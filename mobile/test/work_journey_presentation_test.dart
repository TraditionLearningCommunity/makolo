import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/space/space_work_g2_depth.dart';
import 'package:makolo_mobile/features/space/space_work_surface.dart';
import 'package:makolo_mobile/presentation/fields/work_journey_milestone.dart';

void main() {
  testWidgets(
    'G2 labels the actual Journey and distinguishes homonymous rows',
    (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SingleChildScrollView(
              child: SpaceWorkG2Depth(
                slug: 'school',
                archetype: 'education',
                occurrences: const {'items': []},
                work: const {
                  'items': [
                    {
                      'source': {'kind': 'journey', 'id': 'a'},
                      'title': 'Inscription',
                      'state': 'confirmed',
                      'owner_state_label': 'Inscription : confirmée',
                      'journey_milestone': {
                        'field': 'confirmed_at',
                        'label': 'Confirmée le',
                        'at': '2026-12-29T11:30:00Z',
                      },
                    },
                    {
                      'source': {'kind': 'journey', 'id': 'b'},
                      'title': 'Inscription',
                      'state': 'confirmed',
                      'owner_state_label': 'Inscription : confirmée',
                      'journey_milestone': {
                        'field': 'confirmed_at',
                        'label': 'Confirmée le',
                        'at': '2026-12-30T11:30:00Z',
                      },
                    },
                    {
                      'source': {'kind': 'journey', 'id': 'c'},
                      'title': 'Inscription',
                      'state': 'pending_approval',
                      'owner_state_label':
                          'Inscription : en attente d’approbation',
                      'journey_milestone': null,
                    },
                  ],
                },
                onOccurrencesPageChange: (_) {},
                onWorkPageChange: (_) {},
              ),
            ),
          ),
        ),
      );
      expect(find.text('Inscription : confirmée'), findsNWidgets(2));
      final milestoneTexts = tester
          .widgetList<Text>(find.textContaining('Confirmée le'))
          .map((text) => text.data)
          .toSet();
      expect(milestoneTexts.length, 2);
      expect(find.text('Confirmé'), findsNothing);
      final pendingTile = tester.widget<ListTile>(
        find.ancestor(
          of: find.text('Inscription : en attente d’approbation'),
          matching: find.byType(ListTile),
        ),
      );
      expect(pendingTile.subtitle, isNull);
    },
  );

  testWidgets('Métier shows the same owner status and temporal fact', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(720, 1000));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: SpaceWorkSurface(
            payload: {
              'primary_business_label': 'Programmes',
              'archetype': 'education',
              'responsibility': 'all',
              'space': {'id': 'school', 'slug': 'school'},
              'coverage_state': 'established',
              'sections': {
                'active': {
                  'representation': 'Inscriptions',
                  'has_more': false,
                  'items': [
                    {
                      'title': 'Programme identique',
                      'source': {'kind': 'journey', 'id': 'a'},
                      'state': 'confirmed',
                      'capabilities': ['view'],
                      'context': {
                        'activity': {'title': 'Programme identique'},
                        'work_label': 'Inscription',
                        'owner_state_label': 'Inscription : confirmée',
                        'journey_milestone': {
                          'field': 'confirmed_at',
                          'label': 'Confirmée le',
                          'at': '2026-12-29T11:30:00Z',
                        },
                      },
                    },
                  ],
                },
              },
            },
          ),
        ),
      ),
    );
    expect(find.text('Inscription : confirmée'), findsOneWidget);
    expect(find.textContaining('Confirmée le'), findsOneWidget);
    expect(find.text('Confirmé'), findsNothing);
  });

  testWidgets('No timestamp or timezone is manufactured from a date', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Builder(
          builder: (context) {
            expect(spaceJourneyMilestoneLine(context, null), isNull);
            expect(
              spaceJourneyMilestoneLine(context, {
                'label': 'Confirmée le',
                'at': '2026-12-30',
              }),
              isNull,
            );
            expect(
              spaceJourneyMilestoneLine(context, {
                'label': 'Confirmée le',
                'at': '2026-12-30T11:30:00',
              }),
              isNull,
            );
            return const SizedBox.shrink();
          },
        ),
      ),
    );
  });
}
