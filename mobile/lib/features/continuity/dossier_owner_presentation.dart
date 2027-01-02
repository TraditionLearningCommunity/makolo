import '../../app/runtime/actor_context.dart';

/// Present the owner already projected by Django. This is not a permission
/// check: ownership, Assignments and Mandates remain distinct.
String dossierOwnerLabel(
  Map<String, dynamic> owner, {
  required String profileId,
  required ActorContext? actor,
}) {
  final id = owner['id']?.toString() ?? '';
  final label = owner['label']?.toString() ?? '';
  if (id.isEmpty) return label;
  if (actor is SpaceActorContext) {
    if (owner['kind'] == 'space' && id == actor.space.id) return 'Nous';
  } else if (owner['kind'] == 'profile' && id == profileId) {
    return 'Moi';
  }
  return label;
}
