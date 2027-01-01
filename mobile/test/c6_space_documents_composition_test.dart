import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/resources/resource_presentation.dart';
import 'package:makolo_mobile/features/space/space_document_detail_screen.dart';
import 'package:makolo_mobile/features/space/space_documents_screen.dart';
import 'package:makolo_mobile/features/space/space_repository.dart';
import 'package:makolo_mobile/features/space/space_resource_family_screen.dart';
import 'package:makolo_mobile/features/space/space_resource_item_screen.dart';
import 'package:makolo_mobile/features/space/space_us_resources_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';

class _LocalActorStore implements ActorContextStore {
  ActorContext current = const PersonalActorContext();

  @override
  Future<ActorContext> readActorContext(String profileId) async => current;

  @override
  Future<void> writeActorContext(String profileId, ActorContext value) async {
    current = value;
  }

  @override
  Future<void> removeActorContext(String profileId) async {
    current = const PersonalActorContext();
  }
}

void main() {
  testWidgets('Nous resources uses the shared Resources hub presentation', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final store = ProfileStore(database, 'profile-a');
    final actor = await ActorContextController.restore(
      profileId: 'profile-a',
      store: _LocalActorStore(),
    );
    addTearDown(actor.dispose);
    await actor.selectSpace(SpaceActorIdentity(id: 'space-a', slug: 'atelier'));
    final repository = WorkspaceContextRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
      actorContext: actor,
    );
    await store.putProjection(
      kind: SpaceSyncKeys.resourcesProjectionKind,
      resourceKey: SpaceSyncKeys.resourcesResourceKey('space-a'),
      schemaVersion: 1,
      payload: {
        'space_id': 'space-a',
        'visibility': 'visible',
        'kind': 'document',
        'count': 2,
        'total_count': 5,
        'counts': {
          'document': 2,
          'asset': 0,
          'template': 2,
          'theme': 1,
          'credential': 0,
          'received_title': 0,
        },
        'items': const [],
        'has_more': false,
        'next_offset': 0,
      },
    );
    await store.putProjection(
      kind: SpaceProjectionKind.us.wireValue,
      resourceKey: SpaceSyncKeys.resourceKey('space-a'),
      schemaVersion: 1,
      payload: {
        'handoffs': {'resources': '/space/atelier/us/resources'},
      },
    );
    final tokens = MemoryTokenStore(
      session: const AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
    );
    final runtime = AppRuntime(
      tokens: tokens,
      session: const AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
      recovery: SessionRecoveryController(),
      actorContext: actor,
      database: database,
      store: store,
      space: repository,
    );

    await tester.pumpWidget(
      MaterialApp(
        home: SpaceUsResourcesScreen(runtime: runtime, slug: 'atelier'),
      ),
    );
    await tester.pump();

    expect(find.text('Nos ressources'), findsOneWidget);
    // The shared Resources hub is a lazy ListView: the sixth entry may not
    // be mounted at the default 800x600 viewport. Verify the complete
    // presentation contract, then traverse every actual, scrollable entry.
    final hub = tester.widget<ResourceHubScaffold>(
      find.byType(ResourceHubScaffold),
    );
    final expected = <String, int?>{
      'Nos documents': 2,
      'Nos médias': null,
      'Nos modèles': 2,
      'Nos thèmes': 1,
      'Titres émis': null,
      'Titres reçus': null,
    };
    expect(
      hub.entries.map((entry) => entry.title).toList(),
      expected.keys.toList(),
    );
    expect(hub.entries.length, 6);
    for (final entry in hub.entries) {
      expect(entry.count, expected[entry.title]);
      expect(entry.onTap, isNotNull);
    }
    for (final title in expected.keys) {
      final label = find.text(title);
      await tester.scrollUntilVisible(
        label,
        120,
        scrollable: find.byType(Scrollable).first,
      );
      expect(label, findsOneWidget);
      expect(
        find.ancestor(of: label, matching: find.byType(ResourceHubEntry)),
        findsOneWidget,
      );
      expect(find.text('0'), findsNothing);
      expect(find.text('Passeports émis'), findsNothing);
    }
    expect(find.text('Ressources de cet Espace'), findsNothing);
    expect(find.byType(ChoiceChip), findsNothing);
    expect(find.byTooltip('Actualiser'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
    // Let Drift release StreamBuilder subscriptions before closing the DB.
    await tester.pumpAndSettle();
  });

  testWidgets('Space resource rows expose a detail action and detail screen', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final store = ProfileStore(database, 'profile-a');
    final actor = await ActorContextController.restore(
      profileId: 'profile-a',
      store: _LocalActorStore(),
    );
    addTearDown(actor.dispose);
    await actor.selectSpace(SpaceActorIdentity(id: 'space-a', slug: 'atelier'));
    final repository = WorkspaceContextRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
      actorContext: actor,
    );
    await store.putProjection(
      kind: SpaceSyncKeys.resourceFamilyProjectionKind,
      resourceKey: SpaceSyncKeys.resourceFamilyResourceKey('space-a', 'asset'),
      schemaVersion: 1,
      payload: {
        'space_id': 'space-a',
        'visibility': 'visible',
        'kind': 'asset',
        'count': 1,
        'counts': const <String, int>{'asset': 1},
        'total_count': 1,
        'items': [
          {
            'kind': 'asset',
            'id': '42',
            'title': 'Média de présentation',
            'detail': 'Image appartenant à cet Espace',
            'owner': 'presentations',
            'metadata': {
              'mime_type': 'image/png',
              'size': 2048,
              'created_at': '2026-11-21T10:00:00Z',
              'uses': [
                {
                  'id': 'use-1',
                  'activity_id': 'activity-1',
                  'activity_title': 'Forum des membres',
                  'purpose_label': 'Comprendre',
                  'state_label': 'Brouillon',
                  'alt_text': 'Photo du forum',
                },
              ],
              'use_count': 1,
            },
          },
        ],
        'has_more': false,
        'next_offset': 1,
      },
    );
    final tokens = MemoryTokenStore(
      session: const AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
    );
    final runtime = AppRuntime(
      tokens: tokens,
      session: const AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
      recovery: SessionRecoveryController(),
      actorContext: actor,
      database: database,
      store: store,
      space: repository,
    );

    await tester.pumpWidget(
      MaterialApp(
        home: SpaceResourceFamilyScreen(
          runtime: runtime,
          slug: 'atelier',
          kind: 'asset',
        ),
      ),
    );
    await tester.pump();

    final tile = tester.widget<ListTile>(find.byType(ListTile).first);
    expect(tile.onTap, isNotNull);
    expect(find.byIcon(Icons.chevron_right_rounded), findsOneWidget);

    await tester.pumpWidget(
      MaterialApp(
        home: SpaceResourceItemScreen(
          runtime: runtime,
          slug: 'atelier',
          kind: 'asset',
          id: '42',
        ),
      ),
    );
    await tester.pump();

    expect(find.text('Média de présentation'), findsOneWidget);
    expect(find.text('Utilisé dans'), findsOneWidget);
    expect(find.text('Forum des membres'), findsOneWidget);
    expect(find.text('Comprendre · Brouillon'), findsOneWidget);
    expect(find.text('Informations du fichier'), findsOneWidget);
    expect(find.text('image/png'), findsNothing);
    await tester.pumpWidget(const SizedBox.shrink());
    // Let Drift release StreamBuilder subscriptions before closing the DB.
    await tester.pumpAndSettle();
  });

  testWidgets(
    'Space document detail shares the Resources presentation without duplicate versions',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      final actor = await ActorContextController.restore(
        profileId: 'profile-a',
        store: _LocalActorStore(),
      );
      addTearDown(actor.dispose);
      await actor.selectSpace(
        SpaceActorIdentity(id: 'space-a', slug: 'atelier'),
      );
      const documentId = '00000000-0000-4000-8000-000000000001';
      final repository = WorkspaceContextRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
        actorContext: actor,
      );
      await store.putProjection(
        kind: SpaceSyncKeys.documentDetailProjectionKind,
        resourceKey: SpaceSyncKeys.documentDetailResourceKey(
          'space-a',
          documentId,
        ),
        schemaVersion: 1,
        payload: {
          'document': {
            'id': documentId,
            'title': 'Statuts du collectif',
            'visibility': 'restricted',
            'latest_version': 1,
            'versions': [
              {
                'id': '00000000-0000-4000-8000-000000000002',
                'number': 1,
                'mime_type': 'application/pdf',
              },
            ],
          },
          'can_manage': true,
          'shares': <Object>[],
        },
      );
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'access',
          refreshToken: 'refresh',
          profileId: 'profile-a',
        ),
      );
      final runtime = AppRuntime(
        tokens: tokens,
        session: const AuthSession(
          accessToken: 'access',
          refreshToken: 'refresh',
          profileId: 'profile-a',
        ),
        recovery: SessionRecoveryController(),
        actorContext: actor,
        database: database,
        store: store,
        space: repository,
      );

      await tester.pumpWidget(
        MaterialApp(
          home: SpaceDocumentDetailScreen(
            runtime: runtime,
            slug: 'atelier',
            documentId: documentId,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byType(ResourceDocumentHeader), findsOneWidget);
      expect(find.text('Statuts du collectif'), findsOneWidget);
      expect(find.text('Version 1'), findsOneWidget);
      expect(find.text('Versions précédentes'), findsNothing);
      expect(find.byTooltip('Historique des versions'), findsNothing);
      expect(find.text('Nouvelle version'), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      // Let Drift release StreamBuilder subscriptions before closing the DB.
      await tester.pumpAndSettle();
    },
  );

  testWidgets(
    'Space documents retain prior list on outage but revoke on 403 or switch',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      final actor = await ActorContextController.restore(
        profileId: 'profile-a',
        store: _LocalActorStore(),
      );
      addTearDown(actor.dispose);
      await actor.selectSpace(
        SpaceActorIdentity(id: 'space-a', slug: 'atelier'),
      );
      var failure = 0;
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'access',
          refreshToken: 'refresh',
          profileId: 'profile-a',
        ),
      );
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          expect(
            request.url.path,
            '/api/v1/organizations/workspaces/atelier/documents/',
          );
          if (failure != 0) {
            return MockResponse('{"detail":"owner unavailable"}', failure);
          }
          return MockResponse(
            jsonEncode({
              'space_id': 'space-a',
              'count': 1,
              'items': [
                {
                  'id': '00000000-0000-4000-8000-000000000001',
                  'title': 'Document déjà connu',
                  'visibility': 'restricted',
                  'latest_version': 1,
                },
              ],
              'can_manage': true,
              'has_more': false,
              'next_offset': 1,
            }),
            200,
          );
        }).dio,
      );
      addTearDown(api.close);
      final sync = SyncEngine(
        api: api,
        store: store,
        database: database,
        profileId: 'profile-a',
      );
      final repository = WorkspaceContextRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
        actorContext: actor,
        sync: sync,
      );
      final runtime = AppRuntime(
        tokens: tokens,
        session: const AuthSession(
          accessToken: 'access',
          refreshToken: 'refresh',
          profileId: 'profile-a',
        ),
        recovery: SessionRecoveryController(),
        actorContext: actor,
        api: api,
        database: database,
        store: store,
        sync: sync,
        space: repository,
      );
      await tester.pumpWidget(
        MaterialApp(
          home: SpaceDocumentsScreen(runtime: runtime, slug: 'atelier'),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Nos documents'), findsOneWidget);
      expect(find.text('1'), findsOneWidget);
      expect(find.text('Document déjà connu'), findsOneWidget);
      expect(find.byTooltip('Ajouter'), findsOneWidget);
      expect(find.byTooltip('Rechercher'), findsOneWidget);
      expect(find.byType(TextField), findsNothing);

      failure = 503;
      await tester.tap(find.byTooltip('Actualiser'));
      await tester.pumpAndSettle();
      expect(find.text('Document déjà connu'), findsOneWidget);
      expect(find.textContaining('dernière consultation'), findsNothing);
      expect(find.textContaining('Actualisation indisponible'), findsNothing);
      expect(
        find.byTooltip('Ajouter'),
        findsNothing,
        reason: 'Old list never grants fresh upload authority',
      );

      failure = 403;
      await tester.tap(find.byTooltip('Actualiser'));
      await tester.pumpAndSettle();
      expect(find.text('Document déjà connu'), findsNothing);
      expect(find.textContaining('non accessibles'), findsOneWidget);

      await actor.selectPersonal();
      await tester.pumpAndSettle();
      expect(find.text('Document déjà connu'), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      // Let Drift release StreamBuilder subscriptions before closing the DB.
      await tester.pumpAndSettle();
    },
  );
  testWidgets(
    'An empty Space document snapshot stops claiming completeness after a failed refresh',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      final actor = await ActorContextController.restore(
        profileId: 'profile-a',
        store: _LocalActorStore(),
      );
      addTearDown(actor.dispose);
      await actor.selectSpace(
        SpaceActorIdentity(id: 'space-a', slug: 'atelier'),
      );
      var unavailable = false;
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'access',
          refreshToken: 'refresh',
          profileId: 'profile-a',
        ),
      );
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (unavailable) {
            return MockResponse('{"detail":"unavailable"}', 503);
          }
          return MockResponse(
            jsonEncode({
              'space_id': 'space-a',
              'count': 0,
              'items': <Object>[],
              'can_manage': false,
              'has_more': false,
              'next_offset': 0,
            }),
            200,
          );
        }).dio,
      );
      addTearDown(api.close);
      final sync = SyncEngine(
        api: api,
        store: store,
        database: database,
        profileId: 'profile-a',
      );
      final repository = WorkspaceContextRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
        actorContext: actor,
        sync: sync,
      );
      final runtime = AppRuntime(
        tokens: tokens,
        session: const AuthSession(
          accessToken: 'access',
          refreshToken: 'refresh',
          profileId: 'profile-a',
        ),
        recovery: SessionRecoveryController(),
        actorContext: actor,
        api: api,
        database: database,
        store: store,
        sync: sync,
        space: repository,
      );

      await tester.pumpWidget(
        MaterialApp(
          home: SpaceDocumentsScreen(runtime: runtime, slug: 'atelier'),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Aucun document pour le moment.'), findsOneWidget);

      unavailable = true;
      await tester.tap(find.byTooltip('Actualiser'));
      await tester.pumpAndSettle();
      expect(find.text('Aucun document pour le moment.'), findsNothing);
      expect(find.text('Aucun document à afficher.'), findsOneWidget);
      expect(find.textContaining('dernière consultation'), findsNothing);
      expect(find.text('0'), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      // Let Drift release StreamBuilder subscriptions before closing the DB.
      await tester.pumpAndSettle();
    },
  );
  test('Space resource continuation shares owner projection, rejects drift and scoped refusal', () async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final store = ProfileStore(database, 'profile-a');
    final actor = await ActorContextController.restore(
      profileId: 'profile-a',
      store: _LocalActorStore(),
    );
    addTearDown(actor.dispose);
    final space = SpaceActorIdentity(id: 'space-a', slug: 'atelier');
    await actor.selectSpace(space);
    final tokens = MemoryTokenStore(
      session: const AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
    );
    var failure = 0;
    var count = 21;
    final requests = <int>[];
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        expect(
          request.url.path,
          '/api/v1/organizations/workspaces/atelier/us/resources/',
        );
        final offset = int.parse(request.url.queryParameters['offset']!);
        expect(request.url.queryParameters['kind'], 'template');
        requests.add(offset);
        if (offset > 0 && failure != 0) {
          return MockResponse('{"detail":"owner unavailable"}', failure);
        }
        final items = [
          for (
            var index = offset;
            index < count && index < offset + 20;
            index++
          )
            {'id': 'row-$index', 'kind': 'template', 'title': 'Modèle $index'},
        ];
        return MockResponse(
          jsonEncode({
            'space_id': 'space-a',
            'kind': 'template',
            'visibility': 'visible',
            'counts': {'template': count},
            'count': count,
            'total_count': count,
            'items': items,
            'has_more': offset + items.length < count,
            'next_offset': offset + items.length,
          }),
          200,
        );
      }).dio,
    );
    addTearDown(api.close);
    final sync = SyncEngine(
      api: api,
      store: store,
      database: database,
      profileId: 'profile-a',
    );
    final repository = WorkspaceContextRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
      actorContext: actor,
      sync: sync,
    );
    final source = repository.resourceFamilySource(space, 'template');
    Future<List> rows() async =>
        (await repository.readResourceFamily(
              space,
              'template',
            ))!.payload['items']
            as List;
    await repository.refreshResourceFamily(space, 'template');
    expect(await rows(), hasLength(20));
    failure = 503;
    await repository.loadMoreResourceFamily(space, 'template');
    expect(await rows(), hasLength(20));
    failure = 0;
    await Future.wait([
      repository.loadMoreResourceFamily(space, 'template'),
      repository.loadMoreResourceFamily(space, 'template'),
    ]);
    expect(await rows(), hasLength(21));
    expect((await rows()).last['id'], 'row-20');
    expect(requests, [0, 20, 20]);
    await repository.loadMoreResourceFamily(space, 'template');
    expect(requests, [0, 20, 20]);
    await repository.refreshResourceFamily(space, 'template');
    count = 0;
    await repository.loadMoreResourceFamily(space, 'template');
    expect(await rows(), isEmpty);
    expect(requests.sublist(requests.length - 2), [20, 0]);
    count = 21;
    await repository.refreshResourceFamily(space, 'template');
    failure = 403;
    await repository.loadMoreResourceFamily(space, 'template');
    expect(await repository.readResourceFamily(space, 'template'), isNull);
    expect((await repository.readSource(source)).invalidated, isTrue);
  });

  testWidgets(
    'Space resource continuation opens the acquired owner detail and clears changed context',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      final actor = await ActorContextController.restore(
        profileId: 'profile-a',
        store: _LocalActorStore(),
      );
      addTearDown(actor.dispose);
      final space = SpaceActorIdentity(id: 'space-a', slug: 'atelier');
      await actor.selectSpace(space);
      const session = AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      );
      final tokens = MemoryTokenStore(session: session);
      final requested = <int>[];
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          expect(
            request.url.path,
            '/api/v1/organizations/workspaces/atelier/us/resources/',
          );
          expect(request.url.queryParameters['kind'], 'template');
          final offset = int.parse(request.url.queryParameters['offset']!);
          requested.add(offset);
          final items = [
            for (var index = offset; index < 21 && index < offset + 20; index++)
              {
                'id': 'item-$index',
                'kind': 'template',
                'title': 'Modèle $index',
                'owner': 'presentations',
                'metadata': {'version_number': 1},
              },
          ];
          return MockResponse(
            jsonEncode({
              'space_id': 'space-a',
              'kind': 'template',
              'visibility': 'visible',
              'counts': {'template': 21},
              'count': 21,
              'total_count': 21,
              'items': items,
              'has_more': offset + items.length < 21,
              'next_offset': offset + items.length,
            }),
            200,
          );
        }).dio,
      );
      addTearDown(api.close);
      final sync = SyncEngine(
        api: api,
        store: store,
        database: database,
        profileId: 'profile-a',
      );
      final repository = WorkspaceContextRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
        actorContext: actor,
        sync: sync,
      );
      await tester.runAsync(
        () => repository.refreshResourceFamily(space, 'template'),
      );
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        actorContext: actor,
        api: api,
        database: database,
        store: store,
        sync: sync,
        space: repository,
      );
      final router = GoRouter(
        initialLocation: '/space/atelier/us/resources/template',
        routes: [
          GoRoute(
            path: '/space/atelier/us/resources/template',
            builder: (_, _) => SpaceResourceFamilyScreen(
              runtime: runtime,
              slug: 'atelier',
              kind: 'template',
            ),
          ),
          GoRoute(
            path: '/space/atelier/us/resources/template/:id',
            builder: (_, state) => SpaceResourceItemScreen(
              runtime: runtime,
              slug: 'atelier',
              kind: 'template',
              id: state.pathParameters['id']!,
            ),
          ),
        ],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(MaterialApp.router(routerConfig: router));
      await tester.pumpAndSettle();
      await tester.scrollUntilVisible(find.text('Voir la suite'), 400);
      await tester.runAsync(() => tester.tap(find.text('Voir la suite')));
      var observed = 0;
      for (var frame = 0; frame < 120; frame++) {
        await tester.runAsync(
          () => Future<void>.delayed(const Duration(milliseconds: 10)),
        );
        await tester.pump(const Duration(milliseconds: 25));
        observed =
            await tester.runAsync(() async {
              final page = await repository.readResourceFamily(
                space,
                'template',
              );
              return (page?.payload['items'] as List?)?.length ?? 0;
            }) ??
            0;
        if (observed == 21) break;
      }
      expect(observed, 21);
      await tester.scrollUntilVisible(find.text('Modèle 20'), 250);
      expect(requested, [0, 20]);
      expect(find.text('Voir la suite'), findsNothing);
      await tester.tap(find.text('Modèle 20'));
      await tester.pumpAndSettle();
      // Imperative GoRouter pushes may preserve the browser URL. Verify the
      // real route builder and the exact path parameter from the pushed page.
      final detail = find.byType(SpaceResourceItemScreen);
      expect(detail, findsOneWidget);
      expect(tester.widget<SpaceResourceItemScreen>(detail).id, 'item-20');
      expect(find.text('Modèle 20'), findsOneWidget);
      expect(requested, [0, 20]);
      await tester.runAsync(
        () => actor.selectSpace(
          SpaceActorIdentity(id: 'space-b', slug: 'ailleurs'),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Modèle 20'), findsNothing);
      expect(
        find.text('Cette ressource n’est plus disponible.'),
        findsOneWidget,
      );
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpAndSettle();
    },
  );

  testWidgets(
    'same slug and resource id under a different runtime never retains old Profile snapshot',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final space = SpaceActorIdentity(id: 'same-space', slug: 'atelier');
      Future<AppRuntime> runtime(String profile, String title) async {
        final store = ProfileStore(database, profile);
        final actor = await ActorContextController.restore(
          profileId: profile,
          store: _LocalActorStore(),
        );
        addTearDown(actor.dispose);
        await actor.selectSpace(space);
        final repository = WorkspaceContextRepository(
          database: database,
          store: store,
          profileId: profile,
          actorContext: actor,
        );
        await store.putProjection(
          kind: SpaceSyncKeys.resourceFamilyProjectionKind,
          resourceKey: SpaceSyncKeys.resourceFamilyResourceKey(
            space.id,
            'template',
          ),
          schemaVersion: 1,
          payload: {
            'space_id': space.id,
            'kind': 'template',
            'visibility': 'visible',
            'count': 1,
            'counts': {'template': 1},
            'total_count': 1,
            'items': [
              {
                'id': 'same-item',
                'kind': 'template',
                'title': title,
                'owner': 'presentations',
                'metadata': {'version_number': 1},
              },
            ],
            'has_more': false,
            'next_offset': 1,
          },
        );
        final session = AuthSession(
          accessToken: 'access-$profile',
          refreshToken: 'refresh-$profile',
          profileId: profile,
        );
        return AppRuntime(
          tokens: MemoryTokenStore(session: session),
          session: session,
          recovery: SessionRecoveryController(),
          actorContext: actor,
          database: database,
          store: store,
          space: repository,
        );
      }

      final before = await runtime('profile-a', 'Seulement A');
      final after = await runtime('profile-b', 'Seulement B');
      Widget family(AppRuntime r) => MaterialApp(
        home: SpaceResourceFamilyScreen(
          runtime: r,
          slug: 'atelier',
          kind: 'template',
        ),
      );
      Widget detail(AppRuntime r) => MaterialApp(
        home: SpaceResourceItemScreen(
          runtime: r,
          slug: 'atelier',
          kind: 'template',
          id: 'same-item',
        ),
      );
      await tester.pumpWidget(family(before));
      await tester.pumpAndSettle();
      expect(find.text('Seulement A'), findsOneWidget);
      await tester.pumpWidget(family(after));
      expect(find.text('Seulement A'), findsNothing);
      await tester.pumpAndSettle();
      expect(find.text('Seulement B'), findsOneWidget);
      await tester.pumpWidget(detail(before));
      await tester.pumpAndSettle();
      expect(find.text('Seulement A'), findsOneWidget);
      await tester.pumpWidget(detail(after));
      expect(find.text('Seulement A'), findsNothing);
      await tester.pumpAndSettle();
      expect(find.text('Seulement B'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpAndSettle();
    },
  );
}
