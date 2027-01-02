import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

import 'package:makolo_mobile/features/now/now_action_controller.dart';
import 'package:makolo_mobile/features/now/now_proposal_decision.dart';
import 'package:makolo_mobile/navigation/destination.dart';
import 'package:makolo_mobile/presentation/contracts/now_presentation.dart';

void main() {
  const id = '11111111-2222-4333-8444-555555555555';
  const owner = StructuredDestination(kind: 'recognition_redemption', id: id);
  const situation = NowSituationPresentation(
    identity: 'now:r',
    reference: owner,
    ownerDestination: owner,
    humanContext: 'Reconnaissance',
    meaning: 'Votre décision',
    emphasis: NowPresentationEmphasis.primary,
  );
  testWidgets(
    'NOW-R39: focused proposal decision presents its fresh owner meaning before accepting',
    (tester) async {
      const proposal = StructuredDestination(kind: 'action_proposal', id: id);
      const item = NowSituationPresentation(
        identity: 'proposal',
        reference: proposal,
        ownerDestination: proposal,
        humanContext: 'Ancien aperçu',
        meaning: 'Réponse attendue.',
        emphasis: NowPresentationEmphasis.primary,
      );
      const action = NowBusinessActionPresentation(
        capability: 'respond',
        label: 'Répondre',
        href: '/api/v1/social/action-proposals/$id/respond/',
        interactionDepth: NowInteractionDepth.focused,
      );
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'a',
          refreshToken: 'r',
          profileId: 'profile-a',
          localSessionId: 'lineage-a',
        ),
      );
      var posts = 0;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.method == 'POST') {
            posts++;
            return MockResponse(
              jsonEncode({
                'identity': {'kind': 'action_proposal', 'id': id},
                'state': 'accepted',
                'acting_context': {
                  'kind': 'profile',
                  'id': 'profile-a',
                  'explicit': false,
                },
              }),
              200,
            );
          }
          return MockResponse(
            jsonEncode({
              'identity': {'kind': 'action_proposal', 'id': id},
              'state': 'pending',
              'need': {'id': 'need-a'},
              'acting_context': {
                'kind': 'profile',
                'id': 'profile-a',
                'explicit': false,
              },
              'capabilities': ['respond'],
              'links': {
                'respond': '/api/v1/social/action-proposals/$id/respond/',
              },
              'decision_review': {
                'title': 'Atelier mardi',
                'description': 'Conditions du besoin',
                'message': 'Proposition précise',
                'sender_label': 'Maya Ilunga',
                'match_label': 'Collaborer',
                'effect': {
                  'kind': 'proposal_response',
                  'accept_label': 'Votre accord sera enregistré.',
                  'decline_label': 'Votre refus sera enregistré.',
                },
              },
            }),
            200,
          );
        }).dio,
      );
      addTearDown(api.close);
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: NowProposalDecision(
              situation: item,
              action: action,
              api: api,
              tokens: tokens,
              profileId: 'profile-a',
              scopeActive: () => true,
            ),
          ),
        ),
      );
      await tester.tap(find.text('Répondre'));
      await tester.pump(const Duration(milliseconds: 300));
      expect(find.text('Atelier mardi'), findsOneWidget);
      expect(find.text('Maya Ilunga'), findsOneWidget);
      expect(find.text('Conditions du besoin'), findsOneWidget);
      expect(find.text('Proposition précise'), findsOneWidget);
      expect(posts, 0);
      await tester.tap(find.text('Annuler'));
      await tester.pumpAndSettle();
    },
  );

  testWidgets(
    'NOW-R39/41: changes to owner review, loss of permission or scope never silently dispatch; confirmed Space receipt refreshes',
    (tester) async {
      const proposal = StructuredDestination(kind: 'action_proposal', id: id);
      const item = NowSituationPresentation(
        identity: 'proposal',
        reference: proposal,
        ownerDestination: proposal,
        humanContext: 'Aperçu',
        meaning: 'Réponse attendue.',
        emphasis: NowPresentationEmphasis.primary,
      );
      const action = NowBusinessActionPresentation(
        capability: 'respond',
        label: 'Répondre',
        href: '/api/v1/social/action-proposals/$id/respond/',
        interactionDepth: NowInteractionDepth.focused,
      );
      const spaceId = 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee';
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'a',
          refreshToken: 'r',
          profileId: 'profile-a',
          localSessionId: 'lineage-a',
        ),
      );
      var active = true, revoked = false, wrongAck = false;
      var sender = 'Maya Ilunga';
      var acceptLabel = 'Participation contextuelle.';
      var posts = 0, reads = 0, refreshed = 0;
      Map<String, dynamic>? sent;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.method == 'POST') {
            posts++;
            sent = Map<String, dynamic>.from(request.data as Map);
            return MockResponse(
              jsonEncode({
                'identity': {
                  'kind': 'action_proposal',
                  'id': wrongAck ? 'autre' : id,
                },
                'need': {'id': 'need-a'},
                'state': sent!['status'],
                'acting_context': {
                  'kind': 'space',
                  'id': spaceId,
                  'name': 'Atelier',
                  'explicit': true,
                },
              }),
              200,
            );
          }
          reads++;
          if (revoked) {
            return const MockResponse('{"detail":"inaccessible"}', 404);
          }
          return MockResponse(
            jsonEncode({
              'identity': {'kind': 'action_proposal', 'id': id},
              'state': 'pending',
              'need': {'id': 'need-a'},
              'acting_context': {
                'kind': 'space',
                'id': spaceId,
                'name': 'Atelier',
                'explicit': true,
              },
              'capabilities': ['respond'],
              'links': {
                'respond': '/api/v1/social/action-proposals/$id/respond/',
              },
              'decision_review': {
                'title': 'Atelier mardi',
                'description': 'Conditions',
                'message': 'Proposition',
                'sender_label': sender,
                'match_label': 'Collaborer',
                'effect': {
                  'kind': 'activity_involvement',
                  'function_kind': 'speaker',
                  'function_label': 'Intervenant',
                  'visibility': 'context',
                  'accept_label': acceptLabel,
                  'decline_label': 'Refus enregistré.',
                },
              },
            }),
            200,
          );
        }).dio,
      );
      addTearDown(api.close);
      Future<void> open() async {
        await tester.tap(find.text('Répondre'));
        await tester.pumpAndSettle();
        expect(find.text('Réponse au nom de Atelier'), findsOneWidget);
      }

      Future<void> accept() async {
        await tester.tap(find.text('Accepter'));
        await tester.pumpAndSettle();
      }

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: NowProposalDecision(
              situation: item,
              action: action,
              api: api,
              tokens: tokens,
              profileId: 'profile-a',
              scopeActive: () => active,
              onRefresh: () async {
                refreshed++;
              },
            ),
          ),
        ),
      );
      await open();
      sender = 'Autre proposant';
      await accept();
      expect(posts, 0);
      expect(find.textContaining('La proposition a changé'), findsOneWidget);
      await open();
      expect(find.text('Autre proposant'), findsOneWidget);
      acceptLabel = 'Participation publique.';
      await accept();
      expect(posts, 0);
      expect(find.textContaining('La proposition a changé'), findsOneWidget);
      await open();
      expect(find.text('Participation publique.'), findsOneWidget);
      await tokens.writeSession(
        const AuthSession(
          accessToken: 'new',
          refreshToken: 'new-refresh',
          profileId: 'profile-a',
          localSessionId: 'lineage-new',
        ),
      );
      await accept();
      expect(posts, 0);
      await open();
      revoked = true;
      await accept();
      expect(posts, 0);
      revoked = false;
      await open();
      active = false;
      await accept();
      expect(posts, 0);
      active = true;
      // Trigger a rebuild for the now-current authorized context.
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: NowProposalDecision(
              situation: item,
              action: action,
              api: api,
              tokens: tokens,
              profileId: 'profile-a',
              scopeActive: () => active,
              onRefresh: () async {
                refreshed++;
              },
            ),
          ),
        ),
      );
      await open();
      wrongAck = true;
      await accept();
      expect(posts, 1);
      expect(refreshed, 0);
      expect(find.text('Réponse confirmée.'), findsNothing);
      expect(
        find.textContaining('La décision n’a pas été confirmée'),
        findsOneWidget,
      );
      await open(); // Fresh owner read is required before a new human decision.
      wrongAck = false;
      await accept();
      expect(posts, 2);
      expect(sent, {'status': 'accepted', 'acting_space_id': spaceId});
      expect(refreshed, 1);
      expect(find.text('Réponse confirmée.'), findsOneWidget);
      expect(reads, greaterThan(5));
    },
  );

  test('proposal focus does not infer authority from an arbitrary URL', () {
    const proposal = StructuredDestination(kind: 'action_proposal', id: id);
    const item = NowSituationPresentation(
      identity: 'now:proposal',
      reference: proposal,
      ownerDestination: proposal,
      humanContext: 'Proposition',
      meaning: 'Une réponse est demandée.',
      emphasis: NowPresentationEmphasis.primary,
    );
    const accepted = NowBusinessActionPresentation(
      capability: 'respond',
      label: 'Répondre',
      href: '/api/v1/social/action-proposals/$id/respond/',
      interactionDepth: NowInteractionDepth.focused,
    );
    const invalid = NowBusinessActionPresentation(
      capability: 'respond',
      label: 'Répondre',
      href: 'https://other.invalid/decision',
      interactionDepth: NowInteractionDepth.focused,
    );
    expect(
      NowProposalDecision.authorizedPath(item, accepted),
      'api/v1/social/action-proposals/$id/respond/',
    );
    expect(NowProposalDecision.authorizedPath(item, invalid), isNull);
  });

  test(
    'existing ticket owner APIs are callable only for the matching resource',
    () {
      for (final entry in [
        ('waitlist', 'accept', 'api/v1/tickets/waitlist/'),
        ('waitlist', 'leave', 'api/v1/tickets/waitlist/'),
        ('ticket_transfer', 'accept', 'api/v1/tickets/transfers/'),
        ('ticket_transfer', 'decline', 'api/v1/tickets/transfers/'),
      ]) {
        final scopedOwner = StructuredDestination(kind: entry.$1, id: id);
        final item = NowSituationPresentation(
          identity: 'now:${entry.$1}',
          reference: scopedOwner,
          ownerDestination: scopedOwner,
          humanContext: 'Décision',
          meaning: 'Une réponse est requise.',
          emphasis: NowPresentationEmphasis.primary,
        );
        final action = NowBusinessActionPresentation(
          capability: entry.$2,
          label: 'Confirmer',
          href: '/${entry.$3}$id/${entry.$2}/',
          interactionDepth: NowInteractionDepth.directNow,
          confirmationRequired: true,
        );
        expect(
          NowOwnerAction.authorizedPath(item, action),
          '${entry.$3}$id/${entry.$2}/',
        );
      }
    },
  );

  test('owner-issued direct decision is the only callable action', () {
    const allowed = NowBusinessActionPresentation(
      capability: 'accept',
      label: 'Accepter',
      href: '/api/v1/recognition/redemptions/$id/accept/',
      interactionDepth: NowInteractionDepth.directNow,
      confirmationRequired: true,
    );
    expect(
      NowOwnerAction.authorizedPath(situation, allowed),
      'api/v1/recognition/redemptions/$id/accept/',
    );
    const unconfirmed = NowBusinessActionPresentation(
      capability: 'accept',
      label: 'Accepter',
      href: '/api/v1/recognition/redemptions/$id/accept/',
      interactionDepth: NowInteractionDepth.directNow,
    );
    expect(NowOwnerAction.authorizedPath(situation, unconfirmed), isNull);
    const wrong = NowBusinessActionPresentation(
      capability: 'accept',
      label: 'Accepter',
      href: '/api/v1/recognition/redemptions/$id/decline/',
      interactionDepth: NowInteractionDepth.directNow,
      confirmationRequired: true,
    );
    expect(NowOwnerAction.authorizedPath(situation, wrong), isNull);
  });
}
