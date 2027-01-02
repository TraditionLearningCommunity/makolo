import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/launch_preferences.dart';
import 'package:makolo_mobile/app/makolo_app.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/runtime/backend_storage_binding.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/now/now_screen.dart';
import 'package:makolo_mobile/features/services/service_start_screen.dart';
import 'package:makolo_mobile/features/splash/splash_screen.dart';
import 'package:makolo_mobile/repositories/personal_repository.dart';

import 'fakes.dart';

class _Preferences implements LaunchPreferencesStore {
  @override
  Future<LaunchPreferencesSnapshot> read() async => LaunchPreferencesSnapshot(
    hasCompletedOnboarding: true,
    lastBrandMomentAt: DateTime.now(),
  );

  @override
  Future<void> setLastBrandMomentAt(DateTime value) async {}

  @override
  Future<void> setOnboardingCompleted() async {}
}

void main() {
  testWidgets(
    'push registration completion preserves the post-auth intent router',
    (tester) async {
      final pushRegistration = Completer<void>();
      final recovery = SessionRecoveryController()
        ..requireAuthenticationFor(
          '/services/service-1/start?opportunity=opp-1',
        );
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      await tester.runAsync(
        () => store.putProjection(
          kind: 'personal.now',
          schemaVersion: 1,
          payload: {'items': <Object>[]},
        ),
      );
      final runtime = AppRuntime(
        database: database,
        store: store,
        personal: PersonalRepository(store),
        tokens: MemoryTokenStore(),
        session: const AuthSession(
          accessToken: 'synthetic-access',
          refreshToken: 'synthetic-refresh',
          profileId: 'profile-a',
        ),
        recovery: recovery,
        launchPreferences: _Preferences(),
      );
      var activeRuntime = runtime;
      final container = ProviderContainer(
        overrides: [
          appRuntimeProvider.overrideWith((ref) async => activeRuntime),
          pushEndpointRegistrationProvider.overrideWith(
            (ref) => pushRegistration.future,
          ),
        ],
      );
      addTearDown(container.dispose);
      await tester.pumpWidget(
        UncontrolledProviderScope(
          container: container,
          child: const MakoloApp(),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      expect(find.byType(ServiceStartScreen), findsOneWidget);
      final before = tester.widget<ServiceStartScreen>(
        find.byType(ServiceStartScreen),
      );
      expect(before.serviceId, 'service-1');
      expect(before.initialOpportunityId, 'opp-1');
      expect(recovery.awaitingAuthentication, isFalse);
      GoRouter currentRouter() =>
          tester.widget<MaterialApp>(find.byType(MaterialApp)).routerConfig!
              as GoRouter;
      final firstRouter = currentRouter();
      pushRegistration.complete();
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(find.byType(NowScreen), findsNothing);
      expect(find.byType(ServiceStartScreen), findsOneWidget);
      final after = tester.widget<ServiceStartScreen>(
        find.byType(ServiceStartScreen),
      );
      expect(after.serviceId, 'service-1');
      expect(after.initialOpportunityId, 'opp-1');
      expect(identical(after.runtime, runtime), isTrue);
      expect(identical(currentRouter(), firstRouter), isTrue);
      unawaited(
        firstRouter.push<void>('/services/service-2/start?opportunity=opp-2'),
      );
      await tester.pumpAndSettle();
      expect(
        tester
            .widget<ServiceStartScreen>(find.byType(ServiceStartScreen))
            .serviceId,
        'service-2',
      );
      expect(firstRouter.canPop(), isTrue);
      firstRouter.pop();
      await tester.pumpAndSettle();
      expect(
        tester
            .widget<ServiceStartScreen>(find.byType(ServiceStartScreen))
            .initialOpportunityId,
        'opp-1',
      );

      // Reusing a router is explicitly restricted to one runtime. A
      // deliberate account switch must not replay the old private route.
      final otherDatabase = MakoloDatabase.memory();
      addTearDown(otherDatabase.close);
      final otherStore = ProfileStore(otherDatabase, 'profile-b');
      await tester.runAsync(
        () => otherStore.putProjection(
          kind: 'personal.now',
          schemaVersion: 1,
          payload: {'items': <Object>[]},
        ),
      );
      recovery.rememberLocation('/services/service-1/start?opportunity=opp-1');
      recovery.markAccountSwitch();
      activeRuntime = AppRuntime(
        database: otherDatabase,
        store: otherStore,
        personal: PersonalRepository(otherStore),
        tokens: MemoryTokenStore(),
        session: const AuthSession(
          accessToken: 'synthetic-access-b',
          refreshToken: 'synthetic-refresh-b',
          profileId: 'profile-b',
        ),
        recovery: recovery,
        launchPreferences: _Preferences(),
      );
      container.invalidate(appRuntimeProvider);
      await tester.pumpAndSettle();
      expect(find.byType(ServiceStartScreen), findsNothing);
      expect(find.byType(NowScreen), findsOneWidget);
      expect(identical(currentRouter(), firstRouter), isFalse);
      expect(currentRouter().routeInformationProvider.value.uri.path, '/now');
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(Duration.zero);
    },
  );

  testWidgets(
    'runtime failure releases native splash to the recoverable error',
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
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            appRuntimeProvider.overrideWith(
              (ref) async => throw StateError('local initialization failed'),
            ),
          ],
          child: const MakoloApp(),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.textContaining('Makolo n’a pas pu ouvrir'), findsOneWidget);
      expect(find.text('Réessayer'), findsOneWidget);
      expect(calls.map((call) => call.method), contains('ready'));
      expect(find.byType(SplashScreen), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );
  testWidgets('origin refusal preserves data and offers the correct recovery', (
    tester,
  ) async {
    const channel = MethodChannel('makolo/launch');
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      channel,
      (call) async => null,
    );
    addTearDown(
      () => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        channel,
        null,
      ),
    );
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          appRuntimeProvider.overrideWith(
            (ref) async => throw const BackendStorageBindingRequired(),
          ),
        ],
        child: const MakoloApp(),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.textContaining('Ce serveur ne correspond pas'), findsOneWidget);
    expect(find.textContaining('Vos données sont conservées'), findsOneWidget);
    expect(find.textContaining('installation séparée'), findsOneWidget);
    expect(find.byType(SplashScreen), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    'runtime replacement unmounts readers before using the new store',
    (tester) async {
      final replacement = Completer<AppRuntime>();
      final database = MakoloDatabase.memory();
      final store = ProfileStore(database, 'profile-a');
      await tester.runAsync(
        () => store.putProjection(
          kind: 'personal.now',
          schemaVersion: 1,
          payload: {'items': <Object>[]},
        ),
      );
      final runtime = AppRuntime(
        tokens: MemoryTokenStore(),
        session: const AuthSession(
          accessToken: 'test',
          refreshToken: 'test',
          profileId: 'profile-a',
        ),
        recovery: SessionRecoveryController(),
        launchPreferences: _Preferences(),
        database: database,
        personal: PersonalRepository(store),
      );
      var builds = 0;
      final container = ProviderContainer(
        overrides: [
          appRuntimeProvider.overrideWith((ref) async {
            if (builds++ == 0) {
              ref.onDispose(() => unawaited(runtime.close()));
              return runtime;
            }
            return replacement.future;
          }),
        ],
      );
      addTearDown(container.dispose);
      await tester.pumpWidget(
        UncontrolledProviderScope(
          container: container,
          child: const MakoloApp(),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      expect(find.byType(NowScreen), findsOneWidget);

      container.invalidate(appRuntimeProvider);
      await tester.pump();
      expect(find.byType(NowScreen), findsNothing);
      expect(find.byType(SplashScreen), findsOneWidget);
      expect(tester.takeException(), isNull);

      replacement.complete(
        AppRuntime(
          tokens: MemoryTokenStore(),
          session: null,
          recovery: SessionRecoveryController(),
          launchPreferences: _Preferences(),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      expect(find.byType(NowScreen), findsNothing);
      expect(find.byKey(const Key('guest-public-home')), findsOneWidget);
      expect(find.byKey(const Key('guest-login-action')), findsOneWidget);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump();
    },
  );
}
