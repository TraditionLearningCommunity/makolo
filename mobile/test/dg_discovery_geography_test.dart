import 'package:flutter_test/flutter_test.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/discovery/detail_selector.dart';
import 'package:makolo_mobile/features/discovery/discovery_repository.dart';
import 'package:makolo_mobile/features/discovery/discovery_selector.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'fakes.dart';

void main() {
  setUpAll(() async {
    await initializeDateFormatting('fr');
  });

  late MakoloDatabase database;
  late ProfileStore store;
  late DiscoveryRepository repository;

  setUp(() {
    database = MakoloDatabase.memory();
    store = ProfileStore(database, 'profile-a');
    repository = DiscoveryRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
      api: MakoloApiClient(
        baseUri: Uri.parse('https://example.test/'),
        tokenStore: MemoryTokenStore(),
      ),
    );
  });

  tearDown(() async {
    repository.api.close(force: true);
    await database.close();
  });

  test('the same Discovery search survives route -> map -> search', () {
    const original = DiscoveryQuery(
      text: 'concert',
      place: 'Lubumbashi',
      when: 'week',
      period: 'upcoming',
      vertical: 'activity',
      price: 'paid',
      dateFrom: '2026-11-01',
      dateTo: '2026-11-30',
      latitude: -11.66,
      longitude: 27.48,
      radiusKm: 25,
      page: 3,
      pageSize: 12,
      continuation: 'signed+opaque/==',
    );
    final location = original.routeLocation(
      '/discover/map',
      selectedCandidateKey: 'activity:concert-1',
    );
    final uri = Uri.parse(location);
    expect(uri.path, '/discover/map');
    expect(uri.queryParameters['selected'], 'activity:concert-1');
    final restored = DiscoveryQuery.fromRouteParameters(uri.queryParameters);
    expect(restored.parameters['q'], original.parameters['q']);
    expect(restored.parameters['place'], original.parameters['place']);
    expect(restored.parameters['when'], original.parameters['when']);
    expect(restored.parameters['period'], original.parameters['period']);
    expect(restored.parameters['vertical'], original.parameters['vertical']);
    expect(restored.parameters['price'], original.parameters['price']);
    expect(restored.parameters['lat'], original.parameters['lat']);
    expect(restored.parameters['lon'], original.parameters['lon']);
    expect(restored.parameters['radius_km'], original.parameters['radius_km']);
    expect(restored.parameters['date_from'], original.parameters['date_from']);
    expect(restored.parameters['date_to'], original.parameters['date_to']);
    expect(restored.page, 3);
    expect(restored.pageSize, 12);
    expect(restored.continuation, 'signed+opaque/==');
    expect(restored.mapFingerprint, original.mapFingerprint);
    final returnToSearch = restored.routeLocation(
      '/discover/search',
      selectedCandidateKey: uri.queryParameters['selected'],
    );
    expect(
      Uri.parse(returnToSearch).queryParameters['selected'],
      'activity:concert-1',
    );
    expect(
      DiscoveryQuery.fromRouteParameters(
        Uri.parse(returnToSearch).queryParameters,
      ).fingerprint,
      original.fingerprint,
    );
  });

  test('invalid geographic route filters are rejected, never relaxed', () {
    expect(
      () => DiscoveryQuery.fromRouteParameters({
        'q': 'formation',
        'lat': '999',
        'lon': '27.5',
        'radius_km': '25',
      }),
      throwsFormatException,
    );
    expect(
      () => DiscoveryQuery.fromRouteParameters({
        'q': 'formation',
        'lat': '-11.66',
      }),
      throwsFormatException,
    );
    expect(
      () => DiscoveryQuery.fromRouteParameters({
        'lat': '-11.66',
        'lon': '27.48',
        'radius_km': 'invalid',
      }),
      throwsFormatException,
    );
    expect(
      () => DiscoveryQuery.fromRouteParameters({'q': 'formation', 'page': '5'}),
      throwsFormatException,
    );
    final valid = DiscoveryQuery.fromRouteParameters({
      'q': 'formation',
      'page_size': '10000',
    });
    expect(valid.text, 'formation');
    expect(valid.pageSize, 24);
  });

  test(
    'Discovery source fingerprints query and keeps server pages separate',
    () {
      const first = DiscoveryQuery(text: 'concert', page: 1, pageSize: 24);
      const second = DiscoveryQuery(text: 'concert', page: 2, pageSize: 24);

      final firstSource = repository.itemsSource(first);
      final secondSource = repository.itemsSource(second);

      expect(firstSource.owner, 'Discovery');
      expect(firstSource.projectionKind, 'discovery.items');
      expect(firstSource.path, contains('q=concert'));
      expect(firstSource.path, contains('page=1'));
      expect(secondSource.path, contains('page=2'));
      expect(firstSource.resourceKey, isNot(secondSource.resourceKey));
    },
  );

  test('Map corpus identity ignores collection page', () {
    const first = DiscoveryQuery(text: 'concert', page: 1);
    const second = DiscoveryQuery(text: 'concert', page: 4);

    final firstSource = repository.mapSource(first);
    final secondSource = repository.mapSource(second);

    expect(firstSource.path, secondSource.path);
    expect(firstSource.resourceKey, secondSource.resourceKey);
    expect(firstSource.path, isNot(contains('page=')));
  });

  test(
    'Discovery selector preserves server order and does not invent save',
    () {
      final projection = StoredProjection(
        kind: DiscoveryRepository.itemsProjectionKind,
        schemaVersion: 1,
        receivedAt: DateTime.utc(2026, 9, 30),
        payload: const {
          'count': 2,
          'page': 1,
          'page_size': 24,
          'has_next': false,
          'results': [
            {
              'identity': {
                'family': 'activity',
                'candidate_key': 'occurrence:occurrence-b',
                'resource': {'kind': 'activity', 'id': 'activity-b'},
                'occurrence': {'kind': 'occurrence', 'id': 'occurrence-b'},
              },
              'representation': {
                'title': 'Second selon le serveur',
                'summary': '',
              },
              'saved': {'state': 'not_saved'},
              'capabilities': ['view'],
              'links': {
                'detail': '/api/v1/discovery/items/activity/activity-b/',
              },
            },
            {
              'identity': {
                'family': 'activity',
                'candidate_key': 'occurrence:occurrence-a',
                'resource': {'kind': 'activity', 'id': 'activity-a'},
                'occurrence': {'kind': 'occurrence', 'id': 'occurrence-a'},
              },
              'representation': {
                'title': 'Premier alphabétiquement',
                'summary': '',
              },
              'saved': {'state': 'not_saved'},
              'capabilities': ['view', 'save'],
              'links': {
                'detail': '/api/v1/discovery/items/activity/activity-a/',
              },
            },
          ],
        },
      );

      final selected = const DiscoverySelector().collection(projection);

      expect(selected.items.map((item) => item.id), [
        'activity-b',
        'activity-a',
      ]);
      expect(selected.items.first.canSave, isFalse);
      expect(selected.items.last.canSave, isTrue);
    },
  );

  test('Watch replay consumes its own projection without losing Discovery identity', () {
    final projection = StoredProjection(
      kind: DiscoveryRepository.watchResultsProjectionKind,
      schemaVersion: 1,
      receivedAt: DateTime.utc(2026, 11, 5),
      payload: const {
        'watch': {'id': 'watch-1', 'name': 'Logistique'},
        'supported_families': ['activity', 'service_activity'],
        'count': 1,
        'page': 1,
        'page_size': 24,
        'has_next': false,
        'results': [
          {
            'identity': {
              'family': 'activity',
              'candidate_key': 'occurrence:occurrence-watch',
              'resource': {'kind': 'activity', 'id': 'activity-watch'},
              'occurrence': {'kind': 'occurrence', 'id': 'occurrence-watch'},
            },
            'representation': {'title': 'Atelier logistique', 'summary': ''},
            'watch': {'state': 'covered', 'watch_id': 'watch-1'},
            'saved': {'state': 'not_saved'},
            'capabilities': ['view'],
            'links': {
              'detail': '/api/v1/discovery/items/activity/activity-watch/',
            },
          },
        ],
      },
    );
    final selected = const DiscoverySelector().watchCollection(projection);
    expect(selected.items.single.id, 'activity-watch');
    expect(selected.items.single.family, 'activity');
    expect(selected.items.single.watch?['watch_id'], 'watch-1');
    expect(selected.hasNext, isFalse);
    expect(
      () => const DiscoverySelector().collection(projection),
      throwsFormatException,
    );
  });

  test(
    'known Discovery items seed Activity and Occurrence read previews',
    () async {
      const query = DiscoveryQuery(text: 'known');
      await store.putProjection(
        kind: DiscoveryRepository.itemsProjectionKind,
        resourceKey: query.fingerprint,
        schemaVersion: 1,
        payload: const {
          'viewer': {'type': 'profile', 'id': 'profile-a'},
          'surface': 'discover_me',
          'actor': {'type': 'profile', 'id': 'profile-a'},
          'count': 1,
          'page': 1,
          'page_size': 24,
          'has_next': false,
          'results': [
            {
              'identity': {
                'family': 'activity',
                'candidate_key': 'occurrence:occurrence-known',
                'resource': {'kind': 'activity', 'id': 'activity-known'},
                'occurrence': {'kind': 'occurrence', 'id': 'occurrence-known'},
              },
              'representation': {
                'title': 'Atelier prise de parole',
                'summary': 'Une session déjà connue.',
                'eyebrow': 'Atelier',
              },
              'owner': {'display_name': 'Makolo Campus'},
              'timing': {'start_at': '2026-11-09T14:00:00+00:00'},
              'place': {'name': 'Campus', 'locality': 'Lubumbashi'},
              'availability': {'state': 'available'},
              'saved': {'state': 'not_saved'},
              'capabilities': ['view'],
              'links': {},
            },
          ],
        },
      );

      await repository.indexItemPreviews(query);

      final activity = const DiscoveryDetailSelector().activityPreview(
        await repository.readActivityPreview('activity-known'),
        now: DateTime.utc(2026, 11, 9, 10),
      );
      final occurrence = const DiscoveryDetailSelector().occurrencePreview(
        await repository.readOccurrencePreview('occurrence-known'),
        now: DateTime.utc(2026, 11, 9, 10),
      );

      expect(activity?.title, 'Atelier prise de parole');
      expect(activity?.owner, 'Makolo Campus');
      expect(activity?.availability, 'Disponible');
      expect(activity?.occurrences.single.id, 'occurrence-known');
      expect(occurrence?.activityId, 'activity-known');
      expect(occurrence?.place, 'Campus · Lubumbashi');
      expect(occurrence?.availability, 'Disponible');
      expect(occurrence?.canOpenDayOf, isFalse);
    },
  );

  test('Real empty Discovery remains empty', () {
    final projection = StoredProjection(
      kind: DiscoveryRepository.itemsProjectionKind,
      schemaVersion: 1,
      receivedAt: DateTime.utc(2026, 9, 30),
      payload: const {
        'count': 0,
        'page': 1,
        'page_size': 24,
        'has_next': false,
        'results': [],
      },
    );

    final selected = const DiscoverySelector().collection(projection);

    expect(selected.items, isEmpty);
    expect(selected.count, 0);
  });

  test('Map selector consumes only owner coordinates', () {
    final projection = StoredProjection(
      kind: DiscoveryRepository.mapProjectionKind,
      schemaVersion: 1,
      receivedAt: DateTime.utc(2026, 9, 30),
      payload: const {
        'results': [
          {
            'activity_id': 'activity-1',
            'occurrence_id': 'occurrence-1',
            'title': 'Concert',
            'place': {
              'name': 'Salle A',
              'locality': 'Lubumbashi',
              'latitude': -11.66,
              'longitude': 27.48,
            },
          },
          {
            'activity_id': 'activity-2',
            'occurrence_id': 'occurrence-2',
            'title': 'Sans coordonnées',
            'place': {'name': 'Lieu'},
          },
        ],
      },
    );

    final points = const DiscoverySelector().mapPoints(projection);

    expect(points, hasLength(1));
    expect(points.single.activityId, 'activity-1');
    expect(points.single.latitude, -11.66);
  });

  test('Activity and Occurrence sources stay owner-backed and keyed', () {
    final activity = repository.activitySource('activity-1');
    final occurrence = repository.occurrenceSource('occurrence-1');

    expect(activity.owner, 'Activities');
    expect(activity.path, 'api/v1/activities/activity-1/');
    expect(activity.projectionKind, 'activity.detail');
    expect(activity.resourceKey, 'activity-1');

    expect(occurrence.owner, 'Occurrences');
    expect(occurrence.path, 'api/v1/occurrences/occurrence-1/');
    expect(occurrence.projectionKind, 'occurrence.detail');
    expect(occurrence.resourceKey, 'occurrence-1');
  });

  test('Occurrence selector never derives day-of without owner capability', () {
    final projection = StoredProjection(
      kind: DiscoveryRepository.occurrenceProjectionKind,
      resourceKey: 'occurrence-1',
      schemaVersion: 1,
      receivedAt: DateTime.utc(2026, 9, 30),
      payload: const {
        'activity': {
          'kind': 'activity',
          'id': 'activity-1',
          'title': 'Concert',
        },
        'state': {'code': 'scheduled'},
        'availability': {'state': 'available'},
        'timing': {'start_at': '2026-10-04T07:00:00+00:00'},
        'capabilities': [],
      },
    );

    final selected = const DiscoveryDetailSelector().occurrence(
      projection,
      now: DateTime.utc(2026, 10, 4, 12),
    );

    expect(selected, isNotNull);
    expect(selected!.state, 'Prévu');
    expect(selected.availability, 'Disponible');
    expect(selected.timing, isNot(contains('2026-10-04T')));
    expect(selected.canOpenDayOf, isFalse);
  });

  test('Watch replay is an owner collection source, not a local engine', () {
    final source = repository.watchResultsSource('watch-1', page: 3);

    expect(source.owner, 'Discovery');
    expect(
      source.path,
      'api/v1/discovery/watches/watch-1/results/?page=3&page_size=24',
    );
    expect(source.projectionKind, 'discovery.watch-results');
    expect(source.resourceKey, 'watch-1:3');
  });

  test('Projection snapshots remain isolated by Profile', () async {
    await store.putProjection(
      kind: DiscoveryRepository.itemsProjectionKind,
      resourceKey: 'query',
      schemaVersion: 1,
      payload: const {'results': []},
    );
    final other = ProfileStore(database, 'profile-b');

    expect(
      await other.readProjection(
        DiscoveryRepository.itemsProjectionKind,
        resourceKey: 'query',
      ),
      isNull,
    );
  });
}
