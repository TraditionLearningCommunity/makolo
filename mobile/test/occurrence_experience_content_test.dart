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
}
