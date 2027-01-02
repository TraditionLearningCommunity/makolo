import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/launch_gate.dart';
import 'package:makolo_mobile/app/launch_preferences.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/router.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/app/sync_lifecycle.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/makolo_mark.dart';
import 'package:makolo_mobile/design/behavior_primitives.dart';
import 'package:makolo_mobile/design/behavior_states.dart';
import 'package:makolo_mobile/features/auth/login_screen.dart';
import 'package:makolo_mobile/features/now/now_screen.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/splash/brand_moment.dart';
import 'package:makolo_mobile/features/splash/splash_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/repositories/personal_repository.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';

class _MemoryLaunchPreferences implements LaunchPreferencesStore {
  _MemoryLaunchPreferences(this.snapshot, {this.readDelay = Duration.zero});

  LaunchPreferencesSnapshot snapshot;
  final Duration readDelay;

  @override
  Future<LaunchPreferencesSnapshot> read() async {
    if (readDelay > Duration.zero) {
      await Future<void>.delayed(readDelay);
    }
    return snapshot;
  }

  @override
  Future<void> setLastBrandMomentAt(DateTime value) async {
    snapshot = snapshot.copyWith(lastBrandMomentAt: value);
  }

  @override
  Future<void> setOnboardingCompleted() async {
    snapshot = snapshot.copyWith(hasCompletedOnboarding: true);
  }
}

AppRuntime _runtime(_MemoryLaunchPreferences preferences) {
  return AppRuntime(
    tokens: MemoryTokenStore(),
    session: null,
    recovery: SessionRecoveryController(),
    launchPreferences: preferences,
  );
}

Widget _app(AppRuntime runtime) {
  final router = createMakoloRouter(runtime, onAuthenticationChanged: () {});

  return MaterialApp.router(
    theme: buildMakoloTheme(),
    routerConfig: router,
    builder: (context, child) {
      final routedChild = child ?? const SizedBox.shrink();
      return LaunchGate(
        runtime: runtime,
        router: router,
        child: runtime.isAuthenticated
            ? SyncLifecycle(
                runtime: runtime,
                onSessionExpired: () => fail('Session expired unexpectedly'),
                child: routedChild,
              )
            : routedChild,
      );
    },
  );
}

void main() {
  testWidgets(
    'native splash releases after local preparation and a drawn destination',
    (tester) async {
      final calls = <MethodCall>[];
      const channel = MethodChannel('makolo/launch');
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(channel, (
        call,
      ) async {
        calls.add(call);
        return null;
      });
      addTearDown(
        () => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
          channel,
          null,
        ),
      );
      final preferences = _MemoryLaunchPreferences(
        const LaunchPreferencesSnapshot(hasCompletedOnboarding: true),
        readDelay: const Duration(milliseconds: 200),
      );
      await tester.pumpWidget(_app(_runtime(preferences)));
      expect(calls, isEmpty);
      await tester.pump(const Duration(milliseconds: 199));
      expect(calls, isEmpty);
      await tester.pump(const Duration(milliseconds: 2));
      await tester.pump();
      expect(find.byKey(const Key('guest-public-home')), findsOneWidget);
      expect(calls.map((call) => call.method), ['ready']);
      await tester.pump();
      expect(calls.length, 1);
    },
  );
  testWidgets(
    'native branded launch does not replay a Flutter animation or add delay',
    (tester) async {
      final preferences = _MemoryLaunchPreferences(
        const LaunchPreferencesSnapshot(hasCompletedOnboarding: true),
      );
      await tester.pumpWidget(_app(_runtime(preferences)));
      await tester.pump();
      expect(find.byType(BrandMoment), findsNothing);
      expect(find.byKey(const Key('brand-footsteps')), findsNothing);
      expect(find.byKey(const Key('guest-public-home')), findsOneWidget);
      expect(find.byType(SplashScreen), findsNothing);
    },
  );

  testWidgets(
    'preparation retains the static final mark without restarting launch',
    (tester) async {
      final preferences = _MemoryLaunchPreferences(
        const LaunchPreferencesSnapshot(hasCompletedOnboarding: true),
        readDelay: const Duration(milliseconds: 1800),
      );
      await tester.pumpWidget(_app(_runtime(preferences)));
      expect(find.byType(SplashScreen), findsOneWidget);
      expect(find.byType(MakoloMark), findsOneWidget);
      expect(find.byType(BrandMoment), findsNothing);
      await tester.pump(const Duration(milliseconds: 1250));
      expect(find.byType(SplashScreen), findsOneWidget);
      expect(find.byKey(const Key('brand-footsteps')), findsNothing);
      await tester.pump(const Duration(milliseconds: 600));
      await tester.pump();
      expect(find.byType(SplashScreen), findsNothing);
      expect(find.byKey(const Key('guest-public-home')), findsOneWidget);
    },
  );

  testWidgets('returning from background does not replay branding', (
    tester,
  ) async {
    final preferences = _MemoryLaunchPreferences(
      const LaunchPreferencesSnapshot(hasCompletedOnboarding: true),
    );
    final app = _app(_runtime(preferences));
    await tester.pumpWidget(app);
    await tester.pumpAndSettle();
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.hidden);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.hidden);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.pump();
    expect(find.byType(BrandMoment), findsNothing);
    expect(find.byType(SplashScreen), findsNothing);
    expect(find.byKey(const Key('guest-public-home')), findsOneWidget);
  });

  testWidgets('priority login route survives native branded launch', (
    tester,
  ) async {
    final preferences = _MemoryLaunchPreferences(
      const LaunchPreferencesSnapshot(hasCompletedOnboarding: true),
    );
    final runtime = _runtime(preferences);
    final router = createMakoloRouter(runtime, onAuthenticationChanged: () {});
    router.go('/login');
    await tester.pumpWidget(
      ProviderScope(
        child: MaterialApp.router(
          routerConfig: router,
          builder: (context, child) =>
              LaunchGate(runtime: runtime, router: router, child: child!),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(router.routeInformationProvider.value.uri.path, '/login');
    expect(find.byType(LoginScreen), findsOneWidget);
    expect(find.text('Connexion'), findsOneWidget);
    expect(find.byKey(const Key('login-email')), findsOneWidget);
    expect(find.byKey(const Key('login-password')), findsOneWidget);
    expect(find.byType(BrandMoment), findsNothing);
    expect(find.byKey(const Key('guest-public-home')), findsNothing);
  });

  testWidgets('new installation completes onboarding then reaches guest', (
    tester,
  ) async {
    final preferences = _MemoryLaunchPreferences(
      const LaunchPreferencesSnapshot(),
    );

    await tester.pumpWidget(_app(_runtime(preferences)));

    await tester.pump();

    await tester.pump(const Duration(milliseconds: 1250));
    await tester.pumpAndSettle();

    expect(find.text('Makolo marche pour vous.'), findsOneWidget);

    await tester.tap(find.text('Continuer'));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('onboarding-location-skip')));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('onboarding-primary')));
    await tester.pumpAndSettle();

    expect(preferences.snapshot.hasCompletedOnboarding, isTrue);

    expect(find.byKey(const Key('guest-public-home')), findsOneWidget);
  });

  testWidgets('authenticated launch remains local-first on network failure', (
    tester,
  ) async {
    // The real MakoloApp wraps authenticated routes in SyncLifecycle.
    // Mock native plugin boundaries, not SyncEngine or Drift.
    const connectivity = MethodChannel(
      'dev.fluttercommunity.plus/connectivity',
    );
    const connectivityEvents = MethodChannel(
      'dev.fluttercommunity.plus/connectivity_status',
    );
    final messenger = tester.binding.defaultBinaryMessenger;
    // Path-provider storage upkeep is unrelated to this launch contract.
    // The widget host has no native path provider; assert the safe
    // unavailable-provider path without real filesystem operations.
    const paths = MethodChannel('plugins.flutter.io/path_provider');
    messenger.setMockMethodCallHandler(
      paths,
      (_) async => throw PlatformException(code: 'test_unavailable'),
    );
    FlutterSecureStorage.setMockInitialValues({});
    messenger.setMockMethodCallHandler(connectivity, (_) async => ['wifi']);
    messenger.setMockMethodCallHandler(connectivityEvents, (_) async => null);
    addTearDown(() {
      messenger.setMockMethodCallHandler(connectivity, null);
      messenger.setMockMethodCallHandler(connectivityEvents, null);
      messenger.setMockMethodCallHandler(paths, null);
    });
    // The secure credential vault serializes platform calls using a
    // process-wide Future. Both launches live in one widget-test zone so
    // no fake-async Future leaks into the next test's clock.
    for (final hasLocalSnapshot in [false, true]) {
      final preferences = _MemoryLaunchPreferences(
        const LaunchPreferencesSnapshot(hasCompletedOnboarding: true),
      );
      final database = MakoloDatabase.memory();
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'access',
          refreshToken: 'refresh',
          profileId: 'profile-a',
        ),
      );
      final store = ProfileStore(database, 'profile-a');
      const knownContext = 'Dossier visa Canada';
      if (hasLocalSnapshot) {
        await store.putProjection(
          kind: 'personal.now',
          schemaVersion: 1,
          payload: {
            'selection': {'state': 'ready'},
            'actor_attention_state': 'active',
            'items': [
              {
                'id': 'now:visa',
                'human_context': knownContext,
                'state_meaning': 'Transmettre le certificat.',
                'response': {'type': 'act', 'label': 'Vérifier'},
              },
            ],
            'terminal': {'state': 'ok'},
          },
        );
      }

      final remoteResponse = Completer<MockResponse>();
      const remoteFailure = MockResponse(
        '{"error":{"code":"unavailable","message":"down"}}',
        503,
      );
      final requestedPaths = <String>[];
      const nowPath = '/api/v1/me/now/';
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          requestedPaths.add(request.url.path);
          if (request.url.path == nowPath) return remoteResponse.future;
          return remoteFailure;
        }).dio,
      );
      final sync = SyncEngine(
        api: api,
        store: store,
        database: database,
        profileId: 'profile-a',
      );
      final runtime = AppRuntime(
        tokens: tokens,
        session: tokens.session,
        recovery: SessionRecoveryController(),
        launchPreferences: preferences,
        api: api,
        database: database,
        store: store,
        personal: PersonalRepository(store),
        sync: sync,
      );

      try {
        await tester.pumpWidget(_app(runtime));
        await tester.pump();
        await tester.pump(const Duration(milliseconds: 1250));
        await tester.pump();

        expect(find.byType(BrandMoment), findsNothing);
        expect(find.byType(SplashScreen), findsNothing);
        expect(find.byType(NowScreen), findsOneWidget);
        // Check the actual Now request, not conversation/notification
        // presence requests started independently by AppShell.
        for (var i = 0; i < 20 && !requestedPaths.contains(nowPath); i++) {
          await tester.runAsync(
            () => Future<void>.delayed(const Duration(milliseconds: 10)),
          );
          await tester.pump(const Duration(milliseconds: 50));
        }
        expect(
          requestedPaths.where((path) => path == nowPath),
          hasLength(1),
          reason: 'Actual paths: ${requestedPaths.join(', ')}',
        );
        expect(remoteResponse.isCompleted, isFalse);
        expect(find.byType(MakoloErrorState), findsNothing);
        if (hasLocalSnapshot) {
          expect(find.text(knownContext), findsOneWidget);
        } else {
          expect(find.byType(MakoloSkeleton), findsOneWidget);
          expect(find.text('Rien à afficher pour le moment.'), findsNothing);
        }

        remoteResponse.complete(remoteFailure);
        await tester.pumpAndSettle();

        expect(requestedPaths.where((path) => path == nowPath), hasLength(1));
        expect(find.byType(SplashScreen), findsNothing);
        expect(find.byType(NowScreen), findsOneWidget);
        if (hasLocalSnapshot) {
          expect(find.text(knownContext), findsOneWidget);
          expect(find.byType(MakoloErrorState), findsNothing);
          expect(
            find.text('Mise à jour momentanément indisponible.'),
            findsNothing,
          );
        } else {
          expect(
            find.text('Impossible d’afficher votre situation actuelle.'),
            findsOneWidget,
          );
          expect(find.byType(MakoloErrorState), findsOneWidget);
          expect(find.text('Réessayer'), findsOneWidget);
          expect(find.text('Rien à afficher pour le moment.'), findsNothing);
        }
      } finally {
        if (!remoteResponse.isCompleted) remoteResponse.complete(remoteFailure);
        await tester.pumpWidget(const SizedBox.shrink());
        await tester.pump(const Duration(seconds: 1));
        sync.deactivate();
        api.close();
        await tester.runAsync(database.close);
      }
    }
  });

  testWidgets('reduce motion shows a static mark and completes launch', (
    tester,
  ) async {
    final preferences = _MemoryLaunchPreferences(
      const LaunchPreferencesSnapshot(hasCompletedOnboarding: true),
      readDelay: const Duration(milliseconds: 200),
    );

    final runtime = _runtime(preferences);

    final router = createMakoloRouter(runtime, onAuthenticationChanged: () {});

    await tester.pumpWidget(
      MaterialApp.router(
        theme: buildMakoloTheme(),
        routerConfig: router,
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context).copyWith(disableAnimations: true),
          child: LaunchGate(
            runtime: runtime,
            router: router,
            child: child ?? const SizedBox.shrink(),
          ),
        ),
      ),
    );

    await tester.pump();

    expect(find.byType(SplashScreen), findsOneWidget);
    expect(find.byType(MakoloMark), findsOneWidget);

    // Aucun pas animé lorsque Reduce Motion est actif.
    expect(find.byKey(const Key('brand-footsteps')), findsNothing);

    await tester.pump(const Duration(milliseconds: 250));
    await tester.pump();

    expect(find.byType(BrandMoment), findsNothing);
    expect(find.byKey(const Key('guest-public-home')), findsOneWidget);
  });
}
