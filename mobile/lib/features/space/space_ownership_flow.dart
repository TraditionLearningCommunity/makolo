import '../../app/runtime/actor_context.dart';
import '../../auth/token_store.dart';
import '../../network/makolo_api_client.dart';

enum SpaceOwnershipMode { addCoowner, transmit }

class SpaceOwnershipCandidate {
  const SpaceOwnershipCandidate({
    required this.membershipId,
    required this.profileId,
    required this.name,
    required this.currentOwner,
    required this.canAddCoowner,
    required this.canTransmit,
  });
  final String membershipId;
  final String profileId;
  final String name;
  final bool currentOwner;
  final bool canAddCoowner;
  final bool canTransmit;

  bool allows(SpaceOwnershipMode mode) => switch (mode) {
    SpaceOwnershipMode.addCoowner => canAddCoowner,
    SpaceOwnershipMode.transmit => canTransmit,
  };

  static SpaceOwnershipCandidate parse(Object? value) {
    final row = value is Map ? value : const {};
    final profile = row['profile'] is Map ? row['profile'] as Map : const {};
    final membership = row['membership_id'];
    final id = profile['id'];
    final name = profile['name'];
    final current = row['current_owner'];
    final add = row['can_add_coowner'];
    final transmit = row['can_transmit'];
    if (membership is! String ||
        membership.isEmpty ||
        id is! String ||
        id.isEmpty ||
        name is! String ||
        name.trim().isEmpty ||
        current is! bool ||
        add is! bool ||
        transmit is! bool ||
        (current && add) ||
        (!add && !transmit)) {
      throw const FormatException('Invalid owner candidate');
    }
    return SpaceOwnershipCandidate(
      membershipId: membership,
      profileId: id,
      name: name,
      currentOwner: current,
      canAddCoowner: add,
      canTransmit: transmit,
    );
  }
}

class SpaceOwnershipCandidateChanged implements Exception {
  const SpaceOwnershipCandidateChanged();
}

class SpaceOwnershipContextChanged implements Exception {
  const SpaceOwnershipContextChanged();
}

/// Owner preflight, explicit decision, and exact receipt. The authorization
/// and all state transitions remain in Organizations/Team/Mandate.
class SpaceOwnershipFlow {
  const SpaceOwnershipFlow({
    required this.api,
    required this.space,
    required this.session,
    required this.contextIsCurrent,
  });
  final MakoloApiClient api;
  final SpaceActorIdentity space;
  final AuthSession session;
  final bool Function() contextIsCurrent;

  String get _route =>
      'api/v1/organizations/workspaces/${Uri.encodeComponent(space.slug)}/ownership/transfer/';

  void _requireCurrent() {
    if (!contextIsCurrent() || session.profileId == null) {
      throw const SpaceOwnershipContextChanged();
    }
  }

  Future<List<SpaceOwnershipCandidate>> prepare(SpaceOwnershipMode mode) async {
    _requireCurrent();
    final response = await api.get(
      _route,
      expectedProfileId: session.profileId,
    );
    _requireCurrent();
    final payload = response.jsonObject();
    final rows = payload['candidates'];
    if (payload['space_id'] != space.id ||
        payload['viewer_profile_id'] != session.profileId ||
        rows is! List) {
      throw const FormatException('Invalid owner options context');
    }
    final candidates = <SpaceOwnershipCandidate>[];
    final seen = <String>{};
    for (final row in rows) {
      final candidate = SpaceOwnershipCandidate.parse(row);
      if (candidate.profileId == session.profileId ||
          !seen.add(candidate.membershipId)) {
        throw const FormatException('Invalid owner candidate scope');
      }
      if (candidate.allows(mode)) candidates.add(candidate);
    }
    return List.unmodifiable(candidates);
  }

  Future<void> confirm(
    SpaceOwnershipMode mode,
    SpaceOwnershipCandidate chosen, {
    void Function()? onDispatch,
  }) async {
    _requireCurrent();
    if (!chosen.allows(mode)) throw const SpaceOwnershipCandidateChanged();
    // The user confirmed a specific effect on a specific membership/Profile.
    // Re-read the owner before dispatch; no implicit switch to a new target or
    // another effect if a parallel governance action intervened.
    final current = await prepare(mode);
    if (!current.any(
      (row) =>
          row.membershipId == chosen.membershipId &&
          row.profileId == chosen.profileId &&
          row.currentOwner == chosen.currentOwner,
    )) {
      throw const SpaceOwnershipCandidateChanged();
    }
    _requireCurrent();
    final relinquish = mode == SpaceOwnershipMode.transmit;
    onDispatch?.call();
    final response = await api.postForSession(
      _route,
      expectedSession: session,
      body: {
        'target_membership_id': chosen.membershipId,
        'expected_target_profile_id': chosen.profileId,
        'expected_target_owner': chosen.currentOwner,
        'relinquish_current_owner': relinquish,
      },
    );
    final receipt = response.jsonObject()['ownership_change'];
    if (receipt is! Map ||
        receipt['space_id'] != space.id ||
        receipt['actor_profile_id'] != session.profileId ||
        receipt['target_membership_id'] != chosen.membershipId ||
        receipt['target_profile_id'] != chosen.profileId ||
        receipt['actor_relinquished'] != relinquish ||
        receipt['kind'] !=
            (relinquish ? 'ownership_transmitted' : 'coowner_added')) {
      throw const FormatException('Ownership effect not confirmed');
    }
    _requireCurrent();
  }
}
