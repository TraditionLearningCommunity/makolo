import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/access/access_repository.dart';
import 'package:makolo_mobile/features/access/access_collection_screen.dart';
import 'package:makolo_mobile/features/access/access_routes.dart';
import 'package:makolo_mobile/features/continuity/continuity_routes.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/network/api_error.dart';

import 'dio_testing.dart';
import 'fakes.dart';

import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/continuity/history_repository.dart';
import 'package:makolo_mobile/features/continuity/history_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

Map<String, dynamic> _page({
  required String query,
  required String type,
  String title = 'Accès retrouvé du serveur',
  int offset = 0,
  bool hasMore = false,
}) => {
  'filter': type,
  'query': query.isEmpty ? null : query,
  'items': [
    {
      'kind': 'access',
      'source': {'kind': 'access', 'id': 'access-$offset'},
      'title': title,
      'occurred_at': '2026-10-10T13:00:00Z',
      'time_quality': 'owner_event',
      'outcome': {'code': 'used', 'label': 'Utilisé'},
      'capabilities': ['view_detail'],
    },
  ],
  'page': {'offset': offset, 'limit': 24, 'has_more': hasMore},
  'coverage': {
    'state': 'partial',
    'owners': ['access', 'journey'],
  },
};

class _OwnerApi implements MakoloApiClient {
  bool offline = false;
  int totalPages = 1;
  int calls = 0;
  final requests = <Uri>[];
  final emptyQueries = <String>{};
  String? failQueryOnce;
  @override
  Uri get baseUri => Uri.parse('https://makolo.test/');

  @override
  Future<ApiResponse> get(
    String path, {
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
  }) async {
    calls++;
    if (offline) throw StateError('offline');
    final uri = Uri.parse(path);
    requests.add(uri);
    final query = uri.queryParameters['q'] ?? '';
    final type = uri.queryParameters['type'] ?? 'all';
    final offset = int.tryParse(uri.queryParameters['offset'] ?? '0') ?? 0;
    if (query == failQueryOnce) {
      failQueryOnce = null;
      throw StateError('search temporarily unavailable');
    }
    final page = _page(
      query: query,
      type: type,
      offset: offset,
      hasMore: offset ~/ 24 < totalPages - 1,
    );
    if (emptyQueries.contains(query)) page['items'] = [];
    return ApiResponse(
      200,
      jsonEncode({
        'meta': {
          'projection': HistoryRepository.projectionKind,
          'schema_version': 1,
          'scope': 'personal',
          'generated_at': DateTime.now().toUtc().toIso8601String(),
        },
        'data': page,
      }),
      const {'cache-control': 'private, no-store'},
    );
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

void main() {
  setUpAll(() => initializeDateFormatting('fr'));
  testWidgets(
    'Mes accès history handoff opens Accès filter and back keeps the route',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final store = ProfileStore(db, 'profile-a');
      final history = HistoryRepository(
        database: db,
        store: store,
        profileId: 'profile-a',
      );
      final accesses = AccessRepository(
        database: db,
        store: store,
        profileId: 'profile-a',
      );
      final historyPage = _page(
        query: '',
        type: 'all',
        title: 'Accès terminé A',
      );
      (historyPage['items'] as List).add({
        'kind': 'journey',
        'source': {'kind': 'journey', 'id': 'journey-b'},
        'title': 'Démarche terminée B',
        'occurred_at': '2026-10-09T13:00:00Z',
        'time_quality': 'owner_event',
        'outcome': {'code': 'fulfilled', 'label': 'Terminé'},
        'capabilities': ['view_detail'],
      });
      await store.putProjection(
        kind: HistoryRepository.projectionKind,
        resourceKey: history.resourceKey(offset: 0, limit: 24),
        schemaVersion: 1,
        payload: historyPage,
      );
      await store.putProjection(
        kind: AccessRepository.collectionProjectionKind,
        resourceKey: accesses.collectionResourceKey(
          relationship: 'beneficiary',
          offset: 0,
        ),
        schemaVersion: 1,
        payload: {
          'relationship': 'beneficiary',
          'items': [
            {
              'identity': {'kind': 'access', 'id': 'active-access'},
              'relationship': 'beneficiary',
              'state': {'code': 'valid', 'label': 'Valide'},
              'activity': {'id': 'activity-a', 'title': 'Accès actif A'},
              'capabilities': <String>[],
            },
          ],
          'page': {'count': 1, 'offset': 0, 'limit': 24, 'has_more': false},
        },
      );
      const session = AuthSession(
        accessToken: 'token',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      );
      final runtime = AppRuntime(
        tokens: MemoryTokenStore(session: session),
        session: session,
        recovery: SessionRecoveryController(),
        database: db,
        store: store,
        accesses: accesses,
        history: history,
      );
      final router = GoRouter(
        initialLocation: '/accesses',
        routes: [...accessRoutes(runtime), ...continuityRoutes(runtime)],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(
        MaterialApp.router(
          theme: buildMakoloLightTheme(),
          routerConfig: router,
        ),
      );
      await tester.pumpAndSettle();
      final handoff = find.text('Voir les accès terminés');
      await tester.ensureVisible(handoff);
      await tester.tap(handoff);
      await tester.pumpAndSettle();
      expect(
        GoRouterState.of(tester.element(find.byType(HistoryScreen))).uri
            .toString(),
        '/history?type=accesses',
      );
      final chip = tester.widget<ChoiceChip>(
        find.ancestor(
          of: find.text('Accès'),
          matching: find.byType(ChoiceChip),
        ),
      );
      expect(chip.selected, isTrue);
      expect(find.text('Accès terminé A'), findsOneWidget);
      expect(find.text('Démarche terminée B'), findsNothing);
      router.pop();
      await tester.pumpAndSettle();
      expect(
        GoRouterState.of(tester.element(find.byType(AccessCollectionScreen)))
            .uri
            .path,
        '/accesses',
      );
      expect(find.text('Accès actif A'), findsOneWidget);
      router.go('/history?type=journeys');
      await tester.pumpAndSettle();
      expect(find.text('Démarche terminée B'), findsOneWidget);
      expect(find.text('Accès terminé A'), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(Duration.zero);
    },
  );
  test(
    'server History search survives restart in its own Profile and scope',
    () async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final store = ProfileStore(db, 'profile-a');
      final api = _OwnerApi();
      final repo = HistoryRepository(
        database: db,
        store: store,
        profileId: 'profile-a',
        sync: SyncEngine(
          api: api,
          store: store,
          database: db,
          profileId: 'profile-a',
        ),
      );
      await repo.searchPage(query: 'trajet', type: 'accesses');
      api.offline = true;
      final offline = HistoryRepository(
        database: db,
        store: store,
        profileId: 'profile-a',
      );
      final copies = await offline.readCachedSearchPages(
        query: 'trajet',
        type: 'accesses',
      );
      expect(copies, hasLength(1));
      expect(copies.single.payload['items'], isNotEmpty);
      expect(
        await offline.readCachedSearchPages(query: 'autre', type: 'accesses'),
        isEmpty,
      );
      expect(
        await offline.readCachedSearchPages(query: 'trajet', type: 'journeys'),
        isEmpty,
      );
      final other = HistoryRepository(
        database: db,
        store: ProfileStore(db, 'profile-b'),
        profileId: 'profile-b',
      );
      expect(
        await other.readCachedSearchPages(query: 'trajet', type: 'accesses'),
        isEmpty,
      );
      expect(
        await store.readProjection(
          HistoryRepository.projectionKind,
          resourceKey: offline.resourceKey(offset: 0, limit: 24),
        ),
        isNull,
      );
    },
  );

  test(
    'full History can be prepared incrementally and resumed from SQLite',
    () async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final store = ProfileStore(db, 'profile-a');
      final api = _OwnerApi()..totalPages = 2;
      final repo = HistoryRepository(
        database: db,
        store: store,
        profileId: 'profile-a',
        sync: SyncEngine(
          api: api,
          store: store,
          database: db,
          profileId: 'profile-a',
        ),
      );
      expect(await repo.prepareHistoryOffline(maxNewPages: 1), isFalse);
      expect(await repo.readPage(offset: 0), isNotNull);
      expect(await repo.readPage(offset: 24), isNull);
      expect(await repo.prepareHistoryOffline(maxNewPages: 1), isTrue);
      expect(await repo.readPage(offset: 24), isNotNull);
      final acquiredRequests = api.calls;
      api.offline = true;
      expect(await repo.prepareHistoryOffline(), isTrue);
      expect(api.calls, acquiredRequests);
      final otherProfile = HistoryRepository(
        database: db,
        store: ProfileStore(db, 'profile-b'),
        profileId: 'profile-b',
      );
      expect(await otherProfile.readPage(offset: 0), isNull);
    },
  );

  test('old History cannot search using a new Profile session', () async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final store = ProfileStore(db, 'profile-a');
    var calls = 0;
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'access-b',
          refreshToken: 'refresh-b',
          profileId: 'profile-b',
        ),
      ),
      dio: MockClient((_) async {
        calls++;
        throw StateError('Must not transmit the new Profile token');
      }).dio,
    );
    addTearDown(api.close);
    final sync = SyncEngine(
      api: api,
      store: store,
      database: db,
      profileId: 'profile-a',
    );
    final repo = HistoryRepository(
      database: db,
      store: store,
      profileId: 'profile-a',
      sync: sync,
    );
    await store.putProjection(
      kind: HistoryRepository.searchProjectionKind,
      resourceKey: HistoryRepository.searchResourceKey(
        query: 'ancien',
        type: 'all',
        offset: 0,
      ),
      schemaVersion: 1,
      payload: _page(query: 'ancien', type: 'all'),
    );
    await expectLater(
      repo.searchPage(query: 'ancien'),
      throwsA(isA<MakoloRequestCancelled>()),
    );
    expect(calls, 0);
    expect(
      await repo.readCachedSearchPages(query: 'ancien', type: 'all'),
      hasLength(1),
    );
    expect(
      () =>
          HistoryRepository(database: db, store: store, profileId: 'profile-b'),
      throwsArgumentError,
    );
  });

  testWidgets('known search result and event details remain readable offline', (
    tester,
  ) async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final store = ProfileStore(db, 'profile-a');
    final repo = HistoryRepository(
      database: db,
      store: store,
      profileId: 'profile-a',
    );
    await store.putProjection(
      kind: HistoryRepository.projectionKind,
      resourceKey: repo.resourceKey(offset: 0, limit: 24),
      schemaVersion: 1,
      payload: {..._page(query: '', type: 'all', title: 'Événement connu')},
    );
    await store.putProjection(
      kind: HistoryRepository.searchProjectionKind,
      resourceKey: HistoryRepository.searchResourceKey(
        query: 'trajet',
        type: 'all',
        offset: 0,
      ),
      schemaVersion: 1,
      payload: _page(query: 'trajet', type: 'all'),
    );
    String? opened;
    await tester.pumpWidget(
      MaterialApp(
        home: HistoryScreen(
          repository: repo,
          onOpenResource: (kind, id) {
            opened = '$kind:$id';
          },
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).first, 'trajet');
    await tester.pumpAndSettle();
    // The global search shortcut and duplicate isolated magnifier are
    // intentionally absent: one contextual editor now owns the interaction.
    expect(find.byTooltip('Rechercher dans Makolo'), findsNothing);
    expect(find.byTooltip('Rechercher dans l’historique'), findsNothing);
    expect(find.byKey(const Key('history-search-input')), findsOneWidget);
    expect(find.text('Accès retrouvé du serveur'), findsOneWidget);
    expect(find.text('Événement connu'), findsNothing);
    expect(find.text('Utilisé'), findsOneWidget);
    expect(
      find.textContaining('La recherche porte sur les éléments enregistrés'),
      findsNothing,
    );
    await tester.tap(find.text('Accès retrouvé du serveur'));
    await tester.pumpAndSettle();
    final sheet = find.byType(BottomSheet);
    expect(sheet, findsOneWidget);
    expect(
      find.descendant(
        of: sheet,
        matching: find.text('Accès retrouvé du serveur'),
      ),
      findsOneWidget,
    );
    expect(
      find.descendant(of: sheet, matching: find.text('Utilisé')),
      findsOneWidget,
    );
    expect(find.text('Ouvrir le détail'), findsOneWidget);
    expect(opened, isNull);
    await tester.tap(find.text('Ouvrir le détail'));
    await tester.pumpAndSettle();
    expect(opened, 'access:access-0');
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(milliseconds: 1));
  });
  testWidgets(
    'History progressively searches owner and retains criteria on empty or failed result',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final store = ProfileStore(db, 'profile-a');
      final api = _OwnerApi()..emptyQueries.add('aucun');
      final repo = HistoryRepository(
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
      await store.putProjection(
        kind: HistoryRepository.projectionKind,
        resourceKey: repo.resourceKey(offset: 0, limit: 24),
        schemaVersion: 1,
        payload: _page(query: '', type: 'all', title: 'Événement connu'),
      );
      await tester.pumpWidget(
        MaterialApp(
          home: HistoryScreen(repository: repo, onOpenResource: (_, _) {}),
        ),
      );
      await tester.pumpAndSettle();
      final input = find.byKey(const Key('history-search-input'));
      expect(find.text('Événement connu'), findsOneWidget);
      await tester.enterText(input, 'tra');
      await tester.pump(const Duration(milliseconds: 150));
      await tester.enterText(input, 'trajet');
      await tester.pump(const Duration(milliseconds: 400));
      await tester.pumpAndSettle();
      expect(
        api.requests.where((p) => p.queryParameters['q'] == 'tra'),
        isEmpty,
      );
      expect(
        api.requests.where((p) => p.queryParameters['q'] == 'trajet'),
        hasLength(1),
      );
      expect(find.text('Accès retrouvé du serveur'), findsOneWidget);
      await tester.tap(find.widgetWithText(ChoiceChip, 'Accès'));
      await tester.pump(const Duration(milliseconds: 400));
      await tester.pumpAndSettle();
      expect(api.requests.last.queryParameters['type'], 'accesses');
      expect(api.requests.last.queryParameters['q'], 'trajet');
      await tester.enterText(input, 'aucun');
      await tester.pump(const Duration(milliseconds: 400));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('history-search-input')), findsOneWidget);
      expect(
        find.text('Aucun résultat dans les sources consultées.'),
        findsOneWidget,
      );
      expect(find.text('Aucun historique à afficher'), findsNothing);
      expect(find.text('Vous avez tout vu'), findsNothing);
      api.failQueryOnce = 'retenter';
      await tester.enterText(input, 'retenter');
      await tester.pump(const Duration(milliseconds: 400));
      await tester.pumpAndSettle();
      final retry = find.text('Réessayer');
      await tester.ensureVisible(retry);
      await tester.tap(retry);
      await tester.pumpAndSettle();
      expect(
        api.requests.where((p) => p.queryParameters['q'] == 'retenter'),
        hasLength(2),
      );
      expect(api.requests.last.queryParameters['offset'], '0');
      expect(api.requests.last.queryParameters['type'], 'accesses');
      await tester.tap(find.byTooltip('Effacer la recherche'));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('history-search-input')), findsOneWidget);
      expect(find.text('Événement connu'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    },
  );
  testWidgets(
    'a cached later History page cannot certify missing intermediate pages',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final store = ProfileStore(db, 'profile-a');
      final repo = HistoryRepository(
        database: db,
        store: store,
        profileId: 'profile-a',
      );
      await store.putProjection(
        kind: HistoryRepository.projectionKind,
        resourceKey: repo.resourceKey(offset: 0, limit: 24),
        schemaVersion: 1,
        payload: _page(
          query: '',
          type: 'all',
          title: 'Événement connu',
          hasMore: true,
        ),
      );
      await store.putProjection(
        kind: HistoryRepository.projectionKind,
        resourceKey: repo.resourceKey(offset: 48, limit: 24),
        schemaVersion: 1,
        payload: _page(
          query: '',
          type: 'all',
          title: 'Événement plus ancien',
          offset: 48,
        ),
      );
      await tester.pumpWidget(
        MaterialApp(
          home: HistoryScreen(repository: repo, onOpenResource: (_, _) {}),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Événement connu'), findsOneWidget);
      expect(find.text('Événement plus ancien'), findsOneWidget);
      expect(
        find.text('D’autres résultats restent à vérifier.'),
        findsOneWidget,
      );
      expect(
        find.text('Fin des résultats dans les sources consultées.'),
        findsNothing,
      );
      expect(find.text('Vous avez tout vu'), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    },
  );
}
