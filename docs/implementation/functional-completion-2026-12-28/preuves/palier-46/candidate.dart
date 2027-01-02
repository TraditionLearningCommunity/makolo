import 'dart:convert';
import 'dart:io';
class LocationFix {
  const LocationFix({
    required this.latitude,
    required this.longitude,
    required this.accuracyMeters,
    required this.observedAt,
    this.altitudeMeters,
    this.speedMetersPerSecond,
    this.headingDegrees,
  });

  final double latitude;
  final double longitude;
  final double accuracyMeters;
  final DateTime observedAt;
  final double? altitudeMeters;
  final double? speedMetersPerSecond;
  final double? headingDegrees;
}


class DiscoveryLocationContext {
  DiscoveryLocationContext._();

  static LocationFix? _fix;

  static LocationFix? get current => _fix;

  static void update(LocationFix? fix) {
    _fix = fix;
  }

  static Map<String, String> get parameters {
    final fix = _fix;
    if (fix == null) return const {};
    return {
      'client_lat': fix.latitude.toString(),
      'client_lon': fix.longitude.toString(),
      'client_accuracy_m': fix.accuracyMeters.toString(),
      'client_observed_at': fix.observedAt.toUtc().toIso8601String(),
    };
  }
}

class DiscoveryQuery {
  const DiscoveryQuery({
    this.text = '',
    this.spaceSlug,
    this.spaceId,
    this.place = '',
    this.when = '',
    this.period = '',
    this.vertical = '',
    this.price = '',
    this.date = '',
    this.dateFrom = '',
    this.dateTo = '',
    this.latitude,
    this.longitude,
    this.radiusKm,
    this.page = 1,
    this.pageSize = 24,
    this.continuation,
  });

  /// Recreate an exploration context from a deep-link or map route, never
  /// from the map's own independent search model.
  factory DiscoveryQuery.fromRouteParameters(Map<String, String> params) {
    double? coordinate(String name, double minimum, double maximum) {
      final raw = params[name];
      if (raw == null) return null;
      final parsed = double.tryParse(raw);
      if (parsed == null ||
          !parsed.isFinite ||
          parsed < minimum ||
          parsed > maximum) {
        return null;
      }
      return parsed;
    }

    int positive(String name, int fallback, int maximum) {
      final value = int.tryParse(params[name] ?? '');
      return value != null && value >= 1 && value <= maximum ? value : fallback;
    }

    final lat = coordinate('lat', -90, 90);
    final lon = coordinate('lon', -180, 180);
    final radius = coordinate('radius_km', 0, 100000);
    final hasSpatial =
        params.containsKey('lat') ||
        params.containsKey('lon') ||
        params.containsKey('radius_km');
    final validLocation =
        lat != null &&
        lon != null &&
        (!params.containsKey('radius_km') || radius != null);
    if (hasSpatial && !validLocation) {
      throw const FormatException('Invalid spatial Discovery filters');
    }
    final page = positive('page', 1, 1000000);
    final continuation = params['continuation'];
    if (page > 1 && (continuation == null || continuation.isEmpty)) {
      throw const FormatException('Missing signed Discovery continuation');
    }
    final context = params['context'];
    final spaceSlug = params['space'];
    if ((context == 'space') != (spaceSlug != null && spaceSlug.isNotEmpty) ||
        (context != null && context != 'space' && context != 'personal')) {
      throw const FormatException('Invalid Discovery actor context');
    }
    return DiscoveryQuery(
      spaceSlug: context == 'space' ? spaceSlug : null,
      text: params['q'] ?? '',
      place: params['place'] ?? '',
      when: params['when'] ?? '',
      period: params['period'] ?? '',
      vertical: params['vertical'] ?? '',
      price: params['price'] ?? '',
      date: params['date'] ?? '',
      dateFrom: params['date_from'] ?? '',
      dateTo: params['date_to'] ?? '',
      latitude: validLocation ? lat : null,
      longitude: validLocation ? lon : null,
      radiusKm: validLocation ? radius : null,
      page: page > 1 && continuation != null && continuation.isNotEmpty
          ? page
          : 1,
      pageSize: positive('page_size', 24, 100),
      continuation: page > 1 && continuation != null && continuation.isNotEmpty
          ? continuation
          : null,
    );
  }

  /// All criteria, current page and opaque server continuation are transported
  /// unchanged to Map; UI-only selection is not sent to the API.
  String routeLocation(String screen, {String? selectedCandidateKey}) {
    final params = <String, String>{
      ...parameters,
      if (selectedCandidateKey != null && selectedCandidateKey.isNotEmpty)
        'selected': selectedCandidateKey,
    }..remove('timezone');
    return Uri(path: screen, queryParameters: params).toString();
  }

  /// The Space identity is resolved by the existing actor selector, never
  /// accepted from a URL as an authority assertion.
  final String? spaceSlug;
  final String? spaceId;
  bool get isSpace => spaceSlug != null;

  final String text;
  final String place;
  final String when;
  final String period;
  final String vertical;
  final String price;
  final String date;
  final String dateFrom;
  final String dateTo;
  final double? latitude;
  final double? longitude;
  final double? radiusKm;
  final int page;
  final int pageSize;

  /// Opaque, signed server continuation; never decoded locally.
  final String? continuation;

  DiscoveryQuery copyWith({
    String? spaceSlug,
    String? spaceId,
    String? text,
    String? place,
    String? when,
    String? period,
    String? vertical,
    String? price,
    String? date,
    String? dateFrom,
    String? dateTo,
    double? latitude,
    double? longitude,
    double? radiusKm,
    int? page,
    int? pageSize,
    String? continuation,
    bool clearContinuation = false,
    bool clearLocation = false,
  }) {
    return DiscoveryQuery(
      spaceSlug: spaceSlug ?? this.spaceSlug,
      spaceId: spaceId ?? this.spaceId,
      text: text ?? this.text,
      place: place ?? this.place,
      when: when ?? this.when,
      period: period ?? this.period,
      vertical: vertical ?? this.vertical,
      price: price ?? this.price,
      date: date ?? this.date,
      dateFrom: dateFrom ?? this.dateFrom,
      dateTo: dateTo ?? this.dateTo,
      latitude: clearLocation ? null : latitude ?? this.latitude,
      longitude: clearLocation ? null : longitude ?? this.longitude,
      radiusKm: clearLocation ? null : radiusKm ?? this.radiusKm,
      page: page ?? this.page,
      pageSize: pageSize ?? this.pageSize,
      continuation: clearContinuation ? null : continuation,
    );
  }

  /// Resolve the URL's Space against the active actor without dropping its
  /// opaque signed continuation. A different already-bound Space is invalid.
  DiscoveryQuery bindSpaceId(String id) {
    if (!isSpace || id.isEmpty || (spaceId != null && spaceId != id)) {
      throw const FormatException('Invalid Discovery Space binding');
    }
    return copyWith(spaceId: id, continuation: continuation);
  }

  /// Watch is a separate owner action. Never persist technical page/cursor,
  /// freshness, viewer, or client map selection as Watch criteria.
  Map<String, String> get watchCriteria {
    const allowed = {
      'q',
      'place',
      'when',
      'period',
      'vertical',
      'price',
      'date',
      'date_from',
      'date_to',
      'lat',
      'lon',
      'radius_km',
      'timezone',
    };
    return Map<String, String>.unmodifiable({
      for (final entry in parameters.entries)
        if (allowed.contains(entry.key) && entry.value.trim().isNotEmpty)
          entry.key:
              entry.key == 'radius_km' &&
                  radiusKm != null &&
                  radiusKm! == radiusKm!.roundToDouble()
              ? radiusKm!.round().toString()
              : entry.value.trim(),
    });
  }

  Map<String, String> get parameters {
    return <String, String>{
      if (isSpace) 'context': 'space',
      'space': ?spaceSlug,
      if (text.trim().isNotEmpty) 'q': text.trim(),
      if (place.trim().isNotEmpty) 'place': place.trim(),
      if (when.trim().isNotEmpty) 'when': when.trim(),
      if (period.trim().isNotEmpty) 'period': period.trim(),
      if (vertical.trim().isNotEmpty) 'vertical': vertical.trim(),
      if (price.trim().isNotEmpty) 'price': price.trim(),
      if (date.trim().isNotEmpty) 'date': date.trim(),
      if (dateFrom.trim().isNotEmpty) 'date_from': dateFrom.trim(),
      if (dateTo.trim().isNotEmpty) 'date_to': dateTo.trim(),
      if (latitude != null) 'lat': latitude!.toString(),
      if (longitude != null) 'lon': longitude!.toString(),
      if (radiusKm != null) 'radius_km': radiusKm!.toString(),
      ...DiscoveryLocationContext.parameters,
      'page': page.toString(),
      'page_size': pageSize.toString(),
      'continuation': ?continuation,
    };
  }

  bool get hasCriteria =>
      text.trim().isNotEmpty ||
      place.trim().isNotEmpty ||
      when.trim().isNotEmpty ||
      period.trim().isNotEmpty ||
      vertical.trim().isNotEmpty ||
      price.trim().isNotEmpty ||
      date.trim().isNotEmpty ||
      dateFrom.trim().isNotEmpty ||
      dateTo.trim().isNotEmpty ||
      latitude != null ||
      longitude != null;

  String get canonicalQuery {
    final entries = parameters.entries.toList()
      ..sort((a, b) => a.key.compareTo(b.key));
    return Uri(queryParameters: Map.fromEntries(entries)).query;
  }

  String get fingerprint => base64Url
      .encode(
        utf8.encode(
          isSpace
              ? '${spaceId ?? 'unresolved'}:$canonicalQuery'
              : canonicalQuery,
        ),
      )
      .replaceAll('=', '');

  String get path => canonicalQuery.isEmpty
      ? 'api/v1/discovery/items/'
      : 'api/v1/discovery/items/?$canonicalQuery';

  String get mapCanonicalQuery {
    final entries = Map<String, String>.from(parameters)
      ..remove('page')
      ..remove('page_size')
      ..remove('continuation');
    final sorted = entries.entries.toList()
      ..sort((a, b) => a.key.compareTo(b.key));
    return Uri(queryParameters: Map.fromEntries(sorted)).query;
  }

  String get mapFingerprint => base64Url
      .encode(
        utf8.encode(
          isSpace
              ? '${spaceId ?? 'unresolved'}:$mapCanonicalQuery'
              : mapCanonicalQuery,
        ),
      )
      .replaceAll('=', '');

  String get mapPath {
    final query = mapCanonicalQuery;
    return query.isEmpty
        ? 'api/v1/discovery/map/'
        : 'api/v1/discovery/map/?$query';
  }
}


int pass=0, fail=0;
void test(String name, bool value) { if(value){pass++; print('PASS $name');} else {fail++; print('FAIL $name');} }
bool rejects(void Function() f){try{f();return false;} on FormatException{return true;}}
void main(){
  const actor=DiscoveryQuery(spaceSlug:'atelier',spaceId:'space-a',text:'atelier',place:'Kinshasa',pageSize:2);
  final next=actor.copyWith(page:2,continuation:'opaque-signed-cursor');
  for(final path in ['/discover/search','/discover/map']){
    final route=Uri.parse(next.routeLocation(path));
    final raw=DiscoveryQuery.fromRouteParameters(route.queryParameters);
    final bound=raw.bindSpaceId('space-a');
    test('token restored $path',bound.continuation==next.continuation);
    test('fingerprint restored $path',bound.fingerprint==next.fingerprint);
    test('map fingerprint stable $path',bound.mapFingerprint==next.mapFingerprint);
  }
  test('reset criteria clears old cursor',next.copyWith(text:'festival',page:1,clearContinuation:true).continuation==null);
  test('watch excludes continuation and context',!next.watchCriteria.containsKey('continuation')&&!next.watchCriteria.containsKey('context'));
  test('missing cursor rejected',rejects(()=>DiscoveryQuery.fromRouteParameters({'context':'space','space':'atelier','page':'2'})));
  test('different actor binding denied',rejects(()=>next.bindSpaceId('space-b')));
  test('personal binding denied',rejects(()=>const DiscoveryQuery().bindSpaceId('space-a')));
  test('empty owner denied',rejects(()=>next.bindSpaceId('')));
  test('same binding replay stable',next.bindSpaceId('space-a').fingerprint==next.fingerprint);
  print('$pass passed, $fail failed');
  if(fail>0)exitCode=1;
}
