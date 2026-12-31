import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/router.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/discovery/discovery_repository.dart';
import 'package:makolo_mobile/features/discovery/discovery_screens.dart';
import 'package:makolo_mobile/features/now/now_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/repositories/personal_repository.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

class _MemoryActorStore implements ActorContextStore {
  ActorContext value = const PersonalActorContext();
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
  PresentationHarness.testWithLocalStorage(
    'actual Now and Discover routes free space and keep navigation/search continuity',
    (tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      const session = AuthSession(
        accessToken: 'synthetic-access',
        refreshToken: 'synthetic-refresh',
        profileId: 'profile-a',
      );
      final tokens = MemoryTokenStore(session: session);
      var attention = false;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.url.path.endsWith('attention-presence/')) {
            return MockResponse('{"has_attention":$attention}', 200);
          }
          if (request.url.path.endsWith('unread-presence/')) {
            return MockResponse('{"has_unread":false}', 200);
          }
          return MockResponse('{"code":"server_error"}', 500);
        }).dio,
      );
      addTearDown(api.close);
      final discovery = DiscoveryRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
        api: api,
      );
      await store.putProjection(
        kind: 'personal.now',
        schemaVersion: 1,
        payload: {
          'surface': 'now_me',
          'actor': {'type': 'profile', 'id': 'profile-a'},
          'viewer': {'type': 'profile', 'id': 'profile-a'},
          'items': List.generate(
            22,
            (i) => {
              'id': 'now:$i',
              'continuity_identity': 'now:$i',
              'human_context': 'Situation $i',
              'state_meaning': 'Information utile',
              'response': {'type': 'understand'},
            },
          ),
          'selection': {'state': 'ready'},
          'coverage_state': 'complete',
          'coverage_scope': {
            'kind': 'owner_traversal',
            'started_at': '2026-12-31T00:00:00Z',
          },
          'continuation': {'state': 'end', 'token': null},
          'actor_attention_state': 'active',
          'terminal': {'state': 'ok'},
          'freshness': {'state': 'fresh'},
        },
      );
      await store.putProjection(
        kind: DiscoveryRepository.itemsProjectionKind,
        resourceKey: const DiscoveryQuery().fingerprint,
        schemaVersion: 1,
        payload: {
          'surface': 'discover_me',
          'actor': {'type': 'profile', 'id': 'profile-a'},
          'viewer': {'type': 'profile', 'id': 'profile-a'},
          'count': 22,
          'page': 1,
          'page_size': 24,
          'has_next': false,
          'selection': {'state': 'ready'},
          'terminal': {'state': 'ok'},
          'freshness': {'state': 'fresh'},
          'continuation': {'state': 'end', 'token': null},
          'results': List.generate(
            22,
            (i) => {
              'identity': {
                'family': 'activity',
                'candidate_key': 'occurrence:occurrence-$i',
                'resource': {'kind': 'activity', 'id': 'activity-$i'},
                'occurrence': {'kind': 'occurrence', 'id': 'occurrence-$i'},
              },
              'representation': {
                'title': 'Atelier $i',
                'summary': 'Une session déjà connue.',
                'eyebrow': 'Atelier',
              },
              'owner': {'display_name': 'Makolo Campus'},
              'place': {'name': 'Campus', 'locality': 'Lubumbashi'},
              'availability': {'state': 'available'},
              'saved': {'state': 'not_saved'},
              'capabilities': ['view'],
              'links': {},
            },
          ),
        },
      );
      final actor = await ActorContextController.restore(
        profileId: 'profile-a',
        store: _MemoryActorStore(),
      );
      addTearDown(actor.dispose);
      final runtime = AppRuntime(
        actorContext: actor,
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        database: database,
        store: store,
        personal: PersonalRepository(store),
        discovery: discovery,
        api: api,
      );
      final router = createMakoloRouter(
        runtime,
        onAuthenticationChanged: () {},
      );
      addTearDown(router.dispose);
      router.go('/now');
      await tester.pumpWidget(
        ProviderScope(
          child: MaterialApp.router(
            theme: buildMakoloLightTheme(),
            routerConfig: router,
          ),
        ),
      );
      await tester.pumpAndSettle();
      final now = find.byType(NowScreen);
      expect(now, findsOneWidget);
      expect(find.text('Situation 0'), findsWidgets);
      final nowScroll = find
          .descendant(of: now, matching: find.byType(Scrollable))
          .first;
      await tester.drag(nowScroll, const Offset(0, -300));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Avatar'), findsNothing);
      await tester.drag(nowScroll, const Offset(0, 40));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Avatar'), findsOneWidget);
      expect(
        tester.state<ScrollableState>(nowScroll).position.pixels,
        greaterThan(0),
      );

      await tester.tap(find.text('Découvrir'));
      await tester.pumpAndSettle();
      final discover = find.byType(DiscoveryScreen);
      expect(discover, findsOneWidget);
      // The real Discovery field owns its main vertical viewport.
      final list = find
          .descendant(of: discover, matching: find.byType(Scrollable))
          .first;
      expect(
        tester.state<ScrollableState>(list).position.maxScrollExtent,
        greaterThan(300),
      );
      await tester.drag(list, const Offset(0, -300));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Rechercher'), findsNothing);
      await tester.drag(list, const Offset(0, 40));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Rechercher'), findsOneWidget);
      // The compact Search layout correction keeps the entire real
      // field -> Search -> field round trip at the original 360x800.
      final offset = tester.state<ScrollableState>(list).position.pixels;
      expect(offset, greaterThan(0));
      await tester.tap(find.byTooltip('Rechercher'));
      await tester.pumpAndSettle();
      expect(find.byType(DiscoverySearchScreen), findsOneWidget);
      expect(find.byKey(const Key('discover-search-field')), findsOneWidget);
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      expect(discover, findsOneWidget);
      expect(
        tester.state<ScrollableState>(list).position.pixels,
        closeTo(offset, 1),
      );
      expect(tester.takeException(), isNull);
      await tester.drag(list, const Offset(0, -170));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Rechercher'), findsNothing);
      await actor.selectSpace(
        SpaceActorIdentity(id: 'space-a', slug: 'atelier'),
      );
      await tester.pumpAndSettle();
      expect(actor.value, isA<SpaceActorContext>());
      expect(find.byTooltip('Avatar'), findsOneWidget);
      await actor.selectPersonal();
      await tester.pumpAndSettle();
      expect(discover, findsOneWidget);
      expect(find.byTooltip('Rechercher'), findsOneWidget);
      expect(tester.takeException(), isNull);

      // A known attention signal must not lose its primary command.
      attention = true;
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Now'));
      await tester.pumpAndSettle();
      expect(
        find.byTooltip('Conversations — quelque chose demande votre attention'),
        findsOneWidget,
      );
      await tester.drag(nowScroll, const Offset(0, -220));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Avatar'), findsOneWidget);
      expect(
        find.byTooltip('Conversations — quelque chose demande votre attention'),
        findsOneWidget,
      );
      expect(tester.takeException(), isNull);
    },
  );
}
