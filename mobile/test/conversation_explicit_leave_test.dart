import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/continuity/conversation_repository.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';
import 'package:makolo_mobile/repositories/draft_repository.dart';
import 'package:makolo_mobile/sync/outbox/outbox_repository.dart';

import 'dio_testing.dart';
import 'fakes.dart';

void main() {
  const session = AuthSession(
    accessToken: 'access',
    refreshToken: 'refresh',
    localSessionId: 'session-a',
    profileId: 'profile-a',
  );
  const joinedAt = '2026-12-30T11:00:00+00:00';
  late MakoloDatabase db;
  late ProfileStore store;
  late MemoryTokenStore tokens;
  late SyncEngine engine;
  late ConversationRepository repository;
  late int writes;
  late bool remains;
  late String receiptId;
  Future<MockResponse> Function(MockRequest)? reads;

  setUp(() async {
    db = MakoloDatabase.memory();
    await db.customSelect('SELECT 1').getSingle();
    store = ProfileStore(db, 'profile-a');
    tokens = MemoryTokenStore(session: session);
    writes = 0;
    remains = false;
    receiptId = 'participation-a';
    reads = null;
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        if (request.method == 'POST') {
          writes++;
          expect(request.url.path, '/api/v1/conversations/conv-1/entry/');
          expect(jsonDecode(request.body), {
            'action': 'leave',
            'participation_id': 'participation-a',
            'joined_at': joinedAt,
          });
          return MockResponse(
            jsonEncode({
              'id': receiptId,
              'status': 'left',
              'conversation_id': 'conv-1',
              'joined_at': joinedAt,
              'access_remaining': remains,
            }),
            200,
          );
        }
        if (reads != null) return reads!(request);
        // Owner acknowledged the action, but reads are unavailable.
        return const MockResponse('{}', 503);
      }).dio,
    );
    engine = SyncEngine(
      api: api,
      store: store,
      database: db,
      profileId: 'profile-a',
    );
    repository = ConversationRepository(
      database: db,
      store: store,
      profileId: 'profile-a',
      sync: engine,
      tokens: tokens,
    );
    await store.putProjection(
      kind: ConversationRepository.detailProjectionKind,
      resourceKey: 'conv-1',
      schemaVersion: 1,
      payload: {
        'id': 'conv-1',
        'members': {
          'self_participation': {
            'id': 'participation-a',
            'joined_at': joinedAt,
          },
        },
      },
    );
    await store.putProjection(
      kind: ConversationRepository.depthProjectionKind,
      resourceKey: 'conv-1',
      schemaVersion: 1,
      payload: {'results': []},
    );
    for (final kind in [
      ConversationRepository.listProjectionKind,
      ConversationRepository.archivedProjectionKind,
    ]) {
      await store.putProjection(
        kind: kind,
        schemaVersion: 1,
        payload: {
          'count': 2,
          'results': [
            {'id': 'conv-1'},
            {'id': 'another-conversation'},
          ],
        },
      );
    }
  });

  tearDown(() async {
    await repository.realtime?.dispose();
    await db.close();
  });

  Future<bool?> leave() => repository.conversationSelfEntry(
    conversationId: 'conv-1',
    action: 'leave',
    expectedParticipationId: 'participation-a',
    expectedJoinedAt: joinedAt,
    expectedSession: session,
  );

  test(
    'exact owner receipt removes stale access when owner reads fail',
    () async {
      expect(await leave(), false);
      expect(writes, 1);
      expect(await repository.readDetail('conv-1'), isNull);
      expect(await repository.readPointDepth('conv-1'), isNull);
      expect((await repository.readList())!.payload['results'], [
        {'id': 'another-conversation'},
      ]);
      expect((await repository.readArchived())!.payload['results'], [
        {'id': 'another-conversation'},
      ]);
    },
  );

  test('derived access preserves the list, not old Point details', () async {
    remains = true;
    expect(await leave(), true);
    expect(writes, 1);
    expect(await repository.readDetail('conv-1'), isNull);
    expect(await repository.readPointDepth('conv-1'), isNull);
    expect((await repository.readList())!.payload['count'], 2);
  });

  test('wrong ACK never authorizes a claimed withdrawal', () async {
    receiptId = 'other-participation';
    await expectLater(leave(), throwsFormatException);
    expect(writes, 1);
    expect(await repository.readDetail('conv-1'), isNotNull);
  });

  test(
    'new session of the same Profile does not borrow old confirmation',
    () async {
      await tokens.writeSession(session.copyWith(localSessionId: 'session-b'));
      await expectLater(leave(), throwsStateError);
      expect(writes, 0);
      expect(await repository.readDetail('conv-1'), isNotNull);
    },
  );

  Map<String, dynamic> row(String pointId, String id) => {
    'id': id,
    'point_id': pointId,
    'sequence': 1,
    'last_change_version': 1,
    'body': 'Local',
    'removed': false,
  };

  MockResponse pointPage(
    String pointId,
    String conversationId, {
    String id = 'fresh',
  }) => MockResponse(
    jsonEncode({
      'viewer_profile_id': 'profile-a',
      'point_id': pointId,
      'conversation_id': conversationId,
      'scope': 'owner-scope',
      'results': [row(pointId, id)],
    }),
    200,
  );

  test(
    'known and legacy Exchange caches remain bounded to withdrawn Conversation',
    () async {
      final entries = repository.exchangeStore;
      await entries.rememberOwnerContext('known', 'conv-1');
      await entries.rememberOwnerContext('other', 'another-conversation');
      for (final point in [
        'known',
        'other',
        'legacy-depth',
        'legacy-unknown',
      ]) {
        await entries.apply(point, [row(point, point)], nextVersion: 1);
      }
      await store.putProjection(
        kind: ConversationRepository.depthProjectionKind,
        resourceKey: 'conv-1',
        schemaVersion: 1,
        payload: {
          'results': [
            {
              'id': 'legacy-depth',
              'kind': 'exchange',
              'conversation_id': 'conv-1',
            },
            {
              'id': 'other',
              'kind': 'exchange',
              'conversation_id': 'another-conversation',
            },
          ],
        },
      );
      final drafts = DraftRepository(
        database: db,
        outbox: OutboxRepository(db, 'profile-a'),
        profileId: 'profile-a',
      );
      await drafts.saveLocal(
        draftId: 'conv:draft:profile-a:conv-1:exchange:known',
        owner: 'Conversations',
        resourceKind: 'conversation.compose.draft',
        resourceId: 'conv-1:exchange:known',
        payload: {'body': 'À conserver'},
      );
      final anotherProfile = ProfileStore(db, 'profile-b');
      await anotherProfile.putProjection(
        kind: 'conversation.exchange.entry',
        resourceKey: 'known:mine',
        schemaVersion: 1,
        payload: row('known', 'mine'),
      );
      expect(
        await entries.localContextUsable('conv-1', 'legacy-unknown'),
        true,
      );
      remains = true;
      expect(await leave(), true);
      expect(await entries.read('known'), isEmpty);
      expect(await entries.version('known'), 0);
      expect(await entries.read('legacy-depth'), isEmpty);
      expect(await entries.read('other'), hasLength(1));
      expect(
        await entries.read('legacy-unknown'),
        hasLength(1),
      ); // no invented association
      expect(
        (await drafts.read(
          owner: 'Conversations',
          resourceKind: 'conversation.compose.draft',
          resourceId: 'conv-1:exchange:known',
        ))?.payload['body'],
        'À conserver',
      );
      expect(
        await entries.localContextUsable('conv-1', 'legacy-unknown'),
        false,
      );
      expect(
        await entries.localContextUsable(
          'another-conversation',
          'legacy-unknown',
        ),
        true,
      );
      expect(
        await anotherProfile.readProjection(
          'conversation.exchange.entry',
          resourceKey: 'known:mine',
        ),
        isNotNull,
      );

      // Fresh association from the owner (e.g. retained derived right or re-entry)
      // replaces old unassociated cached content, never merges it.
      reads = (request) async => pointPage('legacy-unknown', 'conv-1');
      await repository.exchangeEntries(
        pointId: 'legacy-unknown',
        conversationId: 'conv-1',
      );
      expect(
        await entries.localContextUsable('conv-1', 'legacy-unknown'),
        true,
      );
      expect((await entries.read('legacy-unknown')).single['id'], 'fresh');
      expect(await entries.conversationOf('legacy-unknown'), 'conv-1');
    },
  );

  test(
    'late history and direct depth cannot repopulate a withdrawn Conversation',
    () async {
      final enteredHistory = Completer<void>();
      final enteredDepth = Completer<void>();
      final lateHistory = Completer<MockResponse>();
      final lateDepth = Completer<MockResponse>();
      reads = (request) async {
        if (request.url.path.endsWith('/points/p/entries/')) {
          enteredHistory.complete();
          return lateHistory.future;
        }
        if (request.url.path.endsWith('/conv-1/points/')) {
          enteredDepth.complete();
          return lateDepth.future;
        }
        return const MockResponse('{}', 503);
      };
      final history = repository.exchangeEntries(
        pointId: 'p',
        conversationId: 'conv-1',
      );
      final checkHistory = expectLater(history, throwsStateError);
      final depth = repository.pointDepth(conversationId: 'conv-1');
      final checkDepth = expectLater(depth, throwsStateError);
      await Future.wait([enteredHistory.future, enteredDepth.future]);
      remains = true;
      expect(await leave(), true);
      lateHistory.complete(pointPage('p', 'conv-1'));
      lateDepth.complete(
        MockResponse(
          jsonEncode({
            'results': [
              {'id': 'p', 'kind': 'exchange', 'conversation_id': 'conv-1'},
            ],
            'next_cursor': null,
            'section': 'history',
          }),
          200,
        ),
      );
      await Future.wait([checkHistory, checkDepth]);
      expect(await repository.exchangeStore.read('p'), isEmpty);
      expect(await repository.readPointDepth('conv-1'), isNull);
    },
  );

  test(
    'a returned mismatched Point owner context never populates its cache',
    () async {
      reads = (request) async => pointPage('point-a', 'other-conversation');
      await expectLater(
        repository.exchangeEntries(
          pointId: 'point-a',
          conversationId: 'conv-1',
        ),
        throwsFormatException,
      );
      expect(await repository.exchangeStore.conversationOf('point-a'), isNull);
      expect(await repository.exchangeStore.read('point-a'), isEmpty);
    },
  );

  test(
    'a Profile change during the read does not accept its old response',
    () async {
      final entered = Completer<void>();
      final response = Completer<MockResponse>();
      reads = (_) async {
        entered.complete();
        return response.future;
      };
      final pending = repository.exchangeEntries(
        pointId: 'point-a',
        conversationId: 'conv-1',
      );
      final rejected = expectLater(pending, throwsStateError);
      await entered.future;
      await tokens.writeSession(
        session.copyWith(profileId: 'profile-b', localSessionId: 'session-b'),
      );
      response.complete(pointPage('point-a', 'conv-1'));
      await rejected;
      expect(await repository.exchangeStore.read('point-a'), isEmpty);
      expect(await repository.exchangeStore.conversationOf('point-a'), isNull);
    },
  );

  test(
    'late Exchange delta is rejected before storing cursor or acknowledging it',
    () async {
      final entered = Completer<void>();
      final lateDelta = Completer<MockResponse>();
      reads = (request) async {
        if (request.url.path.endsWith('/points/delta/entries/sync/')) {
          entered.complete();
          return lateDelta.future;
        }
        return const MockResponse('{}', 503);
      };
      final pending = repository.refreshExchange(
        'delta',
        conversationId: 'conv-1',
      );
      final rejected = expectLater(pending, throwsStateError);
      await entered.future;
      remains = true;
      expect(await leave(), true);
      lateDelta.complete(
        MockResponse(
          jsonEncode({
            'viewer_profile_id': 'profile-a',
            'point_id': 'delta',
            'conversation_id': 'conv-1',
            'scope': 'owner-scope',
            'results': [row('delta', 'old')],
            'next_version': 1,
            'has_more': false,
          }),
          200,
        ),
      );
      await rejected;
      expect(await repository.exchangeStore.version('delta'), 0);
      expect(await repository.exchangeStore.read('delta'), isEmpty);
      expect(writes, 1);
    },
  );

  test(
    'delta coalescence shares only the same expected owner context',
    () async {
      var requests = 0;
      final bothEntered = Completer<void>();
      final response = Completer<MockResponse>();
      reads = (request) async {
        if (request.url.path.endsWith('/points/shared/entries/sync/')) {
          requests++;
          if (requests == 2) bothEntered.complete();
          return response.future;
        }
        if (request.url.path.endsWith('/points/shared/receipts/')) {
          return const MockResponse('{"entries":[]}', 200);
        }
        return const MockResponse('{}', 503);
      };
      final correct = repository.refreshExchange(
        'shared',
        conversationId: 'conv-1',
      );
      final duplicate = repository.refreshExchange(
        'shared',
        conversationId: 'conv-1',
      );
      final wrong = repository.refreshExchange(
        'shared',
        conversationId: 'other-conversation',
      );
      expect(identical(correct, duplicate), isTrue);
      expect(identical(correct, wrong), isFalse);
      final accepted = expectLater(correct, completes);
      final rejected = expectLater(wrong, throwsFormatException);
      // With the previous Point-only key this second transport never starts.
      await bothEntered.future.timeout(const Duration(seconds: 5));
      response.complete(
        MockResponse(
          jsonEncode({
            'viewer_profile_id': 'profile-a',
            'point_id': 'shared',
            'conversation_id': 'conv-1',
            'scope': 'owner-scope',
            'results': [],
            'next_version': 0,
            'has_more': false,
          }),
          200,
        ),
      );
      await Future.wait([accepted, rejected]);
      expect(requests, 2);
      expect(await repository.exchangeStore.conversationOf('shared'), 'conv-1');
      expect(await repository.exchangeStore.read('shared'), isEmpty);
    },
  );
}
