import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:drift/drift.dart' show Value;
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/space/space_repository.dart';
import 'package:makolo_mobile/features/space/space_shell_routes.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/network/api_error.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/features/space/space_ownership_flow.dart';
import 'package:makolo_mobile/features/space/space_ownership_candidate_dialog.dart';
import 'package:makolo_mobile/design/action_controls.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

const session = AuthSession(
  accessToken: 'token',
  refreshToken: 'refresh',
  profileId: 'profile-a',
  localSessionId: 'session-a',
);
final space = SpaceActorIdentity(id: 'space-a', slug: 'space-a');
const normal = {
  'membership_id': 'member-a',
  'profile': {'id': 'target-a', 'name': 'Collaborateur'},
  'current_owner': false,
  'can_add_coowner': true,
  'can_transmit': true,
};
const coowner = {
  'membership_id': 'member-b',
  'profile': {'id': 'target-b', 'name': 'Copropriétaire'},
  'current_owner': true,
  'can_add_coowner': false,
  'can_transmit': true,
};

MockResponse options({
  List<Object> rows = const [normal, coowner],
  String spaceId = 'space-a',
  String profileId = 'profile-a',
}) => MockResponse(
  jsonEncode({
    'space_id': spaceId,
    'viewer_profile_id': profileId,
    'candidates': rows,
  }),
  200,
);

MockResponse receipt({
  String profileId = 'profile-a',
  String target = 'target-a',
  String membership = 'member-a',
  bool relinquish = false,
}) => MockResponse(
  jsonEncode({
    'ownership_change': {
      'space_id': 'space-a',
      'actor_profile_id': profileId,
      'target_membership_id': membership,
      'target_profile_id': target,
      'actor_relinquished': relinquish,
      'kind': relinquish ? 'ownership_transmitted' : 'coowner_added',
    },
  }),
  200,
);

class _ActorStore implements ActorContextStore {
  ActorContext value = SpaceActorContext(space: space);
  @override
  Future<ActorContext> readActorContext(String profileId) async => value;
  @override
  Future<void> writeActorContext(String profileId, ActorContext context) async {
    value = context;
  }

  @override
  Future<void> removeActorContext(String profileId) async {
    value = const PersonalActorContext();
  }
}

void main() {
  late MemoryTokenStore tokens;
  late SpaceOwnershipFlow flow;
  late bool contextCurrent;
  late int gets;
  late int posts;
  late Future<MockResponse> Function(MockRequest) responder;

  setUp(() {
    tokens = MemoryTokenStore(session: session);
    contextCurrent = true;
    gets = 0;
    posts = 0;
    responder = (request) async =>
        request.method == 'GET' ? options() : receipt();
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        expect(
          request.url.path,
          '/api/v1/organizations/workspaces/space-a/ownership/transfer/',
        );
        if (request.method == 'GET') {
          gets++;
        } else {
          posts++;
        }
        return responder(request);
      }).dio,
    );
    flow = SpaceOwnershipFlow(
      api: api,
      space: space,
      session: session,
      contextIsCurrent: () => contextCurrent,
    );
  });

  test(
    'owner modes distinguish a new appointment from transmission to a coowner',
    () async {
      final add = await flow.prepare(SpaceOwnershipMode.addCoowner);
      final transmit = await flow.prepare(SpaceOwnershipMode.transmit);
      expect(add.map((row) => row.profileId), ['target-a']);
      expect(transmit.map((row) => row.profileId), ['target-a', 'target-b']);
      expect(posts, 0);
      responder = (request) async {
        if (request.method == 'GET') return options();
        expect(jsonDecode(request.body), {
          'target_membership_id': 'member-b',
          'expected_target_profile_id': 'target-b',
          'expected_target_owner': true,
          'relinquish_current_owner': true,
        });
        return receipt(
          target: 'target-b',
          membership: 'member-b',
          relinquish: true,
        );
      };
      await flow.confirm(SpaceOwnershipMode.transmit, transmit.last);
      expect(posts, 1);
      expect(gets, 3);
    },
  );

  test(
    'a recipient becoming coowner before confirmation must be selected again',
    () async {
      final chosen = (await flow.prepare(SpaceOwnershipMode.addCoowner)).single;
      responder = (_) async => options(
        rows: [
          {...normal, 'current_owner': true, 'can_add_coowner': false},
        ],
      );
      await expectLater(
        flow.confirm(SpaceOwnershipMode.addCoowner, chosen),
        throwsA(isA<SpaceOwnershipCandidateChanged>()),
      );
      expect(posts, 0);
    },
  );

  test(
    'other Space and self are refused by the owner-options parser',
    () async {
      responder = (_) async => options(spaceId: 'space-b');
      await expectLater(
        flow.prepare(SpaceOwnershipMode.addCoowner),
        throwsFormatException,
      );
      responder = (_) async => options(
        rows: [
          {
            ...normal,
            'profile': {'id': 'profile-a', 'name': 'Moi'},
          },
        ],
      );
      await expectLater(
        flow.prepare(SpaceOwnershipMode.addCoowner),
        throwsFormatException,
      );
      expect(posts, 0);
    },
  );

  test(
    'context change during re-read does not dispatch an ownership action',
    () async {
      final chosen = (await flow.prepare(SpaceOwnershipMode.addCoowner)).single;
      final entered = Completer<void>();
      final pending = Completer<MockResponse>();
      responder = (_) async {
        entered.complete();
        return pending.future;
      };
      final action = flow.confirm(SpaceOwnershipMode.addCoowner, chosen);
      final rejected = expectLater(
        action,
        throwsA(isA<SpaceOwnershipContextChanged>()),
      );
      await entered.future;
      contextCurrent = false;
      pending.complete(options());
      await rejected;
      expect(posts, 0);
    },
  );

  test(
    'new session of same Profile cannot borrow the old confirmation',
    () async {
      final chosen = (await flow.prepare(SpaceOwnershipMode.addCoowner)).single;
      await tokens.writeSession(session.copyWith(localSessionId: 'session-b'));
      await expectLater(
        flow.confirm(SpaceOwnershipMode.addCoowner, chosen),
        throwsA(isA<MakoloRequestCancelled>()),
      );
      expect(posts, 0);
    },
  );

  test(
    'exact receipt is required and a wrong ACK never resends automatically',
    () async {
      final chosen = (await flow.prepare(SpaceOwnershipMode.addCoowner)).single;
      responder = (request) async {
        if (request.method == 'GET') return options();
        expect(jsonDecode(request.body), {
          'target_membership_id': 'member-a',
          'expected_target_profile_id': 'target-a',
          'expected_target_owner': false,
          'relinquish_current_owner': false,
        });
        return receipt(target: 'another-profile');
      };
      await expectLater(
        flow.confirm(SpaceOwnershipMode.addCoowner, chosen),
        throwsFormatException,
      );
      expect(posts, 1);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'ownership depth offers two explicit effects and the owner supplies each candidate set',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final store = ProfileStore(db, 'profile-a');
      final actor = await ActorContextController.restore(
        profileId: 'profile-a',
        store: _ActorStore(),
      );
      addTearDown(actor.dispose);
      final repo = WorkspaceContextRepository(
        database: db,
        store: store,
        profileId: 'profile-a',
        actorContext: actor,
      );
      await store.putProjection(
        kind: SpaceSyncKeys.inventoryProjectionKind,
        schemaVersion: 1,
        payload: {
          'items': [
            {
              'id': space.id,
              'slug': space.slug,
              'name': 'Espace A',
              'archetype': 'generic',
              'lifecycle': 'active',
              'limited_to_activities': false,
            },
          ],
        },
      );
      final source = repo.usSource(space);
      await store.putProjection(
        kind: source.projectionKind,
        resourceKey: source.resourceKey,
        schemaVersion: 1,
        payload: {
          'identity': {'id': space.id, 'slug': space.slug, 'name': 'Espace A'},
          'authority': {'scope': 'space', 'limited_to_activities': false},
          'ownership': {'items': []},
          'capabilities': {'manage_team': true, 'manage_ownership': true},
          'handoffs': {'ownership': '/space/space-a/us/ownership'},
        },
      );
      await db
          .into(db.syncSources)
          .insertOnConflictUpdate(
            SyncSourcesCompanion.insert(
              profileId: 'profile-a',
              sourceKey: source.sourceKey,
              route: source.path,
              lastSuccessAt: Value(DateTime.now().toUtc()),
            ),
          );
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.method == 'GET') {
            gets++;
            return options(
              rows: [
                normal,
                for (var i = 0; i < 60; i++)
                  {
                    ...normal,
                    'membership_id': 'member-filler-$i',
                    'profile': {'id': 'filler-$i', 'name': 'Agent $i'},
                  },
                coowner,
              ],
            );
          }
          posts++;
          expect(jsonDecode(request.body), {
            'target_membership_id': 'member-b',
            'expected_target_profile_id': 'target-b',
            'expected_target_owner': true,
            'relinquish_current_owner': true,
          });
          return receipt(
            target: 'target-b',
            membership: 'member-b',
            relinquish: true,
          );
        }).dio,
      );
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        database: db,
        store: store,
        api: api,
        actorContext: actor,
        space: repo,
      );
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: SpaceNousDepthScreen(
            runtime: runtime,
            slug: 'space-a',
            depth: 'ownership',
          ),
        ),
      );
      Future<void> waitFor(Finder finder) async {
        for (var frame = 0; frame < 120; frame++) {
          await tester.runAsync(
            () => Future<void>.delayed(const Duration(milliseconds: 10)),
          );
          await tester.pump(const Duration(milliseconds: 25));
          if (finder.evaluate().isNotEmpty) break;
        }
        expect(tester.takeException(), isNull);
        expect(finder, findsWidgets);
      }

      await waitFor(find.text('Ajouter un copropriétaire'));
      expect(find.text('Ajouter un copropriétaire'), findsOneWidget);
      expect(find.text('Transmettre mon rôle de propriétaire'), findsOneWidget);
      await tester.tap(find.text('Ajouter un copropriétaire'));
      await waitFor(find.textContaining('Vous conservez votre rôle'));
      await tester.pump(const Duration(milliseconds: 300));
      expect(find.textContaining('Vous conservez votre rôle'), findsOneWidget);
      final search = find.byKey(const ValueKey('ownership-candidate-search'));
      await tester.enterText(search, 'Copropriétaire');
      await tester.pump();
      expect(
        find.text('Aucun collaborateur ne correspond à la recherche.'),
        findsOneWidget,
      );
      expect(find.text('Copropriétaire (déjà propriétaire)'), findsNothing);
      expect(posts, 0);
      final preflightReads = gets;
      await tester.enterText(search, 'Collaborateur');
      await tester.pump();
      expect(gets, preflightReads);
      final member = find.byKey(const ValueKey('ownership-candidate-member-a'));
      expect(member, findsOneWidget);
      await tester.tap(member);
      await tester.pump();
      expect(find.text('Personne choisie : Collaborateur'), findsOneWidget);
      await tester.tap(find.text('Annuler'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 350));
      expect(find.byType(AlertDialog), findsNothing);
      expect(posts, 0);
      await tester.tap(find.text('Transmettre mon rôle de propriétaire'));
      await waitFor(find.textContaining('Vous renoncerez à votre rôle'));
      await tester.pump(const Duration(milliseconds: 300));
      expect(
        find.textContaining('Vous renoncerez à votre rôle'),
        findsOneWidget,
      );
      await tester.enterText(search, 'Copropriétaire');
      await tester.pump();
      await tester.tap(find.text('Copropriétaire (déjà propriétaire)'));
      await tester.pump();
      expect(
        find.text('Personne choisie : Copropriétaire (déjà propriétaire)'),
        findsOneWidget,
      );
      await tester.tap(find.text('Confirmer la transmission'));
      await waitFor(find.text('Transmission confirmée.'));
      await tester.pump(const Duration(milliseconds: 300));
      expect(posts, 1);
      expect(find.text('Transmission confirmée.'), findsOneWidget);
      expect(find.text('Ajouter un copropriétaire'), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );
  testWidgets('long list search and homonyms preserve explicit exact choice', (
    tester,
  ) async {
    final candidates = [
      for (var i = 0; i < 80; i++)
        SpaceOwnershipCandidate(
          membershipId: 'member-$i',
          profileId: 'profile-$i',
          name: i >= 78 ? 'Même nom' : 'Collaborateur $i',
          currentOwner: false,
          canAddCoowner: true,
          canTransmit: true,
        ),
    ];
    SpaceOwnershipCandidate? result;
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: Builder(
          builder: (context) => Scaffold(
            body: TextButton(
              onPressed: () async {
                result = await showDialog<SpaceOwnershipCandidate>(
                  context: context,
                  builder: (_) => SpaceOwnershipCandidateDialog(
                    mode: SpaceOwnershipMode.addCoowner,
                    candidates: candidates,
                  ),
                );
              },
              child: const Text('Ouvrir'),
            ),
          ),
        ),
      ),
    );
    final search = find.byKey(const ValueKey('ownership-candidate-search'));
    MakoloActionButton confirm() => tester.widget<MakoloActionButton>(
      find.widgetWithText(MakoloActionButton, 'Confirmer l’ajout'),
    );
    await tester.tap(find.text('Ouvrir'));
    await tester.pumpAndSettle();
    expect(confirm().onPressed, isNull);
    await tester.enterText(search, 'MÊME NOM');
    await tester.pumpAndSettle();
    expect(find.text('Même nom'), findsNWidgets(2));
    expect(find.text('Référence du profil : profile-78'), findsOneWidget);
    expect(find.text('Référence du profil : profile-79'), findsOneWidget);
    expect(confirm().onPressed, isNull);
    await tester.tap(
      find.byKey(const ValueKey('ownership-candidate-member-79')),
    );
    await tester.pumpAndSettle();
    expect(find.text('Personne choisie : Même nom'), findsOneWidget);
    expect(confirm().onPressed, isNotNull);
    // Narrowing to another profile cannot silently switch the selection.
    await tester.enterText(search, 'profile-78');
    await tester.pumpAndSettle();
    expect(confirm().onPressed, isNull);
    expect(result, isNull);
    await tester.tap(
      find.byKey(const ValueKey('ownership-candidate-member-78')),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Confirmer l’ajout'));
    await tester.pumpAndSettle();
    expect(result?.membershipId, 'member-78');
    await tester.tap(find.text('Ouvrir'));
    await tester.pumpAndSettle();
    expect(confirm().onPressed, isNull);
    await tester.enterText(search, 'personne absente');
    await tester.pumpAndSettle();
    expect(
      find.text('Aucun collaborateur ne correspond à la recherche.'),
      findsOneWidget,
    );
    await tester.tap(find.text('Annuler'));
    await tester.pumpAndSettle();
    expect(result, isNull);
  });
}
