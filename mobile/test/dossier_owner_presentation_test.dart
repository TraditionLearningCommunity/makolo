import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/features/continuity/dossier_owner_presentation.dart';

void main() {
  test('Only exact active projected ownership changes the display label', () {
    const personal = PersonalActorContext();
    final space = SpaceActorContext(
      space: SpaceActorIdentity(id: 'space-a', slug: 'collectif-a'),
    );
    final owner = {
      'kind': 'profile',
      'id': 'viewer',
      'label': 'Dossier personnel',
    };
    final collective = {
      'kind': 'space',
      'id': 'space-a',
      'label': 'Collectif A',
    };
    String label(Map<String, dynamic> row, ActorContext? actor) =>
        dossierOwnerLabel(row, profileId: 'viewer', actor: actor);
    expect(label(owner, personal), 'Moi');
    expect(label(owner, null), 'Moi');
    expect(label(owner, space), 'Dossier personnel');
    expect(
      label({...owner, 'id': 'someone-else'}, personal),
      'Dossier personnel',
    );
    expect(label({...owner, 'id': ''}, personal), 'Dossier personnel');
    expect(label(collective, space), 'Nous');
    expect(label(collective, personal), 'Collectif A');
    expect(label({...collective, 'id': 'space-b'}, space), 'Collectif A');
    expect(label({...collective, 'kind': 'profile'}, space), 'Collectif A');
  });
}
