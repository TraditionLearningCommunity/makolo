import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/features/space/space_work_surface.dart';

void main() {
  testWidgets(
    'Métier reuses contextual loaded search, preserves partial owner continuation and resets scope',
    (tester) async {
      var more = 0;
      Future<void> render({
        String space = 'space-a',
        String profile = 'profile-a',
        bool expanded = false,
      }) => tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SpaceWorkSurface(
              profileId: profile,
              payload: {
                'primary_business_label': 'Activités',
                'archetype': 'generic',
                'responsibility': 'all',
                'space': {'id': space, 'slug': space},
                'coverage_state': expanded ? 'established' : 'partial',
                'sections': {
                  'activities': {
                    'representation': 'Activités',
                    'has_more': !expanded,
                    'items': [
                      {
                        'title': 'Atelier connu',
                        'summary': 'Première étape',
                        'source': {'kind': 'activity', 'id': 'a'},
                        'capabilities': ['view'],
                      },
                      if (expanded)
                        {
                          'title': 'École suivante',
                          'summary': 'Second lot',
                          'source': {'kind': 'activity', 'id': 'b'},
                          'capabilities': ['view'],
                        },
                    ],
                  },
                },
              },
              onLoadMore: (section) {
                expect(section, 'activities');
                more++;
              },
            ),
          ),
        ),
      );
      await render();
      final search = find.byKey(const ValueKey('space-work-search-input'));
      expect(search, findsOneWidget);
      await tester.enterText(search, 'ecole');
      await tester.pumpAndSettle();
      expect(find.text('Atelier connu'), findsNothing);
      expect(
        find.textContaining('La sélection peut être incomplète'),
        findsOneWidget,
      );
      await tester.ensureVisible(find.text('Afficher la suite'));
      await tester.tap(find.text('Afficher la suite'));
      expect(more, 1);
      await render(expanded: true);
      expect(find.text('École suivante'), findsOneWidget);
      expect(find.text('Atelier connu'), findsNothing);
      expect(tester.widget<TextField>(search).controller!.text, 'ecole');
      await render(profile: 'profile-b', expanded: true);
      expect(tester.widget<TextField>(search).controller!.text, isEmpty);
      await tester.enterText(search, 'ecole');
      await tester.pumpAndSettle();
      await render(space: 'space-b', profile: 'profile-b', expanded: true);
      expect(tester.widget<TextField>(search).controller!.text, isEmpty);
      expect(find.text('Atelier connu'), findsOneWidget);
    },
  );

  testWidgets(
    'Métier continuation carries search and title filter, then returns to the same local state',
    (tester) async {
      final router = GoRouter(
        initialLocation: '/space/work',
        routes: [
          GoRoute(
            path: '/space/work',
            builder: (_, _) => const Scaffold(
              body: SpaceWorkSurface(
                payload: {
                  'primary_business_label': 'Métier',
                  'archetype': 'generic',
                  'responsibility': 'all',
                  'space': {'id': 'space-a', 'slug': 'atelier'},
                  'coverage_state': 'partial',
                  'sections': {
                    'activities': {
                      'representation': 'Activités',
                      'has_more': true,
                      'items': [
                        {
                          'title': 'Atelier connu',
                          'summary': 'École',
                          'source': {'kind': 'activity', 'id': 'a'},
                          'capabilities': ['view'],
                        },
                      ],
                    },
                  },
                },
              ),
            ),
          ),
          GoRoute(
            path: '/space/:slug/work/:section',
            builder: (_, state) => Scaffold(body: Text(state.uri.toString())),
          ),
        ],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(MaterialApp.router(routerConfig: router));
      await tester.pumpAndSettle();
      final search = find.byKey(const ValueKey('space-work-search-input'));
      await tester.enterText(search, 'ecole');
      await tester.pumpAndSettle();
      expect(find.text('Atelier connu'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('space-work-filter-button')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Uniquement dans les intitulés'));
      await tester.pumpAndSettle();
      expect(find.text('Atelier connu'), findsNothing);
      await tester.ensureVisible(find.text('Afficher la suite'));
      await tester.tap(find.text('Afficher la suite'));
      await tester.pumpAndSettle();
      expect(
        find.text('/space/atelier/work/activities?q=ecole&title_only=1'),
        findsOneWidget,
      );
      router.pop();
      await tester.pumpAndSettle();
      expect(tester.widget<TextField>(search).controller!.text, 'ecole');
      expect(find.text('Atelier connu'), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );

  testWidgets(
    'Métier shows exact owner state and only authorized destination',
    (tester) async {
      final router = GoRouter(
        initialLocation: '/space/work',
        routes: [
          GoRoute(
            path: '/space/work',
            builder: (_, _) => Scaffold(
              body: SpaceWorkSurface(
                initialQuery: 'Vélo',
                initialTitleOnly: true,
                onLoadMore: (_) {},
                payload: const {
                  'space': {'id': 'space-a', 'slug': 'atelier'},
                  'responsibility': 'all',
                  'archetype': 'commerce',
                  'coverage_state': 'established',
                  'sections': {
                    'activities': {
                      'representation': 'Activités',
                      'items': [
                        {
                          'title': 'Vélo réservé',
                          'state': 'confirmed',
                          'source': {'kind': 'journey', 'id': 'a'},
                          'context': {
                            'owner_state_label':
                                'Réservation : démarche confirmée',
                          },
                          'capabilities': ['view'],
                        },
                        {
                          'title': 'Vélo pour examen',
                          'state': 'confirmed',
                          'source': {'kind': 'commerce_order', 'id': 'b'},
                          'context': {'owner_state_label': 'Confirmée'},
                          'capabilities': [],
                        },
                      ],
                    },
                  },
                },
              ),
            ),
          ),
          GoRoute(
            path: '/space/:slug/retrieval/:kind/:id',
            builder: (_, state) => Scaffold(
              body: Text(
                state.uri.toString(),
                key: const ValueKey('work-owner-destination'),
              ),
            ),
          ),
        ],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(MaterialApp.router(routerConfig: router));
      await tester.pumpAndSettle();
      expect(find.text('Réservation : démarche confirmée'), findsOneWidget);
      await tester.ensureVisible(find.text('Confirmée'));
      expect(find.text('Confirmé'), findsNothing);
      expect(find.text('Voir la commande'), findsNothing);
      final action = find.text('Ouvrir la démarche');
      await tester.ensureVisible(action);
      expect(action.hitTestable(), findsOneWidget);
      await tester.tap(action.hitTestable());
      await tester.pumpAndSettle();
      // GoRouter's imperative push does not necessarily update the reported
      // platform URL. Assert the actual rendered owner route and its state.
      final destination = find.byKey(const ValueKey('work-owner-destination'));
      expect(destination, findsOneWidget);
      expect(router.canPop(), isTrue);
      final uri = Uri.parse(tester.widget<Text>(destination).data!);
      expect(uri.path, '/space/atelier/retrieval/journey/a');
      expect(uri.queryParameters, {
        'work_section': 'activities',
        'work_collection': '1',
        'q': 'Vélo',
        'title_only': '1',
      });
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );

  testWidgets(
    'Commerce preparation is visible only with direct owner capability and all lens',
    (tester) async {
      Future<void> render(
        String archetype,
        bool allowed,
        String responsibility,
      ) => tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SpaceWorkSurface(
              payload: {
                'primary_business_label': 'Commerce',
                'archetype': archetype,
                'responsibility': responsibility,
                'space': {'slug': 'commercial'},
                'capabilities': {'create_activity': allowed},
                'sections': <String, dynamic>{},
              },
            ),
          ),
        ),
      );
      await render('commerce', true, 'all');
      expect(find.text('Préparer une activité commerciale'), findsOneWidget);
      await render('commerce', false, 'all');
      expect(find.text('Préparer une activité commerciale'), findsNothing);
      await render('commerce', true, 'mandate:limited');
      expect(find.text('Préparer une activité commerciale'), findsNothing);
      await render('generic', true, 'all');
      expect(find.text('Préparer une activité commerciale'), findsNothing);
    },
  );

  testWidgets(
    'MT5 Transport creator requires direct owner capability and all lens',
    (tester) async {
      Future<void> render({
        required String archetype,
        required bool allowed,
        String responsibility = 'all',
      }) => tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SpaceWorkSurface(
              payload: {
                'primary_business_label': 'Métier',
                'archetype': archetype,
                'responsibility': responsibility,
                'space': {'slug': 'mt5-space'},
                'capabilities': {'create_transport': allowed},
                'presentation': {'empty_message': 'Aucun départ.'},
                'sections': <String, dynamic>{},
              },
            ),
          ),
        ),
      );
      await render(archetype: 'transport_operator', allowed: true);
      expect(find.text('Planifier dans Transport'), findsOneWidget);
      await render(archetype: 'transport_operator', allowed: false);
      expect(find.text('Planifier dans Transport'), findsNothing);
      await render(
        archetype: 'transport_operator',
        allowed: true,
        responsibility: 'mandate:scoped',
      );
      expect(find.text('Planifier dans Transport'), findsNothing);
      await render(archetype: 'commerce', allowed: true);
      expect(find.text('Planifier dans Transport'), findsNothing);
    },
  );

  testWidgets(
    'MT4 Programmes and Prestations create only with Space owner capability',
    (tester) async {
      Future<void> show({
        required String archetype,
        required bool permitted,
        String responsibility = 'all',
      }) => tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SpaceWorkSurface(
              payload: {
                'primary_business_label': 'Métier',
                'archetype': archetype,
                'responsibility': responsibility,
                'space': {'slug': 'mt4-space'},
                'capabilities': {'create_g2': permitted},
                'presentation': {'empty_message': 'Rien pour le moment.'},
                'sections': <String, dynamic>{},
              },
            ),
          ),
        ),
      );
      await show(archetype: 'education', permitted: true);
      expect(find.text('Nouveau programme'), findsOneWidget);
      await show(archetype: 'service_provider', permitted: true);
      expect(find.text('Nouvelle prestation'), findsOneWidget);
      await show(archetype: 'service_provider', permitted: false);
      expect(find.text('Nouvelle prestation'), findsNothing);
      await show(
        archetype: 'education',
        permitted: true,
        responsibility: 'mandate:restricted',
      );
      expect(find.text('Nouveau programme'), findsNothing);
      await show(archetype: 'commerce', permitted: true);
      expect(find.text('Nouvelle prestation'), findsNothing);
    },
  );

  testWidgets(
    'MT3 G1 native creation follows owner capability and perspective',
    (tester) async {
      Future<void> render({
        required String archetype,
        required bool allowed,
        String responsibility = 'all',
      }) => tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SpaceWorkSurface(
              payload: {
                'primary_business_label': 'Métier',
                'archetype': archetype,
                'responsibility': responsibility,
                'space': {'slug': 'mt3-space'},
                'capabilities': {'create_activity': allowed},
                'presentation': {'empty_message': 'Aucun élément.'},
                'sections': <String, dynamic>{},
              },
            ),
          ),
        ),
      );

      await render(archetype: 'community', allowed: true);
      expect(find.text('Nouvelle initiative'), findsOneWidget);
      await render(archetype: 'generic', allowed: true);
      expect(find.text('Nouvelle activité'), findsOneWidget);
      await render(archetype: 'generic', allowed: false);
      expect(find.text('Nouvelle activité'), findsNothing);
      await render(
        archetype: 'community',
        allowed: true,
        responsibility: 'mandate:limited',
      );
      expect(find.text('Nouvelle initiative'), findsNothing);
      await render(archetype: 'education', allowed: true);
      expect(find.text('Nouvelle activité'), findsNothing);
    },
  );

  testWidgets('generic work empty state stays honest and calm', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: SpaceWorkSurface(
            payload: {
              'primary_business_label': 'Activités',
              'presentation': {
                'empty_message': 'Aucune activité visible pour le moment.',
              },
              'sections': {
                'preparation': {
                  'representation': 'À préparer',
                  'role': 'continuity',
                  'items': [],
                },
                'activities': {
                  'representation': 'Toutes les activités',
                  'role': 'structure',
                  'items': [],
                },
              },
            },
          ),
        ),
      ),
    );
    expect(
      find.text('Aucune activité visible pour le moment.'),
      findsOneWidget,
    );
    expect(find.text('À préparer'), findsNothing);
    expect(find.text('Toutes les activités'), findsNothing);
  });

  testWidgets('generic work renders continuity and structure', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: SpaceWorkSurface(
            payload: {
              'primary_business_label': 'Activités',
              'presentation': {
                'empty_message': 'Aucune activité visible pour le moment.',
              },
              'sections': {
                'upcoming': {
                  'representation': 'À venir',
                  'role': 'continuity',
                  'items': [
                    {
                      'title': 'Atelier demain',
                      'summary': 'Atelier emploi',
                      'timing': {'start_date': '2026-10-09'},
                      'context': {},
                      'source': {'kind': 'occurrence', 'id': 'occ-1'},
                      'capabilities': ['view'],
                    },
                  ],
                },
                'activities': {
                  'representation': 'Toutes les activités',
                  'role': 'structure',
                  'items': [
                    {
                      'title': 'Atelier emploi',
                      'timing': {},
                      'context': {},
                      'source': {'kind': 'activity', 'id': 'activity-1'},
                      'capabilities': ['view'],
                    },
                  ],
                },
              },
            },
          ),
        ),
      ),
    );
    expect(find.text('Activités'), findsOneWidget);
    expect(find.text('À venir'), findsOneWidget);
    expect(find.text('Atelier demain'), findsOneWidget);
    expect(find.text('Toutes les activités'), findsOneWidget);
  });

  testWidgets('transport work keeps structure separate from departures', (
    tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: SpaceWorkSurface(
            payload: {
              'primary_business_label': 'Transport',
              'presentation': {'empty_message': 'Aucun transport visible.'},
              'sections': {
                'upcoming': {
                  'representation': 'Prochains départs',
                  'role': 'continuity',
                  'items': [
                    {
                      'title': 'Lubumbashi → Kolwezi',
                      'timing': {'start_date': '2026-10-09'},
                      'context': {},
                      'source': {'kind': 'departure', 'id': 'dep-1'},
                      'capabilities': ['view'],
                    },
                  ],
                },
                'routes': {
                  'representation': 'Routes',
                  'role': 'structure',
                  'items': [
                    {
                      'title': 'Route Lubumbashi → Kolwezi',
                      'timing': {},
                      'context': {},
                      'source': {'kind': 'transport_route', 'id': 'route-1'},
                      'capabilities': ['view'],
                    },
                  ],
                },
              },
            },
          ),
        ),
      ),
    );
    expect(find.text('Transport'), findsOneWidget);
    expect(find.text('Prochains départs'), findsOneWidget);
    expect(find.text('Routes'), findsOneWidget);
  });
}
