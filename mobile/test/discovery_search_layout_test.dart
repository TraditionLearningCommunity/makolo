import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/router.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/discovery/discovery_repository.dart';
import 'package:makolo_mobile/features/discovery/discovery_screens.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/repositories/personal_repository.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

const _query = DiscoveryQuery(text: 'concert');

Future<void> _seed(ProfileStore store, DiscoveryQuery query) async {
  await store.putProjection(
    kind: DiscoveryRepository.itemsProjectionKind,
    resourceKey: query.fingerprint,
    schemaVersion: 1,
    payload: {
      'surface': 'discover_me',
      'actor': {'type': 'profile', 'id': 'profile-a'},
      'viewer': {'type': 'profile', 'id': 'profile-a'},
      'count': 1,
      'page': 1,
      'page_size': 24,
      'has_next': false,
      'selection': {'state': 'ready'},
      'terminal': {'state': 'ok'},
      'freshness': {'state': 'fresh'},
      'continuation': {'state': 'end', 'token': null},
      'results': [
        {
          'identity': {
            'family': 'activity',
            'candidate_key': 'occurrence:occurrence-concert',
            'resource': {'kind': 'activity', 'id': 'activity-concert'},
            'occurrence': {'kind': 'occurrence', 'id': 'occurrence-concert'},
          },
          'representation': {
            'title': 'Concert en ville',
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
      ],
    },
  );
}

void main() {
  PresentationHarness.testWithLocalStorage(
    'collective Discovery keeps internal filters without unusable personal external commands',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'synthetic-access',
          refreshToken: 'synthetic-refresh',
          profileId: 'profile-a',
        ),
      );
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient(
          (_) async => const MockResponse('{"code":"server_error"}', 500),
        ).dio,
      );
      addTearDown(api.close);
      final discovery = DiscoveryRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
        api: api,
        sync: SyncEngine(
          api: api,
          store: store,
          database: database,
          profileId: 'profile-a',
        ),
      );
      await PresentationHarness.pump(
        tester,
        viewport: const Size(320, 720),
        brightness: Brightness.dark,
        textScale: 2,
        child: DiscoverySearchScreen(
          repository: discovery,
          initialQuery: const DiscoveryQuery(
            text: 'concert',
            spaceId: 'space-a',
            spaceSlug: 'space-a',
          ),
          onOpenActivity: (_) {},
          onOpenItem: (_, _) {},
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('discover-search-field')), findsOneWidget);
      expect(
        find.byKey(const Key('discover-search-categories')),
        findsOneWidget,
      );
      expect(
        find.byKey(const Key('discover-search-filter-toggle')),
        findsOneWidget,
      );
      expect(find.byKey(const Key('discover-search-clarify')), findsNothing);
      expect(find.byKey(const Key('discover-search-sources')), findsNothing);
      expect(
        find.text('Frais possibles selon le service connecté.'),
        findsNothing,
      );
      expect(discovery.activeExploration.isSpace, isTrue);
      expect(tester.takeException(), isNull);
    },
  );

  for (final (brightness, textScale) in [
    (Brightness.light, 1.0),
    (Brightness.dark, 2.0),
  ]) {
    PresentationHarness.testWithLocalStorage(
      'real Discovery Search 360x800 $brightness text x$textScale with keyboard, criteria and local results',
      (tester) async {
        tester.view.physicalSize = const Size(360, 800);
        tester.view.devicePixelRatio = 1;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);
        addTearDown(tester.view.resetViewInsets);
        final database = MakoloDatabase.memory();
        addTearDown(database.close);
        final store = ProfileStore(database, 'profile-a');
        await _seed(store, _query);
        await _seed(store, _query.copyWith(vertical: 'event'));
        const session = AuthSession(
          accessToken: 'synthetic-access',
          refreshToken: 'synthetic-refresh',
          profileId: 'profile-a',
        );
        final tokens = MemoryTokenStore(session: session);
        final requests = <MockRequest>[];
        final api = MakoloApiClient(
          baseUri: Uri.parse('https://makolo.invalid/'),
          tokenStore: tokens,
          dio: MockClient((request) async {
            requests.add(request);
            return MockResponse('{"code":"server_error"}', 500);
          }).dio,
        );
        addTearDown(api.close);
        final sync = SyncEngine(
          api: api,
          store: store,
          database: database,
          profileId: 'profile-a',
        );
        final discovery = DiscoveryRepository(
          database: database,
          store: store,
          profileId: 'profile-a',
          api: api,
          sync: sync,
        );
        final runtime = AppRuntime(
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
        router.go('/discover/search');
        await tester.pumpWidget(
          ProviderScope(
            child: MaterialApp.router(
              theme: buildMakoloLightTheme(),
              darkTheme: buildMakoloDarkTheme(),
              themeMode: brightness == Brightness.dark
                  ? ThemeMode.dark
                  : ThemeMode.light,
              routerConfig: router,
              builder: (context, child) => MediaQuery(
                data: MediaQuery.of(context)
                    .copyWith(textScaler: TextScaler.linear(textScale)),
                child: child!,
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.byType(DiscoverySearchScreen), findsOneWidget);
        expect(tester.takeException(), isNull);
        final field = find.byKey(const Key('discover-search-field'));
        final editable = find.descendant(
          of: field,
          matching: find.byType(EditableText),
        );
        final focusNode = tester.widget<EditableText>(editable).focusNode;
        expect(focusNode.hasFocus, isTrue);
        tester.view.viewInsets = const FakeViewPadding(bottom: 300);
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
        expect(
          tester.widget<EditableText>(editable).focusNode,
          same(focusNode),
        );
        expect(focusNode.hasFocus, isTrue);
        expect(field.hitTestable(), findsOneWidget);
        await tester.enterText(field, 'concert');
        await tester.pump(const Duration(milliseconds: 480));
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
        expect(
          tester.widget<EditableText>(editable).controller.text,
          'concert',
        );
        expect(focusNode.hasFocus, isTrue);
        expect(discovery.activeExploration.text, 'concert');
        expect(
          requests.any((r) => r.url.queryParameters['q'] == 'concert'),
          isTrue,
        );
        // Both optional external-service actions remain reachable and retain
        // their existing enabled state; the test makes no provider invocation.
        for (final key in const [
          Key('discover-search-clarify'),
          Key('discover-search-sources'),
        ]) {
          await tester.ensureVisible(find.byKey(key));
          await tester.pumpAndSettle();
          expect(find.byKey(key).hitTestable(), findsOneWidget);
          expect(tester.takeException(), isNull);
        }
        expect(
          tester
              .widget<OutlinedButton>(
                find.byKey(const Key('discover-search-clarify')),
              )
              .onPressed,
          isNotNull,
        );
        expect(
          tester
              .widget<TextButton>(
                find.byKey(const Key('discover-search-sources')),
              )
              .onPressed,
          isNotNull,
        );
        expect(
          find.text('Frais possibles selon le service connecté.'),
          findsOneWidget,
        );
        tester.view.resetViewInsets();
        focusNode.unfocus();
        await tester.pumpAndSettle();
        final category = find.widgetWithText(ChoiceChip, 'Événements');
        final categories = find.byKey(const Key('discover-search-categories'));
        await tester.ensureVisible(categories);
        await tester.pumpAndSettle();
        await tester.scrollUntilVisible(
          category,
          160,
          scrollable: find.descendant(
            of: categories,
            matching: find.byType(Scrollable),
          ),
        );
        await tester.ensureVisible(category);
        await tester.pumpAndSettle();
        expect(category.hitTestable(), findsOneWidget);
        await tester.tap(category);
        await tester.pumpAndSettle();
        expect(discovery.activeExploration.vertical, 'event');
        expect(discovery.activeExploration.text, 'concert');
        expect(
          requests.any((r) => r.url.queryParameters['vertical'] == 'event'),
          isTrue,
        );
        expect(find.text('Concert en ville'), findsWidgets);
        expect(
          find.byKey(const Key('discover-search-open-map')),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
        await tester.ensureVisible(field);
        await tester.pumpAndSettle();
        final filter = find.byKey(const Key('discover-search-filter-toggle'));
        expect(filter.hitTestable(), findsOneWidget);
        await tester.tap(filter);
        await tester.pumpAndSettle();
        expect(
          find.byKey(const Key('discover-search-filter-panel')),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
        final apply = find.byKey(const Key('discovery-show-results'));
        await tester.ensureVisible(apply);
        await tester.pumpAndSettle();
        await tester.tap(apply);
        await tester.pumpAndSettle();
        expect(
          find.byKey(const Key('discover-search-filter-panel')),
          findsNothing,
        );
        expect(
          tester.widget<EditableText>(editable).controller.text,
          'concert',
        );
        expect(discovery.activeExploration.vertical, 'event');
        expect(find.text('Concert en ville'), findsWidgets);
        expect(tester.takeException(), isNull);
      },
    );
  }
}
