import 'dart:math' as math;

import 'package:flutter/foundation.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:maplibre_gl/maplibre_gl.dart';

const mapFixtureSourceId = 'makolo-discovery-locations';
const mapFixturePoint = math.Point<double>(32, 54);

/// Only the native MapLibre platform is replaced. The Makolo views,
/// MapLibreMap, SDK Dart controller, annotation callbacks, owner projection
/// and picker all run through their real implementation.
class MapPlatformFixture extends MapLibrePlatform {
  MapPlatformFixture({this.rejectCluster = false});
  final bool rejectCluster;
  final sources = <String, Map<String, dynamic>>{};
  final layers = <String>{};
  final cameras = <Object?>[];
  final clusterZoomRequests = <(String, int)>[];
  final queries = <(math.Point<double>, List<String>)>[];
  List<Map<String, dynamic>> hits = [];
  Map<String, dynamic>? options;
  bool _viewRequested = false;
  bool initialized = false;

  @override
  Widget buildView(
    Map<String, dynamic> creationParams,
    OnPlatformViewCreatedCallback onPlatformViewCreated,
    Set<Factory<OneSequenceGestureRecognizer>>? gestureRecognizers,
  ) {
    options = Map<String, dynamic>.from(creationParams['options'] as Map);
    if (!_viewRequested) {
      _viewRequested = true;
      WidgetsBinding.instance.addPostFrameCallback(
        (_) => onPlatformViewCreated(1),
      );
    }
    return const SizedBox.expand();
  }

  @override
  Future<void> initPlatform(int id) async {
    initialized = true;
  }

  @override
  Future<CameraPosition?> updateMapOptions(Map<String, dynamic> update) async =>
      null;

  @override
  Future<void> addSource(String sourceId, SourceProperties properties) async {
    expect(sourceId, mapFixtureSourceId);
    expect(properties, isA<GeojsonSourceProperties>());
    final geo = properties as GeojsonSourceProperties;
    expect(geo.cluster, isTrue);
    if (rejectCluster) throw StateError('Synthetic native style limitation');
    sources[sourceId] = Map<String, dynamic>.from(geo.data as Map);
  }

  @override
  Future<void> addGeoJsonSource(
    String sourceId,
    Map<String, dynamic> geojson, {
    String? promoteId,
  }) async {
    sources[sourceId] = geojson;
  }

  @override
  Future<void> setGeoJsonSource(
    String sourceId,
    Map<String, dynamic> geojson,
  ) async {
    sources[sourceId] = geojson;
  }

  @override
  Future<void> removeSource(String sourceId) async {
    sources.remove(sourceId);
  }

  @override
  Future<void> removeLayer(String layerId) async {
    layers.remove(layerId);
  }

  @override
  Future<void> addImage(
    String name,
    Uint8List bytes, [
    bool sdf = false,
  ]) async {
    expect(bytes, isNotEmpty);
  }

  @override
  Future<List> queryRenderedFeatures(
    math.Point<double> point,
    List<String> layerIds,
    List<Object>? filter,
  ) async {
    queries.add((point, List<String>.of(layerIds)));
    return hits;
  }

  @override
  Future<int> getClusterExpansionZoom(String sourceId, int clusterId) async {
    clusterZoomRequests.add((sourceId, clusterId));
    return 14;
  }

  @override
  Future<bool?> animateCamera(
    CameraUpdate cameraUpdate, {
    Duration? duration,
  }) async {
    cameras.add(cameraUpdate.toJson());
    return true;
  }

  @override
  dynamic noSuchMethod(Invocation invocation) {
    // The real SDK establishes its native layer managers through these
    // calls. Model their successful registration, never a candidate choice.
    if ({
      #addCircleLayer,
      #addSymbolLayer,
      #addLineLayer,
      #addFillLayer,
    }.contains(invocation.memberName)) {
      layers.add(invocation.positionalArguments[1] as String);
      return Future<void>.value();
    }
    throw StateError('Unexpected native call ${invocation.memberName}');
  }

  void tapMap() => onMapClickPlatform({
    'point': mapFixturePoint,
    'latLng': const LatLng(-11.65, 27.49),
  });

  List<Map<String, dynamic>> get discoveryFeatures =>
      (sources[mapFixtureSourceId]!['features'] as List)
          .cast<Map<String, dynamic>>();

  Iterable<(String, Map<String, dynamic>)> get annotationFeatures sync* {
    for (final entry in sources.entries) {
      if (entry.key == mapFixtureSourceId) continue;
      for (final feature in (entry.value['features'] as List)) {
        yield (entry.key, Map<String, dynamic>.from(feature as Map));
      }
    }
  }
}

void installMapFixture(MapPlatformFixture platform) {
  final oldFactory = MapLibrePlatform.createInstance;
  MapLibrePlatform.createInstance = () => platform;
  addTearDown(() => MapLibrePlatform.createInstance = oldFactory);
}

Future<void> finishMapFixtureStyle(
  WidgetTester tester,
  MapPlatformFixture platform,
) async {
  await tester.pump();
  expect(platform.initialized, isTrue);
  expect(platform.options?['featureTapsTriggersMapClick'], isTrue);

  // Simulate the native style-loaded event. The SDK and Makolo render
  // admitted pins (including real in-memory sprite generation), not a fake
  // preselected result. Give engine PNG conversion its real clock.
  platform.onMapStyleLoadedPlatform(null);
  for (var i = 0; i < 100 && platform.cameras.isEmpty; i++) {
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 20)),
    );
    await tester.pump(const Duration(milliseconds: 20));
  }
  await tester.pumpAndSettle();
  expect(
    platform.cameras,
    isNotEmpty,
    reason:
        'native layers: ${platform.layers}; sources: ${platform.sources.keys}',
  );
}
