import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/router.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/space/space_repository.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/space/space_insight_surfaces.dart';
import 'package:makolo_mobile/features/space/space_insight_screen.dart';
import 'package:makolo_mobile/features/space/space_work_surface.dart';
import 'package:makolo_mobile/features/space/space_work_collection_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/presentation/contracts/space_presentation.dart';

import 'dio_testing.dart';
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

const _pilot = <String, dynamic>{
  'capabilities': {'view_financials': false},
  'sections': {
    'analytics': {
      'state': 'known',
      'generated_at': '2026-10-12T08:00:00Z',
      'coverage': {'kind': 'latest_visible_events', 'limit': 40},
      'signals': [
        {
          'title': 'Des personnes attendent une place disponible.',
          'summary': '3 demandes dans le portefeuille couvert.',
          'why': 'Vérifier les possibilités de délivrance.',
          'owner': 'Analytics',
          'evidence': {'metric_key': 'waitlist_waiting', 'value': 3},
          'uncertainty': 'Ce constat ne prouve pas une saturation globale.',
        },
      ],
      'metrics': [
        {
          'key': 'active_tickets',
          'state': 'known',
          'value': 0,
          'unit': 'count',
        },
        {
          'key': 'attendance_percent',
          'state': 'insufficient_data',
          'value': null,
        },
      ],
      'money': [
        {'currency': 'USD', 'gross': '10', 'refunds': '0', 'net': '10'},
      ],
    },
  },
};

void main() {
  testWidgets(
    'Work continuation uses existing actor-scoped root while owner is offline',
    (tester) async {
      final actors = await ActorContextController.restore(
        profileId: 'viewer',
        store: _ActorStore(),
      );
      addTearDown(actors.dispose);
      final space = SpaceActorIdentity(id: 'space-a', slug: 'atelier');
      await actors.selectSpace(
        space,
        perspective: ActorPerspective.opaque('mandate:viewer'),
      );
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final store = ProfileStore(db, 'viewer');
      final owner = WorkspaceContextRepository(
        database: db,
        store: store,
        profileId: 'viewer',
        actorContext: actors,
        sync: null,
      );
      final actor = actors.value as SpaceActorContext;
      expect(actor.perspective.isAll, isTrue);
      final source = owner.workSource(space, actor.perspective);
      await store.putProjection(
        kind: source.projectionKind,
        resourceKey: source.resourceKey,
        schemaVersion: 1,
        payload: {
          'space': {'id': 'space-a', 'slug': 'atelier'},
          'responsibility': 'all',
          'primary_business_label': 'Créations',
          'archetype': 'generic',
          'presentation': {'empty_message': 'Aucune réalisation.'},
          'sections': {
            'preparation': {
              'representation': 'À préparer',
              'role': 'continuity',
              'has_more': true,
              'items': [
                {
                  'title': 'Œuvre déjà connue',
                  'source': {'kind': 'activity', 'id': 'known-1'},
                  'capabilities': ['view'],
                },
              ],
            },
          },
        },
      );
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'test',
          refreshToken: 'test',
          profileId: 'viewer',
        ),
      );
      var offline = true;
      final runtime = AppRuntime(
        tokens: tokens,
        session: const AuthSession(
          accessToken: 'test',
          refreshToken: 'test',
          profileId: 'viewer',
        ),
        recovery: SessionRecoveryController(),
        actorContext: actors,
        database: db,
        store: store,
        space: owner,
        api: MakoloApiClient(
          baseUri: Uri.parse('https://makolo.invalid/'),
          tokenStore: tokens,
          dio: MockClient((request) async {
            expect(request.url.queryParameters['responsibility'], isNull);
            expect(request.url.queryParameters['offset'], '0');
            if (offline) return const MockResponse('{"detail":"offline"}', 503);
            return MockResponse(
              jsonEncode({
                'space': {'id': 'space-a', 'slug': 'atelier'},
                'responsibility': 'all',
                'primary_business_label': 'Créations',
                'page': {'offset': 0, 'limit': 20},
                'sections': {
                  'preparation': {
                    'representation': 'À préparer',
                    'has_more': false,
                    'items': [
                      {
                        'title': 'Œuvre actuelle',
                        'source': {'kind': 'activity', 'id': 'current-1'},
                        'capabilities': ['view'],
                      },
                    ],
                  },
                },
              }),
              200,
            );
          }).dio,
        ),
      );
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: SpaceWorkCollectionScreen(
            runtime: runtime,
            actor: actor,
            section: 'preparation',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Œuvre déjà connue'), findsOneWidget);
      expect(find.text('Réessayer la liste'), findsNothing);
      final search = find.byKey(const ValueKey('space-work-search-input'));
      await tester.enterText(search, 'actuelle');
      await tester.pumpAndSettle();
      expect(find.text('Œuvre déjà connue'), findsNothing);
      expect(
        find.textContaining('La sélection peut être incomplète'),
        findsOneWidget,
      );
      offline = false;
      await tester.tap(find.text('Afficher la suite'));
      await tester.pumpAndSettle();
      expect(find.text('Œuvre déjà connue'), findsNothing);
      expect(find.text('Œuvre actuelle'), findsOneWidget);
      expect(tester.widget<TextField>(search).controller!.text, 'actuelle');

      await actors.selectPersonal();
      await tester.pumpAndSettle();
      expect(find.text('Œuvre actuelle'), findsNothing);
      expect(find.textContaining('n’est plus accessible'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
      runtime.api?.close();
    },
  );

  testWidgets(
    'work continuation retries the same page and drops revoked content',
    (tester) async {
      final actors = await ActorContextController.restore(
        profileId: 'viewer',
        store: _ActorStore(),
      );
      addTearDown(actors.dispose);
      final space = SpaceActorIdentity(id: 'space-a', slug: 'atelier');
      await actors.selectSpace(
        space,
        perspective: ActorPerspective.opaque('mandate:viewer'),
      );
      var attempts = 0;
      var revoked = false;
      final client = MockClient((request) async {
        expect(request.url.queryParameters['responsibility'], isNull);
        final offset = int.parse(request.url.queryParameters['offset']!);
        if (offset == 20 && ++attempts == 1) {
          return const MockResponse('{"detail":"Unavailable"}', 503);
        }
        if (revoked) return const MockResponse('{"detail":"Not found"}', 404);
        return MockResponse(
          jsonEncode({
            'space': {'id': 'space-a', 'slug': 'atelier'},
            'responsibility': 'all',
            'primary_business_label': 'Créations',
            'page': {'offset': offset, 'limit': 20},
            'sections': {
              'preparation': {
                'representation': 'À préparer',
                'has_more': true,
                'items': [
                  {
                    'title': 'Œuvre A',
                    'source': {'kind': 'activity', 'id': 'a'},
                    'capabilities': ['view'],
                  },
                  if (offset > 0)
                    {
                      'title': 'Œuvre B',
                      'source': {'kind': 'activity', 'id': 'b'},
                      'capabilities': ['view'],
                    },
                ],
              },
            },
          }),
          200,
        );
      });
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'test',
          refreshToken: 'test',
          profileId: 'viewer',
        ),
      );
      final runtime = AppRuntime(
        tokens: tokens,
        session: null,
        recovery: SessionRecoveryController(),
        actorContext: actors,
        api: MakoloApiClient(
          baseUri: Uri.parse('https://makolo.invalid/'),
          dio: client.dio,
          tokenStore: tokens,
        ),
      );
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: SpaceWorkCollectionScreen(
            runtime: runtime,
            actor: actors.value as SpaceActorContext,
            section: 'preparation',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Œuvre A'), findsOneWidget);
      await tester.tap(find.text('Afficher la suite'));
      await tester.pumpAndSettle();
      expect(find.text('Réessayer la liste'), findsOneWidget);
      expect(find.text('Œuvre A'), findsOneWidget);
      await tester.tap(find.text('Réessayer la liste'));
      await tester.pumpAndSettle();
      expect(find.text('Œuvre A'), findsOneWidget);
      expect(find.text('Œuvre B'), findsOneWidget);
      revoked = true;
      await tester.tap(find.text('Afficher la suite'));
      await tester.pumpAndSettle();
      expect(find.text('Œuvre A'), findsNothing);
      expect(find.textContaining('n’est plus accessible'), findsOneWidget);
    },
  );
  test(
    'knowledge labels preserve zero and distinguish unknown from insufficient',
    () {
      expect(spaceMetricValue({'state': 'known', 'value': 0}), '0');
      expect(spaceMetricValue({'state': 'known', 'value': null}), 'Inconnu');
      expect(
        spaceMetricValue({'state': 'insufficient_data'}),
        'Données insuffisantes',
      );
      expect(
        spaceTimingLines({
          'start_date': '2026-10-12',
          'start_time': '14:00',
          'timezone': 'Africa/Lubumbashi',
        }).single,
        contains('Africa/Lubumbashi'),
      );
      expect(
        spaceOwnerRoute(slug: 'a', kind: 'private_secret', id: '1'),
        isNull,
      );
    },
  );

  testWidgets('Pilot supports service-only owner metrics without fake signal', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: const Scaffold(
          body: SpacePilotSurface(
            payload: {
              'capabilities': {'view_financials': false},
              'sections': {
                'analytics': {
                  'state': 'known',
                  'signals': [],
                  'coverage': {'kind': 'latest_visible_events', 'limit': 40},
                  'activity_metrics': [
                    {'key': 'services_count', 'state': 'known', 'value': 1},
                    {
                      'key': 'service_journeys_fulfilled',
                      'state': 'known',
                      'value': 0,
                    },
                  ],
                  'activity_coverage': {'kind': 'all_space_activities'},
                  'metrics': [
                    {'key': 'events_count', 'state': 'known', 'value': 0},
                  ],
                },
              },
            },
          ),
        ),
      ),
    );
    expect(find.text('Ensemble des activités de cet Espace'), findsOneWidget);
    expect(find.textContaining('40 derniers événements'), findsOneWidget);
    await tester.tap(find.text('Activités et démarches de cet Espace'));
    await tester.pumpAndSettle();
    expect(find.text('Prestations'), findsOneWidget);
    expect(find.text('Démarches de prestation réalisées'), findsOneWidget);
    expect(find.text('Données insuffisantes'), findsNothing);
    expect(find.text('Montants par devise'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    'Pilot distinguishes a partial cohort and inspects only owner references',
    (tester) async {
      String? opened;
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: Scaffold(
            body: SpacePilotSurface(
              onInspectActivity: (id) => opened = id,
              payload: const {
                'capabilities': {'view_financials': false},
                'sections': {
                  'analytics': {
                    'state': 'known',
                    'coverage': {
                      'kind': 'latest_visible_events',
                      'limit': 40,
                      'state': 'partial',
                      'observed_count': 40,
                    },
                    'observed_events': {
                      'state': 'partial',
                      'items': [
                        {
                          'title': 'Activité autorisée',
                          'start_at': '2027-01-02T09:00:00Z',
                          'active_tickets': 2,
                          'used_tickets': 1,
                          'confirmed_orders': 1,
                          'waitlist_waiting': 0,
                          'work_ref': {'kind': 'activity', 'id': 'a'},
                        },
                        {
                          'title': 'Observation seule',
                          'active_tickets': 0,
                          'used_tickets': 0,
                          'confirmed_orders': 0,
                          'waitlist_waiting': 0,
                        },
                      ],
                    },
                  },
                },
              },
            ),
          ),
        ),
      );
      expect(
        find.text('40 événements couverts ; d’autres ne sont pas inclus.'),
        findsOneWidget,
      );
      await tester.tap(find.text('Examiner les événements couverts'));
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.text('Activité autorisée'));
      expect(find.textContaining('Accès utilisés : 1'), findsOneWidget);
      await tester.tap(find.text('Activité autorisée'));
      expect(opened, 'a');
      opened = null;
      await tester.ensureVisible(find.text('Observation seule'));
      await tester.tap(find.text('Observation seule'));
      expect(opened, isNull);
      expect(find.textContaining('Demandes en attente : 0'), findsNWidgets(2));
      expect(
        find.text('Le détail de certaines mesures n’est pas établi.'),
        findsOneWidget,
      );
      expect(tester.takeException(), isNull);
    },
  );

  for (final width in [360.0, 800.0, 1280.0]) {
    testWidgets('Pilot evidence remains readable at $width with large text', (
      tester,
    ) async {
      tester.view.physicalSize = Size(width, 1000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: MediaQuery(
            data: MediaQueryData(
              size: Size(width, 1000),
              textScaler: const TextScaler.linear(1.6),
            ),
            child: const Scaffold(body: SpacePilotSurface(payload: _pilot)),
          ),
        ),
      );
      expect(
        find.text('Ces mesures ne comparent pas différentes périodes.'),
        findsOneWidget,
      );
      expect(find.textContaining('Observation du '), findsOneWidget);
      expect(find.textContaining('2026-10-12T08:00:00Z'), findsNothing);
      await tester.tap(
        find.text('Des personnes attendent une place disponible.'),
      );
      await tester.pumpAndSettle();
      expect(find.text('Demandes en liste d’attente : 3'), findsOneWidget);
      expect(
        find.text('Ce constat ne prouve pas une saturation globale.'),
        findsOneWidget,
      );
      await tester.scrollUntilVisible(
        find.textContaining('40 derniers événements'),
        150,
      );
      expect(find.textContaining('40 derniers événements'), findsOneWidget);
      expect(find.text('Montants par devise'), findsNothing);
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets(
    'two owner relations to one Profile remain independently recognizable',
    (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: Scaffold(
            body: ListView(
              children: [
                SpaceRelationshipCard(
                  row: const {
                    'kind': 'team_member',
                    'profile': {'id': 'same', 'name': 'Alex'},
                    'relation_type': 'Collaborateur · Équipe',
                    'owner_identity': 'Équipe terrain',
                  },
                  onOpen: () {},
                ),
                SpaceRelationshipCard(
                  row: const {
                    'kind': 'crm_contact',
                    'profile': {'id': 'same', 'name': 'Alex'},
                    'relation_type': 'Contact CRM',
                    'owner_identity': 'Contact terrain',
                  },
                  onOpen: () {},
                ),
              ],
            ),
          ),
        ),
      );
      expect(find.text('Alex'), findsNWidgets(2));
      expect(find.text('Collaborateur · Équipe'), findsOneWidget);
      expect(find.text('Contact CRM'), findsOneWidget);
    },
  );

  for (final label in [
    'Activités',
    'Commerce',
    'Créations',
    'Initiatives',
    'Prestations',
    'Productions',
    'Programmes',
    'Transport',
  ]) {
    testWidgets('$label work opens the existing owner destination', (
      tester,
    ) async {
      final router = GoRouter(
        routes: [
          GoRoute(
            path: '/',
            builder: (_, _) => Scaffold(
              body: SpaceWorkSurface(
                payload: {
                  'space': {'slug': 'atelier'},
                  'primary_business_label': label,
                  'sections': {
                    'preparation': {
                      'representation': 'À préparer',
                      'has_more': true,
                      'items': [
                        {
                          'title': 'Travail concret',
                          'source': {'kind': 'activity', 'id': 'a-1'},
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
            path: '/space/:slug/retrieval/:kind/:id',
            builder: (_, state) =>
                Scaffold(body: Text('Owner ${state.pathParameters['id']}')),
          ),
        ],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(
        MaterialApp.router(theme: buildMakoloTheme(), routerConfig: router),
      );
      expect(find.textContaining('Aperçu partiel'), findsOneWidget);
      await tester.tap(find.text('Travail concret'));
      await tester.pumpAndSettle();
      expect(find.text('Owner a-1'), findsOneWidget);
    });
  }

  testWidgets(
    'production owner route revalidates responsibility and clears data on actor switch',
    (tester) async {
      final actors = await ActorContextController.restore(
        profileId: 'viewer',
        store: _ActorStore(),
      );
      addTearDown(actors.dispose);
      final space = SpaceActorIdentity(id: 'space-a', slug: 'atelier');
      await actors.selectSpace(space);
      final client = MockClient((request) async {
        expect(
          request.url.path,
          '/api/v1/organizations/workspaces/atelier/work/',
        );
        expect(request.url.queryParameters['kind'], 'activity');
        expect(request.url.queryParameters['id'], 'a-1');
        return MockResponse(
          jsonEncode({
            'space': {'id': 'space-a', 'slug': 'atelier'},
            'responsibility': 'all',
            'primary_business_label': 'Créations',
            'selection': {
              'source': {'kind': 'activity', 'id': 'a-1'},
              'title': 'Œuvre autorisée',
              'state': 'draft',
              'timing': {},
              'context': {},
            },
          }),
          200,
        );
      });
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'test',
          refreshToken: 'test',
          profileId: 'viewer',
        ),
      );
      final runtime = AppRuntime(
        tokens: tokens,
        session: tokens.session,
        recovery: SessionRecoveryController()
          ..restoreLaunchLocation('/space/atelier/retrieval/activity/a-1'),
        actorContext: actors,
        api: MakoloApiClient(
          baseUri: Uri.parse('https://makolo.invalid/'),
          dio: client.dio,
          tokenStore: tokens,
        ),
      );
      final router = createMakoloRouter(
        runtime,
        onAuthenticationChanged: () {},
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(
        MaterialApp.router(theme: buildMakoloTheme(), routerConfig: router),
      );
      await tester.pumpAndSettle();
      expect(find.text('Œuvre autorisée'), findsOneWidget);
      expect(find.text('À préparer'), findsOneWidget);
      await actors.selectPersonal();
      await tester.pumpAndSettle();
      expect(find.text('Œuvre autorisée'), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );
  testWidgets(
    'Pilot shows owner waitlist evidence, not rights inferred from the count',
    (tester) async {
      final opened = <String>[];
      final payload = <String, dynamic>{
        'capabilities': {'view_financials': false},
        'sections': {
          'analytics': {
            'state': 'known',
            'metrics': [],
            'signals': [
              {
                'title': 'Attente observée',
                'contributors': {
                  'state': 'partial',
                  'items': [
                    {
                      'title': 'Atelier A',
                      'waiting_requests': 2,
                      'work_ref': {
                        'kind': 'activity',
                        'id': 'a-1',
                        'section': 'activities',
                      },
                    },
                    {'title': 'Atelier B', 'waiting_requests': 1},
                  ],
                },
              },
            ],
          },
        },
      };
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: Scaffold(
            body: SpacePilotSurface(
              payload: payload,
              onInspectActivity: opened.add,
            ),
          ),
        ),
      );
      await tester.tap(find.text('Attente observée'));
      await tester.pumpAndSettle();
      await tester.scrollUntilVisible(find.text('Atelier B'), 180);
      expect(find.text('2 demandes en attente'), findsOneWidget);
      expect(find.text('1 demande en attente'), findsOneWidget);
      expect(
        find.text('Le détail de certaines demandes n’est pas établi.'),
        findsOneWidget,
      );
      await tester.tap(find.text('Atelier B'));
      expect(opened, isEmpty);
      await tester.ensureVisible(find.text('Atelier A'));
      await tester.tap(find.text('Atelier A'));
      expect(opened, ['a-1']);
    },
  );

  testWidgets(
    'Pilot changes Profile with same Space without retaining old observation',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final space = SpaceActorIdentity(id: 'same-space', slug: 'atelier');
      Future<AppRuntime> runtime(String profile, String title) async {
        final store = ProfileStore(database, profile);
        final actor = await ActorContextController.restore(
          profileId: profile,
          store: _ActorStore(),
        );
        addTearDown(actor.dispose);
        await actor.selectSpace(space);
        final repository = WorkspaceContextRepository(
          database: database,
          store: store,
          profileId: profile,
          actorContext: actor,
        );
        await store.putProjection(
          kind: SpaceProjectionKind.pilot.wireValue,
          resourceKey: SpaceSyncKeys.resourceKey(space.id),
          schemaVersion: 1,
          payload: {
            'sections': {
              'analytics': {
                'state': 'known',
                'metrics': [],
                'signals': [
                  {'title': title},
                ],
              },
            },
            'capabilities': {'view_financials': false},
          },
        );
        final session = AuthSession(
          accessToken: 'access-$profile',
          refreshToken: 'refresh-$profile',
          profileId: profile,
        );
        return AppRuntime(
          tokens: MemoryTokenStore(session: session),
          session: session,
          recovery: SessionRecoveryController(),
          actorContext: actor,
          database: database,
          store: store,
          space: repository,
        );
      }

      final before = await runtime('profile-a', 'Seulement A');
      final after = await runtime('profile-b', 'Seulement B');
      Widget screen(AppRuntime r) => MaterialApp(
        theme: buildMakoloTheme(),
        home: SpaceInsightScreen(
          runtime: r,
          surface: SpaceProjectionKind.pilot,
          expectedSlug: 'atelier',
        ),
      );
      await tester.pumpWidget(screen(before));
      await tester.pumpAndSettle();
      expect(find.text('Seulement A'), findsOneWidget);
      await tester.pumpWidget(screen(after));
      expect(find.text('Seulement A'), findsNothing);
      await tester.pumpAndSettle();
      expect(find.text('Seulement B'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpAndSettle();
    },
  );
}
