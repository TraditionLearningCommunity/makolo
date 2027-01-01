import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/features/continuity/continuity_routes.dart';
import 'package:makolo_mobile/features/continuity/objective_repository.dart';
import 'package:makolo_mobile/features/continuity/dossier_workspace_screen.dart';
import 'package:makolo_mobile/features/continuity/project_workspace_screen.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/continuity/transverse_retrieval_screen.dart';

import 'dio_testing.dart';
import 'fakes.dart';

AppRuntime _runtime(ProfileStore store) => AppRuntime(
  tokens: MemoryTokenStore(),
  session: null,
  recovery: SessionRecoveryController(),
  store: store,
);

class _SpaceActorStore implements ActorContextStore {
  _SpaceActorStore(this.actor);
  ActorContext actor;

  @override
  Future<ActorContext> readActorContext(String profileId) async => actor;

  @override
  Future<void> writeActorContext(String profileId, ActorContext value) async {
    actor = value;
  }

  @override
  Future<void> removeActorContext(String profileId) async {}
}

Map<String, dynamic> _objectiveResult(String kind, String id, String title) {
  final segment = kind == 'dossier' ? 'dossiers' : 'projects';
  return {
    'source': {'kind': kind, 'id': id},
    'title': title,
    'human_type': kind == 'dossier' ? 'Dossier' : 'Projet',
    'relation': kind == 'dossier' ? 'Mon dossier' : 'Mon projet',
    'historical': false,
    'context': 'Mes démarches',
    'destination': kind == 'dossier'
        ? '/objectives/$id/'
        : '/objectives/projects/$id/',
    'owner_api': '/api/v1/objectives/$segment/$id/',
  };
}

MockResponse _objectiveSearch(
  List<Map<String, dynamic>> rows, {
  String actor = 'profile',
}) => MockResponse(
  jsonEncode({
    'data': {
      'actor_context': {'kind': actor},
      'items': rows,
      'page': {'offset': 0, 'limit': 24, 'has_more': false},
      'coverage': {
        'state': 'partial',
        'owners': ['dossier', 'project'],
      },
    },
  }),
  200,
);

void main() {
  testWidgets(
    'PP27 personal search opens both canonical native objective depths',
    (tester) async {
      const dossierId = '00000000-0000-0000-0000-000000000001';
      const projectId = '00000000-0000-0000-0000-000000000002';
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'p1');
      const session = AuthSession(
        accessToken: 'a',
        refreshToken: 'r',
        profileId: 'p1',
      );
      final tokens = MemoryTokenStore(session: session);
      final ownerReads = <String>[];
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.url.path == '/api/v1/me/search/') {
            return _objectiveSearch([
              _objectiveResult('dossier', dossierId, 'Dossier retrouvé'),
              _objectiveResult('project', projectId, 'Projet retrouvé'),
            ]);
          }
          ownerReads.add(request.url.path);
          return const MockResponse('{"detail":"not found"}', 404);
        }).dio,
      );
      addTearDown(api.close);
      final sync = SyncEngine(
        api: api,
        store: store,
        database: database,
        profileId: 'p1',
      );
      final repo = ObjectiveRepository(
        database: database,
        store: store,
        profileId: 'p1',
        sync: sync,
      );
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        store: store,
        database: database,
        api: api,
        objectives: repo,
      );
      final router = GoRouter(
        initialLocation: '/search',
        routes: [
          GoRoute(
            path: '/search',
            builder: (_, _) => TransverseRetrievalScreen(
              runtime: runtime,
              initialQuery: 'retrouvé',
            ),
          ),
          ...continuityRoutes(runtime),
        ],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(MaterialApp.router(routerConfig: router));
      await tester.pumpAndSettle();
      expect(find.text('Dossier retrouvé'), findsOneWidget);
      expect(find.text('Projet retrouvé'), findsOneWidget);
      await tester.tap(find.text('Dossier retrouvé'));
      await tester.pumpAndSettle();
      expect(
        router.routerDelegate.currentConfiguration.last.matchedLocation,
        '/dossiers/$dossierId',
      );
      expect(
        tester
            .widget<DossierWorkspaceScreen>(find.byType(DossierWorkspaceScreen))
            .id,
        dossierId,
      );
      expect(ownerReads, contains('/api/v1/objectives/dossiers/$dossierId/'));
      router.pop();
      await tester.pumpAndSettle();
      await tester.tap(find.text('Projet retrouvé'));
      await tester.pumpAndSettle();
      expect(
        router.routerDelegate.currentConfiguration.last.matchedLocation,
        '/projects/$projectId',
      );
      expect(
        tester
            .widget<ProjectWorkspaceScreen>(find.byType(ProjectWorkspaceScreen))
            .id,
        projectId,
      );
      expect(ownerReads, contains('/api/v1/objectives/projects/$projectId/'));
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpAndSettle();
    },
  );

  testWidgets('PP27 refuses forged owner path and foreign actor result', (
    tester,
  ) async {
    const id = '00000000-0000-0000-0000-000000000001';
    const session = AuthSession(
      accessToken: 'a',
      refreshToken: 'r',
      profileId: 'p1',
    );
    final tokens = MemoryTokenStore(session: session);
    var foreignActor = false;
    var requests = 0;
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        requests++;
        final row = _objectiveResult('dossier', id, 'Dossier non conforme');
        if (!foreignActor) {
          row['owner_api'] = '/api/v1/objectives/projects/$id/';
        }
        return _objectiveSearch([
          row,
        ], actor: foreignActor ? 'space' : 'profile');
      }).dio,
    );
    addTearDown(api.close);
    final runtime = AppRuntime(
      tokens: tokens,
      session: session,
      recovery: SessionRecoveryController(),
      api: api,
    );
    await tester.pumpWidget(
      MaterialApp(
        home: TransverseRetrievalScreen(
          runtime: runtime,
          initialQuery: 'dossier',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Dossier non conforme'), findsNothing);
    expect(requests, 1);
    foreignActor = true;
    await tester.enterText(find.byType(TextField), 'autre dossier');
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();
    expect(requests, greaterThanOrEqualTo(2));
    expect(find.text('Dossier non conforme'), findsNothing);
    expect(find.byIcon(Icons.chevron_right), findsNothing);
  });

  testWidgets(
    'PP27 a new login of the same Profile cannot open a prior result',
    (tester) async {
      const id = '00000000-0000-0000-0000-000000000001';
      const session = AuthSession(
        accessToken: 'a',
        refreshToken: 'r',
        profileId: 'p1',
      );
      final tokens = MemoryTokenStore(session: session);
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient(
          (request) async => _objectiveSearch([
            _objectiveResult('dossier', id, 'Dossier ancien'),
          ]),
        ).dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        api: api,
      );
      await tester.pumpWidget(
        MaterialApp(
          home: TransverseRetrievalScreen(
            runtime: runtime,
            initialQuery: 'dossier',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Dossier ancien'), findsOneWidget);
      await tokens.writeSession(
        const AuthSession(
          accessToken: 'b',
          refreshToken: 's',
          profileId: 'p1',
          localSessionId: 'new-lineage',
        ),
      );
      await tester.tap(find.text('Dossier ancien'));
      await tester.pumpAndSettle();
      expect(find.text('Dossier ancien'), findsNothing);
      expect(
        find.textContaining('Ce contexte n’est plus autorisé'),
        findsOneWidget,
      );
    },
  );

  testWidgets('Space History names its scope once from the owner response', (
    tester,
  ) async {
    final actor = SpaceActorContext(
      space: SpaceActorIdentity(id: 'space-a', slug: 'technical-space-slug'),
    );
    final actorContext = await ActorContextController.restore(
      profileId: 'p1',
      store: _SpaceActorStore(actor),
    );
    addTearDown(actorContext.dispose);
    const session = AuthSession(
      accessToken: 'token',
      refreshToken: 'refresh',
      profileId: 'p1',
    );
    final tokens = MemoryTokenStore(session: session);
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      dio: MockClient(
        (request) async => MockResponse(
          jsonEncode({
            'actor_context': {
              'kind': 'space',
              'id': 'space-a',
              'name': 'Atelier Rivière',
            },
            'items': [],
            'page': {'has_more': false},
            'coverage': {
              'state': 'partial',
              'owners': ['occurrence'],
              'message': 'Séances passées. D’autres événements ne sont pas encore tous réunis ici.',
            },
          }),
          200,
        ),
      ).dio,
      tokenStore: tokens,
    );
    addTearDown(api.close);
    await tester.pumpWidget(
      MaterialApp(
        home: TransverseRetrievalScreen(
          runtime: AppRuntime(
            tokens: tokens,
            session: session,
            recovery: SessionRecoveryController(),
            api: api,
            actorContext: actorContext,
          ),
          spaceActor: actor,
          history: true,
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Historique · Atelier Rivière'), findsOneWidget);
    expect(find.textContaining('technical-space-slug'), findsNothing);
    expect(find.text('0/120'), findsNothing);
    expect(
      find.textContaining(
        'D’autres événements ne sont pas encore tous réunis ici.',
      ),
      findsOneWidget,
    );
    await tester.tap(find.byType(DropdownButtonFormField<String>));
    await tester.pumpAndSettle();
    expect(find.text('Séances passées'), findsOneWidget);
    expect(find.text('Commandes annulées'), findsNothing);
  });

  testWidgets(
    'Space History resets revoked order filter after owner revalidation',
    (tester) async {
      final actor = SpaceActorContext(
        space: SpaceActorIdentity(id: 'space-a', slug: 'atelier'),
      );
      final actorContext = await ActorContextController.restore(
        profileId: 'p1',
        store: _SpaceActorStore(actor),
      );
      addTearDown(actorContext.dispose);
      const session = AuthSession(
        accessToken: 'token',
        refreshToken: 'refresh',
        profileId: 'p1',
      );
      final tokens = MemoryTokenStore(session: session);
      var restricted = false;
      final kinds = <String>[];
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          final kind = request.url.queryParameters['kind'] ?? 'all';
          kinds.add(kind);
          return MockResponse(
            jsonEncode({
              'actor_context': {
                'kind': 'space',
                'id': 'space-a',
                'name': 'Atelier',
              },
              'items': restricted && kind == 'all'
                  ? [
                      {
                        'source': {'kind': 'occurrence', 'id': 'occ-1'},
                        'title': 'Séance autorisée',
                        'occurred_at': '2026-12-20T12:00:00Z',
                        'outcome': {'code': 'completed', 'label': 'Terminée'},
                        'capabilities': ['view_detail'],
                      },
                    ]
                  : [],
              'page': {
                'count': restricted && kind == 'all' ? 1 : 0,
                'has_more': false,
              },
              'coverage': {
                'state': 'partial',
                'owners': ['occurrence', if (!restricted) 'commerce_order'],
                'message': restricted
                    ? 'Séances passées. D’autres événements ne sont pas encore tous réunis ici.'
                    : 'Séances passées et commandes annulées. D’autres événements ne sont pas encore tous réunis ici.',
              },
            }),
            200,
          );
        }).dio,
      );
      addTearDown(api.close);
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloLightTheme(),
          home: TransverseRetrievalScreen(
            runtime: AppRuntime(
              tokens: tokens,
              session: session,
              recovery: SessionRecoveryController(),
              api: api,
              actorContext: actorContext,
            ),
            spaceActor: actor,
            history: true,
          ),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byType(DropdownButtonFormField<String>));
      await tester.pumpAndSettle();
      expect(find.text('Commandes annulées'), findsOneWidget);
      restricted = true;
      await tester.tap(find.text('Commandes annulées'));
      await tester.pumpAndSettle();
      expect(kinds, ['all', 'commerce_order', 'all']);
      expect(find.text('Séance autorisée'), findsOneWidget);
      await tester.tap(find.byType(DropdownButtonFormField<String>));
      await tester.pumpAndSettle();
      expect(find.text('Commandes annulées'), findsNothing);
      await tester.tap(find.text('Tout').last);
      await tester.pumpAndSettle();
      await actorContext.selectPersonal();
      await tester.pumpAndSettle();
      expect(find.text('Séance autorisée'), findsNothing);
      await actorContext.selectSpace(actor.space);
      await tester.pumpAndSettle();
      expect(kinds.last, 'all');
      expect(find.text('Séance autorisée'), findsOneWidget);
    },
  );

  testWidgets('offline Search only returns synced personal owner results', (
    tester,
  ) async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final alice = ProfileStore(db, 'alice');
    await alice.putProjection(
      kind: 'personal.history',
      resourceKey: 'offset:0:limit:24',
      schemaVersion: 1,
      payload: {
        'items': [
          {
            'source': {'kind': 'journey', 'id': 'journey-1'},
            'title': 'Atelier mémorable',
            'outcome': {'label': 'Démarche terminée'},
          },
        ],
        'page': {'offset': 0, 'limit': 24, 'has_more': false},
      },
    );
    await ProfileStore(db, 'bob').putProjection(
      kind: 'personal.history',
      resourceKey: 'offset:0:limit:24',
      schemaVersion: 1,
      payload: {
        'items': [
          {
            'source': {'kind': 'journey', 'id': 'private-journey'},
            'title': 'Atelier privé de Bob',
          },
        ],
        'page': {'offset': 0, 'limit': 24, 'has_more': false},
      },
    );
    await tester.pumpWidget(
      MaterialApp(
        home: TransverseRetrievalScreen(
          runtime: _runtime(alice),
          initialQuery: 'Atelier',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Atelier mémorable'), findsOneWidget);
    expect(find.text('Atelier privé de Bob'), findsNothing);
    expect(find.textContaining('Actualisation indisponible'), findsNothing);
  });

  testWidgets(
    'offline Search reuses acquired Proof and Title owner snapshots',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final store = ProfileStore(db, 'alice');
      await store.putProjection(
        kind: 'personal.proofs',
        resourceKey: 'proofs:0:24',
        schemaVersion: 1,
        payload: {
          'items': [
            {
              'id': 'proof-1',
              'proof_type_label': 'Journey accomplie',
              'status_label': 'Active',
              'activity': {'title': 'Formation Makolo'},
            },
          ],
        },
      );
      await store.putProjection(
        kind: 'personal.titles',
        resourceKey: 'titles:0:24',
        schemaVersion: 1,
        payload: {
          'items': [
            {
              'id': 'credential-1',
              'title': 'Certificat pratique',
              'credential_type_label': 'Certificat de complétion',
              'status_label': 'Valide',
              'issuer': {'name': 'Institut Makolo'},
              'activity': {'title': 'Formation pratique'},
            },
          ],
        },
      );

      await tester.pumpWidget(
        MaterialApp(
          home: TransverseRetrievalScreen(
            runtime: _runtime(store),
            initialQuery: 'Makolo',
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Journey accomplie'), findsOneWidget);
      expect(find.text('Certificat pratique'), findsOneWidget);
      expect(find.byIcon(Icons.verified_outlined), findsOneWidget);
      expect(find.byIcon(Icons.workspace_premium_outlined), findsOneWidget);
      expect(find.byIcon(Icons.chevron_right), findsNWidgets(2));
    },
  );

  testWidgets('account switch does not retain previous Search results', (
    tester,
  ) async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final alice = ProfileStore(db, 'alice');
    final bob = ProfileStore(db, 'bob');
    await alice.putProjection(
      kind: 'personal.history',
      resourceKey: 'offset:0:limit:24',
      schemaVersion: 1,
      payload: {
        'items': [
          {
            'source': {'kind': 'journey', 'id': 'private-a'},
            'title': 'Privé Alice',
          },
        ],
      },
    );
    await tester.pumpWidget(
      MaterialApp(
        home: TransverseRetrievalScreen(
          runtime: _runtime(alice),
          initialQuery: 'Privé',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Privé Alice'), findsOneWidget);

    await tester.pumpWidget(
      MaterialApp(
        home: TransverseRetrievalScreen(
          runtime: _runtime(bob),
          initialQuery: 'Privé',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Privé Alice'), findsNothing);
  });

  testWidgets('1.6 text scale preserves search controls on Compact', (
    tester,
  ) async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    tester.view.devicePixelRatio = 1;
    tester.view.physicalSize = const Size(360, 800);
    addTearDown(() {
      tester.view.resetDevicePixelRatio();
      tester.view.resetPhysicalSize();
    });
    await tester.pumpWidget(
      MaterialApp(
        home: MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.6)),
          child: TransverseRetrievalScreen(
            runtime: _runtime(ProfileStore(db, 'alice')),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byType(TextField), findsOneWidget);
    expect(find.byTooltip('Lancer la recherche'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
  testWidgets('offline Search reuses Moi documents but excludes Space groups', (
    tester,
  ) async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final store = ProfileStore(db, 'alice');
    await store.putProjection(
      kind: 'personal.me',
      resourceKey: 'root',
      schemaVersion: 1,
      payload: {
        'resources': {
          'documents': {
            'items': [
              {'id': 'asset-1', 'title': 'Dossier personnel'},
            ],
          },
        },
        'collectives': {
          'groups': {
            'items': [
              {
                'id': 'space-group',
                'name': 'Dossier du Space',
                'owner': {'kind': 'space', 'id': 's'},
              },
            ],
          },
        },
      },
    );
    await tester.pumpWidget(
      MaterialApp(
        home: TransverseRetrievalScreen(
          runtime: _runtime(store),
          initialQuery: 'Dossier',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Dossier personnel'), findsOneWidget);
    expect(find.text('Dossier du Space'), findsNothing);
    expect(find.text('Document'), findsWidgets);
  });
  testWidgets(
    'typing retains identifiable previous results until the new search',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final store = ProfileStore(db, 'search-user');
      await store.putProjection(
        kind: 'personal.history',
        resourceKey: 'offset:0:limit:24',
        schemaVersion: 1,
        payload: {
          'items': [
            {
              'source': {'kind': 'journey', 'id': 'journey-prior'},
              'title': 'Atelier déjà connu',
              'outcome': {'label': 'Démarche terminée'},
            },
          ],
          'page': {'offset': 0, 'limit': 24, 'has_more': false},
        },
      );
      await tester.pumpWidget(
        MaterialApp(
          home: TransverseRetrievalScreen(
            runtime: _runtime(store),
            initialQuery: 'Atelier',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Atelier déjà connu'), findsOneWidget);
      await tester.enterText(find.byType(TextField), 'Autre recherche');
      await tester.pump();
      expect(find.text('Atelier déjà connu'), findsOneWidget);
      expect(find.text('Résultats précédents'), findsOneWidget);

      await tester.pump(const Duration(milliseconds: 400));
      await tester.pumpAndSettle();
      expect(find.text('Atelier déjà connu'), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );
}
