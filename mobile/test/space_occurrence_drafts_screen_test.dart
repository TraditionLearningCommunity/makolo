import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/space/space_occurrence_drafts_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

final actor = SpaceActorContext(
  space: SpaceActorIdentity(id: 'space-a', slug: 'atelier'),
);

class _ActorStore implements ActorContextStore {
  @override
  Future<ActorContext> readActorContext(String profileId) async => actor;
  @override
  Future<void> writeActorContext(
    String profileId,
    ActorContext context,
  ) async {}
  @override
  Future<void> removeActorContext(String profileId) async {}
}

void main() {
  testWidgets(
    'Education uses the same date draft owner with Session language',
    (tester) async {
      const session = AuthSession(
        accessToken: 'a',
        refreshToken: 'r',
        profileId: 'viewer',
      );
      final tokens = MemoryTokenStore(session: session);
      final controller = await ActorContextController.restore(
        profileId: 'viewer',
        store: _ActorStore(),
      );
      addTearDown(controller.dispose);
      int posts = 0;
      Map<String, dynamic>? row;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.method == 'GET') {
            return MockResponse(
              jsonEncode({
                'archetype': 'education',
                'activity': {'id': 'act', 'title': 'Programme'},
                'items': [?row],
                'has_more': false,
              }),
              200,
            );
          }
          posts++;
          final body = jsonDecode(request.body) as Map;
          expect(body['timing_kind'], 'date_only');
          expect(body.containsKey('status'), false);
          row = {
            'id': 'sess',
            'activity_id': 'act',
            'state': 'draft',
            'state_label': 'Brouillon',
            'timing_kind': 'date_only',
            'start_date': '2027-04-10',
            'editable': true,
          };
          return MockResponse(jsonEncode(row), 201);
        }).dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        actorContext: controller,
        recovery: SessionRecoveryController(),
        api: api,
      );
      await tester.pumpWidget(
        MaterialApp(
          home: SpaceOccurrenceDraftsScreen(
            runtime: runtime,
            actor: actor,
            activityId: 'act',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Aucune session préparée.'), findsOneWidget);
      await tester.tap(find.text('Préparer une session'));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.widgetWithText(TextField, 'Date de début (AAAA-MM-JJ)'),
        '2027-04-10',
      );
      final save = find.text('Enregistrer le brouillon');
      await tester.ensureVisible(save);
      await tester.tap(save);
      await tester.pumpAndSettle();
      expect(posts, 1);
      expect(find.text('Brouillon'), findsOneWidget);
    },
  );

  testWidgets(
    'date-only creation retries same reference after uncertain receipt, then clears upon actor switch',
    (tester) async {
      const session = AuthSession(
        accessToken: 'a',
        refreshToken: 'r',
        profileId: 'viewer',
      );
      final tokens = MemoryTokenStore(session: session);
      final controller = await ActorContextController.restore(
        profileId: 'viewer',
        store: _ActorStore(),
      );
      addTearDown(controller.dispose);
      String? ref;
      int posts = 0;
      Map<String, dynamic>? row;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          expect(
            request.url.path,
            '/api/v1/organizations/workspaces/atelier/work/activities/act/occurrences/',
          );
          expect(request.url.queryParameters['responsibility'], 'all');
          if (request.method == 'GET') {
            return MockResponse(
              jsonEncode({
                'activity': {'id': 'act', 'title': 'Projet'},
                'items': [?row],
                'has_more': false,
              }),
              200,
            );
          }
          expect(request.method, 'POST');
          final command = jsonDecode(request.body) as Map;
          expect(command['timing_kind'], 'date_only');
          expect(command['start_date'], '2027-03-09');
          expect(command.containsKey('start_time'), false);
          expect(command['creation_ref'], isA<String>());
          posts++;
          if (posts == 1) {
            ref = command['creation_ref'] as String;
            row = {
              'id': 'occ',
              'activity_id': 'act',
              'state_label': 'Brouillon',
              'timing_kind': 'date_only',
              'start_date': '2027-03-09',
              'editable': true,
            };
            return const MockResponse('{"detail":"unavailable"}', 500);
          }
          expect(command['creation_ref'], ref);
          return MockResponse(jsonEncode(row), 201);
        }).dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        actorContext: controller,
        recovery: SessionRecoveryController(),
        api: api,
      );
      await tester.pumpWidget(
        MaterialApp(
          home: SpaceOccurrenceDraftsScreen(
            runtime: runtime,
            actor: actor,
            activityId: 'act',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Aucune date préparée.'), findsOneWidget);
      await tester.tap(find.text('Préparer une date'));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.widgetWithText(TextField, 'Date de début (AAAA-MM-JJ)'),
        '2027-03-09',
      );
      final submit = find.text('Enregistrer le brouillon');
      await tester.ensureVisible(submit);
      await tester.tap(submit);
      await tester.pumpAndSettle();
      expect(posts, 1);
      expect(
        find.textContaining('Enregistrement non confirmé'),
        findsOneWidget,
      );
      await tester.ensureVisible(submit);
      await tester.tap(submit);
      await tester.pumpAndSettle();
      expect(posts, 2);
      expect(find.text('2027-03-09'), findsOneWidget);
      await controller.selectPersonal();
      await tester.pumpAndSettle();
      expect(find.text('2027-03-09'), findsNothing);
      expect(
        find.text('Espace ou responsabilité indisponible.'),
        findsOneWidget,
      );
    },
  );
}
