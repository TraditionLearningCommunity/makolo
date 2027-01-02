import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../platform/links/external_url_opener.dart';
import '../../sync/projection_contract.dart';

final _ticketPath = RegExp(
  r'^/tickets/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/$',
);
final _accessId = RegExp(
  r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
);

/// A read-only owner handoff. Neither a local Access nor this URL is a
/// permission to transfer a Ticket.
String? accessTransferWebPath(Map<String, dynamic> payload, String accessId) {
  final identity = payload['identity'];
  final holder = payload['holder'];
  final capabilities = payload['capabilities'];
  final links = payload['links'];
  if (identity is! Map ||
      identity['kind'] != 'access' ||
      identity['id'] != accessId ||
      holder is! Map ||
      holder['relationship'] != 'beneficiary' ||
      capabilities is! List ||
      !capabilities.contains('open_ticket_transfer_web') ||
      links is! Map) {
    return null;
  }
  final path = links['ticket_transfer_web'];
  return path is String && _ticketPath.hasMatch(path) ? path : null;
}

Future<bool> openAccessTransferWeb({
  required AppRuntime runtime,
  required String accessId,
  required String observedPath,
  required bool Function() stillCurrent,
  Future<bool> Function(Uri) opener = openExternalUrl,
}) async {
  if (!_accessId.hasMatch(accessId) || !_ticketPath.hasMatch(observedPath)) {
    return false;
  }
  final session = runtime.session;
  final actor = runtime.actorContext;
  var changed = false;
  void onActorChange() => changed = true;
  actor?.addListener(onActorChange);
  bool isCurrent() =>
      !changed &&
      stillCurrent() &&
      !runtime.isClosed &&
      session != null &&
      runtime.isAuthenticated &&
      (actor?.value ?? const PersonalActorContext()) is PersonalActorContext;
  try {
    if (!isCurrent() ||
        session == null ||
        !session.sameLineage(await runtime.tokens.readSession()) ||
        !isCurrent()) {
      return false;
    }
    final api = runtime.api;
    if (api == null) return false;
    final response = await api.get(
      'api/v1/me/accesses/$accessId/',
      expectedProfileId: session.profileId,
    );
    final data = ProjectionEnvelope.parse(
      response.jsonObject(),
      expectedProjection: 'personal.access.detail',
      expectedScope: 'personal',
    ).data;
    if (accessTransferWebPath(data, accessId) != observedPath ||
        !isCurrent() ||
        !session.sameLineage(await runtime.tokens.readSession()) ||
        !isCurrent()) {
      return false;
    }
    final base = api.baseUri;
    return await opener(
      Uri(
        scheme: base.scheme,
        host: base.host,
        port: base.hasPort ? base.port : null,
        path: observedPath,
      ),
    );
  } on Object {
    return false;
  } finally {
    actor?.removeListener(onActorChange);
  }
}
