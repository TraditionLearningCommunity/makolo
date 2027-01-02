import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/discovery/discovery_mature_view.dart';
import 'package:makolo_mobile/features/discovery/discovery_selector.dart';
import 'package:makolo_mobile/platform/maps/map_runtime_config.dart';
import 'package:makolo_mobile/platform/maps/discovery_map_controller.dart';
import 'package:makolo_mobile/platform/maps/public_discovery_points_map.dart';
import 'package:maplibre_gl/maplibre_gl.dart';

import 'discovery_mature_screen_test.dart' show item, selection;
import 'support/maplibre_platform_fixture.dart';
import 'support/presentation_harness.dart';

Future<void> _mount(
  WidgetTester tester,
  MapPlatformFixture platform,
  DiscoverySpatialView view,
) async {
  installMapFixture(platform);
  await PresentationHarness.pump(
    tester,
    viewport: const Size(390, 840),
    child: view,
  );
  await finishMapFixtureStyle(tester, platform);
}

void main() {
  testWidgets(
    'clustered map clicks zoom, select one admitted point or offer real co-located choices',
    (tester) async {
      final platform = MapPlatformFixture();
      final selected = <String?>[];
      final focused = <DiscoverySpatialAnchor?>[];
      final resolved = <String>[];
      final opened = <String>[];
      final candidates = [
        item('a', 'Unique', mappable: true),
        item('bb', 'Premier au même lieu', mappable: true),
        item('cc', 'Second au même lieu', mappable: true),
        item('remote', 'À distance'),
      ];
      await _mount(
        tester,
        platform,
        DiscoverySpatialView(
          selection: selection(items: candidates),
          mapConfig: const MakoloMapsConfig(
            enabled: true,
            style: '{"version":8}',
          ),
          showMapOnCompact: true,
          onSelectionChanged: selected.add,
          onFocusedAnchorChanged: focused.add,
          resolveItem: (candidate) async {
            resolved.add(candidate.candidateKey);
            return null; // map selection grants no owner-confirmed mutation
          },
          onSave: (_) async => fail('No mutation grant from the map'),
          onOpen: (candidate) => opened.add(candidate.candidateKey),
        ),
      );
      expect(platform.discoveryFeatures, hasLength(2));
      expect(platform.layers, contains('makolo-discovery-clusters'));
      final single = platform.discoveryFeatures.singleWhere(
        (e) => e['properties']['opportunity_count'] == 1,
      );
      final shared = platform.discoveryFeatures.singleWhere(
        (e) => e['properties']['opportunity_count'] == 2,
      );

      // A true zoom cluster is not one opportunity nor a co-located chooser.
      platform.hits = [
        {
          'properties': {'cluster_id': 17, 'point_count': 2},
          'geometry': {
            'coordinates': [27.48, -11.66],
          },
        },
      ];
      platform.tapMap();
      await tester.pumpAndSettle();
      expect(platform.queries.single.$1, mapFixturePoint);
      expect(platform.queries.single.$2, contains('makolo-discovery-clusters'));
      expect(platform.clusterZoomRequests, [(mapFixtureSourceId, 17)]);
      expect(
        platform.cameras.last,
        CameraUpdate.newLatLngZoom(const LatLng(-11.66, 27.48), 14).toJson(),
      );
      expect(selected, isEmpty);
      expect(resolved, isEmpty);
      expect(find.byType(DiscoveryCoLocatedPicker), findsNothing);

      // A native rendered feature refers only to its admitted location.
      platform.hits = [single];
      platform.tapMap();
      await tester.pumpAndSettle();
      expect(selected, ['activity:a']);
      expect(focused.single?.candidateKey, 'activity:a');
      expect(resolved, ['activity:a']);
      expect(
        find.byKey(const Key('discover-map-selected-preview')),
        findsOneWidget,
      );
      expect(
        tester
            .widget<IconButton>(find.byKey(const Key('discover-map-save')))
            .onPressed,
        isNull,
      );
      await tester.tap(find.byKey(const Key('discover-map-open-n2')));
      await tester.pumpAndSettle();
      expect(opened, ['activity:a']);

      // Several opportunities at one exact location require user choice.
      platform.hits = [shared];
      platform.tapMap();
      await tester.pumpAndSettle();
      expect(find.byType(DiscoveryCoLocatedPicker), findsOneWidget);
      expect(find.text('2 opportunités ici'), findsOneWidget);
      expect(selected, ['activity:a']);
      expect(
        find.byKey(const Key('discover-map-place-choice-activity:bb')),
        findsOneWidget,
      );
      expect(
        find.byKey(const Key('discover-map-place-choice-activity:cc')),
        findsOneWidget,
      );
      expect(
        find.byKey(const Key('discover-map-place-choice-activity:remote')),
        findsNothing,
      );
      await tester.tap(
        find.byKey(const Key('discover-map-place-choice-activity:cc')),
      );
      await tester.pumpAndSettle();
      expect(selected, ['activity:a', 'activity:cc']);
      expect(focused.last?.candidateKey, 'activity:cc');
      expect(resolved, ['activity:a', 'activity:cc']);

      // An unknown/obsolete owner location must not manufacture a new choice.
      platform.hits = [
        {
          'properties': {'location_key': 'unknown-location'},
        },
      ];
      platform.tapMap();
      await tester.pumpAndSettle();
      expect(selected, ['activity:a', 'activity:cc']);
      expect(resolved, ['activity:a', 'activity:cc']);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump();
    },
  );

  testWidgets(
    'annotation circle tap survives native clustered-style refusal and does not double-select',
    (tester) async {
      final platform = MapPlatformFixture(rejectCluster: true);
      final selected = <String?>[];
      final candidate = item('one', 'Admitted fallback', mappable: true);
      await _mount(
        tester,
        platform,
        DiscoverySpatialView(
          selection: selection(items: [candidate]),
          mapConfig: const MakoloMapsConfig(
            enabled: true,
            style: '{"version":8}',
          ),
          showMapOnCompact: true,
          onSelectionChanged: selected.add,
          onOpen: (_) {},
        ),
      );
      expect(platform.sources.containsKey(mapFixtureSourceId), isFalse);
      final annotation = platform.annotationFeatures.single;
      // Dispatch a real SDK feature event, resolved by the Dart SDK to its
      // managed Circle. The MapLibre annotation callback is not invoked by us.
      platform.onFeatureTappedPlatform({
        'id': annotation.$2['id'],
        'layerId': annotation.$1,
        'point': mapFixturePoint,
        'latLng': const LatLng(-11.63, 27.51),
      });
      // Some platforms also emit the generic map click for that same gesture.
      platform.tapMap();
      await tester.pumpAndSettle();
      expect(selected, ['activity:one']);
      expect(platform.queries, isEmpty);
      expect(
        find.byKey(const Key('discover-map-selected-preview')),
        findsOneWidget,
      );
      expect(find.text('Admitted fallback'), findsOneWidget);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump();
    },
  );

  testWidgets(
    'public fallback annotations are bounded to the current admitted field',
    (tester) async {
      final platform = MapPlatformFixture(rejectCluster: true);
      installMapFixture(platform);
      final selected = <String>[];
      Widget map(DiscoveryMapPin pin) => PublicDiscoveryPointsMap(
        config: const MakoloMapsConfig(enabled: true, style: '{"version":8}'),
        pins: [pin],
        onLocationTap: selected.add,
        fallbackBuilder: (_, _, _) => const Text('Public map unavailable'),
      );
      await PresentationHarness.pump(
        tester,
        viewport: const Size(390, 840),
        child: map(const DiscoveryMapPin(-11.66, 27.48, locationKey: 'a')),
      );
      await finishMapFixtureStyle(tester, platform);
      final old = platform.annotationFeatures.single;
      await PresentationHarness.pump(
        tester,
        viewport: const Size(390, 840),
        child: map(const DiscoveryMapPin(-11.67, 27.49, locationKey: 'b')),
      );
      await tester.pumpAndSettle();
      final current = platform.annotationFeatures.single;
      expect(current.$2['id'], isNot(old.$2['id']));

      void tap((String, Map<String, dynamic>) feature) {
        platform.onFeatureTappedPlatform({
          'id': feature.$2['id'],
          'layerId': feature.$1,
          'point': mapFixturePoint,
          'latLng': const LatLng(-11.67, 27.49),
        });
        platform.tapMap();
      }

      tap(old);
      await tester.pumpAndSettle();
      expect(selected, isEmpty);
      tap(current);
      await tester.pumpAndSettle();
      expect(selected, ['b']);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump();
    },
  );
}
