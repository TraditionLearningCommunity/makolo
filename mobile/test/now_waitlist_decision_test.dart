import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/now/now_action_controller.dart';
import 'package:makolo_mobile/navigation/destination.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/presentation/contracts/now_presentation.dart';

import 'dio_testing.dart';
import 'fakes.dart';

void main() {
  const entryId = '11111111-2222-4333-8444-555555555555';
  const orderId = 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee';
  const owner = StructuredDestination(kind: 'waitlist', id: entryId);
  const action = NowBusinessActionPresentation(
    capability: 'accept',
    label: 'Accepter',
    href: '/api/v1/tickets/waitlist/$entryId/accept/',
    interactionDepth: NowInteractionDepth.directNow,
    confirmationRequired: true,
  );
  const situation = NowSituationPresentation(
    identity: 'now:waitlist',
    reference: owner,
    ownerDestination: owner,
    humanContext: 'Liste d’attente',
    meaning: 'Une place proposée',
    emphasis: NowPresentationEmphasis.primary,
    businessActions: [action],
  );
  for (final verdict in ['pending', 'foreign', 'cancelled']) {
    testWidgets(
      'Waitlist $verdict owner result controls exact order continuation',
      (tester) async {
        var calls = 0;
        final api = MakoloApiClient(
          baseUri: Uri.parse('https://makolo.invalid/'),
          tokenStore: MemoryTokenStore(
            session: const AuthSession(
              accessToken: 'access',
              refreshToken: 'refresh',
              profileId: 'profile-1',
            ),
          ),
          dio: MockClient((request) async {
            calls++;
            expect(request.method, 'POST');
            expect(
              request.url.path,
              '/api/v1/tickets/waitlist/$entryId/accept/',
            );
            return MockResponse(
              jsonEncode({
                'id': orderId,
                'waitlist_entry_id': verdict == 'foreign' ? orderId : entryId,
                'status': verdict == 'cancelled' ? 'cancelled' : 'pending',
              }),
              200,
            );
          }).dio,
        );
        addTearDown(api.close);
        final router = GoRouter(
          routes: [
            GoRoute(
              path: '/',
              builder: (_, _) => Scaffold(
                body: NowActionGroup(situation: situation, api: api),
              ),
            ),
            GoRoute(
              path: '/tickets/orders/:id',
              builder: (_, state) => Scaffold(
                body: Text('Commande ${state.pathParameters['id']}'),
              ),
            ),
          ],
        );
        addTearDown(router.dispose);
        await tester.pumpWidget(MaterialApp.router(routerConfig: router));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Accepter'));
        await tester.pumpAndSettle();
        expect(calls, 0);
        await tester.tap(find.text('Confirmer'));
        await tester.pumpAndSettle();
        expect(calls, 1);
        if (verdict == 'pending') {
          expect(find.text('Commande $orderId'), findsOneWidget);
        } else {
          expect(find.text('Commande $orderId'), findsNothing);
          expect(find.textContaining('Décision non confirmée'), findsOneWidget);
        }
      },
    );
  }
}
