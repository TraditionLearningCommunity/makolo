import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/space/space_us_trust_facts.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

class _ActorStore implements ActorContextStore {
  ActorContext value = const PersonalActorContext();
  @override
  Future<ActorContext> readActorContext(String profileId) async => value;
  @override
  Future<void> writeActorContext(String profileId, ActorContext context) async {
    value = context;
  }

  @override
  Future<void> removeActorContext(String profileId) async {
    value = const PersonalActorContext();
  }
}

void main() {
  testWidgets(
    'Trust reads the exact operator route, not only public badges; refusal removes private observations',
    (tester) async {
      final actor = await ActorContextController.restore(
        profileId: 'p',
        store: _ActorStore(),
      );
      addTearDown(actor.dispose);
      final space = SpaceActorIdentity(id: 's', slug: 'atelier');
      await actor.selectSpace(space);
      const session = AuthSession(
        accessToken: 'a',
        refreshToken: 'r',
        profileId: 'p',
      );
      final tokens = MemoryTokenStore(session: session);
      const path = '/api/v1/trust/spaces/s/operator/';
      var deny = false;
      Completer<MockResponse>? pending;
      int requests = 0;
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        actorContext: actor,
        api: MakoloApiClient(
          baseUri: Uri.parse('https://makolo.invalid/'),
          tokenStore: tokens,
          dio: MockClient((request) async {
            requests++;
            expect(request.url.path, path);
            if (pending != null) return pending.future;
            if (deny) return const MockResponse('{}', 404);
            return MockResponse(
              jsonEncode({
                'subject': {'type': 'space', 'id': 's'},
                'links': {'self': path},
                'claims_coverage': {'has_more': true},
                'claims': [
                  {
                    'id': 'a',
                    'status': 'requested',
                    'claim_type': 'organization_identity',
                  },
                  {
                    'id': 'b',
                    'status': 'revoked',
                    'claim_type': 'contact',
                    'private_note': 'private note',
                  },
                ],
              }),
              200,
            );
          }).dio,
        ),
      );
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: Scaffold(
            body: SingleChildScrollView(
              child: SpaceUsTrustFacts(
                runtime: runtime,
                space: space,
                ownerPath: path,
                publicClaims: const [],
              ),
            ),
          ),
        ),
      );
      await tester.runAsync(() async {
        await Future<void>.delayed(const Duration(milliseconds: 80));
      });
      await tester.pumpAndSettle();
      expect(find.text('Décision : Demandée'), findsOneWidget);
      expect(find.text('Décision : Révoquée'), findsOneWidget);
      expect(
        find.textContaining('ne couvre pas nécessairement'),
        findsOneWidget,
      );
      expect(find.textContaining('private note'), findsNothing);
      deny = true;
      await tester.ensureVisible(find.text('Actualiser le suivi'));
      await tester.tap(find.text('Actualiser le suivi'));
      await tester.runAsync(() async {
        await Future<void>.delayed(const Duration(milliseconds: 80));
      });
      await tester.pumpAndSettle();
      expect(find.text('Décision : Demandée'), findsNothing);
      expect(
        find.textContaining('pas accessible avec vos droits'),
        findsOneWidget,
      );
      expect(requests, 2);
      deny = false;
      pending = Completer<MockResponse>();
      await tester.ensureVisible(find.text('Réessayer'));
      await tester.pumpAndSettle();
      await tester.runAsync(() async {
        await tester.tap(find.text('Réessayer'));
        await Future<void>.delayed(const Duration(milliseconds: 50));
      });
      for (var frame = 0; frame < 120 && requests < 3; frame++) {
        await tester.pump(const Duration(milliseconds: 16));
        await tester.runAsync(() async {
          await Future<void>.delayed(const Duration(milliseconds: 5));
        });
      }
      expect(requests, 3);
      await actor.selectSpace(SpaceActorIdentity(id: 'other', slug: 'autre'));
      pending.complete(
        MockResponse(
          jsonEncode({
            'subject': {'type': 'space', 'id': 's'},
            'links': {'self': path},
            'claims': [
              {'id': 'late', 'status': 'requested', 'claim_type': 'contact'},
            ],
          }),
          200,
        ),
      );
      await tester.runAsync(() async {
        await Future<void>.delayed(const Duration(milliseconds: 50));
      });
      await tester.pumpAndSettle();
      expect(find.text('Décision : Demandée'), findsNothing);
      expect(requests, 3);
    },
  );
}
