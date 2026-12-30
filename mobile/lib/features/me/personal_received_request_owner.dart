import 'personal_activity_owner.dart';

class PersonalDecisionUnavailable implements Exception {
  const PersonalDecisionUnavailable();
}

final _uuid = RegExp(
  r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
);

class PersonalReceivedRequest {
  PersonalReceivedRequest.fromJson(Map<String, dynamic> item)
    : id = item['id'] as String,
      status = item['status'] as String,
      statusLabel = item['status_label'] as String,
      purposeLabel = item['purpose_label'] as String,
      message = item['message'] as String?,
      requester = item['requester_name'] as String,
      beneficiary = item['beneficiary_name'] as String,
      activityId = (item['activity'] as Map)['id'] as String,
      activityTitle = (item['activity'] as Map)['title'] as String,
      journeyId = (item['journey'] as Map)['id'] as String,
      journeyState = (item['journey'] as Map)['state'] as String,
      submittedAt = DateTime.parse(item['submitted_at'] as String),
      expiresAt = item['expires_at'] == null
          ? null
          : DateTime.parse(item['expires_at'] as String),
      decide = (item['capabilities'] as Map)['decide'] as bool,
      detail = (item['links'] as Map)['detail'] as String {
    if (!_uuid.hasMatch(id) ||
        !_uuid.hasMatch(activityId) ||
        !_uuid.hasMatch(journeyId) ||
        detail != '/$personalReceivedRequestsPath$id/' ||
        !const {
          'pending',
          'approved',
          'rejected',
          'cancelled',
          'expired',
        }.contains(status) ||
        (decide &&
            (status != 'pending' ||
                !const {
                  'submitted',
                  'pending_approval',
                }.contains(journeyState)))) {
      throw const FormatException('Demande propriétaire incohérente');
    }
  }
  final String id,
      status,
      statusLabel,
      purposeLabel,
      requester,
      beneficiary,
      activityId,
      activityTitle,
      journeyId,
      journeyState,
      detail;
  final String? message;
  final DateTime submittedAt;
  final DateTime? expiresAt;
  final bool decide;
}

class PersonalRequestPage {
  const PersonalRequestPage(this.items, this.hasMore);
  final List<PersonalReceivedRequest> items;
  final bool hasMore;
}

/// No-store owner reads and exact, session-bound decisions. No outbox, no
/// client-side workflow transition or inference about admissions or payments.
class PersonalReceivedRequestOwner {
  const PersonalReceivedRequestOwner(this.owner);
  final PersonalActivityOwner owner;
  Future<PersonalRequestPage> list(String state, int offset) async {
    await owner.check();
    final path = Uri(
      path: personalReceivedRequestsPath,
      queryParameters: {'state': state, 'offset': '$offset', 'limit': '20'},
    ).toString();
    final response = await owner.runtime.api!.get(
      path,
      expectedProfileId: owner.profileId,
    );
    await owner.check();
    final json = response.jsonObject();
    final meta = json['meta'] as Map;
    final data = json['data'] as Map;
    final page = data['page'] as Map;
    if (meta['projection'] != 'personal.received_requests' ||
        meta['scope'] != 'authorized' ||
        meta['schema_version'] != 1 ||
        page['offset'] != offset ||
        page['limit'] != 20) {
      throw const FormatException('Collection de demandes inconnue');
    }
    return PersonalRequestPage(
      (data['items'] as List)
          .map(
            (value) => PersonalReceivedRequest.fromJson(
              Map<String, dynamic>.from(value as Map),
            ),
          )
          .toList(),
      page['has_more'] as bool,
    );
  }

  Future<PersonalReceivedRequest> detail(String id) async {
    if (!_uuid.hasMatch(id)) throw const FormatException('Demande inconnue');
    await owner.check();
    final response = await owner.runtime.api!.get(
      '$personalReceivedRequestsPath$id/',
      expectedProfileId: owner.profileId,
    );
    await owner.check();
    final item = PersonalReceivedRequest.fromJson(response.jsonObject());
    if (item.id != id) throw const FormatException('Demande incohérente');
    return item;
  }

  Future<PersonalReceivedRequest> decide(
    PersonalReceivedRequest current,
    String decision, {
    required bool Function() stillCurrent,
  }) async {
    if (!current.decide || !const {'approve', 'reject'}.contains(decision)) {
      throw const PersonalDecisionUnavailable();
    }
    final fresh = await detail(current.id);
    if (!fresh.decide ||
        fresh.journeyId != current.journeyId ||
        fresh.activityId != current.activityId ||
        fresh.requester != current.requester ||
        fresh.beneficiary != current.beneficiary ||
        fresh.message != current.message ||
        fresh.purposeLabel != current.purposeLabel ||
        fresh.expiresAt != current.expiresAt ||
        !stillCurrent()) {
      throw const PersonalDecisionUnavailable();
    }
    await owner.check();
    if (!stillCurrent()) throw const PersonalDecisionUnavailable();
    final response = await owner.runtime.api!.postForSession(
      fresh.detail.substring(1),
      expectedSession: owner.runtime.session!,
      body: {'decision': decision},
    );
    await owner.check();
    final json = response.jsonObject();
    final result = PersonalReceivedRequest.fromJson(json);
    final expected = decision == 'approve' ? 'approved' : 'rejected';
    if (response.statusCode != 200 ||
        json['confirmed_by_owner'] != true ||
        result.id != current.id ||
        result.journeyId != current.journeyId ||
        result.activityId != current.activityId ||
        result.status != expected ||
        result.journeyState != expected ||
        result.decide) {
      throw const FormatException('Décision non confirmée');
    }
    return result;
  }
}
