import 'dart:convert';
import 'dart:math';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../auth/token_store.dart';
import '../../network/api_error.dart';
import '../../repositories/draft_repository.dart';

const personalActivitiesPath = 'api/v1/activities/personal/';
const personalScannerDatesPath = 'api/v1/scanner/personal-occurrences/';
const personalReceivedRequestsPath = 'api/v1/activities/personal/requests/';
const personalManagedAccessesPath = 'api/v1/activities/personal/accesses/';
String personalAccessGrantPath(String activityId) =>
    '$personalActivitiesPath$activityId/accesses/grant/';
const personalServiceCasesWebPath = '/services/operator/?context=personal';

class PersonalActivityItem {
  PersonalActivityItem.fromJson(Map<String, dynamic> json, String profileId)
    : id = json['id'] as String,
      title = json['title'] as String,
      shortDescription = json['short_description'] as String,
      description = json['description'] as String,
      state = json['state'] as String,
      stateLabel = json['state_label'] as String,
      visibility = json['visibility'] as String,
      relationship = json['relationship'] as String,
      ownerProfileId = json['owner_profile_id'] as String,
      draft = (json['links'] as Map)['draft'] as String?,
      publish = (json['links'] as Map)['publish'] as String?,
      revision = json['revision'] as String?,
      offers = (json['links'] as Map)['offers'] as String?,
      grantAccess = (json['links'] as Map)['grant_access'] as String? {
    if (json['kind'] != 'activity' ||
        !RegExp(
          r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
        ).hasMatch(id) ||
        !const {'owner', 'activity_mandate'}.contains(relationship) ||
        (relationship == 'owner') != (ownerProfileId == profileId) ||
        !const {
          'draft',
          'published',
          'cancelled',
          'completed',
          'archived',
        }.contains(state) ||
        !const {'private', 'public', 'unlisted'}.contains(visibility) ||
        (json['links'] as Map)['detail'] != '/api/v1/activities/$id/' ||
        (draft != null &&
            (state != 'draft' ||
                draft != '/$personalActivitiesPath$id/draft/')) ||
        (publish != null &&
            (state != 'draft' ||
                draft == null ||
                publish != '/$personalActivitiesPath$id/publish/' ||
                revision == null ||
                DateTime.tryParse(revision!) == null)) ||
        (json['capabilities'] as List).contains('publish_draft') !=
            (publish != null) ||
        (offers != null &&
            (state != 'draft' ||
                offers != '/$personalActivitiesPath$id/offers/')) ||
        (grantAccess != null &&
            (const {'cancelled', 'completed', 'archived'}.contains(state) ||
                grantAccess != '/${personalAccessGrantPath(id)}')) ||
        (json['capabilities'] as List).contains('edit_draft') !=
            (draft != null)) {
      throw const FormatException('Projection Activity incohérente');
    }
  }
  final String id,
      title,
      shortDescription,
      description,
      state,
      stateLabel,
      visibility,
      relationship,
      ownerProfileId;
  final String? draft;
  final String? publish;
  final String? revision;
  final String? offers;
  final String? grantAccess;
}

class PersonalActivityPage {
  const PersonalActivityPage(
    this.items,
    this.hasMore, {
    this.hasScannerDates = false,
    this.hasReceivedRequests = false,
    this.hasManagedAccesses = false,
    this.hasServiceCasesWeb = false,
  });
  final List<PersonalActivityItem> items;
  final bool hasMore;
  final bool hasScannerDates;
  final bool hasReceivedRequests;
  final bool hasManagedAccesses;
  final bool hasServiceCasesWeb;
}

/// A command reference, not an Activity identifier. Its exact payload is frozen
/// before the first transport; only the originating runtime may resume it.
class PersonalActivityCreation {
  PersonalActivityCreation._(
    this.runtime,
    this.session,
    this.profileId,
    this.reference,
    Map<String, String> fields,
  ) : fields = Map.unmodifiable(fields);

  final AppRuntime runtime;
  final AuthSession session;
  final String profileId;
  final String reference;
  final Map<String, String> fields;
}

/// Metadata only. The stored command is revealed by an explicit, session-bound
/// review, never by opening the creation route.
class PersonalActivityPending {
  const PersonalActivityPending._(
    this._record, {
    required this.canReview,
    required this.canRetry,
  });

  final StoredLocalDraft _record;
  final bool canReview;
  final bool canRetry;
}

class PersonalActivityJournalUnavailable implements Exception {
  const PersonalActivityJournalUnavailable();
}

/// Django confirmed the item, but the local reference could not be removed.
/// A later review must not silently turn that reference into a new command.
class PersonalActivityReceiptRetained implements Exception {
  const PersonalActivityReceiptRetained(this.item);
  final PersonalActivityItem item;
}

String _creationReference() {
  final random = Random.secure();
  final bytes = List<int>.generate(16, (_) => random.nextInt(256));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  final hex = bytes
      .map((byte) => byte.toRadixString(16).padLeft(2, '0'))
      .join();
  return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-'
      '${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
}

/// The owner explicitly sends no-store. Only user-authored creation fields may
/// be retained in the existing local draft store; no owner projections, secrets
/// or automatic replay are persisted.
class PersonalActivityOwner {
  const PersonalActivityOwner(this.runtime);
  final AppRuntime runtime;
  String get profileId => runtime.session!.profileId!;
  bool get available =>
      !runtime.isClosed &&
      runtime.isAuthenticated &&
      runtime.api != null &&
      (runtime.actorContext?.value ?? const PersonalActorContext())
          is PersonalActorContext;

  Future<void> check() async {
    if (!available ||
        !runtime.session!.sameLineage(await runtime.tokens.readSession()) ||
        !available) {
      throw const MakoloRequestCancelled();
    }
  }

  Future<PersonalActivityPage> list({
    required String query,
    required String state,
    required int offset,
  }) async {
    await check();
    final path = Uri(
      path: personalActivitiesPath,
      queryParameters: {
        'q': query,
        'state': state,
        'offset': '$offset',
        'limit': '20',
      },
    ).toString();
    final response = await runtime.api!.getForSession(
      path,
      expectedSession: runtime.session!,
    );
    await check();
    final json = response.jsonObject();
    final meta = json['meta'] as Map;
    if (meta['projection'] != 'activity.personal' ||
        meta['scope'] != 'authorized' ||
        meta['schema_version'] != 1) {
      throw const FormatException('Projection Activity inconnue');
    }
    final data = json['data'] as Map;
    final page = data['page'] as Map;
    if (page['offset'] != offset || page['limit'] != 20) {
      throw const FormatException('Pagination incohérente');
    }
    return PersonalActivityPage(
      (data['items'] as List)
          .map(
            (item) => PersonalActivityItem.fromJson(
              Map<String, dynamic>.from(item as Map),
              profileId,
            ),
          )
          .toList(),
      page['has_more'] as bool,
      hasScannerDates:
          (data['links'] as Map?)?['scanner_occurrences'] ==
          '/$personalScannerDatesPath',
      hasReceivedRequests:
          (data['links'] as Map?)?['received_requests'] ==
          '/$personalReceivedRequestsPath',
      hasManagedAccesses:
          (data['links'] as Map?)?['managed_accesses'] ==
          '/$personalManagedAccessesPath',
      hasServiceCasesWeb:
          (data['links'] as Map?)?['web_service_cases'] ==
          personalServiceCasesWebPath,
    );
  }

  Future<PersonalActivityItem> draft(String id) async {
    await check();
    final response = await runtime.api!.getForSession(
      '$personalActivitiesPath${Uri.encodeComponent(id)}/draft/',
      expectedSession: runtime.session!,
    );
    await check();
    final item = PersonalActivityItem.fromJson(
      response.jsonObject(),
      profileId,
    );
    if (item.id != id || item.draft == null) {
      throw const FormatException('Brouillon incohérent');
    }
    return item;
  }

  PersonalActivityCreation prepareCreation({
    required String title,
    required String shortDescription,
    required String description,
    required String visibility,
  }) {
    if (!available) throw const MakoloRequestCancelled();
    return PersonalActivityCreation._(
      runtime,
      runtime.session!,
      profileId,
      _creationReference(),
      {
        'title': title.trim(),
        'short_description': shortDescription.trim(),
        'description': description.trim(),
        'visibility': visibility,
      },
    );
  }

  static const _journalOwner = 'Activity';
  static const _journalKind = 'activity.personal.creation';
  static const _journalResource = 'personal';
  static const _fieldNames = {
    'title',
    'short_description',
    'description',
    'visibility',
  };

  bool get hasCreationJournal =>
      runtime.drafts != null || runtime.database != null;

  DraftRepository get _journal {
    final repository = runtime.drafts;
    if (repository == null ||
        repository.profileId != profileId ||
        (runtime.database != null &&
            !identical(runtime.database, repository.database)) ||
        (runtime.session?.localSessionId?.isEmpty ?? true)) {
      throw const PersonalActivityJournalUnavailable();
    }
    return repository;
  }

  String get _journalId => 'activity:personal:create:$profileId';

  Future<StoredLocalDraft?> _readJournal(DraftRepository repository) =>
      repository.read(
        owner: _journalOwner,
        resourceKind: _journalKind,
        resourceId: _journalResource,
      );

  bool _sameRecord(StoredLocalDraft? current, StoredLocalDraft expected) =>
      current != null &&
      current.draftId == expected.draftId &&
      current.updatedAt == expected.updatedAt &&
      jsonEncode(current.payload) == jsonEncode(expected.payload);

  Map<String, String>? _journalFields(StoredLocalDraft record) {
    final payload = record.payload;
    final reference = payload['reference'];
    if (record.draftId != _journalId ||
        payload.length != _fieldNames.length + 3 ||
        payload['lineage'] != runtime.session?.localSessionId ||
        reference is! String ||
        !RegExp(
          r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
        ).hasMatch(reference) ||
        !const {'pending', 'review_required'}.contains(payload['state']) ||
        !_fieldNames.every((key) => payload[key] is String)) {
      return null;
    }
    final fields = {for (final key in _fieldNames) key: payload[key] as String};
    if (fields['title']!.trim().isEmpty ||
        !const {
          'private',
          'public',
          'unlisted',
        }.contains(fields['visibility']) ||
        fields.values.any((value) => value != value.trim())) {
      return null;
    }
    return fields;
  }

  Future<PersonalActivityPending?> pendingCreation() async {
    await check();
    if (!hasCreationJournal) return null;
    final record = await _readJournal(_journal);
    await check();
    if (record == null) return null;
    final valid = _journalFields(record) != null;
    return PersonalActivityPending._(
      record,
      canReview: valid,
      canRetry: valid && record.payload['state'] == 'pending',
    );
  }

  Future<PersonalActivityCreation> reviewCreation(
    PersonalActivityPending pending,
  ) async {
    await check();
    final record = await _readJournal(_journal);
    await check();
    if (!_sameRecord(record, pending._record)) {
      throw const PersonalActivityJournalUnavailable();
    }
    final current = record!;
    final fields = _journalFields(current);
    if (fields == null) throw const PersonalActivityJournalUnavailable();
    return PersonalActivityCreation._(
      runtime,
      runtime.session!,
      profileId,
      current.payload['reference'] as String,
      fields,
    );
  }

  /// Removes only this exact local Activity slot, never a server Activity.
  Future<void> withdrawCreation(PersonalActivityPending pending) async {
    await check();
    await _removeJournal(pending._record);
    await check();
  }

  Map<String, dynamic> _journalPayload(
    PersonalActivityCreation intent,
    String state,
  ) => {
    'lineage': intent.session.localSessionId,
    'reference': intent.reference,
    'state': state,
    ...intent.fields,
  };

  Future<StoredLocalDraft> _reserveCreation(
    PersonalActivityCreation intent, {
    required bool resume,
  }) async {
    final repository = _journal;
    try {
      return await repository.database.transaction(() async {
        final prior = await _readJournal(repository);
        if (prior != null) {
          final fields = _journalFields(prior);
          if (!resume ||
              fields == null ||
              prior.payload['reference'] != intent.reference ||
              prior.payload['state'] != 'pending' ||
              !_fieldNames.every((key) => fields[key] == intent.fields[key])) {
            throw const PersonalActivityJournalUnavailable();
          }
          return prior;
        }
        if (resume) throw const PersonalActivityJournalUnavailable();
        await repository.saveLocal(
          draftId: _journalId,
          owner: _journalOwner,
          resourceKind: _journalKind,
          resourceId: _journalResource,
          payload: _journalPayload(intent, 'pending'),
        );
        final saved = await _readJournal(repository);
        if (saved == null || _journalFields(saved) == null) {
          throw const PersonalActivityJournalUnavailable();
        }
        return saved;
      });
    } on Object {
      throw const PersonalActivityJournalUnavailable();
    }
  }

  Future<void> _removeJournal(StoredLocalDraft expected) async {
    final repository = _journal;
    await repository.database.transaction(() async {
      final current = await _readJournal(repository);
      if (!_sameRecord(current, expected)) {
        throw const PersonalActivityJournalUnavailable();
      }
      await repository.delete(
        owner: _journalOwner,
        resourceKind: _journalKind,
        resourceId: _journalResource,
      );
    });
  }

  Future<void> _blockJournal(StoredLocalDraft expected) async {
    final repository = _journal;
    await repository.database.transaction(() async {
      final current = await _readJournal(repository);
      if (!_sameRecord(current, expected)) {
        throw const PersonalActivityJournalUnavailable();
      }
      await repository.saveLocal(
        draftId: expected.draftId,
        owner: _journalOwner,
        resourceKind: _journalKind,
        resourceId: _journalResource,
        payload: {...expected.payload, 'state': 'review_required'},
      );
    });
  }

  Future<PersonalActivityItem> submitCreation(
    PersonalActivityCreation intent, {
    bool resume = false,
  }) async {
    await check();
    if (!identical(intent.runtime, runtime) ||
        intent.profileId != profileId ||
        !intent.session.sameLineage(runtime.session)) {
      throw const MakoloRequestCancelled();
    }
    // Persist BEFORE any mutation. A failed write blocks the POST, while a
    // cold restart may only offer an explicit review of the exact reference.
    final stored = hasCreationJournal
        ? await _reserveCreation(intent, resume: resume)
        : null;
    await check();
    late final PersonalActivityItem item;
    try {
      final response = await runtime.api!.postForSession(
        personalActivitiesPath,
        expectedSession: intent.session,
        body: {...intent.fields, 'creation_id': intent.reference},
      );
      await check();
      item = PersonalActivityItem.fromJson(response.jsonObject(), profileId);
      if (!const {201, 200}.contains(response.statusCode) ||
          item.relationship != 'owner' ||
          item.ownerProfileId != intent.profileId ||
          item.state != 'draft' ||
          item.draft == null ||
          item.title != intent.fields['title'] ||
          item.shortDescription != intent.fields['short_description'] ||
          item.description != intent.fields['description'] ||
          item.visibility != intent.fields['visibility']) {
        throw const FormatException('Confirmation de création incohérente');
      }
    } on MakoloApiError catch (error) {
      if (stored != null) {
        try {
          if (error.statusCode == 400 && !resume) {
            await _removeJournal(stored);
          } else if (const {
            400,
            401,
            403,
            404,
            409,
          }.contains(error.statusCode)) {
            await _blockJournal(stored);
          }
        } on Object {
          throw const PersonalActivityJournalUnavailable();
        }
      }
      rethrow;
    }
    if (stored != null) {
      try {
        await _removeJournal(stored);
      } on Object {
        // If only deletion failed, preserve a review-only reference. If the
        // entire store is unavailable, the previous pending record survives;
        // a cold restart still cannot replay it without an explicit gesture.
        try {
          await _blockJournal(stored);
        } on Object {
          // Keep the exact server acknowledgement, even on local IO failure.
        }
        throw PersonalActivityReceiptRetained(item);
      }
    }
    await check();
    return item;
  }

  Future<PersonalActivityItem> save({
    PersonalActivityItem? existing,
    required String title,
    required String shortDescription,
    required String description,
    required String visibility,
  }) async {
    await check();
    if (existing == null && hasCreationJournal) {
      throw StateError(
        'Durable creation requires prepareCreation and submitCreation',
      );
    }
    final body = {
      'title': title.trim(),
      'short_description': shortDescription.trim(),
      'description': description.trim(),
      'visibility': visibility,
    };
    final response = existing == null
        ? await runtime.api!.postForSession(
            personalActivitiesPath,
            expectedSession: runtime.session!,
            body: body,
          )
        : await runtime.api!.patch(
            existing.draft!.substring(1),
            expectedSession: runtime.session!,
            body: body,
          );
    await check();
    if (response.statusCode != (existing == null ? 201 : 200)) {
      throw const FormatException('Confirmation inconnue');
    }
    final item = PersonalActivityItem.fromJson(
      response.jsonObject(),
      profileId,
    );
    if (item.draft == null ||
        (existing == null
            ? item.relationship != 'owner'
            : item.id != existing.id ||
                  item.ownerProfileId != existing.ownerProfileId)) {
      throw const FormatException('Confirmation Activity incohérente');
    }
    return item;
  }

  Future<PersonalActivityItem> publishDraft(
    PersonalActivityItem existing,
  ) async {
    await check();
    final path = existing.publish;
    final revision = existing.revision;
    if (existing.state != 'draft' ||
        path != '/$personalActivitiesPath${existing.id}/publish/' ||
        revision == null ||
        DateTime.tryParse(revision) == null) {
      throw const FormatException(
        'Publication non proposée par le propriétaire',
      );
    }
    final response = await runtime.api!.postForSession(
      path!.substring(1),
      expectedSession: runtime.session!,
      body: {'revision': revision, 'confirm': true},
    );
    await check();
    final item = PersonalActivityItem.fromJson(
      response.jsonObject(),
      profileId,
    );
    if (response.statusCode != 200 ||
        item.id != existing.id ||
        item.ownerProfileId != existing.ownerProfileId ||
        item.relationship != existing.relationship ||
        item.state != 'published' ||
        item.visibility != existing.visibility ||
        item.title != existing.title ||
        item.shortDescription != existing.shortDescription ||
        item.description != existing.description ||
        item.draft != null ||
        item.publish != null) {
      throw const FormatException(
        'Publication non confirmée par le propriétaire',
      );
    }
    return item;
  }
}
