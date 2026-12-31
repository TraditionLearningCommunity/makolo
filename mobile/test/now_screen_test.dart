import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/surface_states.dart';
import 'package:makolo_mobile/features/now/now_screen.dart';
import 'package:makolo_mobile/features/now/now_display_labels.dart';
import 'package:makolo_mobile/features/now/now_selector.dart';
import 'package:makolo_mobile/navigation/destination.dart';
import 'package:makolo_mobile/presentation/contracts/now_presentation.dart';
import 'package:makolo_mobile/repositories/personal_repository.dart';
import 'package:makolo_mobile/sync/owner_source_state.dart';
import 'package:makolo_mobile/sync/sync_status.dart';

import 'support/presentation_harness.dart';

NowSituationPresentation situation(
  String id,
  String context,
  String meaning, {
  bool primary = false,
  String? whyNow,
  String? capability,
}) {
  final destination = StructuredDestination(kind: 'journey', id: id);
  return NowSituationPresentation(
    identity: 'now:$id',
    reference: destination,
    humanContext: context,
    meaning: meaning,
    emphasis: primary
        ? NowPresentationEmphasis.primary
        : NowPresentationEmphasis.secondary,
    ownerDestination: destination,
    whyNow: whyNow,
    responseType: capability == null ? null : 'act',
    responseLabel: capability == null ? null : 'Ouvrir',
    responseCapability: capability,
  );
}

NowSelection contentSelection({
  MakoloReachabilityCue reachability = MakoloReachabilityCue.unknown,
  MakoloCommitCue commit = MakoloCommitCue.none,
  MakoloFailureCue failure = MakoloFailureCue.none,
}) {
  return NowSelection(
    situations: [
      situation(
        'visa',
        'Visa Canada',
        'Votre certificat doit être transmis aujourd’hui.',
        primary: true,
        whyNow: 'La fenêtre ferme aujourd’hui.',
        capability: 'open_detail',
      ),
      situation('trip', 'Départ vers Kolwezi', 'Le départ est prévu à 14:00.'),
    ],
    state: MakoloSurfacePresentation(
      availability: MakoloAvailabilityCue.content,
      reachability: reachability,
      commit: commit,
      failure: failure,
    ),
  );
}

void main() {
  testWidgets(
    'contextual Now search keeps owner order and no-result distinct from calm',
    (tester) async {
      var profile = 'profile-a';
      var loads = 0;
      late StateSetter switchProfile;
      final selection = NowSelection(
        situations: contentSelection().situations,
        state: contentSelection().state,
        selectionState: 'partial',
        continuation: const NowContinuationPresentation(
          state: NowContinuationState.more,
          token: 'owner-next',
        ),
      );
      await PresentationHarness.pump(
        tester,
        child: StatefulBuilder(
          builder: (context, setState) {
            switchProfile = setState;
            return NowView(
              profileId: profile,
              selection: selection,
              onLoadMore: () => loads++,
            );
          },
        ),
      );
      final search = find.byKey(const ValueKey('now-search-input'));
      await tester.enterText(search, 'depart kolwezi');
      await tester.pump();
      expect(find.text('Visa Canada'), findsNothing);
      expect(find.text('Départ vers Kolwezi'), findsOneWidget);
      expect(find.text('Aussi maintenant'), findsNothing);
      expect(
        find.textContaining('La sélection peut être incomplète.'),
        findsOneWidget,
      );
      await tester.enterText(search, 'introuvable');
      await tester.pump();
      expect(
        find.textContaining('Aucun résultat dans les éléments chargés.'),
        findsOneWidget,
      );
      expect(find.textContaining('Tout est en ordre'), findsNothing);
      final before = loads;
      await tester.ensureVisible(find.text('Afficher davantage'));
      await tester.tap(find.text('Afficher davantage'));
      await tester.pump();
      expect(loads, before + 1);
      switchProfile(() => profile = 'profile-b');
      await tester.pump();
      expect(tester.widget<TextField>(search).controller?.text, isEmpty);
      expect(find.text('Visa Canada'), findsOneWidget);
      expect(find.text('Aussi maintenant'), findsOneWidget);
    },
  );

  test(
    'identical Now owner cursor can recover known pages after re-receipt',
    () {
      StoredProjection root(String actor, String cursor, List<String> keys) =>
          StoredProjection(
            kind: 'personal.now',
            schemaVersion: 1,
            receivedAt: DateTime.utc(2026, 11, 4, 12),
            payload: {
              'actor': {'id': actor},
              'items': [
                for (final key in keys) {'continuity_identity': key},
              ],
              'continuation': {'state': 'more', 'token': cursor},
            },
          );
      final saved = <String, dynamic>{
        'actor_id': 'profile-a',
        'base_received_at': '2026-11-03T12:00:00.000Z',
        'root_token': 'opaque-one',
        'first_keys': ['now:a', 'now:b'],
        'items': [
          {'continuity_identity': 'now:c'},
        ],
        'continuation': {'state': 'end'},
      };
      expect(
        nowContinuationCanRebase(
          root('profile-a', 'opaque-one', ['now:a', 'now:b']),
          saved,
        ),
        isTrue,
      );
      expect(
        nowContinuationCanRebase(
          root('profile-b', 'opaque-one', ['now:a', 'now:b']),
          saved,
        ),
        isFalse,
      );
      expect(
        nowContinuationCanRebase(
          root('profile-a', 'new-cursor', ['now:a', 'now:b']),
          saved,
        ),
        isFalse,
      );
      expect(
        nowContinuationCanRebase(
          root('profile-a', 'opaque-one', ['now:new', 'now:b']),
          saved,
        ),
        isFalse,
      );
    },
  );

  test(
    'Now continuation is recovered only for the same Profile and root revision',
    () {
      final received = DateTime.utc(2026, 10, 30, 9);
      StoredProjection root(String actor, DateTime timestamp) =>
          StoredProjection(
            kind: 'personal.now',
            schemaVersion: 1,
            payload: {
              'actor': {'id': actor},
              'items': <dynamic>[],
            },
            receivedAt: timestamp,
          );
      final saved = <String, dynamic>{
        'actor_id': 'profile-a',
        'base_received_at': received.toIso8601String(),
        'items': [
          {'id': 'seen-a'},
        ],
        'continuation': {'state': 'more', 'token': 'opaque'},
      };

      expect(
        nowContinuationMatchesRoot(root('profile-a', received), saved),
        isTrue,
      );
      expect(
        nowContinuationMatchesRoot(root('profile-b', received), saved),
        isFalse,
      );
      expect(
        nowContinuationMatchesRoot(
          root('profile-a', received.add(const Duration(seconds: 1))),
          saved,
        ),
        isFalse,
      );
      expect(
        nowContinuationMatchesRoot(root('profile-a', received), {
          ...saved,
          'continuation': 'invalid',
        }),
        isFalse,
      );
    },
  );

  test('N1 copy removes repeated context without changing intent', () {
    expect(
      nowDisplayHeadline(
        'Vérifier la prochaine étape — Conférence cybersécurité',
        'Conférence cybersécurité',
      ),
      'Vérifier la prochaine étape',
    );
    expect(
      nowDisplayActionLabel(
        'Confirmer : Louer un véhicule à Kolwezi',
        'Louer un véhicule à Kolwezi',
      ),
      'Confirmer',
    );
    expect(
      nowDisplayActionLabel('Accepter le transfert', 'Billet de concert'),
      'Accepter le transfert',
    );
    expect(
      nowDisplayHandoffLabel(
        'Vérifier la prochaine étape — Conférence cybersécurité',
        'Vérifier la prochaine étape — Conférence cybersécurité',
        'Conférence cybersécurité',
      ),
      'Voir les détails',
    );
  });

  testWidgets('N1 uses flat Discover units, not padded cards', (tester) async {
    await PresentationHarness.pump(
      tester,
      child: NowView(selection: contentSelection()),
    );
    expect(find.byType(Card), findsNothing);
    expect(find.byKey(const Key('now-unit-now:trip')), findsOneWidget);
    expect(find.text('Aussi maintenant'), findsOneWidget);
    expect(find.text('Vous avez tout exploré'), findsNothing);
  });

  testWidgets('N1 separates the context from a repeated heading', (
    tester,
  ) async {
    final item = NowSituationPresentation(
      identity: 'now:conference',
      reference: const StructuredDestination(kind: 'now', id: 'conference'),
      humanContext: 'Conférence cybersécurité',
      meaning: 'Vérifier la prochaine étape — Conférence cybersécurité',
      emphasis: NowPresentationEmphasis.primary,
    );
    await PresentationHarness.pump(
      tester,
      child: NowView(
        selection: NowSelection(
          situations: [item],
          state: const MakoloSurfacePresentation(
            availability: MakoloAvailabilityCue.content,
          ),
        ),
      ),
    );
    expect(find.text('Conférence cybersécurité'), findsOneWidget);
    expect(find.text('Vérifier la prochaine étape'), findsOneWidget);
    expect(
      find.text('Vérifier la prochaine étape — Conférence cybersécurité'),
      findsNothing,
    );
  });

  test('S5 requires consequence and a coherent owner response', () {
    final base = NowSituationPresentation(
      identity: 'now:conflict',
      reference: const StructuredDestination(kind: 'now', id: 'conflict'),
      humanContext: 'Deux rendez-vous',
      meaning: 'Les horaires se chevauchent.',
      emphasis: NowPresentationEmphasis.primary,
      relationMembers: const [
        NowRelationMemberPresentation(id: 'a', label: 'Rendez-vous A'),
        NowRelationMemberPresentation(id: 'b', label: 'Rendez-vous B'),
      ],
      relations: const [
        NowRelationPresentation(kind: 'conflict', memberIds: ['a', 'b']),
      ],
    );
    expect(topologyFor(base), NowTopology.meaning);
    final composed = NowSituationPresentation(
      identity: base.identity,
      reference: base.reference,
      humanContext: base.humanContext,
      meaning: base.meaning,
      emphasis: base.emphasis,
      relationMembers: base.relationMembers,
      relations: base.relations,
      whyNow: 'Les rendez-vous ont lieu au même moment.',
      consequence: 'Une présence simultanée est impossible.',
      responseType: 'decide',
    );
    expect(topologyFor(composed), NowTopology.composition);
  });

  test('S5 rejects unrelated or repeated member references', () {
    NowSituationPresentation value(List<String> links) =>
        NowSituationPresentation(
          identity: 'now:relations',
          reference: const StructuredDestination(kind: 'now', id: 'relations'),
          humanContext: 'Deux démarches',
          meaning: 'Une interaction est annoncée.',
          emphasis: NowPresentationEmphasis.primary,
          whyNow: 'Une décision doit être prise.',
          consequence: 'Les horaires sont incompatibles.',
          responseType: 'decide',
          relationMembers: const [
            NowRelationMemberPresentation(id: 'a', label: 'A'),
            NowRelationMemberPresentation(id: 'b', label: 'B'),
          ],
          relations: [
            NowRelationPresentation(kind: 'conflict', memberIds: links),
          ],
        );
    expect(topologyFor(value(['a', 'not-a-member'])), NowTopology.meaning);
    expect(topologyFor(value(['a', 'a'])), NowTopology.meaning);
    expect(topologyFor(value(['a', 'b'])), NowTopology.composition);
  });

  testWidgets('S3 focused action only hands off to a real owner', (
    tester,
  ) async {
    StructuredDestination? opened;
    const journey = StructuredDestination(kind: 'journey', id: 'visa');
    const item = NowSituationPresentation(
      identity: 'now:action',
      reference: journey,
      humanContext: 'Visa Canada',
      meaning: 'Le dossier attend votre vérification.',
      emphasis: NowPresentationEmphasis.primary,
      ownerDestination: journey,
      responseType: 'act',
      businessActions: [
        NowBusinessActionPresentation(
          capability: 'open_detail',
          label: 'Vérifier le dossier',
          interactionDepth: NowInteractionDepth.focused,
        ),
      ],
    );
    final selection = NowSelection(
      situations: const [item],
      state: const MakoloSurfacePresentation(
        availability: MakoloAvailabilityCue.content,
      ),
    );
    await PresentationHarness.pump(
      tester,
      child: NowView(
        selection: selection,
        onOpenOwner: (destination) => opened = destination,
      ),
    );
    expect(topologyFor(item), NowTopology.action);
    expect(find.text('Vérifier le dossier'), findsOneWidget);
    await tester.tap(find.text('Vérifier le dossier'));
    await tester.pump();
    expect(opened?.id, 'visa');
    expect(find.text('Confirmé'), findsNothing);
  });

  testWidgets('S3 cannot execute a capability without an owner handoff', (
    tester,
  ) async {
    const item = NowSituationPresentation(
      identity: 'now:unbound',
      reference: StructuredDestination(kind: 'now', id: 'unbound'),
      humanContext: 'Action proposée',
      meaning: 'Une étape est à vérifier.',
      emphasis: NowPresentationEmphasis.primary,
      businessActions: [
        NowBusinessActionPresentation(
          capability: 'submit',
          label: 'Envoyer',
          interactionDepth: NowInteractionDepth.directNow,
        ),
      ],
    );
    await PresentationHarness.pump(
      tester,
      child: const NowView(
        selection: NowSelection(
          situations: [item],
          state: MakoloSurfacePresentation(
            availability: MakoloAvailabilityCue.content,
          ),
        ),
      ),
    );
    expect(find.text('Envoyer'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Envoyer'), findsNothing);
  });

  test('S4 is based on explicit response, never a waiting status', () {
    NowSituationPresentation item(String? responseType, String? serverState) {
      return NowSituationPresentation(
        identity: 'now:wait',
        reference: const StructuredDestination(kind: 'now', id: 'wait'),
        humanContext: 'Demande fournisseur',
        meaning: 'La demande a été envoyée.',
        emphasis: NowPresentationEmphasis.primary,
        responseType: responseType,
        serverState: serverState,
      );
    }

    expect(topologyFor(item(null, 'waiting')), NowTopology.meaning);
    expect(topologyFor(item('wait', 'submitted')), NowTopology.waiting);
    expect(topologyFor(item('monitor', null)), NowTopology.waiting);
  });

  test('S2 and S3 precedence is independent of viewport', () {
    final situation = NowSituationPresentation(
      identity: 'now:media-action',
      reference: const StructuredDestination(kind: 'now', id: 'media-action'),
      humanContext: 'Certificat',
      meaning: 'Vérifiez la pièce.',
      emphasis: NowPresentationEmphasis.primary,
      mediaBindings: const [
        NowMediaBindingPresentation(
          resourceRef: 'resource:1',
          target: NowMediaTarget.state,
          purpose: NowMediaPurpose.understand,
          kind: NowMediaKind.pdf,
          authorized: true,
        ),
      ],
      businessActions: const [
        NowBusinessActionPresentation(
          capability: 'review',
          label: 'Vérifier',
          interactionDepth: NowInteractionDepth.focused,
        ),
      ],
    );
    expect(topologyFor(situation), NowTopology.media);
  });

  testWidgets(
    'G01 compact keeps one dominant consequence and quieter secondary',
    (tester) async {
      await PresentationHarness.pump(
        tester,
        child: NowView(selection: contentSelection()),
      );

      expect(
        find.text('Votre certificat doit être transmis aujourd’hui.'),
        findsOneWidget,
      );
      expect(find.text('Aussi maintenant'), findsOneWidget);
      expect(find.text('Départ vers Kolwezi'), findsOneWidget);
      expect(find.text('Ouvrir'), findsNothing);
    },
  );

  testWidgets('known calm is a successful quiet ending', (tester) async {
    await PresentationHarness.pump(
      tester,
      child: const NowView(
        selection: NowSelection(
          situations: [],
          selectionState: 'empty',
          actorAttentionState: 'calm',
          state: MakoloSurfacePresentation(
            availability: MakoloAvailabilityCue.empty,
          ),
        ),
      ),
    );

    expect(find.text('Tout est en ordre. ✓'), findsOneWidget);
  });

  testWidgets('content plus offline remains visually Now', (tester) async {
    await PresentationHarness.pump(
      tester,
      child: NowView(
        selection: contentSelection(
          reachability: MakoloReachabilityCue.temporarilyUnavailable,
        ),
      ),
    );

    expect(find.text('Visa Canada'), findsOneWidget);
    expect(find.textContaining('Hors connexion'), findsNothing);
    expect(
      find.textContaining('état actuel ne peut pas être confirmé'),
      findsNothing,
    );
  });

  testWidgets('refresh error preserves known content', (tester) async {
    await PresentationHarness.pump(
      tester,
      child: NowView(
        selection: contentSelection(failure: MakoloFailureCue.recoverable),
      ),
    );

    expect(find.text('Visa Canada'), findsOneWidget);
    expect(find.text('Mise à jour momentanément indisponible.'), findsNothing);
  });

  testWidgets('duplicate context and meaning render only once', (tester) async {
    final duplicate = situation(
      'speech',
      'Vérifier la prochaine étape — Atelier prise de parole',
      'Vérifier la prochaine étape — Atelier prise de parole',
      primary: true,
      whyNow: 'Vérifier la prochaine étape — Atelier prise de parole',
    );
    await PresentationHarness.pump(
      tester,
      child: NowView(
        selection: NowSelection(
          situations: [duplicate],
          state: const MakoloSurfacePresentation(
            availability: MakoloAvailabilityCue.content,
          ),
        ),
      ),
    );

    expect(
      find.text('Vérifier la prochaine étape — Atelier prise de parole'),
      findsOneWidget,
    );

    await tester.tap(
      find.text('Vérifier la prochaine étape — Atelier prise de parole'),
    );
    await tester.pump();

    expect(
      find.text('Vérifier la prochaine étape — Atelier prise de parole'),
      findsOneWidget,
    );
    expect(find.text('Pourquoi maintenant'), findsNothing);
  });

  testWidgets('uncertain empty does not claim all clear', (tester) async {
    await PresentationHarness.pump(
      tester,
      child: const NowView(
        selection: NowSelection(
          situations: [],
          selectionState: 'partial',
          calmIsCurrent: false,
          state: MakoloSurfacePresentation(
            availability: MakoloAvailabilityCue.empty,
          ),
        ),
      ),
    );

    expect(find.text('Tout est en ordre. ✓'), findsNothing);
    expect(
      find.text('Impossible d’afficher votre situation pour le moment.'),
      findsOneWidget,
    );
  });

  testWidgets('offline calm snapshot does not claim all clear', (tester) async {
    await PresentationHarness.pump(
      tester,
      child: const NowView(
        selection: NowSelection(
          situations: [],
          selectionState: 'empty',
          actorAttentionState: 'calm',
          state: MakoloSurfacePresentation(
            availability: MakoloAvailabilityCue.empty,
            reachability: MakoloReachabilityCue.temporarilyUnavailable,
          ),
        ),
      ),
    );

    expect(find.text('Tout est en ordre. ✓'), findsNothing);
    expect(find.textContaining('Hors connexion'), findsNothing);
    expect(
      find.text('Impossible d’afficher votre situation pour le moment.'),
      findsOneWidget,
    );
  });

  testWidgets('NowScreen consumes the real sync scope', (tester) async {
    final value = StoredProjection(
      kind: 'personal.now',
      schemaVersion: 1,
      payload: const {
        'surface': 'now_me',
        'freshness': {'state': 'fresh'},
        'selection': {'state': 'ready'},
        'actor_attention_state': 'active',
        'items': [
          {
            'id': 'now:visa',
            'human_context': 'Visa Canada',
            'state': 'journey.step.action_required',
            'state_meaning': 'Une action compte maintenant.',
            'handoffs': [
              {'type': 'owner', 'target': 'journey', 'id': 'journey:visa'},
            ],
          },
        ],
        'continuation': null,
        'terminal': {'state': 'ok'},
      },
      receivedAt: DateTime.utc(2026, 10, 7, 12),
      freshUntil: DateTime.utc(2026, 10, 8),
    );

    await PresentationHarness.pump(
      tester,
      child: SyncStatusScope(
        status: const SyncStatus(state: SyncVisualState.offline),
        child: NowScreen(
          repository: _NowStreamRepository(
            projection: Stream.value(value),
            source: Stream.value(OwnerSourceState.unknown),
          ),
          now: () => DateTime.utc(2026, 10, 7, 14),
        ),
      ),
    );

    expect(find.text('Visa Canada'), findsOneWidget);
    expect(find.textContaining('Hors connexion'), findsNothing);
  });

  testWidgets('pending never renders confirmed', (tester) async {
    await PresentationHarness.pump(
      tester,
      child: NowView(
        selection: contentSelection(commit: MakoloCommitCue.pending),
      ),
    );

    expect(find.text('Confirmation en attente'), findsOneWidget);
    expect(find.text('Confirmé'), findsNothing);
  });

  testWidgets('compact N2 replaces field and back restores it', (tester) async {
    await PresentationHarness.pump(
      tester,
      child: NowView(selection: contentSelection()),
    );

    await tester.tap(find.text('Visa Canada'));
    await tester.pump();

    expect(find.text('Pourquoi maintenant'), findsOneWidget);
    expect(find.text('Aussi maintenant'), findsNothing);

    await tester.tap(find.text('Maintenant'));
    await tester.pump();

    expect(find.text('Aussi maintenant'), findsOneWidget);
  });

  testWidgets('G02 wide opens shared split only after a real selection', (
    tester,
  ) async {
    await PresentationHarness.pump(
      tester,
      viewport: const Size(1440, 900),
      child: NowView(selection: contentSelection()),
    );

    expect(find.byKey(const Key('makolo-adaptive-split-row')), findsNothing);

    await tester.tap(find.text('Visa Canada'));
    await tester.pump();

    expect(find.byKey(const Key('makolo-adaptive-split-row')), findsOneWidget);
    expect(find.text('Pourquoi maintenant'), findsOneWidget);
    expect(find.text('Aussi maintenant'), findsOneWidget);
  });

  testWidgets('shared Now breakpoint opens split at 960 but not below', (
    tester,
  ) async {
    for (final width in [920.0, 960.0, 1000.0]) {
      await PresentationHarness.pump(
        tester,
        viewport: Size(width, 800),
        child: NowView(
          key: ValueKey('now-breakpoint-$width'),
          selection: contentSelection(),
        ),
      );

      await tester.tap(find.text('Visa Canada').first);
      await tester.pump();

      final expected = width >= 960 ? findsOneWidget : findsNothing;
      expect(find.byKey(const Key('makolo-adaptive-split-row')), expected);
    }
  });

  testWidgets('critical text scale keeps content reachable', (tester) async {
    await PresentationHarness.pump(
      tester,
      textScale: 1.6,
      child: NowView(selection: contentSelection()),
    );

    expect(
      find.text('Votre certificat doit être transmis aujourd’hui.'),
      findsOneWidget,
    );
    expect(tester.takeException(), isNull);
  });

  testWidgets('owner CTA appears only when an executable handoff exists', (
    tester,
  ) async {
    StructuredDestination? opened;

    await PresentationHarness.pump(
      tester,
      child: NowView(
        selection: contentSelection(),
        onOpenOwner: (value) => opened = value,
      ),
    );

    expect(find.text('Ouvrir'), findsOneWidget);
    await tester.tap(find.text('Ouvrir'));
    await tester.pump();

    expect(opened?.id, 'visa');
  });

  test('owner handoff reuses native dossier and conversation routes', () {
    expect(
      NowScreen.ownerPathFor(
        const StructuredDestination(kind: 'dossier', id: 'dossier:1'),
      ),
      '/dossiers/dossier%3A1',
    );
    expect(
      NowScreen.ownerPathFor(
        const StructuredDestination(kind: 'conversation', id: 'thread:1'),
      ),
      '/conversations/thread%3A1',
    );
  });

  test('owner deep link accepts the opaque owner-prefixed id', () {
    expect(
      NowScreen.ownerPathFor(
        StructuredDestination(kind: 'journey', id: 'journey:visa-canada'),
      ),
      '/journeys/journey%3Avisa-canada',
    );
  });
}

class _NowStreamRepository extends PersonalRepository {
  _NowStreamRepository({required this.projection, required this.source})
    : super(_NeverUsedStore());

  final Stream<StoredProjection?> projection;
  final Stream<OwnerSourceState> source;

  @override
  Stream<StoredProjection?> watchNow() => projection;

  @override
  Stream<OwnerSourceState> watchNowSource() => source;
}

class _NeverUsedStore implements ProfileStore {
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}
