import 'destination.dart';

class DeepLinkResolver {
  const DeepLinkResolver();

  String? resolve(StructuredDestination target) {
    switch (target.kind.toLowerCase()) {
      case 'occurrence_day_of':
        return '/occurrences/${target.id}/day-of';
      case 'occurrence_live':
        return '/occurrences/${target.id}/live';
      case 'space_occurrence_day_of':
        return '/space/occurrences/${target.id}/day-of';
      case 'space_occurrence_live':
        return '/space/occurrences/${target.id}/live';
      case 'space_request':
        return '/space/requests/${target.id}';
      case 'space_work_journey':
      case 'space_work_activity':
      case 'space_commerce_order':
      case 'space_payment_obligation':
        final expectedOwner = switch (target.kind.toLowerCase()) {
          'space_work_journey' => 'journey',
          'space_work_activity' => 'activity',
          'space_payment_obligation' => 'payment_obligation',
          _ => 'commerce_order',
        };
        final link = target.link;
        final uri = link == null ? null : Uri.tryParse(link);
        if (uri == null ||
            uri.hasScheme ||
            uri.hasAuthority ||
            uri.hasQuery ||
            uri.hasFragment ||
            uri.pathSegments.length != 5 ||
            uri.pathSegments[0] != 'space' ||
            uri.pathSegments[1].isEmpty ||
            uri.pathSegments[2] != 'retrieval' ||
            uri.pathSegments[3] != expectedOwner ||
            uri.pathSegments[4] != target.id) {
          return null;
        }
        return link;
      case 'conversation':
        final route = '/conversations/${target.id}';
        final link = target.link;
        final uri = link == null ? null : Uri.tryParse(link);
        // Focus is an owner-admitted destination, not a new permission or a
        // mutation URL. Old retained projections still open the Conversation.
        if (uri == null ||
            uri.hasScheme ||
            uri.hasAuthority ||
            uri.hasFragment ||
            uri.path != '/api/v1/conversations/${target.id}/' ||
            uri.queryParametersAll.length != 1) {
          return route;
        }
        final values = uri.queryParametersAll['focus_point'];
        final point = values?.length == 1 ? values!.single : null;
        if (point == null ||
            !RegExp(
              r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$',
            ).hasMatch(point)) {
          return route;
        }
        return '$route?focus=${Uri.encodeQueryComponent(point)}';
      case 'journey':
        return '/journeys/${target.id}';
      case 'passport_verify':
        return target.id.isEmpty
            ? null
            : '/passport/verify/${Uri.encodeComponent(target.id)}';
      case 'passport_shared':
        return target.id.isEmpty
            ? null
            : '/passport/shared/${Uri.encodeComponent(target.id)}';
      case 'share_delivery':
        return '/shares/${Uri.encodeComponent(target.id)}';
      case 'share_link':
        return '/s/${Uri.encodeComponent(target.id)}';
      case 'activity':
        return '/activities/${target.id}';
      case 'occurrence':
        return '/occurrences/${target.id}';
      case 'access':
        return '/accesses/${target.id}';
      case 'resource':
      case 'personal_asset':
        return target.id.isEmpty
            ? null
            : '/me/resources/documents/${target.id}';
      case 'proof':
        return target.id.isEmpty ? null : '/me/resources/proofs/${target.id}';
      case 'credential':
        return target.id.isEmpty ? null : '/me/resources/titles/${target.id}';
      case 'resource_collection':
        return '/me/resources';
      case 'proof_collection':
        return '/me/resources/proofs';
      case 'credential_collection':
      case 'title_collection':
        return '/me/resources/titles';
      case 'dossier':
        return '/dossiers/${target.id}';
      case 'project':
        return '/projects/${target.id}';
      case 'group':
        return '/groups/${target.id}';
      case 'space_us_team':
      case 'space_us_responsibilities':
      case 'space_us_relationships':
      case 'space_us_ownership':
      case 'space_us_trust':
      case 'space_us_pilot':
      case 'space_us_settings':
        return target.link;
      default:
        return null;
    }
  }
}
