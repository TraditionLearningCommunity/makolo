import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/continuity/conversation_repository.dart';
import 'package:makolo_mobile/features/continuity/conversation_screens.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';
import 'package:makolo_mobile/features/now/now_screen.dart';
import 'package:makolo_mobile/features/now/now_selector.dart';
import 'package:makolo_mobile/navigation/destination.dart';
import 'package:makolo_mobile/presentation/contracts/now_presentation.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

const conversation = 'aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa';
const question = 'bbbbbbbb-bbbb-4bbb-bbbb-bbbbbbbbbbbb';
const information = 'cccccccc-cccc-4ccc-cccc-cccccccccccc';
const detail = '/api/v1/conversations/$conversation/';

Map<String, dynamic> situation(
  String point,
  String capability,
  String label,
) => {
  'id': 'now-$point',
  'human_context': label,
  'state_meaning': 'Une intervention est attendue.',
  'dimension': 'action',
  'source': {'kind': 'conversation', 'id': conversation},
  'handoffs': [
    {'type': 'owner', 'target': 'conversation', 'id': conversation},
  ],
  'links': {'detail': '$detail?focus_point=$point'},
  'capabilities': [capability],
  'business_actions': [
    {'capability': capability, 'label': label, 'interaction_depth': 'focused'},
  ],
};

void main() {
  testWidgets('two distinct Now Point actions open exact focus and return', (
    tester,
  ) async {
    final now = DateTime.utc(2026, 12, 31);
    final selection = const NowSelector().select(
      projection: StoredProjection(
        kind: 'personal.now',
        schemaVersion: 1,
        receivedAt: now,
        payload: {
          'items': [
            situation(question, 'respond', 'Répondre'),
            situation(information, 'acknowledge', 'Confirmer la lecture'),
          ],
        },
      ),
      now: now,
    );
    final opened = <String?>[];
    await PresentationHarness.pump(
      tester,
      child: Builder(
        builder: (context) => NowView(
          selection: selection,
          onOpenOwner: (owner) async {
            final path = NowScreen.ownerPathFor(owner);
            opened.add(path);
            await Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => Scaffold(
                  appBar: AppBar(title: const Text('Conversation')),
                  body: Text(
                    Uri.parse(path!).queryParameters['focus'] ?? 'Fil',
                  ),
                ),
              ),
            );
          },
        ),
      ),
    );
    for (final entry in [
      ('Répondre', question),
      ('Confirmer la lecture', information),
    ]) {
      final action = find.text(entry.$1).last;
      await tester.ensureVisible(action);
      await tester.tap(action);
      await tester.pumpAndSettle();
      expect(find.text(entry.$2), findsOneWidget);
      expect(opened.last, '/conversations/$conversation?focus=${entry.$2}');
      await tester.pageBack();
      await tester.pumpAndSettle();
    }
    expect(opened.length, 2);
  });

  PresentationHarness.testWithLocalStorage(
    'Now owner focus reaches real ConversationDetail and preserves older Point',
    (tester) async {
      final db = MakoloDatabase.memory();
      final store = ProfileStore(db, 'profile-a');
      final requests = <Uri>[];
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: MemoryTokenStore(
          session: const AuthSession(
            accessToken: 'synthetic-access',
            refreshToken: 'synthetic-refresh',
            profileId: 'profile-a',
          ),
        ),
        dio: MockClient((request) async {
          requests.add(request.url);
          if (request.url.path == detail) {
            final focus = request.url.queryParameters['focus_point'];
            return MockResponse(
              jsonEncode({
                'id': conversation,
                'title': 'Coordination',
                'context': {'kind': 'activity', 'label': 'Démarche'},
                'points': [],
                'essential': [],
                'elsewhere': [],
                'focused_point': focus == question
                    ? {
                        'id': question,
                        'title': 'Question du propriétaire',
                        'kind': 'question',
                        'response_mode': 'free_text',
                        'lifecycle': 'open',
                        'can_respond': true,
                        'section': 'focus',
                        'options': [],
                      }
                    : null,
              }),
              200,
            );
          }
          throw StateError('Unexpected owner request');
        }).dio,
      );
      final repository = ConversationRepository(
        database: db,
        store: store,
        profileId: 'profile-a',
        sync: SyncEngine(
          api: api,
          database: db,
          store: store,
          profileId: 'profile-a',
        ),
      );
      try {
        await tester.runAsync(() => repository.refreshDetail(conversation));
        final now = DateTime.utc(2026, 12, 31);
        final selection = const NowSelector().select(
          projection: StoredProjection(
            kind: 'personal.now',
            schemaVersion: 1,
            receivedAt: now,
            payload: {
              'items': [situation(question, 'respond', 'Répondre')],
            },
          ),
          now: now,
        );
        await PresentationHarness.pump(
          tester,
          child: Builder(
            builder: (context) => NowView(
              selection: selection,
              onOpenOwner: (owner) {
                final route = Uri.parse(NowScreen.ownerPathFor(owner)!);
                Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) => ConversationDetailScreen(
                      id: route.pathSegments.last,
                      repository: repository,
                      focusPointId: route.queryParameters['focus'],
                    ),
                  ),
                );
              },
            ),
          ),
        );
        final direct = find.byKey(
          ValueKey('now-point-direct-${selection.situations.single.identity}'),
        );
        expect(direct, findsOneWidget);
        await tester.tap(direct);
        for (var frame = 0; frame < 120; frame++) {
          await tester.pump(const Duration(milliseconds: 25));
          if (find.text('Question du propriétaire').evaluate().isNotEmpty) {
            break;
          }
        }
        expect(
          requests.any(
            (uri) =>
                uri.path == detail &&
                uri.queryParameters['focus_point'] == question,
          ),
          isTrue,
        );
        expect(find.text('Question du propriétaire'), findsOneWidget);
        await tester.pageBack();
        await tester.pumpAndSettle();
        expect(find.text('Répondre'), findsWidgets);
      } finally {
        await tester.pumpWidget(const SizedBox.shrink());
        await tester.pump(Duration.zero);
        await repository.realtime?.dispose();
        await db.close();
      }
    },
  );

  test('owner route safely keeps legacy Conversation when focus is absent or not canonical', () {
    for (final link in [
      null,
      detail,
      '/api/v1/conversations/$information/?focus_point=$question',
      '/api/v1/conversations/$conversation/?focus_point=',
    ]) {
      expect(
        NowScreen.ownerPathFor(
          StructuredDestination(
            kind: 'conversation',
            id: conversation,
            link: link,
          ),
        ),
        '/conversations/$conversation',
      );
    }
  });
  for (final spaceId in <String?>[null, 'space-a']) {
    testWidgets(
      'simple Point title opens precise owner without N2 in ${spaceId ?? "Profile"}',
      (tester) async {
        final now = DateTime.utc(2026, 12, 31);
        final selection = const NowSelector().select(
          projection: StoredProjection(
            kind: spaceId == null ? 'personal.now' : 'space.now',
            schemaVersion: 1,
            receivedAt: now,
            payload: {
              'items': [
                situation(question, 'respond', 'Répondre'),
                situation(information, 'acknowledge', 'Confirmer la lecture'),
              ],
            },
          ),
          now: now,
        );
        final opened = <String?>[];
        final items = selection.situations;
        expect(items.length, 2);
        await PresentationHarness.pump(
          tester,
          child: Builder(
            builder: (context) => NowView(
              selection: selection,
              actorSpaceId: spaceId,
              profileId: 'profile-a',
              onOpenOwner: (owner) async {
                final path = NowScreen.ownerPathFor(
                  owner,
                  actorSpaceId: spaceId,
                );
                opened.add(path);
                await Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) => Scaffold(
                      appBar: AppBar(title: const Text('Conversation')),
                      body: Text(Uri.parse(path!).queryParameters['focus']!),
                    ),
                  ),
                );
              },
            ),
          ),
        );
        for (final point in [question, information]) {
          final item = items.singleWhere(
            (e) => e.ownerDestination?.link?.endsWith(point) == true,
          );
          final title = find.byKey(
            ValueKey('now-point-direct-${item.identity}'),
          );
          expect(title, findsOneWidget);
          expect(
            find.byKey(ValueKey('now-focus-${item.identity}')),
            findsNothing,
          );
          await tester.ensureVisible(title);
          await tester.tap(title);
          await tester.pumpAndSettle();
          expect(find.text(point), findsOneWidget);
          expect(opened.last, '/conversations/$conversation?focus=$point');
          await tester.pageBack();
          await tester.pumpAndSettle();
          expect(
            find.byKey(ValueKey('now-n2-scroll-${item.identity}')),
            findsNothing,
          );
        }
        expect(opened, [
          '/conversations/$conversation?focus=$question',
          '/conversations/$conversation?focus=$information',
        ]);
      },
    );
  }

  testWidgets(
    'legacy or malformed Point focus keeps Now depth and no direct title navigation',
    (tester) async {
      final now = DateTime.utc(2026, 12, 31);
      final raw = situation(question, 'respond', 'Répondre')
        ..['links'] = {'detail': '$detail?focus_point=not-a-uuid'};
      final selection = const NowSelector().select(
        projection: StoredProjection(
          kind: 'personal.now',
          schemaVersion: 1,
          receivedAt: now,
          payload: {
            'items': [raw],
          },
        ),
        now: now,
      );
      final id = selection.situations.single.identity;
      var opened = 0;
      await PresentationHarness.pump(
        tester,
        child: NowView(selection: selection, onOpenOwner: (_) => opened++),
      );
      expect(find.byKey(ValueKey('now-point-direct-$id')), findsNothing);
      final focus = find.byKey(ValueKey('now-focus-$id'));
      expect(focus, findsOneWidget);
      await tester.tap(focus);
      await tester.pumpAndSettle();
      expect(find.byKey(ValueKey('now-n2-scroll-$id')), findsOneWidget);
      expect(opened, 0);
    },
  );

  testWidgets('Point with real preparation retains useful N2', (tester) async {
    final now = DateTime.utc(2026, 12, 31);
    final raw = situation(question, 'respond', 'Répondre')
      ..['makolo_preparation'] = ['Document déjà préparé'];
    final selection = const NowSelector().select(
      projection: StoredProjection(
        kind: 'personal.now',
        schemaVersion: 1,
        receivedAt: now,
        payload: {
          'items': [raw],
        },
      ),
      now: now,
    );
    final id = selection.situations.single.identity;
    var opened = 0;
    await PresentationHarness.pump(
      tester,
      child: NowView(selection: selection, onOpenOwner: (_) => opened++),
    );
    expect(find.byKey(ValueKey('now-point-direct-$id')), findsNothing);
    await tester.tap(find.byKey(ValueKey('now-focus-$id')));
    await tester.pumpAndSettle();
    expect(find.byKey(ValueKey('now-n2-scroll-$id')), findsOneWidget);
    expect(find.text('Document déjà préparé'), findsWidgets);
    expect(opened, 0);
  });

  test(
    'direct handoff excludes extra media, relations and decision actions',
    () {
      const focusOwner = StructuredDestination(
        kind: 'conversation',
        id: conversation,
        link: '$detail?focus_point=$question',
      );
      const focused = NowBusinessActionPresentation(
        capability: 'respond',
        label: 'Répondre',
        interactionDepth: NowInteractionDepth.focused,
      );
      NowSituationPresentation candidate({
        List<NowMediaBindingPresentation> media = const [],
        List<NowRelationPresentation> relations = const [],
        List<NowBusinessActionPresentation> actions = const [focused],
        String? responseLabel = 'Répondre',
      }) => NowSituationPresentation(
        identity: 'point',
        reference: const StructuredDestination(kind: 'now', id: 'point'),
        humanContext: 'Conversation',
        meaning: 'Question reçue',
        emphasis: NowPresentationEmphasis.primary,
        ownerDestination: focusOwner,
        mediaBindings: media,
        relations: relations,
        businessActions: actions,
        responseLabel: responseLabel,
      );
      expect(nowDirectPointHandoff(candidate()), same(focusOwner));
      expect(
        nowDirectPointHandoff(candidate(actions: const [])),
        same(focusOwner),
      );
      expect(
        nowDirectPointHandoff(
          candidate(actions: const [], responseLabel: null),
        ),
        isNull,
      );
      expect(
        nowDirectPointHandoff(
          candidate(
            media: const [
              NowMediaBindingPresentation(
                resourceRef: 'attachment',
                target: NowMediaTarget.subject,
                purpose: NowMediaPurpose.establish,
                kind: NowMediaKind.document,
                authorized: true,
              ),
            ],
          ),
        ),
        isNull,
      );
      expect(
        nowDirectPointHandoff(
          candidate(
            relations: const [
              NowRelationPresentation(kind: 'related', memberIds: ['x', 'y']),
            ],
          ),
        ),
        isNull,
      );
      expect(
        nowDirectPointHandoff(candidate(actions: const [focused, focused])),
        isNull,
      );
      expect(
        nowDirectPointHandoff(
          candidate(
            actions: const [
              NowBusinessActionPresentation(
                capability: 'respond',
                label: 'Répondre',
                interactionDepth: NowInteractionDepth.focused,
                confirmationRequired: true,
              ),
            ],
          ),
        ),
        isNull,
      );
      expect(
        nowDirectPointHandoff(
          candidate(
            actions: const [
              NowBusinessActionPresentation(
                capability: 'accept',
                label: 'Accepter',
                interactionDepth: NowInteractionDepth.directNow,
              ),
            ],
          ),
        ),
        isNull,
      );
    },
  );
}
