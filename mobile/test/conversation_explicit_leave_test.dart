import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/continuity/conversation_repository.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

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

  setUp(() async {
    db = MakoloDatabase.memory();
    await db.customSelect('SELECT 1').getSingle();
    store = ProfileStore(db, 'profile-a');
    tokens = MemoryTokenStore(session: session);
    writes = 0;
    remains = false;
    receiptId = 'participation-a';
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
}
