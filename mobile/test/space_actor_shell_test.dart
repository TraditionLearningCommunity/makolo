import 'package:flutter/material.dart';
import 'package:drift/drift.dart' show Value, BooleanExpressionOperators;
import 'package:makolo_mobile/navigation/active_context_avatar.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/app_shell.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/mark/mark_screen.dart';
import 'package:makolo_mobile/features/space/space_repository.dart';
import 'package:makolo_mobile/features/space/space_shell_routes.dart';
import 'package:makolo_mobile/repositories/personal_repository.dart';

import 'fakes.dart';

class _ActorStore implements ActorContextStore {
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

class _Harness {
  _Harness({
    required this.runtime,
    required this.actorContext,
    required this.database,
    required this.router,
  });

  final AppRuntime runtime;
  final ActorContextController actorContext;
  final MakoloDatabase database;
  final GoRouter router;
  bool _closed = false;

  Future<void> close() async {
    if (_closed) return;
    _closed = true;
    router.dispose();
    actorContext.dispose();
    await database.close();
  }
}

Future<_Harness> _harness({
  bool startInSpace = false,
  bool emptyInventory = false,
}) async {
  final database = MakoloDatabase.memory();
  final store = ProfileStore(database, 'profile-a');
  await store.putProjection(
    kind: 'personal.me',
    schemaVersion: 1,
    payload: {
      'identity': {'display_name': 'Amina'},
    },
  );
  await store.putProjection(
    kind: SpaceSyncKeys.inventoryProjectionKind,
    schemaVersion: 1,
    payload: {
      'items': emptyInventory
          ? <Object>[]
          : [
              {
                'id': 'space-x',
                'slug': 'space-x',
                'name': 'Space X',
                'archetype': 'generic',
                'lifecycle': 'active',
                'limited_to_activities': false,
              },
              {
                'id': 'space-y',
                'slug': 'space-y',
                'name': 'Space Y',
                'archetype': 'generic',
                'lifecycle': 'active',
                'limited_to_activities': false,
              },
            ],
    },
  );
  await store.putProjection(
    kind: SpaceProjectionKind.workspace.wireValue,
    resourceKey: SpaceSyncKeys.resourceKey('space-x'),
    schemaVersion: 1,
    payload: {
      'space': {'id': 'space-x', 'slug': 'space-x', 'name': 'Space X'},
      'responsibilities': [
        {
          'key': 'all',
          'label': 'Toutes mes responsabilités',
          'scope': 'space',
          'combined': true,
        },
        {
          'key': 'mandate:a',
          'label': 'Exploitation',
          'scope': 'space',
          'combined': false,
        },
      ],
    },
  );
  await store.putProjection(
    kind: SpaceProjectionKind.us.wireValue,
    resourceKey: SpaceSyncKeys.resourceKey('space-x'),
    schemaVersion: 1,
    payload: {
      'identity': {'id': 'space-x', 'slug': 'space-x', 'name': 'Space X'},
      'authority': {'scope': 'space', 'limited_to_activities': false},
      'team': {
        'items': [
          {
            'profile': {'name': 'Amina'},
          },
        ],
      },
      'responsibilities': {'items': []},
      'ownership': {'items': []},
      'trust': {
        'verified': true,
        'claims': [
          {
            // Canonical public claim from workspace.verification.
            'claim_type': 'organization_identity',
            'status': 'verified',
            'valid_until': '2030-01-01T00:00:00Z',
          },
        ],
      },
      'capabilities': {'manage_team': true},
      'handoffs': {
        'team': '/space/space-x/us/team',
        'responsibilities': '/space/space-x/us/responsibilities',
        'authority': '/space/space-x/us/authority',
        'trust': '/space/space-x/us/trust',
      },
      'links': {'workspace': '/api/v1/organizations/workspaces/space-x/'},
    },
  );
  await store.putProjection(
    kind: SpaceProjectionKind.workspace.wireValue,
    resourceKey: SpaceSyncKeys.resourceKey('space-y'),
    schemaVersion: 1,
    payload: {
      'space': {'id': 'space-y', 'slug': 'space-y', 'name': 'Space Y'},
      'responsibilities': [
        {
          'key': 'all',
          'label': 'Toutes mes responsabilités',
          'scope': 'space',
          'combined': true,
        },
      ],
    },
  );

  final actorContext = await ActorContextController.restore(
    profileId: 'profile-a',
    store: _ActorStore(),
  );
  if (startInSpace) {
    await actorContext.selectSpace(
      SpaceActorIdentity(id: 'space-x', slug: 'space-x'),
    );
  }
  final recovery = SessionRecoveryController();
  final runtime = AppRuntime(
    tokens: MemoryTokenStore(),
    session: null,
    recovery: recovery,
    database: database,
    store: store,
    personal: PersonalRepository(store),
    actorContext: actorContext,
    space: WorkspaceContextRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
      actorContext: actorContext,
    ),
  );

  final router = GoRouter(
    initialLocation: startInSpace ? '/space/now' : '/now',
    routes: [
      StatefulShellRoute.indexedStack(
        builder: (context, state, navigationShell) => AppShell(
          navigationShell: navigationShell,
          recovery: recovery,
          runtime: runtime,
        ),
        branches: [
          _branch('/now', 'Personal Now'),
          _branch('/discover', 'Personal Discover'),
          _branch('/ongoing', 'Personal Ongoing', counter: true),
          _branch('/me', 'Personal Me'),
          _branch('/space/now', 'Space Now'),
          _branch('/space/discover', 'Space Discover'),
          _branch('/space/work', 'Space Work', counter: true),
          _branch('/space/us', 'Space Us'),
        ],
      ),
      GoRoute(
        path: '/mark',
        builder: (context, state) => MarkScreen(runtime: runtime),
      ),
    ],
  );

  return _Harness(
    runtime: runtime,
    actorContext: actorContext,
    database: database,
    router: router,
  );
}

StatefulShellBranch _branch(
  String path,
  String label, {
  bool counter = false,
}) => StatefulShellBranch(
  routes: [
    GoRoute(
      path: path,
      builder: (context, state) => counter
          ? _CounterTab(label: label)
          : ListView(children: [Text(label)]),
    ),
  ],
);

Future<void> _pump(
  WidgetTester tester,
  _Harness harness, {
  double textScale = 1,
}) async {
  await tester.pumpWidget(
    MaterialApp.router(
      theme: buildMakoloTheme(),
      routerConfig: harness.router,
      builder: (context, child) => textScale == 1
          ? child!
          : MediaQuery(
              data: MediaQuery.of(context)
                  .copyWith(textScaler: TextScaler.linear(textScale)),
              child: child!,
            ),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> _disposeUi(WidgetTester tester) async {
  await tester.pumpWidget(const SizedBox.shrink());
  await tester.pumpAndSettle();
}

/// The shell mapping is tested with actor-context transitions directly:
/// the real picker requires a live inventory/workspace revalidation and
/// intentionally refuses offline actors in this repository-only harness.
Future<void> _switchShellActor(
  WidgetTester tester,
  _Harness harness,
  String label,
) async {
  if (label == 'Moi') {
    await harness.actorContext.selectPersonal();
  } else {
    final slug = switch (label) {
      'Space X' => 'space-x',
      'Space Y' => 'space-y',
      _ => throw ArgumentError.value(label, 'label'),
    };
    await harness.actorContext.selectSpace(
      SpaceActorIdentity(id: slug, slug: slug),
    );
  }
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('Nous depth keeps the authorized Space context', (tester) async {
    final harness = await _harness(startInSpace: true);
    addTearDown(harness.close);

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: SpaceNousDepthScreen(
          runtime: harness.runtime,
          slug: 'space-x',
          depth: 'team',
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(
      find.descendant(of: find.byType(AppBar), matching: find.text('Équipe')),
      findsOneWidget,
    );
    expect(find.text('Amina'), findsOneWidget);
    expect(harness.actorContext.value, isA<SpaceActorContext>());
    expect(
      (harness.actorContext.value as SpaceActorContext).space.slug,
      'space-x',
    );
    await _disposeUi(tester);
  });

  testWidgets('Nous N3 cannot render cached rights without live confirmation', (
    tester,
  ) async {
    final harness = await _harness(startInSpace: true);
    addTearDown(harness.close);
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: SpaceNousDepthScreen(
          runtime: harness.runtime,
          slug: 'space-x',
          depth: 'authority',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Droits associés à ce rôle'), findsNothing);
    expect(find.textContaining('autorisations'), findsWidgets);
    await harness.actorContext.selectPersonal();
    await tester.pumpAndSettle();
    expect(find.textContaining('Vous avez changé d’Espace'), findsOneWidget);
    expect(find.text('Droits associés à ce rôle'), findsNothing);
    await _disposeUi(tester);
  });

  testWidgets('Nous shows actual trust claims instead of a generic score', (
    tester,
  ) async {
    final harness = await _harness(startInSpace: true);
    addTearDown(harness.close);
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: SpaceNousDepthScreen(
          runtime: harness.runtime,
          slug: 'space-x',
          depth: 'trust',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Vérifications publiques'), findsOneWidget);
    expect(find.text('Identité de l’Espace'), findsOneWidget);
    expect(find.text('Vérifiée'), findsOneWidget);
    expect(
      find.text('Fin de validité annoncée : 2030-01-01T00:00:00Z'),
      findsOneWidget,
    );
    expect(find.text('organization_identity'), findsNothing);
    expect(find.text('État : active'), findsNothing);
    // No operator route was granted in this fixture: public proof is not
    // authority to inspect private verification decisions.
    expect(
      find.text('Le suivi des vérifications est indisponible pour le moment.'),
      findsOneWidget,
    );
    expect(find.textContaining('Décision :'), findsNothing);
    expect(find.textContaining('score global'), findsNothing);
    expect(
      find.textContaining('Consultation uniquement pour le moment'),
      findsNothing,
    );
    await _disposeUi(tester);
  });

  testWidgets('Nous depth no longer exposes its team after an actor switch', (
    tester,
  ) async {
    final harness = await _harness(startInSpace: true);
    addTearDown(harness.close);
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: SpaceNousDepthScreen(
          runtime: harness.runtime,
          slug: 'space-x',
          depth: 'team',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Amina'), findsOneWidget);
    await harness.actorContext.selectPersonal();
    await tester.pumpAndSettle();
    expect(find.text('Amina'), findsNothing);
    expect(find.textContaining('Vous avez changé d’Espace'), findsOneWidget);
    await _disposeUi(tester);
  });

  testWidgets('Nous depth refuses a Space outside the authorized inventory', (
    tester,
  ) async {
    final harness = await _harness(startInSpace: false);
    addTearDown(harness.close);

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: SpaceNousDepthScreen(
          runtime: harness.runtime,
          slug: 'not-authorized',
          depth: 'team',
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(
      find.text(
        'Vous ne pouvez pas accéder à cet Espace avec votre compte actuel.',
      ),
      findsOneWidget,
    );
    expect(harness.actorContext.value, const PersonalActorContext());
    await _disposeUi(tester);
  });

  testWidgets(
    'Agir en tant que distinguishes unverified inventory from verified absence',
    (tester) async {
      final harness = await _harness(emptyInventory: true);
      addTearDown(harness.close);
      await _pump(tester, harness);
      await tester.tap(find.byTooltip('Avatar'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Agir en tant que'));
      await tester.pumpAndSettle();

      expect(
        find.text('Vos Espaces ne sont pas encore disponibles.'),
        findsOneWidget,
      );
      expect(find.text('Aucun Espace accessible.'), findsNothing);
      final source = harness.runtime.space!.inventorySource();
      await harness.database
          .into(harness.database.syncSources)
          .insert(
            SyncSourcesCompanion.insert(
              profileId: 'profile-a',
              sourceKey: source.sourceKey,
              route: source.path,
              lastSuccessAt: Value(DateTime.now().toUtc()),
            ),
          );
      await tester.pumpAndSettle();
      expect(find.text('Aucun Espace accessible.'), findsOneWidget);
      expect(
        find.text('Vos Espaces ne sont pas encore disponibles.'),
        findsNothing,
      );
      await (harness.database.update(harness.database.syncSources)..where(
            (row) =>
                row.sourceKey.equals(source.sourceKey) &
                row.profileId.equals('profile-a'),
          ))
          .write(const SyncSourcesCompanion(invalidated: Value(true)));
      await tester.pumpAndSettle();
      expect(find.text('Aucun Espace accessible.'), findsNothing);
      expect(
        find.text('Vos Espaces ne sont pas encore disponibles.'),
        findsOneWidget,
      );
      expect(harness.actorContext.value, const PersonalActorContext());
      await _disposeUi(tester);
    },
  );

  testWidgets(
    'Agir en tant que cannot select a Space from unverified offline data',
    (tester) async {
      final harness = await _harness();
      addTearDown(harness.close);
      await _pump(tester, harness);
      await tester.tap(find.byTooltip('Avatar'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Agir en tant que'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Space X'));
      await tester.pumpAndSettle();
      expect(harness.actorContext.value, const PersonalActorContext());
      expect(
        find.text('Cet Espace n’est pas disponible pour le moment.'),
        findsOneWidget,
      );
      await _disposeUi(tester);
    },
  );

  testWidgets(
    'validated actor transition switches the shell from personal to Space',
    (tester) async {
      final harness = await _harness();
      addTearDown(harness.close);
      await _pump(tester, harness);

      expect(find.text('En cours'), findsOneWidget);
      expect(find.text('Moi'), findsOneWidget);
      expect(find.text('Métier'), findsNothing);

      await _switchShellActor(tester, harness, 'Space X');

      expect(harness.actorContext.value, isA<SpaceActorContext>());
      expect(find.text('Space Now'), findsOneWidget);
      expect(find.text('Métier'), findsOneWidget);
      expect(find.text('Nous'), findsOneWidget);
      expect(find.text('En cours'), findsNothing);
      expect(
        find.byWidgetPredicate(
          (w) =>
              w is ActiveContextAvatar &&
              w.actor is SpaceActorContext &&
              (w.actor as SpaceActorContext).space.id == 'space-x',
        ),
        findsOneWidget,
      );
      expect(find.text('Toutes mes responsabilités'), findsNothing);
      expect(
        (harness.actorContext.value as SpaceActorContext).perspective.isAll,
        isTrue,
      );
      await _disposeUi(tester);
      await harness.close();
    },
  );

  testWidgets('actor switch preserves the semantic door and branch state', (
    tester,
  ) async {
    final harness = await _harness();
    addTearDown(harness.close);
    await _pump(tester, harness);

    await tester.tap(find.text('En cours'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Incrémenter'));
    await tester.pump();
    expect(find.text('Personal Ongoing · 1'), findsOneWidget);

    await _switchShellActor(tester, harness, 'Space X');
    expect(find.text('Space Work · 0'), findsOneWidget);
    await tester.tap(find.text('Incrémenter'));
    await tester.pump();
    expect(find.text('Space Work · 1'), findsOneWidget);

    await _switchShellActor(tester, harness, 'Moi');
    expect(find.text('Personal Ongoing · 1'), findsOneWidget);
    expect(find.text('En cours'), findsWidgets);
    expect(find.text('Moi'), findsOneWidget);
    await _disposeUi(tester);
    await harness.close();
  });

  testWidgets('legacy perspective cannot replace cumulative authority', (
    tester,
  ) async {
    final harness = await _harness(startInSpace: true);
    addTearDown(harness.close);
    await _pump(tester, harness);

    expect(find.text('Toutes mes responsabilités'), findsNothing);
    await harness.actorContext.selectPerspective(
      ActorPerspective.opaque('mandate:a'),
    );
    await tester.pumpAndSettle();

    final actor = harness.actorContext.value as SpaceActorContext;
    expect(actor.perspective.isAll, isTrue);
    expect(actor.space.id, 'space-x');
    expect(find.text('Exploitation'), findsNothing);
    expect(find.text('mandate:a'), findsNothing);
    await _disposeUi(tester);
    await harness.close();
  });

  testWidgets('revoked Space context returns to the personal counterpart', (
    tester,
  ) async {
    final harness = await _harness(startInSpace: true);
    addTearDown(harness.close);
    await _pump(tester, harness);

    await tester.tap(find.text('Métier'));
    await tester.pumpAndSettle();
    expect(find.text('Space Work · 0'), findsOneWidget);

    await harness.actorContext.selectPersonal();
    await tester.pumpAndSettle();

    expect(find.text('Personal Ongoing · 0'), findsOneWidget);
    expect(find.text('En cours'), findsWidgets);
    await _disposeUi(tester);
    await harness.close();
  });

  testWidgets(
    'Personal to Space A to Space B to Personal keeps the semantic Now door',
    (tester) async {
      final harness = await _harness();
      addTearDown(harness.close);
      await _pump(tester, harness);

      expect(find.text('Personal Now'), findsOneWidget);

      await _switchShellActor(tester, harness, 'Space X');
      expect(
        harness.actorContext.value,
        SpaceActorContext(
          space: SpaceActorIdentity(id: 'space-x', slug: 'space-x'),
        ),
      );
      expect(find.text('Space Now'), findsOneWidget);
      expect(
        find.byWidgetPredicate(
          (w) =>
              w is ActiveContextAvatar &&
              w.actor is SpaceActorContext &&
              (w.actor as SpaceActorContext).space.id == 'space-x',
        ),
        findsOneWidget,
      );

      await _switchShellActor(tester, harness, 'Space Y');
      expect(
        harness.actorContext.value,
        SpaceActorContext(
          space: SpaceActorIdentity(id: 'space-y', slug: 'space-y'),
        ),
      );
      expect(find.text('Space Now'), findsOneWidget);
      expect(
        find.byWidgetPredicate(
          (w) =>
              w is ActiveContextAvatar &&
              w.actor is SpaceActorContext &&
              (w.actor as SpaceActorContext).space.id == 'space-y',
        ),
        findsOneWidget,
      );
      expect(find.text('Space X'), findsNothing);

      await _switchShellActor(tester, harness, 'Moi');
      expect(harness.actorContext.value, const PersonalActorContext());
      expect(find.text('Personal Now'), findsOneWidget);
      expect(find.text('En cours'), findsOneWidget);
      expect(find.text('Moi'), findsOneWidget);
      await _disposeUi(tester);
      await harness.close();
    },
  );

  testWidgets(
    'Makolo Mark preserves the current actor while Avatar stays human',
    (tester) async {
      final harness = await _harness();
      addTearDown(harness.close);
      await _pump(tester, harness);

      await tester.tap(find.byTooltip('Makolo Mark'));
      await tester.pumpAndSettle();
      expect(find.byType(MarkScreen), findsOneWidget);
      expect(harness.actorContext.value, const PersonalActorContext());
      expect(find.text('Space X'), findsNothing);

      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      await _switchShellActor(tester, harness, 'Space X');

      await tester.tap(find.byTooltip('Makolo Mark'));
      await tester.pumpAndSettle();
      expect(find.byType(MarkScreen), findsOneWidget);
      expect(
        harness.actorContext.value,
        SpaceActorContext(
          space: SpaceActorIdentity(id: 'space-x', slug: 'space-x'),
        ),
      );
      expect(find.text('Space X'), findsOneWidget);

      await tester.tap(find.byTooltip('Avatar'));
      await tester.pumpAndSettle();
      expect(find.text('Compte connecté : Amina'), findsOneWidget);
      expect(find.text('Espace actif'), findsOneWidget);
      await _disposeUi(tester);
      await harness.close();
    },
  );

  testWidgets(
    'Mark searches current contextual responsibilities without changing actor',
    (tester) async {
      final harness = await _harness(startInSpace: true);
      addTearDown(harness.close);
      Future<void> putResponsibilities(List<Map<String, Object?>> rows) =>
          harness.runtime.store!.putProjection(
            kind: SpaceProjectionKind.workspace.wireValue,
            resourceKey: SpaceSyncKeys.resourceKey('space-x'),
            schemaVersion: 1,
            payload: {
              'space': {'id': 'space-x', 'slug': 'space-x', 'name': 'Space X'},
              'responsibilities': [
                {
                  'key': 'all',
                  'label': 'Toutes mes responsabilités',
                  'scope': 'space',
                  'combined': true,
                },
                ...rows,
              ],
            },
          );
      Map<String, Object?> mandate(String id, String title) => {
        'key': id,
        'label': 'Responsable de l’activité',
        'scope': 'activity',
        'combined': false,
        'activity': {'title': title},
      };
      final alpha = mandate('mandate:a', 'Atelier Alpha');
      final beta = mandate('mandate:b', 'Rencontre Bêta');
      final sameTitle = mandate('mandate:c', 'Atelier Alpha');
      final other = List.generate(
        30,
        (index) => mandate('mandate:other-$index', 'Formation $index'),
      );
      await putResponsibilities([alpha, beta, sameTitle, ...other]);
      await _pump(tester, harness);
      await tester.tap(find.byTooltip('Makolo Mark'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Mes responsabilités'));
      await tester.pumpAndSettle();
      expect(find.text('Atelier Alpha'), findsNWidgets(2));
      expect(find.byKey(const ValueKey('mandate:a')), findsOneWidget);
      expect(find.byKey(const ValueKey('mandate:c')), findsOneWidget);
      expect(find.text('Rencontre Bêta'), findsOneWidget);
      final search = find.byKey(const ValueKey('space-responsibility-search'));
      await tester.enterText(search, 'bêta');
      await tester.pumpAndSettle();
      expect(find.text('Rencontre Bêta'), findsOneWidget);
      expect(find.text('Atelier Alpha'), findsNothing);
      expect(harness.actorContext.value, isA<SpaceActorContext>());
      expect(
        (harness.actorContext.value as SpaceActorContext).perspective.isAll,
        isTrue,
      );
      // A revised owner projection must remove a withdrawn responsibility
      // from the open list; no stale row may survive the update.
      await putResponsibilities([alpha, sameTitle, ...other]);
      await tester.pumpAndSettle();
      expect(find.text('Rencontre Bêta'), findsNothing);
      expect(find.text('Aucun résultat'), findsOneWidget);
      await tester.enterText(search, '');
      await tester.pumpAndSettle();
      expect(find.text('Atelier Alpha'), findsNWidgets(2));
      await harness.actorContext.selectSpace(
        SpaceActorIdentity(id: 'space-y', slug: 'space-y'),
      );
      await tester.pumpAndSettle();
      expect(find.text('Atelier Alpha'), findsNothing);
      expect(
        (harness.actorContext.value as SpaceActorContext).space.id,
        'space-y',
      );
      await _disposeUi(tester);
      await harness.close();
    },
  );

  testWidgets('Space shell stays usable at large text on a small phone', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(320, 568));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final harness = await _harness(startInSpace: true);
    addTearDown(harness.close);

    await _pump(tester, harness, textScale: 2);

    expect(find.text('Métier'), findsOneWidget);
    expect(find.text('Nous'), findsOneWidget);
    expect(
      find.byWidgetPredicate(
        (w) =>
            w is ActiveContextAvatar &&
            w.actor is SpaceActorContext &&
            (w.actor as SpaceActorContext).space.id == 'space-x',
      ),
      findsOneWidget,
    );
    expect(tester.takeException(), isNull);
    await _disposeUi(tester);
    await harness.close();
  });

  testWidgets('wide Space shell exposes the same semantics in the rail', (
    tester,
  ) async {
    tester.view.devicePixelRatio = 1;
    tester.view.physicalSize = const Size(1280, 800);
    addTearDown(tester.view.resetDevicePixelRatio);
    addTearDown(tester.view.resetPhysicalSize);
    final harness = await _harness(startInSpace: true);
    addTearDown(harness.close);

    await _pump(tester, harness);

    expect(find.byKey(const Key('makolo-navigation-rail')), findsOneWidget);
    expect(find.text('Métier'), findsOneWidget);
    expect(find.text('Nous'), findsOneWidget);
    await _disposeUi(tester);
    await harness.close();
  });
}

class _CounterTab extends StatefulWidget {
  const _CounterTab({required this.label});

  final String label;

  @override
  State<_CounterTab> createState() => _CounterTabState();
}

class _CounterTabState extends State<_CounterTab> {
  int count = 0;

  @override
  Widget build(BuildContext context) {
    return ListView(
      children: [
        Text('${widget.label} · $count'),
        TextButton(
          onPressed: () => setState(() => count += 1),
          child: const Text('Incrémenter'),
        ),
      ],
    );
  }
}
