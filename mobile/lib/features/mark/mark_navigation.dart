import '../../app/runtime/actor_context.dart';
import 'mark_repository.dart';

/// Only known Flutter destinations may be opened from a Mark owner handoff.
/// The backend's links point to owner APIs or Web views, not GoRouter paths.
String? markHandoffRoute(MarkResult result, ActorContext actor) {
  if (!{'resolved', 'completed', 'unsupported'}.contains(result.state)) {
    return null;
  }
  final owner = result.handoff?['owner']?.toString();
  final surface = result.handoff?['surface']?.toString();
  if (owner == null || surface == null) return null;

  if (actor is SpaceActorContext) {
    // The owner decides authority. A Space destination must stay within
    // Space-native routes, not the personal /occurrences or /accesses depths.
    final raw = result.raw['result'];
    final data = raw is Map ? raw : const {};
    final identity = data['identity'];
    final id = identity is Map ? identity['id']?.toString() : null;
    String? occurrence(String suffix) => id == null || id.trim().isEmpty
        ? null
        : '/space/occurrences/${Uri.encodeComponent(id)}$suffix';
    String? creation(String suffix, Set<String> archetypes) {
      final archetype = data['archetype'];
      if (!actor.perspective.isAll ||
          data['space_slug'] != actor.space.slug ||
          archetype is! String ||
          !archetypes.contains(archetype)) {
        return null;
      }
      return Uri(
        path: '/space/${actor.space.slug}/work/$suffix',
        queryParameters: {'archetype': archetype},
      ).toString();
    }

    // Mobile's current Space context is cumulative. An old or narrow
    // responsibility handoff must not widen into that context, and the
    // exact identity as well as the slug must agree.
    String? work(String path) =>
        actor.perspective.isAll &&
            data['space_id'] == actor.space.id &&
            data['space_slug'] == actor.space.slug &&
            data['responsibility'] == 'all'
        ? path
        : null;

    return switch ('$owner/$surface') {
      'organizations/space_work' => work('/space/work'),
      'organizations/space_published_activities' => work(
        '/space/${Uri.encodeComponent(actor.space.slug)}/work/activities',
      ),
      'activities/space_create' => creation('activities/new', {
        'generic',
        'community',
        'creative',
        'media',
        'commerce',
      }),
      'activities/space_create_g2' => creation('g2/new', {
        'education',
        'service_provider',
      }),
      'organizations/team' => '/space/us',
      'operations/day_of' => occurrence('/day-of'),
      'scanner/occurrence_context' => occurrence('/scanner'),
      _ => null,
    };
  }

  final raw = result.raw['result'];
  final data = raw is Map ? raw : const {};
  final id = data['id']?.toString();
  String? detail(String prefix) => id == null || id.trim().isEmpty
      ? null
      : '$prefix/${Uri.encodeComponent(id)}';

  return switch ('$owner/$surface') {
    'activities/personal_create' => '/me/activities/new',
    'activities/personal_activities' => '/me/activities',
    'objectives/projects' => '/me/projects',
    'objectives/dossiers' => '/me/dossiers',
    'access/personal_accesses' => '/accesses',
    'access/access_detail' => detail('/accesses'),
    'journey/ongoing' || 'objectives/ongoing' => '/ongoing',
    'journey/journey_detail' => detail('/journeys'),
    'objectives/dossier_detail' => detail('/dossiers'),
    'objectives/project_detail' => detail('/projects'),
    'operations/occurrence_day_of' =>
      detail('/occurrences') == null
          ? null
          : '${detail('/occurrences')}/day-of',
    'discovery/discover' => Uri(
      path: '/discover/search',
      queryParameters: {'q': data['query']?.toString() ?? ''},
    ).toString(),
    'discovery/watch' || 'discovery/watches' => '/discover/watches',
    'discovery/saved' || 'discovery/saved_possibility' => '/me/saved',
    'personal_assets/resources' => '/me/resources',
    'personal_assets/resource_detail' => detail('/me/resources/documents'),
    'history/history' => '/history',
    'passport/passport' => '/me/passport',
    'profile/me' => '/me',
    'profile/considerations' => '/me/considerations',
    'attention/now' => '/now',
    _ => null,
  };
}

/// A clarification offers context, never authority. Unknown option kinds,
/// missing identities and incomplete Discovery references remain editable text.
Map<String, String>? markClarificationSelection(Object? option) {
  if (option is! Map) return null;
  final kind = option['kind'];
  final id = option['id'];
  if (kind is! String || id is! String || id.trim().isEmpty) return null;
  const supported = {
    'access',
    'journey',
    'dossier',
    'project',
    'occurrence',
    'discovery_item',
    'recognition_reward',
  };
  if (!supported.contains(kind)) return null;
  final family = option['family'];
  if (kind == 'discovery_item' && (family is! String || family.isEmpty)) {
    return null;
  }
  return {
    'kind': kind,
    'id': id,
    if (family is String && family.isNotEmpty) 'family': family,
  };
}
