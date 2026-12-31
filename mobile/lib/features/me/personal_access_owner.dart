import '../../network/api_error.dart';
import 'personal_activity_owner.dart';

final _uuid = RegExp(
  r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
);
final _version = RegExp(r'^[0-9a-f]{64}$');

const personalAccessStates = {
  'pending',
  'valid',
  'used',
  'cancelled',
  'revoked',
  'expired',
  'transferred',
};

class PersonalAccessUnavailable implements Exception {
  const PersonalAccessUnavailable();
}

String _id(Object? value) {
  if (value is! String || !_uuid.hasMatch(value)) {
    throw const FormatException('Accès propriétaire inconnu');
  }
  return value;
}

DateTime? _instant(Object? value) =>
    value == null ? null : DateTime.parse(value as String);

class PersonalAccessOccurrence {
  PersonalAccessOccurrence.fromJson(
    Map<String, dynamic> json, {
    bool requireStartAt = true,
  }) : id = _id(json['id']),
       startAt = _instant(json['start_at']),
       date = json['date'] as String?,
       time = json['time'] as String?,
       timezone = json['timezone'] as String?,
       label = json['label'] as String? {
    final day = date;
    final clock = time;
    if (day != null) {
      final parsed = DateTime.tryParse(day);
      if (!RegExp(r'^\d{4}-\d{2}-\d{2}$').hasMatch(day) ||
          parsed == null ||
          parsed.toIso8601String().substring(0, 10) != day) {
        throw const FormatException('Date propriétaire inconnue');
      }
      if (timezone == null ||
          timezone!.isEmpty ||
          label == null ||
          (requireStartAt && (startAt == null) != (clock == null))) {
        throw const FormatException('Portée temporelle incohérente');
      }
    }
    if (clock != null &&
        !RegExp(r'^(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?$')
            .hasMatch(clock)) {
      throw const FormatException('Heure propriétaire inconnue');
    }
  }

  final String id;
  final DateTime? startAt;
  final String? date, time, timezone, label;

  /// An older projection may omit the local date. Preserve the read but do not
  /// let a confirmation identify a particular occurrence ambiguously.
  bool get scopeKnown => date != null && timezone != null && label != null;

  String get display {
    if (!scopeKnown) return 'Date de l’accès non précisée';
    final parts = date!.split('-');
    final day = '${parts[2]}/${parts[1]}/${parts[0]}';
    final clock = time;
    return [
      if (label!.isNotEmpty) label!,
      day,
      if (clock != null) '$clock ($timezone)',
    ].join(' · ');
  }
}

class PersonalManagedAccess {
  PersonalManagedAccess.fromJson(Map<String, dynamic> json)
    : id = _id(json['id']),
      activityId = _id((json['activity'] as Map)['id']),
      activityTitle = (json['activity'] as Map)['title'] as String,
      holderName = json['holder_name'] as String,
      status = json['status'] as String,
      statusLabel = json['status_label'] as String,
      validFrom = _instant(json['valid_from']),
      validUntil = _instant(json['valid_until']),
      singleUse = json['single_use'] as bool,
      occurrence = json['occurrence'] == null
          ? null
          : PersonalAccessOccurrence.fromJson(
              Map<String, dynamic>.from(json['occurrence'] as Map),
            ) {
    if (!personalAccessStates.contains(status)) {
      throw const FormatException('État propriétaire inconnu');
    }
    final raw = json['revocation'];
    if (raw != null) {
      final action = Map<String, dynamic>.from(raw as Map);
      final version = action['expected_version'];
      final path = action['api_url'];
      if (!const {'pending', 'valid'}.contains(status) ||
          version is! String ||
          !_version.hasMatch(version) ||
          path != '/$personalManagedAccessesPath$id/revoke/') {
        throw const FormatException('Commande de révocation incohérente');
      }
      _expectedVersion = version;
    }
  }

  final String id, activityId, activityTitle, holderName, status, statusLabel;
  final DateTime? validFrom, validUntil;
  final bool singleUse;
  final PersonalAccessOccurrence? occurrence;
  String? _expectedVersion;

  bool get canRevoke =>
      _expectedVersion != null && (occurrence?.scopeKnown ?? true);

  String get scope => occurrence?.display ?? 'Toute l’activité';
}

class PersonalManagedAccessPage {
  const PersonalManagedAccessPage(this.items, this.hasMore);
  final List<PersonalManagedAccess> items;
  final bool hasMore;
}

/// Private, no-store owner projection and exact session-bound mutation.
/// The owner decides authority, state, freshness and revocation; no QR,
/// beneficiary collection, local transition, outbox or retry is involved.
class PersonalManagedAccessOwner {
  const PersonalManagedAccessOwner(this.owner);
  final PersonalActivityOwner owner;

  Future<PersonalManagedAccessPage> list(String state, int offset) async {
    if ((state.isNotEmpty && !personalAccessStates.contains(state)) ||
        offset < 0) {
      throw const FormatException('Sélection inconnue');
    }
    await owner.check();
    final response = await owner.runtime.api!.get(
      Uri(
        path: personalManagedAccessesPath,
        queryParameters: {'state': state, 'offset': '$offset', 'limit': '20'},
      ).toString(),
      expectedProfileId: owner.profileId,
    );
    await owner.check();
    final json = response.jsonObject();
    final meta = json['meta'] as Map;
    final data = json['data'] as Map;
    final page = data['page'] as Map;
    if (meta['projection'] != 'personal.managed_accesses' ||
        meta['scope'] != 'authorized' ||
        meta['schema_version'] != 1 ||
        page['offset'] != offset ||
        page['limit'] != 20 ||
        page['has_more'] is! bool) {
      throw const FormatException('Collection propriétaire inconnue');
    }
    final items = (data['items'] as List)
        .map(
          (row) => PersonalManagedAccess.fromJson(
            Map<String, dynamic>.from(row as Map),
          ),
        )
        .toList();
    if (items.length > 20 ||
        (state.isNotEmpty && items.any((row) => row.status != state)) ||
        (page['has_more'] == true && items.isEmpty)) {
      throw const FormatException('Pagination propriétaire incohérente');
    }
    return PersonalManagedAccessPage(items, page['has_more'] as bool);
  }

  Future<PersonalManagedAccess> revoke(
    PersonalManagedAccess observed, {
    required bool Function() stillCurrent,
  }) async {
    if (!observed.canRevoke || !stillCurrent()) {
      throw const PersonalAccessUnavailable();
    }
    try {
      await owner.check();
    } on MakoloRequestCancelled {
      throw const PersonalAccessUnavailable();
    }
    if (!stillCurrent()) throw const PersonalAccessUnavailable();
    final response = await owner.runtime.api!.postForSession(
      '$personalManagedAccessesPath${observed.id}/revoke/',
      expectedSession: owner.runtime.session!,
      body: {'confirmed': true, 'expected_version': observed._expectedVersion},
    );
    await owner.check();
    final json = response.jsonObject();
    final result = PersonalManagedAccess.fromJson(json);
    if (response.statusCode != 200 ||
        json['confirmed_by_owner'] != true ||
        result.id != observed.id ||
        result.activityId != observed.activityId ||
        result.occurrence?.id != observed.occurrence?.id ||
        result.status != 'revoked' ||
        result._expectedVersion != null ||
        result.singleUse != observed.singleUse ||
        result.validFrom != observed.validFrom ||
        result.validUntil != observed.validUntil) {
      throw const FormatException('Révocation non confirmée');
    }
    return result;
  }
}
