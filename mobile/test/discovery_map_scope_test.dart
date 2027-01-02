import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/discovery/discovery_repository.dart';
import 'package:makolo_mobile/features/discovery/discovery_mature_view.dart';
import 'package:makolo_mobile/features/discovery/discovery_screens.dart';
import 'package:makolo_mobile/features/discovery/discovery_map_visit_state.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/platform/maps/map_runtime_config.dart';
import 'package:makolo_mobile/platform/maps/makolo_map_view.dart';
import 'package:makolo_mobile/sync/sync_source.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';

import 'dio_testing.dart';
import 'fakes.dart';

class _MapRepository extends DiscoveryRepository {
  _MapRepository({
    required super.database,
    required super.store,
    required super.profileId,
    required super.api,
  });
  final spatial = StreamController<StoredProjection?>.broadcast();
  final states = StreamController<DiscoverySourceState>.broadcast();
  final reusable = Completer<bool>();
  int detailReads = 0;
  int detailRefreshes = 0;

  @override
  Stream<StoredProjection?> watchSpatial(DiscoveryQuery query) =>
      spatial.stream;
  @override
  Stream<DiscoverySourceState> watchSource(SyncSourceDefinition source) =>
      states.stream;
  @override
  Future<StoredProjection?> readSpatial(DiscoveryQuery query) async => null;
  @override
  Future<void> refreshSpatial(DiscoveryQuery query) async {}
  @override
  Future<bool> hasReusableItem(
    String family,
    String id, {
    DiscoveryQuery actorQuery = const DiscoveryQuery(),
  }) => reusable.future;
  @override
  Future<StoredProjection?> readItem(
    String family,
    String id, {
    DiscoveryQuery actorQuery = const DiscoveryQuery(),
  }) async {
    detailReads++;
    return null;
  }

  @override
  Future<void> refreshItem(
    String family,
    String id, {
    DiscoveryQuery actorQuery = const DiscoveryQuery(),
  }) async {
    detailRefreshes++;
  }
}

StoredProjection _field(String owner) => StoredProjection(
  kind: 'discovery.map',
  schemaVersion: 1,
  receivedAt: DateTime.now(),
  payload: {
    'results': [
      {
        'identity': {
          'family': 'activity',
          'candidate_key': 'activity:$owner',
          'resource': {'kind': 'activity', 'id': owner},
        },
        'representation': {'title': 'Possibilité $owner', 'kind': 'event'},
        'place': {'name': 'Place', 'latitude': -11.66, 'longitude': 27.48},
        'spatial_facts': [
          {
            'role': 'departure',
            'place': {'name': 'Place', 'latitude': -11.66, 'longitude': 27.48},
          },
        ],
        'capabilities': ['view'],
        'links': {},
      },
    ],
  },
);

void main() {
  testWidgets(
    'Same map query in another Profile has no retained field, viewport callback or pending detail',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: MemoryTokenStore(),
        dio: MockClient(
          (_) async => throw StateError('No owner calls expected'),
        ).dio,
      );
      addTearDown(api.close);
      final a = _MapRepository(
        database: db,
        store: ProfileStore(db, 'a'),
        profileId: 'a',
        api: api,
      );
      final b = _MapRepository(
        database: db,
        store: ProfileStore(db, 'b'),
        profileId: 'b',
        api: api,
      );
      for (final repo in [a, b]) {
        addTearDown(repo.spatial.close);
        addTearDown(repo.states.close);
      }
      const query = DiscoveryQuery();
      Widget app(_MapRepository repo) => MaterialApp(
        theme: buildMakoloTheme(),
        home: DiscoveryMapScreen(
          repository: repo,
          mapConfig: const MakoloMapsConfig(enabled: false, style: null),
          query: query,
          onOpenOccurrence: (_) {},
        ),
      );
      await tester.pumpWidget(app(a));
      await tester.pump();
      a.spatial.add(_field('a'));
      a.states.add(DiscoverySourceState(lastSuccessAt: DateTime.now()));
      await tester.pump();
      await tester.pump();
      final old = tester.widget<DiscoverySpatialView>(
        find.byType(DiscoverySpatialView),
      );
      expect(old.selection.collection.items.single.title, 'Possibilité a');
      final oldState = tester.state(find.byType(DiscoverySpatialView));
      final original = const MapViewport(center: MapCoordinate(-11, 27));
      old.onViewportChanged!(original);
      final detail = old.resolveItem!(old.selection.collection.items.single);
      await tester.pumpWidget(app(b));
      await tester.pump();
      final waiting = tester.widget<DiscoverySpatialView>(
        find.byType(DiscoverySpatialView),
      );
      expect(waiting.selection.collection.items, isEmpty);
      expect(
        tester.state(find.byType(DiscoverySpatialView)),
        isNot(same(oldState)),
      );
      expect(waiting.restoredViewport, isNull);
      old.onViewportChanged!(const MapViewport(center: MapCoordinate(10, 20)));
      old.onSelectionChanged!('activity:a');
      expect(discoveryMapVisitState(b, query.mapFingerprint).viewport, isNull);
      expect(
        discoveryMapVisitState(b, query.mapFingerprint).selectedCandidateKey,
        isNull,
      );
      expect(
        discoveryMapVisitState(a, query.mapFingerprint).viewport,
        same(original),
      );
      a.reusable.complete(true);
      expect(await detail, isNull);
      expect(a.detailReads, 0);
      expect(a.detailRefreshes, 0);
      expect(b.detailReads, 0);
      expect(b.detailRefreshes, 0);
      b.spatial.add(_field('b'));
      b.states.add(DiscoverySourceState(lastSuccessAt: DateTime.now()));
      await tester.pump();
      await tester.pump();
      final current = tester.widget<DiscoverySpatialView>(
        find.byType(DiscoverySpatialView),
      );
      expect(current.selection.collection.items.single.title, 'Possibilité b');
      b.states.add(
        const DiscoverySourceState(
          invalidated: true,
          lastErrorCode: 'permission_denied',
        ),
      );
      await tester.pump();
      await tester.pump();
      expect(find.byType(DiscoverySpatialView), findsNothing);
      expect(
        find.text('Cette sélection n’est plus disponible.'),
        findsOneWidget,
      );
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );
}
