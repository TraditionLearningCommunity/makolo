import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/conversation_entry_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/continuity/conversation_exchange_sheet.dart';
import 'package:makolo_mobile/features/continuity/conversation_repository.dart';
import 'package:makolo_mobile/features/continuity/conversation_local_delivery.dart';
import 'package:makolo_mobile/repositories/draft_repository.dart';
import 'package:makolo_mobile/sync/outbox/outbox_repository.dart';
import 'package:makolo_mobile/network/api_error.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';

Map<String, dynamic> message(
  String id,
  int sequence,
  int version, {
  String body = 'Message reçu',
  bool removed = false,
}) => {
  'id': id,
  'entry_id': id,
  'point_id': 'point-a',
  'sequence': sequence,
  'last_change_version': version,
  'body': body,
  'removed': removed,
  'own': false,
  'edit_version': 1,
  'author': {'id': 'person-b', 'label': 'Personne B'},
  'created_at': '2026-11-12T10:00:00Z',
  'attachments': [],
  'mentions': [],
  'references': [],
  'reactions': [],
  'capabilities': {},
};

void main() {
  late MakoloDatabase database;
  late ProfileStore store;
  late ConversationEntryStore entries;
  setUp(() {
    database = MakoloDatabase.memory();
    store = ProfileStore(database, 'profile-a');
    entries = ConversationEntryStore(database, store, 'profile-a');
  });
  tearDown(() async {
    await database.close();
  });

  ConversationRepository repository(
    Future<MockResponse> Function(MockRequest) handler, {
    bool withDelivery = false,
  }) {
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
      dio: MockClient(handler).dio,
    );
    final sync = SyncEngine(
      api: api,
      store: store,
      database: database,
      profileId: 'profile-a',
    );
    final repo = ConversationRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
      sync: sync,
    );
    if (withDelivery) {
      final outbox = OutboxRepository(database, 'profile-a');
      repo.delivery = ConversationLocalDelivery(
        database: database,
        drafts: DraftRepository(
          database: database,
          outbox: outbox,
          profileId: 'profile-a',
        ),
        outbox: outbox,
        tokens: tokens,
        api: api,
        profileId: 'profile-a',
        refreshDetail: (_, _) async {},
        mediaMime: (_, _) => 'application/octet-stream',
      );
    }
    return repo;
  }

  test(
    'local projection and watermark survive repository reconstruction',
    () async {
      await entries.apply('point-a', [message('one', 1, 1)], nextVersion: 1);
      final reconstructed = ConversationEntryStore(
        database,
        ProfileStore(database, 'profile-a'),
        'profile-a',
      );
      expect((await reconstructed.read('point-a')).single['id'], 'one');
      expect(await reconstructed.version('point-a'), 1);
    },
  );

  test('delta page and watermark commit atomically; malformed later row rolls back', () async {
    await expectLater(
      entries.apply('point-a', [
        message('one', 1, 1),
        {'id': 'malformed'},
      ], nextVersion: 2),
      throwsFormatException,
    );
    expect(await entries.read('point-a'), isEmpty);
    expect(await entries.version('point-a'), 0);
  });

  test(
    'historical acquisition cannot overwrite a newer edit or tombstone',
    () async {
      await entries.apply('point-a', [
        message('one', 1, 8, body: '', removed: true),
      ], nextVersion: 8);
      await entries.apply('point-a', [
        message('one', 1, 1, body: 'Ancien texte privé'),
      ]);
      final row = (await entries.read('point-a')).single;
      expect(row['removed'], true);
      expect(row['body'], '');
    },
  );

  test('same server identity reconciles without duplicated bubbles', () async {
    final row = message('one', 1, 1)..['client_reference'] = 'stable-intent';
    await entries.apply('point-a', [row], nextVersion: 1);
    await entries.apply('point-a', [row], nextVersion: 1);
    expect(await entries.read('point-a'), hasLength(1));
  });

  test('Profile caches and revocation never touch another Profile', () async {
    final other = ConversationEntryStore(
      database,
      ProfileStore(database, 'profile-b'),
      'profile-b',
    );
    await entries.apply('point-a', [message('one', 1, 1)], nextVersion: 1);
    expect(await other.read('point-a'), isEmpty);
    await other.apply('point-a', [message('two', 2, 2)], nextVersion: 2);
    await entries.revoke('point-a');
    expect(await entries.read('point-a'), isEmpty);
    expect((await other.read('point-a')).single['id'], 'two');
  });

  test(
    'reconnection drains all delta pages before advancing to stream head',
    () async {
      final requested = <int>[];
      final repo = repository((request) async {
        if (request.url.path.endsWith('/receipts/')) {
          return const MockResponse('{"entries":[]}', 200);
        }
        final after = int.parse(request.url.queryParameters['after_version']!);
        requested.add(after);
        return MockResponse(
          jsonEncode({
            'viewer_profile_id': 'profile-a',
            'point_id': 'point-a',
            'scope': 'scope-a',
            'stream_version': 2,
            'results': [
              message(after == 0 ? 'one' : 'two', after + 1, after + 1),
            ],
            'next_version': after + 1,
            'has_more': after == 0,
          }),
          200,
        );
      });
      await repo.refreshExchange('point-a');
      expect(requested, [0, 1]);
      expect(await entries.version('point-a'), 2);
      expect(await entries.read('point-a'), hasLength(2));
    },
  );

  test('revocation purges local messages instead of rendering stale private history', () async {
    await entries.apply('point-a', [message('one', 1, 1)], nextVersion: 1);
    final repo = repository(
      (_) async => const MockResponse('{"detail":"inaccessible"}', 403),
    );
    await expectLater(
      repo.refreshExchange('point-a'),
      throwsA(isA<MakoloApiError>()),
    );
    expect(await entries.read('point-a'), isEmpty);
  });

  test(
    'new Profile response cannot be persisted in the old Profile store',
    () async {
      final repo = repository(
        (_) async => MockResponse(
          jsonEncode({
            'viewer_profile_id': 'profile-b',
            'point_id': 'point-a',
            'scope': 'scope-b',
            'results': [message('private-b', 1, 1)],
            'next_version': 1,
            'has_more': false,
          }),
          200,
        ),
      );
      await expectLater(repo.refreshExchange('point-a'), throwsFormatException);
      expect(await entries.read('point-a'), isEmpty);
    },
  );

  test('remote search paginates through the owner and context navigation preserves its target', () async {
    final cursors = <String?>[];
    final repo = repository((request) async {
      if (request.url.path.endsWith('/search/')) {
        final cursor = request.url.queryParameters['cursor'];
        cursors.add(cursor);
        return MockResponse(
          jsonEncode({
            'viewer_profile_id': 'profile-a',
            'point_id': 'point-a',
            'scope': 'scope-a',
            'results': [
              message(
                cursor == null ? 'two' : 'one',
                cursor == null ? 2 : 1,
                cursor == null ? 2 : 1,
              ),
            ],
            'next_cursor': cursor == null ? 2 : null,
          }),
          200,
        );
      }
      return MockResponse(
        jsonEncode({
          'viewer_profile_id': 'profile-a',
          'point_id': 'point-a',
          'scope': 'scope-a',
          'target_id': 'one',
          'results': [message('one', 1, 1)],
          'before_sequence': 1,
          'has_more': false,
        }),
        200,
      );
    });
    final first = await repo.searchExchange('point-a', 'Message');
    await repo.searchExchange(
      'point-a',
      'Message',
      cursor: first['next_cursor'].toString(),
    );
    expect(cursors, [null, '2']);
    final context = await repo.locateExchangeEntry('point-a', 'one');
    expect(context['target_id'], 'one');
    expect((await entries.read('point-a')).single['id'], 'one');
  });

  test(
    'local search retains useful results when remote acquisition fails',
    () async {
      await entries.apply('point-a', [
        message('one', 1, 1, body: 'Rendez-vous confirmé'),
      ], nextVersion: 1);
      final repo = repository(
        (_) async => const MockResponse('{"detail":"unavailable"}', 503),
      );
      expect(await entries.search('point-a', 'Rendez-vous'), hasLength(1));
      await expectLater(
        repo.searchExchange('point-a', 'Rendez-vous'),
        throwsA(isA<MakoloApiError>()),
      );
      expect(await entries.search('point-a', 'Rendez-vous'), hasLength(1));
    },
  );

  test(
    'a visible later bubble cannot acknowledge earlier unseen messages',
    () async {
      await entries.apply('point-a', [
        message('one', 1, 1),
        message('two', 2, 2),
      ], nextVersion: 2);
      var posted = false;
      final repo = repository((request) async {
        if (request.data != null) posted = true;
        return const MockResponse(
          '{"read_sequence":0,"delivered_sequence":2,"entries":[]}',
          200,
        );
      });
      await repo.markVisibleExchangeRead('point-a', {'two'});
      expect(posted, false);
    },
  );

  testWidgets(
    'CONV-31/32: @ queries the authorized Point, inserts the selected identity and ignores stale results',
    (tester) async {
      final queries = <String>[];
      final stale = Completer<MockResponse>();
      final contextPending = Completer<MockResponse>();
      final repo = repository((request) async {
        if (request.url.path.endsWith('/mentions/')) {
          final query = request.url.queryParameters['q']!;
          queries.add(query);
          if (query == 'An') return stale.future;
          if (query == 'Contexte') return contextPending.future;
          return MockResponse(
            jsonEncode({
              'results': [
                {'id': 'a-1', 'label': 'Maya Ilunga', 'handle': '@maya-1'},
                {'id': 'a-2', 'label': 'Maya Ilunga', 'handle': '@maya-2'},
              ],
            }),
            200,
          );
        }
        if (request.url.path.endsWith('/receipts/')) {
          return const MockResponse('{"entries":[]}', 200);
        }
        return const MockResponse(
          '{"viewer_profile_id":"profile-a","point_id":"point-a","scope":"scope-a","stream_version":0,"results":[],"next_version":0,"has_more":false}',
          200,
        );
      }, withDelivery: true);
      Widget sheet({String? representedSpace}) => MaterialApp(
        home: ConversationExchangeSheet(
          repository: repo,
          conversationId: 'conversation-a',
          pointId: 'point-a',
          title: 'Discussion',
          canRespond: true,
          representedSpaceId: representedSpace,
          capabilities: const {},
          onPublished: (_) {},
        ),
      );
      await tester.pumpWidget(sheet());
      await tester.pumpAndSettle();
      final input = find.byKey(const Key('conversation-exchange-input'));
      await tester.enterText(input, 'contact@example.org');
      await tester.pump(const Duration(milliseconds: 400));
      expect(queries, isEmpty);
      await tester.enterText(input, 'Bonjour @An');
      await tester.pump(const Duration(milliseconds: 400));
      await tester.enterText(input, 'Bonjour @Maya');
      await tester.pump(const Duration(milliseconds: 400));
      await tester.pump();
      expect(queries, ['An', 'Maya']);
      expect(find.text('@maya-1'), findsOneWidget);
      expect(find.text('@maya-2'), findsOneWidget);
      stale.complete(
        const MockResponse(
          '{"results":[{"id":"old","label":"Ancienne réponse"}]}',
          200,
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Ancienne réponse'), findsNothing);
      await tester.tap(find.text('@maya-2'));
      await tester.pumpAndSettle();
      expect(
        tester.widget<TextField>(input).controller!.text,
        'Bonjour @Maya Ilunga ',
      );
      expect(find.byType(InputChip), findsOneWidget);
      expect(find.text('@Maya Ilunga'), findsOneWidget);
      expect(find.text('@maya-1'), findsNothing);
      final draft = await repo.delivery!.readDraft(
        conversationId: 'conversation-a',
        kind: 'exchange:point-a',
      );
      expect(draft!['mention_profile_ids'], ['a-2']);
      expect(draft['mention_labels'], {'a-2': 'Maya Ilunga'});
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
      await tester.pumpWidget(sheet());
      await tester.pumpAndSettle();
      expect(
        tester.widget<TextField>(input).controller!.text,
        'Bonjour @Maya Ilunga ',
      );
      expect(find.text('@Maya Ilunga'), findsOneWidget);
      await tester.enterText(input, 'Bonjour @Contexte');
      await tester.pump(const Duration(milliseconds: 400));
      expect(queries.last, 'Contexte');
      await tester.pumpWidget(sheet(representedSpace: 'space-a'));
      contextPending.complete(
        const MockResponse(
          '{"results":[{"id":"prior-actor","label":"Ancien contexte"}]}',
          200,
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Ancien contexte'), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      await repo.realtime?.dispose();
      await tester.pump(const Duration(milliseconds: 1));
    },
  );

  testWidgets(
    'CONV-34/35: search is a dedicated result mode, no technical success banner',
    (tester) async {
      await entries.apply('point-a', [
        message('one', 1, 1, body: 'Message pour le projet'),
        message('two', 2, 2, body: 'Autre message indépendant'),
      ], nextVersion: 2);
      final located = <String>[];
      final repo = repository((request) async {
        if (request.url.path.endsWith('/entries/one/')) {
          located.add(request.url.path);
          return MockResponse(
            jsonEncode({
              'viewer_profile_id': 'profile-a',
              'point_id': 'point-a',
              'scope': 'scope-a',
              'target_id': 'one',
              'results': [
                message('one', 1, 1, body: 'Message pour le projet'),
                message('two', 2, 2, body: 'Autre message indépendant'),
              ],
              'before_sequence': 1,
              'has_more': false,
            }),
            200,
          );
        }
        if (request.url.path.endsWith('/search/')) {
          return MockResponse(
            jsonEncode({
              'viewer_profile_id': 'profile-a',
              'point_id': 'point-a',
              'scope': 'scope-a',
              'results': [message('one', 1, 1, body: 'Message pour le projet')],
              'next_cursor': null,
            }),
            200,
          );
        }
        if (request.url.path.endsWith('/receipts/')) {
          return const MockResponse('{"entries":[]}', 200);
        }
        return MockResponse(
          jsonEncode({
            'viewer_profile_id': 'profile-a',
            'point_id': 'point-a',
            'scope': 'scope-a',
            'stream_version': 2,
            'results': [
              message('one', 1, 1, body: 'Message pour le projet'),
              message('two', 2, 2, body: 'Autre message indépendant'),
            ],
            'next_version': 2,
            'has_more': false,
          }),
          200,
        );
      });
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationExchangeSheet(
            repository: repo,
            conversationId: 'conversation-a',
            pointId: 'point-a',
            title: 'Discussion',
            canRespond: false,
            capabilities: const {},
            onPublished: (_) {},
          ),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));
      expect(find.text('Autre message indépendant'), findsOneWidget);
      await tester.enterText(find.byType(TextField), 'pour');
      await tester.pump(const Duration(milliseconds: 350));
      await tester.pump(const Duration(milliseconds: 100));
      expect(find.text('Message pour le projet'), findsOneWidget);
      expect(find.text('Autre message indépendant'), findsNothing);
      expect(find.text('Résultats actualisés'), findsNothing);
      await tester.enterText(find.byType(TextField), '');
      await tester.pump();
      expect(find.text('Autre message indépendant'), findsOneWidget);
      await tester.enterText(find.byType(TextField), 'pour');
      await tester.pump(const Duration(milliseconds: 350));
      await tester.pump(const Duration(milliseconds: 100));
      await tester.tap(find.text('Message pour le projet'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));
      expect(located, ['/api/v1/conversations/entries/one/']);
      expect(find.text('Autre message indépendant'), findsOneWidget);
      expect(find.text('Message pour le projet'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
      await repo.realtime?.dispose();
      await tester.pump(const Duration(milliseconds: 1));
    },
  );

  testWidgets(
    'offline screen renders useful Drift messages with no refresh skeleton',
    (tester) async {
      await entries.apply('point-a', [message('one', 1, 1)], nextVersion: 1);
      final repo = ConversationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
      );
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationExchangeSheet(
            repository: repo,
            conversationId: 'conversation-a',
            pointId: 'point-a',
            title: 'Discussion',
            canRespond: false,
            capabilities: const {},
            onPublished: (_) {},
          ),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));
      expect(find.text('Message reçu'), findsOneWidget);
      expect(find.byType(CircularProgressIndicator), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      // Drift closes its query subscriptions on a zero-duration timer.
      await tester.pump(const Duration(milliseconds: 1));
    },
  );
}
