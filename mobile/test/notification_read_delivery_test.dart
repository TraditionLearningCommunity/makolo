import 'dart:convert';

import 'package:drift/drift.dart' show Value;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/network/api_error.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/notifications/notification_repository.dart';
import 'package:makolo_mobile/notifications/notification_screens.dart';
import 'package:makolo_mobile/sync/outbox/outbox_processor.dart';
import 'package:makolo_mobile/sync/outbox/outbox_repository.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';

const notificationId = '10000000-0000-4000-8000-000000000001';
const unseenId = '10000000-0000-4000-8000-000000000002';
const journeyId = '20000000-0000-4000-8000-000000000001';
const ownerReadAt = '2026-12-28T14:15:00Z';
const owner = AuthSession(
  accessToken: 'owner-token',
  refreshToken: 'refresh',
  profileId: 'owner',
);
const other = AuthSession(
  accessToken: 'other-token',
  refreshToken: 'refresh-other',
  profileId: 'other',
);

class Fixture {
  Fixture(this.db, Future<MockResponse> Function(MockRequest) handler) {
    tokens = MemoryTokenStore(session: owner);
    store = ProfileStore(db, 'owner');
    api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient(handler).dio,
    );
    sync = SyncEngine(api: api, store: store, database: db, profileId: 'owner');
    outbox = OutboxRepository(db, 'owner');
    rebuild();
  }

  final MakoloDatabase db;
  late final MemoryTokenStore tokens;
  late final ProfileStore store;
  late final MakoloApiClient api;
  late final SyncEngine sync;
  late final OutboxRepository outbox;
  late NotificationRepository repository;
  late NotificationReadDelivery delivery;
  late OutboxProcessor processor;

  void rebuild() {
    repository = NotificationRepository(
      database: db,
      store: store,
      profileId: 'owner',
      sync: sync,
    );
    delivery = NotificationReadDelivery(
      repository: repository,
      outbox: outbox,
      tokens: tokens,
      api: api,
    );
    repository.readDelivery = delivery;
    processor = OutboxProcessor(
      repository: outbox,
      handlers: {NotificationReadDelivery.operationKind: delivery.handle},
      expectedOwners: {
        NotificationReadDelivery.operationKind: NotificationReadDelivery.owner,
      },
      expectedReplayPolicies: {
        NotificationReadDelivery.operationKind: ReplayPolicy.safe,
      },
      canDispatch: (op) async =>
          (await tokens.readSession())?.profileId == op.profileId,
    );
  }

  Future<void> cache() async {
    for (final unread in [false, true]) {
      await store.putProjection(
        kind: unread
            ? NotificationRepository.unreadProjectionKind
            : NotificationRepository.listProjectionKind,
        schemaVersion: 1,
        payload: {
          'count': 2,
          'total_count': 2,
          'unread_count': 2,
          'next': null,
          'results': [
            {
              'id': notificationId,
              'title': 'Votre démarche',
              'message': 'Consultez la suite.',
              'is_read': false,
              'navigation': {
                'schema_version': 1,
                'target': 'journey',
                'resource': {'kind': 'journey', 'id': journeyId},
              },
            },
            {'id': unseenId, 'title': 'Autre notification', 'is_read': false},
          ],
        },
      );
    }
  }

  Future<Map> row(String id) async =>
      ((await repository.readList())!.payload['results'] as List)
          .cast<Map>()
          .singleWhere((row) => row['id'] == id);

  Future<List<OutboxOperation>> operations() =>
      db.select(db.outboxOperations).get();
}

MockResponse receipt(String id) => MockResponse(
  jsonEncode({'id': id, 'is_read': true, 'read_at': ownerReadAt}),
  200,
);

void main() {
  testWidgets(
    'opening the notification offline preserves an exact intent and opens its destination',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final f = Fixture(
        db,
        (_) async => const MockResponse('{"detail":"Offline"}', 503),
      );
      addTearDown(f.api.close);
      await f.cache();
      String? opened;
      bool intentDurableAtNavigation = false;
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: NotificationInboxScreen(
            repository: f.repository,
            onOpenDestination: (path) async {
              intentDurableAtNavigation =
                  (await f.operations()).single.resourceId == notificationId;
              opened = path;
            },
          ),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.text('Votre démarche'));
      await tester.pumpAndSettle();
      expect(opened, '/journeys/$journeyId');
      expect(intentDurableAtNavigation, isTrue);
      final ops = await f.operations();
      expect(ops.single.resourceId, notificationId);
      expect(ops.single.state, OutboxState.queued.wireValue);
      expect((await f.row(notificationId))['is_read'], isFalse);
      expect((await f.row(unseenId))['is_read'], isFalse);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    },
  );

  test('transport error, process reconstruction, exact receipt and separate unseen notification', () async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    var offline = true;
    final posts = <MockRequest>[];
    final f = Fixture(db, (request) async {
      posts.add(request);
      if (offline) return const MockResponse('{"detail":"Offline"}', 503);
      return receipt(notificationId);
    });
    addTearDown(f.api.close);
    await f.cache();
    await f.repository.markRead(notificationId);
    await f.repository.markRead(notificationId);
    await f.processor.run();
    expect(posts, hasLength(1));
    expect((await f.operations()).single.state, OutboxState.failed.wireValue);
    expect((await f.row(notificationId))['is_read'], false);
    // Explicitly advance the test-only durable retry deadline.
    await (db.update(db.outboxOperations)).write(
      OutboxOperationsCompanion(
        nextRetryAt: Value(
          DateTime.now().toUtc().subtract(const Duration(seconds: 1)),
        ),
      ),
    );
    f.rebuild();
    offline = false;
    await f.processor.run();
    expect(posts, hasLength(2));
    expect(
      posts.every(
        (r) => r.url.path == '/api/v1/notifications/$notificationId/read/',
      ),
      true,
    );
    expect(
      (await f.operations()).single.state,
      OutboxState.confirmed.wireValue,
    );
    expect((await f.row(notificationId))['is_read'], true);
    expect((await f.row(notificationId))['read_at'], ownerReadAt);
    expect((await f.row(unseenId))['is_read'], false);
    expect(
      (await f.repository.readList(onlyUnread: true))!.payload['unread_count'],
      1,
    );
    expect(
      (await f.repository.readList(onlyUnread: true))!.payload['results'],
      hasLength(1),
    );
    await f.processor.run();
    expect(posts, hasLength(2));
  });

  test('foreign active Profile never dispatches, return to original Profile permits exact replay', () async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final posts = <MockRequest>[];
    final f = Fixture(db, (request) async {
      posts.add(request);
      return receipt(notificationId);
    });
    addTearDown(f.api.close);
    await f.cache();
    await f.repository.markRead(notificationId);
    await f.tokens.writeSession(other);
    await f.processor.run();
    expect(posts, isEmpty);
    expect(
      (await f.operations()).single.state,
      OutboxState.awaitingConfirmation.wireValue,
    );
    expect((await f.row(notificationId))['is_read'], false);
    await f.tokens.writeSession(owner);
    // Same recovery guard used by SyncLifecycle after successful owner refresh.
    await f.outbox.releaseAuthenticatedReplayables();
    await f.processor.run();
    expect(posts, hasLength(1));
    expect(posts.single.headers['Authorization'], 'Bearer owner-token');
    expect(
      (await f.operations()).single.state,
      OutboxState.confirmed.wireValue,
    );
  });

  test('owner 404 is terminal and does not make unread locally read', () async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    var calls = 0;
    final f = Fixture(db, (_) async {
      calls++;
      return const MockResponse('{"detail":"Not found"}', 404);
    });
    addTearDown(f.api.close);
    await f.cache();
    await f.repository.markRead(notificationId);
    await f.processor.run();
    await f.repository.markRead(notificationId);
    await f.processor.run();
    expect(calls, 1);
    expect((await f.operations()).single.state, OutboxState.conflict.wireValue);
    expect((await f.row(notificationId))['is_read'], false);
  });

  test('wrong owner receipt never establishes a read', () async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final f = Fixture(db, (_) async => receipt(unseenId));
    addTearDown(f.api.close);
    await f.cache();
    await f.repository.markRead(notificationId);
    await f.processor.run();
    expect((await f.operations()).single.state, OutboxState.failed.wireValue);
    expect((await f.row(notificationId))['is_read'], false);
    expect((await f.row(unseenId))['is_read'], false);
  });
  test('Profile-bound POST rechecks session at transport boundary', () async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    var calls = 0;
    final f = Fixture(db, (request) async {
      calls++;
      return receipt(notificationId);
    });
    addTearDown(f.api.close);
    await f.tokens.writeSession(other);
    await expectLater(
      f.api.postForProfile(
        'api/v1/notifications/$notificationId/read/',
        expectedProfileId: 'owner',
      ),
      throwsA(isA<MakoloRequestCancelled>()),
    );
    await expectLater(
      f.repository.markAllRead(),
      throwsA(isA<MakoloRequestCancelled>()),
    );
    expect(calls, 0);
  });
}
