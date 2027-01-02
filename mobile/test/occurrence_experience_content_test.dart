import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/occurrence/occurrence_experience_content.dart';

void main() {
  testWidgets('Jour J never opens an unrelated credential link', (
    tester,
  ) async {
    var opened = false;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: OccurrenceExperienceContent(
            payload: const {
              'phase': 'arrival',
              'context': {
                'activity': {'title': 'Formation'},
                'occurrence': {'label': 'Session'},
              },
              'sections': {
                'participant': {
                  'access': [
                    {
                      'identity': {'id': 'access-1'},
                      'state': 'valid',
                      'usable': true,
                      'credential': {'presentable': true},
                      'links': {
                        'credential': '/api/v1/me/accesses/other/credential/',
                      },
                    },
                  ],
                },
              },
            },
            live: false,
            remoteActionsAvailable: false,
            onPresentCredential: (_, _) => opened = true,
          ),
        ),
      ),
    );
    expect(
      find.text('Mon accès · Valide à la dernière vérification'),
      findsOneWidget,
    );
    expect(find.text('Présenter mon accès'), findsNothing);
    expect(opened, isFalse);
  });

  testWidgets('Jour J does not fabricate a time or hide place instructions', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: OccurrenceExperienceContent(
            payload: const {
              'phase': 'before',
              'context': {
                'activity': {'title': 'Formation'},
                'occurrence': {'label': 'Session'},
              },
              'sections': {
                'participant': {
                  'timing': {'start_date': '2026-12-29', 'start_time': null},
                  'spatial': {
                    'destination': {
                      'name': 'Maison Makolo',
                      'access_instructions': 'Présentez-vous à l’accueil.',
                    },
                  },
                },
              },
            },
            live: false,
          ),
        ),
      ),
    );
    expect(find.textContaining('Heure à confirmer'), findsOneWidget);
    expect(find.textContaining('Maison Makolo'), findsOneWidget);
    expect(find.text('Présentez-vous à l’accueil.'), findsOneWidget);
    expect(find.textContaining('00:00'), findsNothing);
  });

  testWidgets('Jour J can show participant and organizer moves together', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: OccurrenceExperienceContent(
            payload: const {
              'surface': 'day_of',
              'phase': 'arrival',
              'context': {
                'activity': {'title': 'Formation'},
                'occurrence': {'label': 'Session 1'},
              },
              'live': {'available': false},
              'links': {'day_of': '/occurrences/1/day-of'},
              'sections': {
                'participant': {'access': [], 'queue': [], 'placement': []},
                'organizer': {
                  'operational_readiness': {'state': 'ready'},
                  'queue': [],
                  'capacity': [],
                  'checkpoints': [],
                },
              },
              'actions': [
                {
                  'territory': 'participant',
                  'kind': 'instruction',
                  'label': 'Présenter mon accès',
                },
                {
                  'territory': 'organizer',
                  'kind': 'instruction',
                  'label': 'Préparer les entrées',
                },
              ],
              'capabilities': {},
            },
            live: false,
            onOpenLive: (_) {},
          ),
        ),
      ),
    );
    expect(find.text('Présenter mon accès'), findsOneWidget);
    expect(find.text('Préparer les entrées'), findsOneWidget);
    expect(find.text('Consulter Makolo Live'), findsNothing);
    expect(find.byType(DropdownButton<String>), findsNothing);
  });

  testWidgets(
    'Makolo Live renders established owner facts without technical keys',
    (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: OccurrenceExperienceContent(
              payload: const {
                'surface': 'live',
                'phase': 'live',
                'context': {
                  'activity': {'title': 'Voyage'},
                  'occurrence': {'label': 'Départ'},
                },
                'knowledge': {
                  'coverage': {'state': 'PARTIAL'},
                  'planned_timing': {
                    'truth': 'planned',
                    'start_at': '2026-11-09T10:00:00+01:00',
                  },
                  'temporal_observation': {'truth': 'unknown'},
                  'spatial': {},
                  'facts': [
                    {
                      'domain': 'participant',
                      'label': 'Mon appel',
                      'kind': 'queue_status',
                      'truth': 'observed',
                      'source': 'operations.queue',
                      'value': {'status': 'called', 'position': null},
                      'occurred_at': '2026-11-09T10:00:00.123456Z',
                    },
                  ],
                  'transitions': {'state': 'unavailable'},
                },
              },
              live: true,
            ),
          ),
        ),
      );
      await tester.scrollUntilVisible(find.text('Mon appel'), 160);
      expect(find.text('Mon appel'), findsOneWidget);
      expect(find.text('Votre tour'), findsOneWidget);
      expect(find.textContaining('heure locale'), findsWidgets);
      expect(find.textContaining('operations.queue'), findsNothing);
      expect(find.textContaining('status : called'), findsNothing);
      expect(find.textContaining('2026-11-09T10:00:00.123456Z'), findsNothing);
      expect(find.textContaining('Aucun fil Live'), findsNothing);
    },
  );
  testWidgets('L5 independent owner depths keep direct actions visible', (
    tester,
  ) async {
    String? selected;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: OccurrenceExperienceContent(
            payload: const {
              'surface': 'day_of',
              'phase': 'arrival',
              'context': {
                'activity': {'title': 'Départ'},
                'occurrence': {'label': 'Départ du jour'},
              },
              'live': {'available': false},
              'sections': {
                'organizer': {
                  'operational_readiness': {'state': 'ready'},
                  'queue': [],
                  'capacity': [],
                  'checkpoints': [],
                },
              },
              'actions': [],
              'capabilities': {'finance_view': {}, 'operations_manage': {}},
              'depths': [
                {'kind': 'finance', 'label': 'Finances'},
                {'kind': 'operator_queue', 'label': 'Gérer les files'},
              ],
            },
            live: false,
            onOpenDepth: (kind) => selected = kind,
          ),
        ),
      ),
    );
    await tester.scrollUntilVisible(find.text('Finances'), 170);
    await tester.tap(find.text('Finances'));
    expect(selected, 'finance');
    await tester.scrollUntilVisible(find.text('Gérer les files'), 170);
    await tester.tap(find.text('Gérer les files'));
    expect(selected, 'operator_queue');
    expect(find.byType(DropdownButton<String>), findsNothing);
  });

  testWidgets(
    'Live groups simultaneous personal and delegated observations without repeating roles',
    (tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: OccurrenceExperienceContent(
              payload: const {
                'surface': 'live',
                'phase': 'live',
                'context': {
                  'activity': {'title': 'Activité'},
                  'occurrence': {'label': 'Séance'},
                },
                'knowledge': {
                  'coverage': {'state': 'PARTIAL'},
                  'planned_timing': {
                    'truth': 'planned',
                    'start_date': '2026-12-29',
                  },
                  'temporal_observation': {'truth': 'unknown'},
                  'facts': [
                    {
                      'domain': 'participant',
                      'kind': 'queue_status',
                      'label': 'Accueil des inscrits',
                      'truth': 'observed',
                      'value': {'status': 'called'},
                    },
                    {
                      'domain': 'participant',
                      'kind': 'access_status',
                      'label': 'Mon accès',
                      'truth': 'observed',
                      'value': 'valid',
                    },
                    {
                      'domain': 'organizer',
                      'kind': 'queue_snapshot',
                      'label': 'Entrée visiteurs',
                      'truth': 'observed',
                      'value': {
                        'status': 'open',
                        'counts': {'waiting': 3},
                      },
                    },
                  ],
                },
              },
              live: true,
            ),
          ),
        ),
      );
      expect(find.text('Observations partielles'), findsOneWidget);
      expect(find.textContaining('Fenêtre de suivi ouverte'), findsOneWidget);
      expect(find.text('Ma situation'), findsOneWidget);
      await tester.scrollUntilVisible(find.text('Mon accès'), 120);
      expect(find.text('Votre tour'), findsOneWidget);
      expect(find.text('Valide à la dernière vérification'), findsOneWidget);
      await tester.scrollUntilVisible(find.text('Entrée visiteurs'), 120);
      expect(find.text('Opérations'), findsOneWidget);
      expect(find.text('Ouverte · 3 en attente'), findsOneWidget);
      expect(find.text('Démarche de mon Espace'), findsNothing);
      await tester.scrollUntilVisible(
        find.textContaining('Début prévu :'),
        120,
      );
      expect(find.text('Début réellement observé : Inconnu'), findsOneWidget);
      expect(find.textContaining('00:00'), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'Space Live with only operational facts does not invent participant coverage',
    (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: OccurrenceExperienceContent(
              payload: const {
                'surface': 'live',
                'phase': 'live',
                'context': {
                  'actor_space_id': 'space-demo',
                  'occurrence': {'label': 'Session'},
                },
                'knowledge': {
                  'coverage': {'state': 'PARTIAL'},
                  'facts': [
                    {
                      'domain': 'organizer',
                      'kind': 'readiness',
                      'label': 'Préparation opérationnelle',
                      'truth': 'live',
                      'value': 'ready',
                    },
                    {
                      'domain': 'organizer',
                      'kind': 'capacity_snapshot',
                      'label': 'Salle',
                      'truth': 'observed',
                      'value': {'available': 2, 'total': 8, 'committed': 6},
                    },
                    {
                      'domain': 'institutional',
                      'kind': 'journey_status',
                      'label': 'Demande',
                      'truth': 'observed',
                      'value': {
                        'status': 'in_progress',
                        'journey_id': 'internal-only',
                      },
                    },
                  ],
                },
              },
              live: true,
              remoteActionsAvailable: false,
              readOnlyReason:
                  'Dernières observations connues, non actualisées.',
              lastKnownAt: DateTime.utc(2026, 12, 29, 12),
              onOpenDepth: (_) => fail('No owner depth declared'),
            ),
          ),
        ),
      );
      expect(find.text('Observations partielles'), findsOneWidget);
      expect(find.text('Dernière observation connue'), findsOneWidget);
      expect(find.textContaining('Dernière lecture :'), findsOneWidget);
      expect(find.text('Observé actuellement'), findsNothing);
      expect(find.text('Ma situation'), findsNothing);
      expect(find.text('Opérations'), findsOneWidget);
      expect(find.text('Prêt'), findsOneWidget);
      await tester.scrollUntilVisible(find.text('Salle'), 120);
      expect(
        find.text('2 disponible(s) · Total : 8 · 6 confirmées'),
        findsOneWidget,
      );
      await tester.scrollUntilVisible(find.text('Demande'), 120);
      expect(find.text('Démarche de mon Espace'), findsOneWidget);
      expect(find.text('En cours'), findsOneWidget);
      expect(find.textContaining('internal-only'), findsNothing);
      expect(find.text('Approfondir et agir'), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'Live distinguishes unavailable, partial and unknown coverage without a false event',
    (tester) async {
      for (final entry in <(Map<String, dynamic>, String)>[
        ({'state': 'UNAVAILABLE'}, 'Observations indisponibles'),
        ({'state': 'PARTIAL'}, 'Observations partielles'),
        ({}, 'Couverture non établie'),
      ]) {
        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: OccurrenceExperienceContent(
                payload: {
                  'surface': 'live',
                  'phase': 'live',
                  'context': {
                    'occurrence': {'label': 'Séance'},
                  },
                  'knowledge': {'coverage': entry.$1, 'facts': []},
                },
                live: true,
              ),
            ),
          ),
        );
        expect(find.text(entry.$2), findsOneWidget);
        expect(
          find.text('Aucun fait reçu dans cette lecture.'),
          findsOneWidget,
        );
        expect(find.text('Ma situation'), findsNothing);
        expect(find.text('Opérations'), findsNothing);
        expect(find.text('Temps et lieux'), findsNothing);
        expect(find.text('Début réellement observé : Observé'), findsNothing);
      }
    },
  );

  testWidgets(
    'Jour J preview keeps the owner Live link and truthful partial observation',
    (tester) async {
      String? opened;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: OccurrenceExperienceContent(
              payload: const {
                'surface': 'day_of',
                'phase': 'arrival',
                'context': {
                  'occurrence': {'label': 'Séance'},
                },
                'sections': {
                  'participant': {'access': [], 'queue': [], 'placement': []},
                },
                'live': {'available': true},
                'links': {'live': '/occurrences/demo/live/'},
                'knowledge': {
                  'coverage': {'state': 'PARTIAL'},
                  'facts': [
                    {
                      'domain': 'participant',
                      'kind': 'queue_status',
                      'label': 'Ma file',
                      'truth': 'observed',
                      'value': {'status': 'waiting', 'position': 2},
                    },
                  ],
                },
              },
              live: false,
              onOpenLive: (path) => opened = path,
            ),
          ),
        ),
      );
      await tester.scrollUntilVisible(find.text('Consulter Makolo Live'), 120);
      expect(find.text('Observations partielles'), findsOneWidget);
      expect(find.text('En attente · Position : 2'), findsOneWidget);
      expect(find.text('Observé'), findsOneWidget);
      await tester.tap(find.text('Consulter Makolo Live'));
      expect(opened, '/occurrences/demo/live/');
    },
  );
}
