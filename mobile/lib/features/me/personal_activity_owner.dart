import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../network/api_error.dart';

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

/// The owner explicitly sends no-store. Nothing here persists potentially
/// revoked mandate data, and no mutation is queued for replay.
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

  Future<PersonalActivityItem> save({
    PersonalActivityItem? existing,
    required String title,
    required String shortDescription,
    required String description,
    required String visibility,
  }) async {
    await check();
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
