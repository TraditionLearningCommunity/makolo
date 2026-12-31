import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/design/expansion_storage_boundary.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/space/space_insight_surfaces.dart';

void main() {
  testWidgets(
    'Profile Space Profile restoration keeps offsets and bools apart',
    (tester) async {
      final bucket = PageStorageBucket();
      final metrics = List.generate(
        20,
        (_) => {'key': 'events_count', 'state': 'known', 'value': 0},
      );
      Widget profile() => ListView(
        key: const PageStorageKey<Object>(('profile', 'profile-fixture')),
        children: [
          const SizedBox(height: 120),
          const MakoloExpansionStorageBoundary(
            child: ExpansionTile(
              title: Text('Conditions personnelles'),
              children: [Text('Condition synthétique')],
            ),
          ),
          for (var index = 0; index < 20; index++)
            SizedBox(height: 65, child: Text('Élément $index')),
        ],
      );
      Widget space() => SpacePilotSurface(
        scrollScope: ('profile-fixture', 'space-fixture'),
        payload: {
          'capabilities': {'view_financials': false},
          'sections': {
            'analytics': {
              'state': 'known',
              'signals': [],
              'activity_metrics': metrics,
              'metrics': metrics,
            },
          },
        },
      );
      var personal = true;
      late StateSetter switchContext;
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: Scaffold(
            body: StatefulBuilder(
              builder: (context, setState) {
                switchContext = setState;
                return PageStorage(
                  bucket: bucket,
                  child: personal ? profile() : space(),
                );
              },
            ),
          ),
        ),
      );
      double offset() => tester
          .state<ScrollableState>(find.byType(Scrollable).first)
          .position
          .pixels;
      await tester.timedDrag(
        find.byType(ListView),
        const Offset(0, -80),
        const Duration(milliseconds: 600),
      );
      await tester.pumpAndSettle();
      final profileOffset = offset();
      expect(profileOffset, greaterThan(0));
      await tester.tap(find.text('Conditions personnelles'));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(find.text('Condition synthétique'), findsOneWidget);

      switchContext(() => personal = false);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      await tester.tap(find.text('Activités et démarches de cet Espace'));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);

      switchContext(() => personal = true);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(offset(), closeTo(profileOffset, 1));
      // Revisit actual Space surface: its expansion bool cannot become a
      // ScrollPosition offset even though the PageStorage bucket survived.
      switchContext(() => personal = false);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(find.text('Mesures de cet Espace'), findsOneWidget);
      expect(offset(), closeTo(0, 1));
    },
  );
}
