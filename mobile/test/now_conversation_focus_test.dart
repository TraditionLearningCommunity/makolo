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
        await tester.tap(find.text('Répondre').last);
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
}
