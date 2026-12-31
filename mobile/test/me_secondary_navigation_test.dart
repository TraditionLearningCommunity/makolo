import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/router.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/auth/login_screen.dart';
import 'package:makolo_mobile/features/me/me_screen.dart';
import 'package:makolo_mobile/features/resources/documents_screen.dart';
import 'package:makolo_mobile/features/resources/resource_repository.dart';
import 'package:makolo_mobile/features/resources/resources_screen.dart';
import 'package:makolo_mobile/features/space/space_shell_routes.dart';
import 'package:makolo_mobile/navigation/primary_navigation.dart';
import 'package:makolo_mobile/navigation/shell_header.dart';
import 'package:makolo_mobile/repositories/personal_repository.dart';

import 'fakes.dart';
import 'support/presentation_harness.dart';

Map<String, dynamic> _empty() => {
  'count': 0,
  'items': <Object>[],
  'has_more': false,
};

class _MemoryActorStore implements ActorContextStore {
  ActorContext _value = const PersonalActorContext();

  @override
  Future<ActorContext> readActorContext(String profileId) async => _value;

  @override
  Future<void> writeActorContext(String profileId, ActorContext context) async {
    _value = context;
  }

  @override
  Future<void> removeActorContext(String profileId) async {
    _value = const PersonalActorContext();
  }
}

Future<AppRuntime> _runtime(
  MakoloDatabase database, {
  ActorContextController? actorContext,
}) async {
  final store = ProfileStore(database, 'profile-a');
  await store.putProjection(
    kind: 'personal.me',
    schemaVersion: 1,
    payload: {
      'actor': {'type': 'profile', 'id': 'profile-a'},
      'identity': {
        'kind': 'profile',
        'id': 'profile-a',
        'display_name': 'Profil de recette',
        'username': 'reader',
      },
      'passport': {
        'available': false,
        'links': {'api': '/api/v1/me/passport/'},
      },
      'considerations': {
        'interests': _empty(),
        'open_to': _empty(),
        'watches': _empty(),
        'bookmarks': _empty(),
        'followed_spaces': _empty(),
        'followed_profiles': _empty(),
      },
      'collectives': {
        'authorized_spaces': _empty(),
        'teams': _empty(),
        'groups': _empty(),
      },
      'resources': {
        'documents': _empty(),
        'proofs': _empty(),
        'credentials': _empty(),
      },
      'links': {'self': '/api/v1/me/'},
    },
  );
  final resources = ResourceRepository(
    database: database,
    store: store,
    profileId: 'profile-a',
  );
  await store.putProjection(
    kind: ResourceRepository.collectionProjectionKind,
    resourceKey: resources.collectionResourceKey(query: '', offset: 0),
    schemaVersion: 1,
    payload: {
      'documents': {
        'count': 0,
        'query': null,
        'view': 'current',
        'sort': 'recent',
        'filters': {'kind': null, 'sensitivity': null},
        'items': const [],
        'page': {'offset': 0, 'limit': 24, 'has_more': false},
      },
    },
  );
  const session = AuthSession(
    accessToken: 'synthetic-access',
    refreshToken: 'synthetic-refresh',
    profileId: 'profile-a',
  );
  return AppRuntime(
    tokens: MemoryTokenStore(session: session),
    session: session,
    recovery: SessionRecoveryController(),
    database: database,
    store: store,
    personal: PersonalRepository(store),
    resources: resources,
    actorContext: actorContext,
  );
}

Future<void> _pumpRouter(WidgetTester tester, GoRouter router) async {
  tester.view.physicalSize = const Size(360, 800);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  await tester.pumpWidget(
    ProviderScope(
      child: MaterialApp.router(
        theme: buildMakoloLightTheme(),
        routerConfig: router,
      ),
    ),
  );
  await tester.pumpAndSettle();
}

void _expectSecondary(String title) {
  expect(find.text(title), findsOneWidget);
  expect(find.byType(MakoloPrimaryHeader), findsNothing);
  expect(find.byType(MakoloBottomNavigation), findsNothing);
  expect(find.byType(AppBar), findsOneWidget);
}

void main() {
  setUp(() => FlutterSecureStorage.setMockInitialValues({}));

  PresentationHarness.testWithLocalStorage(
    'Moi resources and documents use one header and retain root navigation on back',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final runtime = await _runtime(database);
      final router = createMakoloRouter(
        runtime,
        onAuthenticationChanged: () {},
      );
      addTearDown(router.dispose);
      router.go('/me');
      await _pumpRouter(tester, router);
      expect(find.byType(MeScreen), findsOneWidget);
      expect(find.byType(MakoloPrimaryHeader), findsOneWidget);
      expect(find.byType(MakoloBottomNavigation), findsOneWidget);

      final entry = find.byKey(const Key('me-entry-resource_collection'));
      await tester.ensureVisible(entry);
      await tester.pumpAndSettle();
      final scroll = tester.state<ScrollableState>(
        find.byType(Scrollable).first,
      );
      final offset = scroll.position.pixels;
      expect(offset, greaterThan(0));
      await tester.tap(entry);
      await tester.pumpAndSettle();
      expect(
        GoRouterState.of(tester.element(find.byType(ResourcesScreen))).uri.path,
        '/me/resources',
      );
      expect(find.byType(ResourcesScreen), findsOneWidget);
      _expectSecondary('Mes ressources');

      await tester.tap(find.text('Mes documents'));
      await tester.pumpAndSettle();
      expect(
        GoRouterState.of(tester.element(find.byType(DocumentsScreen))).uri.path,
        '/me/resources/documents',
      );
      expect(find.byType(DocumentsScreen), findsOneWidget);
      _expectSecondary('Mes documents');

      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();
      expect(
        GoRouterState.of(tester.element(find.byType(ResourcesScreen))).uri.path,
        '/me/resources',
      );
      expect(find.byType(ResourcesScreen), findsOneWidget);
      _expectSecondary('Mes ressources');
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();
      expect(router.routeInformationProvider.value.uri.path, '/me');
      expect(find.byType(MeScreen), findsOneWidget);
      expect(find.byType(MakoloPrimaryHeader), findsOneWidget);
      expect(find.byType(MakoloBottomNavigation), findsOneWidget);
      expect(
        tester
            .state<ScrollableState>(find.byType(Scrollable).first)
            .position
            .pixels,
        closeTo(offset, 1),
      );
      expect(tester.takeException(), isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'direct personal document route and its ancestor retain one visible header',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final runtime = await _runtime(database);
      final router = createMakoloRouter(
        runtime,
        onAuthenticationChanged: () {},
      );
      addTearDown(router.dispose);
      router.go('/me/resources/documents');
      await _pumpRouter(tester, router);
      _expectSecondary('Mes documents');
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();
      _expectSecondary('Mes ressources');
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();
      expect(find.byType(MeScreen), findsOneWidget);
      expect(find.byType(MakoloPrimaryHeader), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'personal depth above a Space origin preserves the actor and returns to that origin',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final actorContext = await ActorContextController.restore(
        profileId: 'profile-a',
        store: _MemoryActorStore(),
      );
      addTearDown(actorContext.dispose);
      final space = SpaceActorIdentity(id: 'space-a', slug: 'atelier-test');
      await actorContext.selectSpace(space);
      final runtime = await _runtime(database, actorContext: actorContext);
      final router = createMakoloRouter(
        runtime,
        onAuthenticationChanged: () {},
      );
      addTearDown(router.dispose);
      router.go('/space/now');
      await _pumpRouter(tester, router);
      expect(find.byType(SpaceShellRootScreen), findsOneWidget);
      expect(find.text('Métier'), findsOneWidget);

      // Explicit personal destination; no Space workspace repository or
      // authority is fabricated in this navigation fixture.
      unawaited(router.push<void>('/me/profile'));
      await tester.pumpAndSettle();
      _expectSecondary('Modifier mon passeport');
      expect(find.text('Profil momentanément indisponible.'), findsOneWidget);
      expect(actorContext.value, SpaceActorContext(space: space));
      await tester.tap(find.byTooltip('Retour'));
      await tester.pumpAndSettle();
      expect(find.byType(SpaceShellRootScreen), findsOneWidget);
      expect(find.text('Métier'), findsOneWidget);
      expect(actorContext.value, SpaceActorContext(space: space));
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('direct personal secondary stays protected for a visitor', (
    tester,
  ) async {
    final recovery = SessionRecoveryController();
    final runtime = AppRuntime(
      tokens: MemoryTokenStore(),
      session: null,
      recovery: recovery,
    );
    final router = createMakoloRouter(runtime, onAuthenticationChanged: () {});
    addTearDown(router.dispose);
    router.go('/me/resources/documents');
    await _pumpRouter(tester, router);
    expect(find.byType(LoginScreen), findsOneWidget);
    expect(find.byType(DocumentsScreen), findsNothing);
    expect(recovery.lastUsefulLocation, '/me/resources/documents');
  });
}
