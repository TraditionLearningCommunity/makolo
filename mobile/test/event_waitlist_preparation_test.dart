import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/discovery/discovery_event_tickets_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

void main() {
  testWidgets(
    'owner waitlist: shows real session, joins exact minimum and rereads state',
    (tester) async {
      const session = AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-1',
      );
      final tokens = MemoryTokenStore(session: session);
      var joined = false;
      var posts = 0;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          expect(
            request.headers.entries.any(
              (entry) => entry.key.toLowerCase() == 'authorization',
            ),
            isTrue,
          );
          if (request.url.path == '/api/v1/events/discover/atelier/') {
            return MockResponse(
              jsonEncode({'id': 'event-1', 'title': 'Atelier'}),
              200,
            );
          }
          if (request.url.path == '/api/v1/events/atelier/ticket-types/') {
            return MockResponse(
              jsonEncode({
                'results': [
                  {
                    'id': 'ticket-1',
                    'name': 'Séance du matin',
                    'price': '0.00',
                    'currency': 'USD',
                    'occurrence': {
                      'id': 'occ-1',
                      'start_date': '2027-01-03',
                      'start_time': '09:00:00',
                      'timezone': 'Africa/Lubumbashi',
                    },
                    'min_per_order': 2,
                    'max_per_order': 2,
                    'is_on_sale': false,
                    'available_quantity': 0,
                    'waitlist_state': joined ? 'waiting' : 'available',
                  },
                  {
                    'id': 'ticket-2',
                    'name': 'Séance terminée',
                    'price': '10.00',
                    'currency': 'USD',
                    'is_on_sale': false,
                    'available_quantity': 0,
                    'waitlist_state': 'unavailable',
                  },
                ],
              }),
              200,
            );
          }
          expect(request.url.path, '/api/v1/tickets/waitlist/');
          expect(jsonDecode(request.body), {
            'ticket_type_id': 'ticket-1',
            'quantity': 2,
          });
          posts++;
          joined = true;
          return MockResponse(
            jsonEncode({
              'id': 'wait-1',
              'ticket_type': {'id': 'ticket-1'},
              'status': 'waiting',
            }),
            201,
          );
        }).dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        api: api,
      );
      await tester.pumpWidget(
        MaterialApp(
          home: DiscoveryEventTicketsScreen(
            runtime: runtime,
            eventSlug: 'atelier',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.textContaining('2027-01-03 · 09:00:00'), findsOneWidget);
      expect(find.text('Attendre 2 places'), findsOneWidget);
      expect(find.text('Attendre une place'), findsNothing);
      await tester.tap(find.text('Attendre 2 places'));
      await tester.pumpAndSettle();
      expect(posts, 1);
      expect(find.text('Sur liste d’attente'), findsOneWidget);
      expect(
        find.text('Inscription sur liste d’attente enregistrée.'),
        findsOneWidget,
      );
      expect(find.text('Attendre 2 places'), findsNothing);
    },
  );
}
