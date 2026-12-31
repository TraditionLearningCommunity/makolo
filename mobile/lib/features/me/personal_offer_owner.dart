import 'personal_activity_owner.dart';

final _uuid = RegExp(
  r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
);

/// A thin adapter to the same Commerce owner rules for personal DRAFT offers.
/// It never grants authority from ownership, keeps private observations only
/// in memory and does not queue, publish, settle or confirm payment.
class PersonalOfferOwner {
  const PersonalOfferOwner(this.owner, this.activityId);
  final PersonalActivityOwner owner;
  final String activityId;

  String path([String? offerId]) {
    if (!_uuid.hasMatch(activityId) ||
        (offerId != null && !_uuid.hasMatch(offerId))) {
      throw const FormatException('Activité ou offre inconnue');
    }
    return '$personalActivitiesPath$activityId/offers/${offerId == null ? '' : '$offerId/'}';
  }

  Map<String, dynamic> _map(Object? value) =>
      Map<String, dynamic>.from(value as Map);

  Map<String, dynamic> _offer(Object? raw, {String? expectedId}) {
    final row = _map(raw);
    final id = row['id'];
    if (id is! String ||
        !_uuid.hasMatch(id) ||
        (expectedId != null && id != expectedId) ||
        row['kind'] != 'offer' ||
        row['status'] != 'draft' ||
        row['name'] is! String ||
        row['unit_price'] is! String ||
        row['currency'] is! String ||
        row['payment_mode'] is! String ||
        row['description'] is! String ||
        row['min_quantity'] is! int ||
        (row['max_quantity'] != null && row['max_quantity'] is! int) ||
        _map(row['links'])['draft'] != '/${path(id)}') {
      throw const FormatException('Offre personnelle incohérente');
    }
    return row;
  }

  Set<String> _options(Object? raw) {
    final options = _map(raw);
    final statuses = options['statuses'];
    final modes = options['payment_modes'];
    if (statuses is! List ||
        statuses.length != 1 ||
        statuses.first is! List ||
        (statuses.first as List).length != 2 ||
        (statuses.first as List).first != 'draft' ||
        (statuses.first as List).last is! String ||
        modes is! List ||
        modes.isEmpty ||
        modes.any(
          (mode) =>
              mode is! List ||
              mode.length != 2 ||
              mode[0] is! String ||
              mode[1] is! String,
        )) {
      throw const FormatException('Options propriétaire inconnues');
    }
    final codes = modes.map((mode) => (mode as List).first as String).toSet();
    if (codes.length != modes.length || !codes.contains('none')) {
      throw const FormatException('Modes propriétaire incohérents');
    }
    return codes;
  }

  Future<Map<String, dynamic>> read({String? offerId, int offset = 0}) async {
    await owner.check();
    final destination = offerId == null
        ? Uri(
            path: path(),
            queryParameters: {'offset': '$offset', 'limit': '20'},
          ).toString()
        : path(offerId);
    final response = await owner.runtime.api!.get(
      destination,
      expectedProfileId: owner.profileId,
    );
    await owner.check();
    final data = response.jsonObject();
    final activity = _map(data['activity']);
    if (activity['id'] != activityId || activity['title'] is! String) {
      throw const FormatException('Activité propriétaire incohérente');
    }
    final modes = _options(data['options']);
    if (offerId != null) {
      final row = _offer(data['offer'], expectedId: offerId);
      if (!modes.contains(row['payment_mode'])) {
        throw const FormatException('Mode propriétaire inconnu');
      }
    } else {
      final page = _map(data['page']);
      if (page['offset'] != offset ||
          page['limit'] != 20 ||
          page['has_more'] is! bool) {
        throw const FormatException('Pagination incohérente');
      }
      for (final row in data['items'] as List) {
        _offer(row);
      }
    }
    return data;
  }

  Future<String> save({
    String? offerId,
    required Map<String, dynamic> body,
    required bool Function() stillCurrent,
    required Map<String, dynamic>? previouslyObserved,
  }) async {
    await owner.check();
    final latest = await read(offerId: offerId);
    if (offerId != null) {
      final previous = _offer(previouslyObserved, expectedId: offerId);
      final fresh = _offer(latest['offer'], expectedId: offerId);
      for (final field in const [
        'name',
        'description',
        'unit_price',
        'currency',
        'payment_mode',
        'min_quantity',
        'max_quantity',
        'status',
      ]) {
        if (previous[field] != fresh[field]) {
          throw const PersonalOfferChanged();
        }
      }
    }
    if (!_options(latest['options']).contains(body['payment_mode'])) {
      throw const PersonalOfferChanged();
    }
    if (body['status'] != null && body['status'] != 'draft') {
      throw const FormatException('Seul le brouillon est admis');
    }
    await owner.check();
    if (!stillCurrent()) throw const PersonalOfferChanged();
    final response = await owner.runtime.api!.postForSession(
      path(offerId),
      expectedSession: owner.runtime.session!,
      body: body,
    );
    await owner.check();
    final result = response.jsonObject();
    if (response.statusCode != (offerId == null ? 201 : 200)) {
      throw const FormatException('Enregistrement non confirmé');
    }
    final modes = _options(result['options']);
    final row = _offer(result['offer'], expectedId: offerId);
    if (!modes.contains(row['payment_mode'])) {
      throw const FormatException('Confirmation incohérente');
    }
    return row['id'] as String;
  }
}

class PersonalOfferChanged implements Exception {
  const PersonalOfferChanged();
}
