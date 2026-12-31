import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/app_shell.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/app/sync_lifecycle.dart';
import 'package:makolo_mobile/design/makolo_mark.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/mark/mark_screen.dart';
import 'package:makolo_mobile/navigation/refresh_boundary.dart';
import 'package:makolo_mobile/sync/sync_status.dart';

import 'fakes.dart';

AppRuntime _runtime(SessionRecoveryController recovery) =>
    AppRuntime(tokens: MemoryTokenStore(), session: null, recovery: recovery);

GoRouter _router(AppRuntime runtime, {bool shortContent = false}) {
  return GoRouter(
    initialLocation: '/now',
    routes: [
      StatefulShellRoute.indexedStack(
        builder: (context, state, navigationShell) => AppShell(
          navigationShell: navigationShell,
          recovery: runtime.recovery,
          runtime: runtime,
        ),
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/now',
                builder: (context, state) => MakoloRefreshBoundary(
                  child: _TestTab(
                    label: 'Now content',
                    scrollKey: const Key('now-scroll'),
                    itemCount: shortContent ? 3 : 60,
                  ),
                ),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/discover',
                builder: (context, state) => const MakoloRefreshBoundary(
                  child: _TestTab(
                    label: 'Discover content',
                    scrollKey: Key('discover-scroll'),
                  ),
                ),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/ongoing',
                builder: (context, state) => const MakoloRefreshBoundary(
                  child: _TestTab(label: 'Ongoing content'),
                ),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/me',
                builder: (context, state) => const MakoloRefreshBoundary(
                  child: _TestTab(label: 'Me content'),
                ),
              ),
            ],
          ),
        ],
      ),
      GoRoute(
        path: '/mark',
        builder: (context, state) => MarkScreen(runtime: runtime),
      ),
      GoRoute(
        path: '/discover/search',
        builder: (context, state) =>
            const Scaffold(body: TextField(key: Key('test-search-field'))),
      ),
      GoRoute(
        path: '/account',
        builder: (context, state) => const Scaffold(body: Text('Account')),
      ),
    ],
  );
}

Future<void> _pumpRouter(
  WidgetTester tester, {
  SyncStatus? status,
  Future<void> Function()? refresh,
  double textScale = 1,
  bool shortContent = false,
  bool accessibleNavigation = false,
}) async {
  final recovery = SessionRecoveryController();
  final runtime = _runtime(recovery);
  final router = _router(runtime, shortContent: shortContent);
  addTearDown(router.dispose);
  await tester.pumpWidget(
    MaterialApp.router(
      theme: buildMakoloTheme(),
      routerConfig: router,
      builder: (context, child) {
        Widget result = SyncRefreshScope(
          refresh: refresh ?? () async {},
          child: child ?? const SizedBox.shrink(),
        );
        if (status != null) {
          result = SyncStatusScope(status: status, child: result);
        }
        if (textScale != 1 || accessibleNavigation) {
          result = MediaQuery(
            data: MediaQuery.of(context).copyWith(
              textScaler: TextScaler.linear(textScale),
              accessibleNavigation: accessibleNavigation,
            ),
            child: result,
          );
        }
        return result;
      },
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'compact long field frees header, fast reverse reveals it without top jump',
    (tester) async {
      await _compactViewport(tester);
      await _pumpRouter(tester);
      final field = find.byKey(const Key('now-scroll'));
      final position = tester
          .state<ScrollableState>(
            find.descendant(of: field, matching: find.byType(Scrollable)),
          )
          .position;
      final height = tester.getSize(field).height;
      position.jumpTo(240);
      await tester.pumpAndSettle();
      expect(find.byTooltip('Avatar'), findsOneWidget);
      await tester.drag(field, const Offset(0, -240));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Avatar'), findsNothing);
      expect(find.byTooltip('Makolo Mark'), findsOneWidget);
      expect(tester.getSize(field).height, greaterThan(height));
      final before = position.pixels;
      await tester.drag(field, const Offset(0, 40));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Avatar'), findsOneWidget);
      expect(find.byTooltip('Conversations'), findsOneWidget);
      expect(position.pixels, greaterThan(0));
      expect(position.pixels, lessThan(before));
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'search command returns on reverse and keeps its route independent of scroll',
    (tester) async {
      await _compactViewport(tester);
      await _pumpRouter(tester);
      await tester.tap(find.text('Découvrir'));
      await tester.pumpAndSettle();
      final field = find.byKey(const Key('discover-scroll'));
      await tester.drag(field, const Offset(0, -300));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Rechercher'), findsNothing);
      await tester.drag(field, const Offset(0, 40));
      await tester.pumpAndSettle();
      final position = tester
          .state<ScrollableState>(
            find.descendant(of: field, matching: find.byType(Scrollable)),
          )
          .position;
      final offset = position.pixels;
      expect(offset, greaterThan(0));
      await tester.tap(find.byTooltip('Rechercher'));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.byKey(const Key('test-search-field')),
        'concert',
      );
      await tester.pumpAndSettle();
      expect(find.text('concert'), findsOneWidget);
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      expect(find.byTooltip('Carte'), findsOneWidget);
      expect(position.pixels, closeTo(offset, 1));
      await tester.drag(field, const Offset(0, -140));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Rechercher'), findsNothing);
      await tester.tap(find.text('Now'));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Avatar'), findsOneWidget);
      expect(find.byTooltip('Conversations'), findsOneWidget);
      await tester.tap(find.text('Découvrir'));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Rechercher'), findsOneWidget);
    },
  );

  for (final (label, short, scale, accessible) in [
    ('short', true, 1.0, false),
    ('text scale 2', false, 2.0, false),
    ('accessible navigation', false, 1.0, true),
  ]) {
    testWidgets('header stays available: $label', (tester) async {
      await _compactViewport(tester);
      await _pumpRouter(
        tester,
        shortContent: short,
        textScale: scale,
        accessibleNavigation: accessible,
      );
      await tester.drag(
        find.byKey(const Key('now-scroll')),
        const Offset(0, -300),
      );
      await tester.pumpAndSettle();
      expect(find.byTooltip('Avatar'), findsOneWidget);
      expect(find.byTooltip('Conversations'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets(
    'keyboard while long content restores header and prevents collapse',
    (tester) async {
      await _compactViewport(tester);
      await _pumpRouter(tester);
      final field = find.byKey(const Key('now-scroll'));
      await tester.drag(field, const Offset(0, -300));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Avatar'), findsNothing);
      tester.view.viewInsets = const FakeViewPadding(bottom: 240);
      addTearDown(tester.view.resetViewInsets);
      await tester.pumpAndSettle();
      expect(find.byTooltip('Avatar'), findsOneWidget);
      await tester.drag(field, const Offset(0, -300));
      await tester.pumpAndSettle();
      expect(find.byTooltip('Avatar'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('Space header uses avatar without two global context selectors', (
    tester,
  ) async {
    final controller = await ActorContextController.restore(
      profileId: 'shell-profile',
      store: _SpaceShellActorStore(),
    );
    addTearDown(controller.dispose);
    await controller.selectSpace(
      SpaceActorIdentity(id: 'space-a', slug: 'atelier-collectif'),
    );
    final recovery = SessionRecoveryController();
    final runtime = AppRuntime(
      tokens: MemoryTokenStore(),
      session: null,
      recovery: recovery,
      actorContext: controller,
    );
    final router = _router(runtime);
    addTearDown(router.dispose);
    await tester.pumpWidget(
      MaterialApp.router(theme: buildMakoloTheme(), routerConfig: router),
    );
    await tester.pumpAndSettle();
    expect(find.byTooltip('Avatar'), findsOneWidget);
    expect(find.text('Toutes mes responsabilités'), findsNothing);
    expect(find.text('atelier-collectif'), findsNothing);
    expect(find.byIcon(Icons.filter_alt_outlined), findsNothing);
    await tester.tap(find.byTooltip('Avatar'));
    await tester.pumpAndSettle();
    expect(find.text('Espace actif'), findsOneWidget);
    expect(find.text('atelier-collectif'), findsWidgets);
  });

  testWidgets('bottom navigation exposes four destinations plus Makolo Mark', (
    tester,
  ) async {
    await _pumpRouter(tester);

    expect(find.text('Now'), findsOneWidget);
    expect(find.text('Découvrir'), findsOneWidget);
    expect(find.text('En cours'), findsOneWidget);
    expect(find.text('Moi'), findsOneWidget);
    expect(find.byTooltip('Makolo Mark'), findsOneWidget);
    expect(find.byIcon(Icons.adjust), findsOneWidget);
    expect(find.byIcon(Icons.schedule_outlined), findsNothing);
    expect(find.byIcon(Icons.route_outlined), findsOneWidget);
    expect(find.byIcon(Icons.home_outlined), findsNothing);
  });

  testWidgets('central Makolo Mark uses the enlarged visual size', (
    tester,
  ) async {
    await _pumpRouter(tester);

    final markFinder = find.descendant(
      of: find.byTooltip('Makolo Mark'),
      matching: find.byType(MakoloMark),
    );
    final mark = tester.widget<MakoloMark>(markFinder);
    expect(mark.size, 32);
  });

  testWidgets('Avatar exposes the personal Connexions entry', (tester) async {
    await _pumpRouter(tester);

    await tester.tap(find.byTooltip('Avatar'));
    await tester.pumpAndSettle();

    expect(find.text('Connexions'), findsOneWidget);
    expect(find.byIcon(Icons.link_outlined), findsOneWidget);
  });

  testWidgets('touching a tab restores it without requesting refresh', (
    tester,
  ) async {
    var refreshes = 0;
    await _pumpRouter(
      tester,
      refresh: () async {
        refreshes += 1;
      },
    );

    await tester.tap(find.text('En cours'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Now'));
    await tester.pumpAndSettle();

    expect(refreshes, 0);
    expect(find.text('Now content'), findsOneWidget);
  });

  testWidgets('pull-to-refresh requests latest data without hiding content', (
    tester,
  ) async {
    final completer = Completer<void>();
    var refreshes = 0;
    await _pumpRouter(
      tester,
      refresh: () {
        refreshes += 1;
        return completer.future;
      },
    );

    await tester.drag(
      find.byKey(const Key('now-scroll')),
      const Offset(0, 320),
    );
    await tester.pump();

    expect(refreshes, 1);
    expect(find.text('Now content'), findsOneWidget);

    completer.complete();
    await tester.pumpAndSettle();
    expect(find.text('Now content'), findsOneWidget);
  });

  testWidgets('tab local state survives branch changes', (tester) async {
    await _pumpRouter(tester);

    await tester.tap(find.text('Incrémenter'));
    await tester.pump();
    expect(find.text('Compteur 1'), findsOneWidget);

    await tester.tap(find.text('En cours'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Now'));
    await tester.pumpAndSettle();

    expect(find.text('Compteur 1'), findsOneWidget);
  });

  testWidgets('tab scroll position survives branch changes', (tester) async {
    await _pumpRouter(tester);

    await tester.drag(
      find.byKey(const Key('now-scroll')),
      const Offset(0, -700),
    );
    await tester.pumpAndSettle();
    final before = tester
        .state<ScrollableState>(
          find.descendant(
            of: find.byKey(const Key('now-scroll')),
            matching: find.byType(Scrollable),
          ),
        )
        .position
        .pixels;
    expect(before, greaterThan(0));

    await tester.tap(find.text('En cours'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Now'));
    await tester.pumpAndSettle();

    final after = tester
        .state<ScrollableState>(
          find.descendant(
            of: find.byKey(const Key('now-scroll')),
            matching: find.byType(Scrollable),
          ),
        )
        .position
        .pixels;
    expect(after, closeTo(before, 0.1));
  });

  testWidgets('Mark is pushed and system back returns to the real origin', (
    tester,
  ) async {
    await _pumpRouter(tester);

    await tester.tap(find.text('En cours'));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Makolo Mark'));
    await tester.pumpAndSettle();
    expect(find.text('Qu’est-ce que vous avez en tête ?'), findsOneWidget);
    expect(find.byKey(const Key('makolo-bottom-navigation')), findsOneWidget);
    final mark = tester.widget<MakoloMark>(
      find.descendant(
        of: find.byTooltip('Makolo Mark'),
        matching: find.byType(MakoloMark),
      ),
    );
    expect(mark.white, isTrue);

    await tester.binding.handlePopRoute();
    await tester.pumpAndSettle();
    expect(find.text('Ongoing content'), findsOneWidget);
  });

  testWidgets('main headers expose only tools for their current context', (
    tester,
  ) async {
    await _pumpRouter(tester);

    expect(find.byTooltip('Conversations'), findsOneWidget);
    expect(find.byTooltip('Notifications'), findsOneWidget);
    expect(find.byTooltip('Avatar'), findsOneWidget);
    expect(find.byTooltip('Rechercher'), findsNothing);

    await tester.tap(find.text('Découvrir'));
    await tester.pumpAndSettle();
    expect(find.byTooltip('Rechercher'), findsOneWidget);
    expect(find.byTooltip('Carte'), findsOneWidget);
    expect(find.byTooltip('Filtres'), findsNothing);
    expect(find.byTooltip('Conversations'), findsNothing);

    await tester.tap(find.text('En cours'));
    await tester.pumpAndSettle();
    expect(find.byTooltip('Calendrier'), findsOneWidget);
    expect(find.byTooltip('Notifications'), findsNothing);

    await tester.tap(find.text('Moi'));
    await tester.pumpAndSettle();
    expect(find.byTooltip('Avatar'), findsOneWidget);
    expect(find.byTooltip('Calendrier'), findsNothing);
  });

  testWidgets('Mark header is minimal', (tester) async {
    await _pumpRouter(tester);
    await tester.tap(find.byTooltip('Makolo Mark'));
    await tester.pumpAndSettle();

    expect(
      find.descendant(
        of: find.byType(AppBar),
        matching: find.bySemanticsLabel('Makolo'),
      ),
      findsOneWidget,
    );
    expect(find.byTooltip('Avatar'), findsOneWidget);
    expect(find.byTooltip('Notifications'), findsNothing);
    expect(find.byTooltip('Rechercher'), findsNothing);
  });

  testWidgets('background syncing stays silent when content is available', (
    tester,
  ) async {
    await _pumpRouter(
      tester,
      status: const SyncStatus(state: SyncVisualState.syncing),
    );

    expect(find.text('Now content'), findsOneWidget);
    expect(find.text('Mise à jour'), findsNothing);
  });

  testWidgets('offline and failed sync never replace existing content', (
    tester,
  ) async {
    await _pumpRouter(
      tester,
      status: const SyncStatus(state: SyncVisualState.offline),
    );
    expect(find.text('Now content'), findsOneWidget);
    // Passive sync state stays silent at the global shell; sensitive
    // surfaces still own their contextual warning and action denial.
    expect(find.byKey(const Key('network-state-cue')), findsNothing);
    expect(find.textContaining('Hors connexion'), findsNothing);

    await _pumpRouter(
      tester,
      status: const SyncStatus(state: SyncVisualState.failed),
    );
    expect(find.text('Now content'), findsOneWidget);
    // Passive sync state stays silent at the global shell; sensitive
    // surfaces still own their contextual warning and action denial.
    expect(find.byKey(const Key('network-state-cue')), findsNothing);
    expect(
      find.text('Impossible de mettre à jour pour le moment.'),
      findsNothing,
    );
  });

  testWidgets('shell remains usable with large text', (tester) async {
    await _pumpRouter(tester, textScale: 2);

    expect(tester.takeException(), isNull);
    expect(find.text('Now'), findsOneWidget);
    expect(find.byTooltip('Avatar'), findsOneWidget);
  });
}

Future<void> _compactViewport(WidgetTester tester) async {
  tester.view.physicalSize = const Size(360, 800);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
}

class _TestTab extends StatefulWidget {
  const _TestTab({required this.label, this.scrollKey, this.itemCount = 60});

  final String label;
  final Key? scrollKey;
  final int itemCount;

  @override
  State<_TestTab> createState() => _TestTabState();
}

class _TestTabState extends State<_TestTab> {
  int _count = 0;

  @override
  Widget build(BuildContext context) {
    return ListView.builder(
      key: widget.scrollKey,
      itemCount: widget.itemCount,
      itemBuilder: (context, index) {
        if (index == 0) return Text(widget.label);
        if (index == 1) {
          return TextButton(
            onPressed: () => setState(() => _count += 1),
            child: const Text('Incrémenter'),
          );
        }
        if (index == 2) return Text('Compteur $_count');
        return SizedBox(height: 48, child: Text('${widget.label} $index'));
      },
    );
  }
}

class _SpaceShellActorStore implements ActorContextStore {
  ActorContext saved = const PersonalActorContext();

  @override
  Future<ActorContext> readActorContext(String profileId) async => saved;

  @override
  Future<void> writeActorContext(String profileId, ActorContext value) async {
    saved = value;
  }

  @override
  Future<void> removeActorContext(String profileId) async {
    saved = const PersonalActorContext();
  }
}
