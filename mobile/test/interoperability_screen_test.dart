import 'dart:convert';
import 'dart:io';

import 'fakes.dart';
import 'dio_testing.dart';
import 'support/presentation_harness.dart';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';
import 'package:makolo_mobile/features/interoperability/connections_screen.dart';
import 'package:makolo_mobile/features/interoperability/connection_detail_screen.dart';
import 'package:makolo_mobile/repositories/interoperability_repository.dart';
import 'package:makolo_mobile/sync/sync_status.dart';

Future<AppRuntime> _runtimeWithPayload(
  Map<String, dynamic> payload, {
  required MakoloDatabase database,
}) async {
  final store = ProfileStore(database, 'profile-a');
  await store.putProjection(
    kind: ProfileInteroperabilityRepository.projectionKind,
    schemaVersion: 1,
    payload: payload,
  );
  return _runtimeWithStore(store, database);
}

AppRuntime _runtimeWithStore(ProfileStore store, MakoloDatabase database) {
  return AppRuntime(
    tokens: MemoryTokenStore(
      session: const AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
    ),
    session: const AuthSession(
      accessToken: 'access',
      refreshToken: 'refresh',
      profileId: 'profile-a',
    ),
    recovery: SessionRecoveryController(),
    database: database,
    store: store,
    interoperability: ProfileInteroperabilityRepository(store),
  );
}

Map<String, dynamic> _payload({
  List<Map<String, dynamic>> providers = const [],
  List<Map<String, dynamic>> connections = const [],
  List<Map<String, dynamic>> actions = const [],
  List<Map<String, dynamic>> extensions = const [],
}) {
  return {
    'schema_version': 'z16.v1',
    'context': 'profile',
    'providers': providers,
    'connections': connections,
    'actions': actions,
    'extensions': extensions,
    'webhooks': <Object>[],
    'links': {'self': '/api/v1/me/interoperability/'},
  };
}

Future<void> _unmount(WidgetTester tester) async {
  await tester.pumpWidget(const SizedBox.shrink());
  await tester.pump(const Duration(seconds: 1));
}

void _localTest(
  String description,
  Future<void> Function(WidgetTester) exercise,
) => PresentationHarness.testWithLocalStorage(description, exercise);

void main() {
  _localTest('Profile Connexions renders a stable honest empty state', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final runtime = await _runtimeWithPayload(_payload(), database: database);

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: ProfileConnectionsScreen(runtime: runtime),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    expect(find.text('Connexions'), findsOneWidget);
    expect(find.text('Découvrir'), findsOneWidget);
    expect(find.text('Mes connexions'), findsOneWidget);
    expect(
      find.textContaining('Service Connexions indisponible'),
      findsOneWidget,
    );
    expect(find.textContaining('Marketplace'), findsNothing);
    expect(find.textContaining('Connecter'), findsNothing);
  });

  _localTest(
    'Profile Connexions keeps scopes isolated and humanizes capabilities',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final runtime = await _runtimeWithPayload(
        _payload(
          connections: [
            {
              'id': 'profile-connection',
              'scope': 'profile',
              'owner': 'intelligence',
              'provider_protocol': 'openai_compatible',
              'display_name': 'Mon service',
              'available': true,
              'connected': true,
              'usable': true,
              'manageable': true,
              'enabled': true,
              'status': 'connected',
              'health': 'healthy',
              'capabilities': ['text_generate'],
              'permissions': {'use': true, 'manage': true},
              'encrypted_secret': 'never-render-me',
            },
            {
              'id': 'space-connection',
              'scope': 'space',
              'owner': 'intelligence',
              'provider_protocol': 'openai_compatible',
              'display_name': 'Service Espace',
              'available': true,
              'connected': true,
              'usable': true,
              'manageable': true,
              'enabled': true,
              'status': 'connected',
              'health': 'healthy',
              'capabilities': ['text_generate'],
              'permissions': {'use': true, 'manage': true},
            },
          ],
        ),
        database: database,
      );

      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: ProfileConnectionsScreen(runtime: runtime),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 50));

      expect(find.text('Mon service'), findsOneWidget);
      await tester.tap(find.text('Mon service'));
      await tester.pumpAndSettle();
      expect(find.text('Ce service est prêt à être utilisé.'), findsOneWidget);
      expect(find.textContaining('Connecté et disponible'), findsOneWidget);
      expect(find.textContaining('Génération de texte'), findsOneWidget);
      expect(find.text('Service Espace'), findsNothing);
      expect(find.textContaining('never-render-me'), findsNothing);
      expect(find.textContaining('openai_compatible'), findsNothing);
      expect(find.textContaining('text_generate'), findsNothing);
      expect(find.textContaining('Déconnecter'), findsNothing);
      expect(find.text('Gérer la connexion'), findsNothing);
      expect(find.textContaining('Gestion suspendue'), findsOneWidget);
      expect(find.byType(TextFormField), findsNothing);
    },
  );

  _localTest('Profile Connexions preserves distinct connection states', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final runtime = await _runtimeWithPayload(
      _payload(
        connections: [
          {
            'id': 'disabled',
            'scope': 'profile',
            'owner': 'intelligence',
            'provider_protocol': 'protocol',
            'display_name': 'Service désactivé',
            'available': true,
            'connected': true,
            'usable': false,
            'manageable': true,
            'enabled': false,
            'status': 'disabled',
            'health': 'healthy',
            'capabilities': <String>[],
            'permissions': {'use': false, 'manage': true},
          },
          {
            'id': 'degraded',
            'scope': 'profile',
            'owner': 'intelligence',
            'provider_protocol': 'protocol',
            'display_name': 'Service dégradé',
            'available': true,
            'connected': true,
            'usable': true,
            'manageable': true,
            'enabled': true,
            'status': 'connected',
            'health': 'degraded',
            'capabilities': <String>[],
            'permissions': {'use': true, 'manage': true},
          },
          {
            'id': 'unavailable',
            'scope': 'profile',
            'owner': 'intelligence',
            'provider_protocol': 'protocol',
            'display_name': 'Service indisponible',
            'available': true,
            'connected': true,
            'usable': false,
            'manageable': true,
            'enabled': true,
            'status': 'connected',
            'health': 'unavailable',
            'capabilities': <String>[],
            'permissions': {'use': false, 'manage': true},
          },
          {
            'id': 'unknown',
            'scope': 'profile',
            'owner': 'intelligence',
            'provider_protocol': 'protocol',
            'display_name': 'Service à vérifier',
            'available': true,
            'connected': true,
            'usable': false,
            'manageable': true,
            'enabled': true,
            'status': 'connected',
            'health': 'unknown',
            'capabilities': <String>[],
            'permissions': {'use': false, 'manage': true},
          },
        ],
      ),
      database: database,
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: ProfileConnectionsScreen(runtime: runtime),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    expect(find.text('Désactivé'), findsOneWidget);
    expect(find.text('Connecté · disponibilité réduite'), findsOneWidget);
    expect(find.text('Momentanément indisponible'), findsOneWidget);
    expect(find.text('Connecté · état à vérifier'), findsOneWidget);
    for (final entry in {
      'Service désactivé': 'Cette connexion est désactivée.',
      'Service dégradé': 'Le service peut être temporairement limité.',
      'Service indisponible': 'Le service ne répond pas actuellement.',
      'Service à vérifier': 'La disponibilité doit être vérifiée.',
    }.entries) {
      final service = find.text(entry.key);
      await tester.ensureVisible(service);
      await tester.tap(service);
      await tester.pumpAndSettle();
      expect(find.text(entry.value), findsOneWidget);
      expect(find.text('Gérer la connexion'), findsNothing);
      await tester.pageBack();
      await tester.pumpAndSettle();
    }
  });

  _localTest('Profile Connexions renders authorized actions and extensions', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final runtime = await _runtimeWithPayload(
      _payload(
        providers: [
          {
            'code': 'provider_internal_code',
            'available': true,
            'capabilities': ['text_generate'],
          },
        ],
        actions: [
          {
            'code': 'calendar.create',
            'capability': 'calendar.write',
            'owner': 'activities',
            'requires_connection': true,
            'available': false,
            'authorized': true,
            'idempotency_required': true,
          },
          {
            'code': 'private.denied',
            'capability': 'private',
            'owner': 'private',
            'requires_connection': false,
            'available': true,
            'authorized': false,
            'idempotency_required': false,
          },
        ],
        extensions: [
          {
            'code': 'profile.helper',
            'actions': ['calendar.create'],
            'read_projections': <String>[],
            'ui_slots': <String>[],
            'available': true,
            'enabled': true,
          },
        ],
      ),
      database: database,
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: ProfileConnectionsScreen(runtime: runtime),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    // Registry metadata is not a connectable owner offer. Never display
    // executable-looking cards for it in the personal connection catalogue.
    expect(find.text('Service disponible'), findsNothing);
    expect(find.text('Calendar create'), findsNothing);
    expect(find.text('Private denied'), findsNothing);
    expect(find.text('Profile helper'), findsNothing);
    expect(find.textContaining('provider_internal_code'), findsNothing);
    expect(find.byType(FilledButton), findsNothing);
  });

  testWidgets('personal Intelligence shows a real Discovery continuation', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final runtime = await _runtimeWithPayload(
      _payload(
        connections: [
          {
            'id': 'research',
            'scope': 'profile',
            'owner': 'intelligence',
            'provider_protocol': 'tavily_search',
            'display_name': 'Recherche externe',
            'available': true,
            'connected': true,
            'usable': true,
            'manageable': true,
            'enabled': true,
            'status': 'connected',
            'health': 'unknown',
            'capabilities': ['web_research'],
          },
          {
            'id': 'space',
            'scope': 'space',
            'owner': 'intelligence',
            'provider_protocol': 'tavily_search',
            'display_name': 'Service autre contexte',
            'available': true,
            'connected': true,
            'usable': true,
            'manageable': true,
            'enabled': true,
            'status': 'connected',
            'health': 'healthy',
            'capabilities': ['web_research'],
          },
        ],
      ),
      database: database,
    );
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: ProfileConnectionsScreen(runtime: runtime),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));
    expect(find.text('Recherche externe'), findsOneWidget);
    expect(find.text('Service autre contexte'), findsNothing);
    await tester.tap(find.text('Recherche externe'));
    await tester.pumpAndSettle();
    expect(
      find.byKey(const Key('discover-from-connection-research')),
      findsOneWidget,
    );
    expect(
      find.byKey(const Key('discover-from-connection-space')),
      findsNothing,
    );
    // Cached connection data does not reopen the mutation controls.
    expect(find.text('Désactiver'), findsNothing);
    expect(find.text('Remplacer la clé API'), findsNothing);
    expect(find.text('Retirer de Makolo'), findsNothing);
    await _unmount(tester);
  });

  testWidgets('cached Discover handoff opens only the personal surface', (
    tester,
  ) async {
    var mutations = 0;
    var ownerCurrent = true;
    final router = GoRouter(
      routes: [
        GoRoute(
          path: '/',
          builder: (_, _) => ConnectionDetailScreen.connected(
            connection: const InteroperabilityConnectionProjection(
              id: 'cached-personal',
              displayName: 'Recherche externe',
              owner: 'intelligence',
              scope: 'profile',
              providerProtocol: 'tavily_search',
              available: true,
              connected: true,
              usable: true,
              manageable: true,
              enabled: true,
              status: 'connected',
              health: 'unknown',
              capabilities: ['web_research'],
            ),
            mutationsEnabled: false,
            isOwnerCurrent: () => ownerCurrent,
            onManage: (_, _) async {
              mutations += 1;
              return false;
            },
          ),
        ),
        GoRoute(
          path: '/discover',
          builder: (_, _) =>
              const Scaffold(body: Text('Personal Discover destination')),
        ),
      ],
    );
    addTearDown(router.dispose);
    await tester.pumpWidget(MaterialApp.router(routerConfig: router));
    await tester.pumpAndSettle();
    expect(find.text('Gérer la connexion'), findsNothing);
    expect(find.text('Désactiver'), findsNothing);
    expect(find.text('Remplacer la clé API'), findsNothing);
    expect(find.text('Retirer de Makolo'), findsNothing);
    ownerCurrent = false; // Profile scope changed after the detail opened.
    await tester.tap(
      find.byKey(const Key('discover-from-connection-cached-personal')),
    );
    await tester.pumpAndSettle();
    expect(find.text('Personal Discover destination'), findsNothing);
    expect(mutations, 0);
    ownerCurrent = true;
    await tester.tap(
      find.byKey(const Key('discover-from-connection-cached-personal')),
    );
    await tester.pumpAndSettle();
    expect(find.text('Personal Discover destination'), findsOneWidget);
    expect(mutations, 0);
  });

  testWidgets('ineligible cached connections do not offer Discover handoff', (
    tester,
  ) async {
    for (final variant in [
      ('space', true, true, true, 'intelligence', ['web_research']),
      ('profile', false, true, true, 'intelligence', ['web_research']),
      ('profile', true, false, true, 'intelligence', ['web_research']),
      ('profile', true, true, false, 'intelligence', ['web_research']),
      ('profile', true, true, true, 'other', ['web_research']),
      ('profile', true, true, true, 'intelligence', ['other']),
    ]) {
      await tester.pumpWidget(
        MaterialApp(
          home: ConnectionDetailScreen.connected(
            connection: InteroperabilityConnectionProjection(
              id: 'ineligible',
              displayName: 'Service',
              owner: variant.$5,
              scope: variant.$1,
              providerProtocol: 'tavily_search',
              available: true,
              connected: true,
              usable: variant.$3,
              manageable: variant.$4,
              enabled: variant.$2,
              status: 'connected',
              health: 'unknown',
              capabilities: variant.$6,
            ),
            mutationsEnabled: false,
            isOwnerCurrent: () => true,
            onManage: (_, _) async => throw StateError('No mutation allowed'),
          ),
        ),
      );
      await tester.pump();
      expect(
        find.byKey(const Key('discover-from-connection-ineligible')),
        findsNothing,
      );
      expect(find.text('Gérer la connexion'), findsNothing);
    }
  });

  _localTest('offline cached connections remain visible without explanation', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final runtime = await _runtimeWithPayload(
      _payload(
        connections: [
          {
            'id': 'cached',
            'scope': 'profile',
            'owner': 'intelligence',
            'provider_protocol': 'protocol',
            'display_name': 'Service en cache',
            'available': true,
            'connected': true,
            'usable': true,
            'manageable': true,
            'enabled': true,
            'status': 'connected',
            'health': 'healthy',
            'capabilities': <String>[],
            'permissions': {'use': true, 'manage': true},
          },
        ],
      ),
      database: database,
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: SyncStatusScope(
          status: const SyncStatus(state: SyncVisualState.offline),
          child: ProfileConnectionsScreen(runtime: runtime),
        ),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    expect(find.text('Service en cache'), findsOneWidget);
    expect(find.textContaining('Dernier état connu'), findsNothing);
    expect(
      find.text('La gestion de ces connexions nécessite une vérification.'),
      findsOneWidget,
    );
    await tester.tap(find.text('Service en cache'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Gestion suspendue'), findsOneWidget);
    expect(find.text('Gérer la connexion'), findsNothing);
    expect(find.byType(TextFormField), findsNothing);
  });

  _localTest('offline without cache degrades only Connexions', (tester) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final store = ProfileStore(database, 'profile-a');
    final runtime = _runtimeWithStore(store, database);

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: SyncStatusScope(
          status: const SyncStatus(state: SyncVisualState.offline),
          child: ProfileConnectionsScreen(runtime: runtime),
        ),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    expect(find.text('Aucune connexion disponible.'), findsOneWidget);
    expect(
      find.byKey(const Key('profile-connections-offline-empty')),
      findsOneWidget,
    );
  });

  _localTest('refresh uses Z16 and retains a known connection after failure', (
    tester,
  ) async {
    var online = true;
    var serviceName = 'Service initial';
    final tokens = MemoryTokenStore(
      session: const AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
    );
    final requests = <MockRequest>[];
    final client = MockClient((request) async {
      requests.add(request);
      if (request.method != 'GET') {
        throw StateError('Read-only fixture received a mutation');
      }
      if (request.url.path == '/api/v1/me/intelligence/connections/') {
        return const MockResponse('{"offers":[]}', 200);
      }
      if (request.url.path != '/api/v1/me/interoperability/') {
        throw StateError('Unexpected owner route: ${request.url.path}');
      }
      if (!online) throw const SocketException('offline');
      return MockResponse(
        jsonEncode(
          _payload(
            connections: [
              {
                'id': 'personal-connection',
                'scope': 'profile',
                'owner': 'intelligence',
                'provider_protocol': 'openai_compatible',
                'display_name': serviceName,
                'available': true,
                'connected': true,
                'usable': true,
                'manageable': true,
                'enabled': true,
                'status': 'connected',
                'health': 'healthy',
                'capabilities': ['text_generate'],
              },
            ],
          ),
        ),
        200,
      );
    });
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      dio: client.dio,
      tokenStore: tokens,
    );
    addTearDown(api.close);
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final store = ProfileStore(database, 'profile-a');
    final sync = SyncEngine(
      api: api,
      store: store,
      database: database,
      profileId: 'profile-a',
    );
    final runtime = AppRuntime(
      tokens: tokens,
      session: const AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
      recovery: SessionRecoveryController(),
      database: database,
      store: store,
      interoperability: ProfileInteroperabilityRepository(store),
      api: api,
      sync: sync,
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: ProfileConnectionsScreen(runtime: runtime),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 150));
    await tester.tap(find.text('Mes connexions'));
    await tester.pump();
    expect(find.text('Service initial'), findsOneWidget);

    serviceName = 'Service actualisé';
    await tester.tap(find.byTooltip('Actualiser les connexions'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 150));
    expect(find.text('Service actualisé'), findsOneWidget);
    expect(find.text('Service initial'), findsNothing);
    await tester.tap(find.text('Service actualisé'));
    await tester.pumpAndSettle();
    expect(find.text('Gérer la connexion'), findsOneWidget);
    expect(find.textContaining('Gestion suspendue'), findsNothing);
    await tester.pageBack();
    await tester.pumpAndSettle();

    online = false;
    await tester.tap(find.byTooltip('Actualiser les connexions'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 150));
    expect(find.text('Service actualisé'), findsOneWidget);
    expect(find.text('Service initial'), findsNothing);
    expect(
      find.text('La gestion de ces connexions nécessite une vérification.'),
      findsOneWidget,
    );
    expect(find.textContaining('Dernier état connu'), findsNothing);
    expect(
      requests.where(
        (request) => request.url.path == '/api/v1/me/interoperability/',
      ),
      hasLength(3),
    );
    expect(
      requests.where(
        (request) => request.url.path == '/api/v1/me/intelligence/connections/',
      ),
      isNotEmpty,
    );
    expect(
      requests.every(
        (request) =>
            request.method == 'GET' &&
            const {
              '/api/v1/me/interoperability/',
              '/api/v1/me/intelligence/connections/',
            }.contains(request.url.path),
      ),
      isTrue,
    );
    await tester.tap(find.text('Service actualisé'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Gestion suspendue'), findsOneWidget);
    expect(find.text('Gérer la connexion'), findsNothing);
  });

  _localTest('an absent projection without a sync owner never spins forever', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final store = ProfileStore(database, 'profile-a');
    final runtime = _runtimeWithStore(store, database);

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: ProfileConnectionsScreen(runtime: runtime),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    expect(find.text('Impossible de vérifier vos connexions.'), findsOneWidget);
    expect(find.byType(CircularProgressIndicator), findsNothing);
    expect(find.text('Aucune connexion pour le moment'), findsNothing);
  });

  _localTest('wide and text scale remain a readable pane', (tester) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final runtime = await _runtimeWithPayload(
      _payload(
        connections: [
          {
            'id': 'wide',
            'scope': 'profile',
            'owner': 'intelligence',
            'provider_protocol': 'protocol',
            'display_name': 'Service large',
            'available': true,
            'connected': true,
            'usable': true,
            'manageable': false,
            'enabled': true,
            'status': 'connected',
            'health': 'healthy',
            'capabilities': ['text_generate'],
            'permissions': {'use': true, 'manage': false},
          },
        ],
      ),
      database: database,
    );

    await tester.binding.setSurfaceSize(const Size(1400, 1000));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context)
              .copyWith(textScaler: const TextScaler.linear(1.6)),
          child: child!,
        ),
        home: ProfileConnectionsScreen(runtime: runtime),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    expect(find.text('Service large'), findsOneWidget);
    expect(
      find.text('La gestion de ces connexions nécessite une vérification.'),
      findsNothing,
    );
    expect(find.textContaining('Dernier état connu'), findsNothing);
    expect(tester.takeException(), isNull);
    await tester.tap(find.text('Service large'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Génération de texte'), findsOneWidget);
    expect(
      find.text('Aucune gestion directe disponible dans ce contexte.'),
      findsOneWidget,
    );
    expect(tester.takeException(), isNull);
  });
}
