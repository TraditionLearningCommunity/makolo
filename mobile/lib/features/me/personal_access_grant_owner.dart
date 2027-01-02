import '../../network/api_error.dart';
import 'personal_access_owner.dart';
import 'personal_activity_owner.dart';

final _uuid = RegExp(
  r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
);
final _version = RegExp(r'^[0-9a-f]{64}$');

Map<String, dynamic> _map(Object? raw) => Map<String, dynamic>.from(raw as Map);

String _reason(String value) =>
    value.trim().replaceAll('\r\n', '\n').replaceAll('\r', '\n');

class PersonalGrantRecipient {
  PersonalGrantRecipient.fromJson(Map<String, dynamic> row)
    : identifier = row['identifier'] as String,
      label = row['label'] as String,
      description = row['description'] as String {
    if (row['kind'] != 'profile' ||
        identifier.length < 2 ||
        identifier.length > 80 ||
        identifier.trim() != identifier ||
        description != '@$identifier') {
      throw const FormatException('Destinataire propriétaire incohérent');
    }
  }
  final String identifier, label, description;
}

class PersonalGrantOptions {
  const PersonalGrantOptions({
    required this.activityTitle,
    required this.query,
    required this.candidates,
    required this.occurrences,
    required this.page,
    required this.pages,
  });
  final String activityTitle, query;
  final List<PersonalGrantRecipient> candidates;
  final List<PersonalAccessOccurrence> occurrences;
  final int page, pages;
}

class PersonalGrantPreparation {
  const PersonalGrantPreparation._({
    required this.activityId,
    required this.activityTitle,
    required this.recipient,
    required this.occurrence,
    required this.reason,
    required String expectedVersion,
    // ignore: prefer_initializing_formals
  }) : _expectedVersion = expectedVersion;

  final String activityId, activityTitle, reason;
  final PersonalGrantRecipient recipient;
  final PersonalAccessOccurrence? occurrence;
  final String _expectedVersion;
  String get scope => occurrence?.display ?? 'Toute l’activité';
}

/// Personal presentation of the real owner workflow: lookup, read-only
/// preparation, explicit confirmed command, then owner receipt. No local
/// entitlement, quota, purchase, payment, persisted recipient or retry.
class PersonalAccessGrantOwner {
  const PersonalAccessGrantOwner(this.owner, this.activityId);

  final PersonalActivityOwner owner;
  final String activityId;
  String get _path {
    if (!_uuid.hasMatch(activityId)) {
      throw const FormatException('Activité inconnue');
    }
    return personalAccessGrantPath(activityId);
  }

  String _title(Object? raw) {
    final item = _map(raw);
    if (item['id'] != activityId || item['title'] is! String) {
      throw const FormatException('Activité propriétaire incohérente');
    }
    return item['title'] as String;
  }

  PersonalAccessOccurrence _occurrence(Object? raw) {
    final item = PersonalAccessOccurrence.fromJson(
      _map(raw),
      requireStartAt: false,
    );
    if (!item.scopeKnown) {
      throw const FormatException('Date propriétaire inconnue');
    }
    return item;
  }

  Future<PersonalGrantOptions> options(String query, int page) async {
    query = query.trim();
    if (query.length > 80 || page < 1) {
      throw const FormatException('Sélection inconnue');
    }
    await owner.check();
    final response = await owner.runtime.api!.get(
      Uri(
        path: _path,
        queryParameters: {'q': query, 'page': '$page'},
      ).toString(),
      expectedProfileId: owner.profileId,
    );
    await owner.check();
    final json = response.jsonObject();
    final title = _title(json['activity']);
    if (json['query'] != query) {
      throw const FormatException('Recherche propriétaire incohérente');
    }
    final candidates = (json['candidates'] as List)
        .map((row) => PersonalGrantRecipient.fromJson(_map(row)))
        .toList();
    final occurrences = (json['occurrences'] as List).map(_occurrence).toList();
    final paging = _map(json['page']);
    final pages = paging['pages'];
    final count = paging['count'];
    if (candidates.length > 8 ||
        (query.isEmpty && candidates.isNotEmpty) ||
        candidates.map((row) => row.identifier).toSet().length !=
            candidates.length ||
        occurrences.length > 20 ||
        occurrences.map((row) => row.id).toSet().length != occurrences.length ||
        paging['number'] != page ||
        pages is! int ||
        pages < page ||
        count is! int ||
        count < 0 ||
        paging['has_more'] != (page < pages)) {
      throw const FormatException('Sélection propriétaire incohérente');
    }
    return PersonalGrantOptions(
      activityTitle: title,
      query: query,
      candidates: candidates,
      occurrences: occurrences,
      page: page,
      pages: pages,
    );
  }

  Future<PersonalGrantPreparation> prepare({
    required PersonalGrantRecipient recipient,
    required PersonalAccessOccurrence? occurrence,
    required String reason,
    required bool Function() stillCurrent,
  }) async {
    reason = _reason(reason);
    if (reason.length > 240 ||
        (occurrence != null && !occurrence.scopeKnown) ||
        !stillCurrent()) {
      throw const PersonalAccessUnavailable();
    }
    await owner.check();
    if (!stillCurrent()) throw const PersonalAccessUnavailable();
    final response = await owner.runtime.api!.postForSession(
      _path,
      expectedSession: owner.runtime.session!,
      body: {
        'action': 'prepare',
        'handle': recipient.identifier,
        'occurrence_id': occurrence?.id,
        'reason': reason,
      },
    );
    await owner.check();
    final preview = _map(response.jsonObject()['preview']);
    final title = _title(preview['activity']);
    final selected = PersonalGrantRecipient.fromJson(
      _map(preview['recipient']),
    );
    final scope = preview['occurrence'] == null
        ? null
        : _occurrence(preview['occurrence']);
    final version = preview['expected_version'];
    if (response.statusCode != 200 ||
        selected.identifier != recipient.identifier ||
        scope?.id != occurrence?.id ||
        preview['reason'] != reason ||
        version is! String ||
        !_version.hasMatch(version)) {
      throw const FormatException('Préparation propriétaire incohérente');
    }
    return PersonalGrantPreparation._(
      activityId: activityId,
      activityTitle: title,
      recipient: selected,
      occurrence: scope,
      reason: reason,
      expectedVersion: version,
    );
  }

  Future<PersonalManagedAccess> confirm(
    PersonalGrantPreparation observed, {
    required bool Function() stillCurrent,
  }) async {
    if (observed.activityId != activityId || !stillCurrent()) {
      throw const PersonalAccessUnavailable();
    }
    try {
      await owner.check();
    } on MakoloRequestCancelled {
      throw const PersonalAccessUnavailable();
    }
    if (!stillCurrent()) throw const PersonalAccessUnavailable();
    final response = await owner.runtime.api!.postForSession(
      _path,
      expectedSession: owner.runtime.session!,
      body: {
        'action': 'confirm',
        'handle': observed.recipient.identifier,
        'occurrence_id': observed.occurrence?.id,
        'reason': observed.reason,
        'expected_version': observed._expectedVersion,
        'confirmed': true,
      },
    );
    await owner.check();
    final json = response.jsonObject();
    final result = PersonalManagedAccess.fromJson(_map(json['access']));
    if (response.statusCode != 201 ||
        json['confirmed_by_owner'] != true ||
        json['recipient_identifier'] != observed.recipient.identifier ||
        result.activityId != activityId ||
        result.activityTitle != observed.activityTitle ||
        result.occurrence?.id != observed.occurrence?.id ||
        result.occurrence?.date != observed.occurrence?.date ||
        result.occurrence?.time != observed.occurrence?.time ||
        result.occurrence?.timezone != observed.occurrence?.timezone ||
        result.occurrence?.label != observed.occurrence?.label ||
        result.status != 'valid') {
      throw const FormatException('Délivrance non confirmée');
    }
    return result;
  }
}
