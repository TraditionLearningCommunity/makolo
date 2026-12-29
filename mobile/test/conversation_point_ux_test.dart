import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/continuity/conversation_repository.dart';
import 'package:makolo_mobile/features/continuity/conversation_composer.dart';
import 'package:makolo_mobile/features/continuity/conversation_screens.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

void main() {
  late MakoloDatabase database;
  late ProfileStore store;

  setUp(() async {
    database = MakoloDatabase.memory();
    store = ProfileStore(database, 'profile-a');
    await database.customSelect('SELECT 1').getSingle();
  });
  tearDown(() async => database.close());

  PresentationHarness.testWithLocalStorage(
    'composer enables and disables send as text changes',
    (tester) async {
      final repository = ConversationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
      );
      await PresentationHarness.pump(
        tester,
        child: ConversationComposer(
          repository: repository,
          conversationId: 'conversation-1',
          capabilities: const {'text_mode': 'information'},
          onPublished: (_) {},
        ),
      );
      final send = find.byKey(const Key('conversation-compose-send'));
      final text = find.byKey(const Key('conversation-compose-text'));
      expect(tester.widget<IconButton>(send).onPressed, isNull);
      await tester.enterText(text, 'Bonjour');
      await tester.pump();
      expect(tester.widget<IconButton>(send).onPressed, isNotNull);
      await tester.enterText(text, ' ');
      await tester.pump();
      expect(tester.widget<IconButton>(send).onPressed, isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'a confirmed long reply wraps on a narrow screen',
    (tester) async {
      final repository = ConversationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
      );
      final reply = List.filled(20, 'Une réponse détaillée.').join(' ');
      await tester.runAsync(
        () => store.putProjection(
          kind: ConversationRepository.detailProjectionKind,
          resourceKey: 'conversation-1',
          schemaVersion: 1,
          payload: {
            'id': 'conversation-1',
            'title': 'Préparation',
            'context': {'kind': 'activity', 'label': 'Atelier'},
            'timeline': [
              {
                'id': 'question-1',
                'title': 'Que faut-il apporter ?',
                'kind': 'question',
                'response_mode': 'free_text',
                'lifecycle': 'open',
                'published_at': '2026-12-10T10:00:00Z',
                'my_response': {
                  'value': reply,
                  'submitted_at': '2026-12-10T11:00:00Z',
                },
                'timeline_compact': true,
              },
            ],
            'points': [],
            'essential': [],
            'composer': {'can_create': false, 'media_kinds': []},
          },
        ),
      );
      await PresentationHarness.pump(
        tester,
        viewport: const Size(320, 800),
        child: ConversationDetailScreen(
          id: 'conversation-1',
          repository: repository,
        ),
      );
      expect(find.text('Réponse enregistrée : $reply'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'a poll uses full-row choices and contextual Point actions',
    (tester) async {
      final sends = <Map<String, dynamic>>[];
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'access',
          refreshToken: 'refresh',
          profileId: 'profile-a',
        ),
      );
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.url.path == '/api/v1/conversations/conversation-1/') {
            final point = <String, dynamic>{
              'id': 'poll-1',
              'title': 'Quelle priorité ?',
              'kind': 'poll',
              'response_mode': 'single_choice',
              'lifecycle': 'open',
              'can_respond': true,
              'response_window_open': true,
              'can_resolve': true,
              'can_close_responses': true,
              'options': [
                {'id': 'option-a', 'label': 'Sécurité'},
                {'id': 'option-b', 'label': 'Organisation'},
              ],
              'poll_results': {'response_count': 0, 'counts': {}},
            };
            return MockResponse(
              jsonEncode({
                'id': 'conversation-1',
                'title': 'Préparation',
                'context': {'kind': 'activity', 'label': 'Atelier'},
                'points': [point],
                // The modern owner projection always sends its chronology.
                'timeline': [
                  {...point, 'section': 'timeline'},
                ],
                'timeline_next_cursor': null,
                'essential': [],
                'composer': {'can_create': false, 'media_kinds': []},
              }),
              200,
            );
          }
          if (request.url.path ==
              '/api/v1/conversations/points/poll-1/respond/') {
            sends.add(Map<String, dynamic>.from(request.data as Map));
            return const MockResponse(
              '{"point_id":"poll-1","id":"response-1","status":"active"}',
              200,
            );
          }
          if (request.url.path == '/api/v1/conversations/') {
            return const MockResponse('{"count":0,"results":[]}', 200);
          }
          throw StateError('Unexpected request ${request.url}');
        }).dio,
      );
      final repository = ConversationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
        sync: SyncEngine(
          api: api,
          database: database,
          store: store,
          profileId: 'profile-a',
        ),
      );
      await tester.runAsync(() => repository.refreshDetail('conversation-1'));
      await PresentationHarness.pump(
        tester,
        viewport: const Size(360, 800),
        child: ConversationDetailScreen(
          id: 'conversation-1',
          repository: repository,
        ),
      );
      expect(
        find.byKey(const Key('conversation-poll-choice-option-a')),
        findsOneWidget,
      );
      expect(find.text('Choisir'), findsNothing);
      expect(find.text('0 sélection(s)'), findsNothing);
      expect(find.text('Gérer ce Point'), findsNothing);

      await tester.tap(
        find.byKey(const Key('conversation-point-management-poll-1')),
      );
      await tester.pumpAndSettle();
      expect(find.text('Clore les réponses'), findsOneWidget);
      expect(find.text('Consigner le résultat'), findsOneWidget);
      await tester.tapAt(const Offset(12, 300));
      await tester.pumpAndSettle();

      await tester.ensureVisible(
        find.byKey(const Key('conversation-poll-choice-option-a')),
      );
      await tester.tap(
        find.byKey(const Key('conversation-poll-choice-option-a')),
      );
      await tester.pumpAndSettle();
      expect(sends.length, 1);
      expect(sends.single['value'], 'option-a');
      expect(tester.takeException(), isNull);
    },
  );
  PresentationHarness.testWithLocalStorage(
    'a free-text Question is answered inside the fil without a dialog',
    (tester) async {
      final sends = <Map<String, dynamic>>[];
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'access',
          refreshToken: 'refresh',
          profileId: 'profile-a',
        ),
      );
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.url.path == '/api/v1/conversations/conversation-1/') {
            final point = <String, dynamic>{
              'id': 'question-1',
              'title': 'Que faut-il apporter ?',
              'kind': 'question',
              'response_mode': 'free_text',
              'lifecycle': 'open',
              'can_respond': true,
              'response_window_open': true,
            };
            return MockResponse(
              jsonEncode({
                'id': 'conversation-1',
                'title': 'Préparation',
                'context': {'kind': 'activity', 'label': 'Atelier'},
                'points': [point],
                // The modern owner projection always sends its chronology.
                'timeline': [
                  {...point, 'section': 'timeline'},
                ],
                'timeline_next_cursor': null,
                'essential': [],
                'composer': {'can_create': false, 'media_kinds': []},
              }),
              200,
            );
          }
          if (request.url.path ==
              '/api/v1/conversations/points/question-1/respond/') {
            sends.add(Map<String, dynamic>.from(request.data as Map));
            return const MockResponse(
              '{"point_id":"question-1","id":"response-1","status":"active"}',
              200,
            );
          }
          if (request.url.path == '/api/v1/conversations/') {
            return const MockResponse('{"count":0,"results":[]}', 200);
          }
          throw StateError('Unexpected request ${request.url}');
        }).dio,
      );
      final repository = ConversationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
        sync: SyncEngine(
          api: api,
          database: database,
          store: store,
          profileId: 'profile-a',
        ),
      );
      await tester.runAsync(() => repository.refreshDetail('conversation-1'));
      await PresentationHarness.pump(
        tester,
        viewport: const Size(360, 800),
        child: ConversationDetailScreen(
          id: 'conversation-1',
          repository: repository,
        ),
      );
      final answer = find.byKey(
        const Key('conversation-inline-answer-question-1'),
      );
      expect(answer, findsOneWidget);
      expect(find.byType(AlertDialog), findsNothing);
      await tester.enterText(answer, 'Un micro et une rallonge');
      // A real user taps after the onChanged-triggered frame has enabled Send.
      await tester.pump();
      final submit = find.byKey(
        const Key('conversation-inline-submit-question-1'),
      );
      await tester.ensureVisible(submit);
      expect(tester.widget<FilledButton>(submit).onPressed, isNotNull);
      await tester.tap(submit);
      await tester.pumpAndSettle();
      expect(sends, hasLength(1));
      expect(sends.single['value'], 'Un micro et une rallonge');
      expect(tester.takeException(), isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'legacy local Point without owner-authorized action remains read-only',
    (tester) async {
      final repository = ConversationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
      );
      await tester.runAsync(
        () => store.putProjection(
          kind: ConversationRepository.detailProjectionKind,
          resourceKey: 'conversation-legacy',
          schemaVersion: 1,
          payload: {
            'id': 'conversation-legacy',
            'title': 'Ancienne conversation',
            'points': [
              {
                'id': 'legacy-question',
                'title': 'Ancienne question à consulter',
                'kind': 'question',
                'response_mode': 'free_text',
                'lifecycle': 'open',
                'section': 'elsewhere',
              },
            ],
            'essential': [],
            'composer': {'can_create': false, 'media_kinds': []},
          },
        ),
      );
      await PresentationHarness.pump(
        tester,
        viewport: const Size(360, 800),
        child: ConversationDetailScreen(
          id: 'conversation-legacy',
          repository: repository,
        ),
      );
      expect(find.text('Ancienne question à consulter'), findsOneWidget);
      expect(
        find.byKey(const Key('conversation-inline-answer-legacy-question')),
        findsNothing,
      );
      expect(
        find.byKey(const Key('conversation-inline-submit-legacy-question')),
        findsNothing,
      );
      expect(
        find.byKey(const Key('conversation-point-management-legacy-question')),
        findsNothing,
      );
      expect(tester.takeException(), isNull);
    },
  );
}
