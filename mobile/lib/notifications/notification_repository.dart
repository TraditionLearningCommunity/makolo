import 'dart:async';
import 'dart:convert';

import '../auth/token_store.dart';
import '../data/local/makolo_database.dart';
import '../network/api_error.dart';
import '../network/makolo_api_client.dart';
import '../sync/outbox/outbox_processor.dart';
import '../sync/outbox/outbox_repository.dart';
import '../data/local/profile_store.dart';
import '../sync/freshness.dart';
import '../sync/owner_source_state.dart';
import '../sync/sync_engine.dart';
import '../sync/sync_source.dart';

class NotificationRepository {
  NotificationRepository({
    required this.database,
    required this.store,
    required this.profileId,
    required this.sync,
  }) {
    if (profileId.trim().isEmpty ||
        store.profileId != profileId ||
        !identical(store.database, database) ||
        (sync != null &&
            (sync!.profileId != profileId ||
                !identical(sync!.database, database)))) {
      throw ArgumentError(
        'Notifications must reuse the authenticated Profile store and sync',
      );
    }
  }

  static const listProjectionKind = 'notification.list';
  static const unreadProjectionKind = 'notification.unread';
  static const preferencesProjectionKind = 'notification.preferences';
  static const listFreshness = FreshnessPolicy(
    id: 'notification-list-contextual',
    refreshRecommendedAfter: Duration(minutes: 10),
    usableButOldAfter: Duration(days: 2),
  );
  static const preferencesFreshness = FreshnessPolicy(
    id: 'notification-preferences-contextual',
    refreshRecommendedAfter: Duration(hours: 6),
    usableButOldAfter: Duration(days: 7),
  );

  final MakoloDatabase database;
  final ProfileStore store;
  final String profileId;
  final SyncEngine? sync;
  bool _loadingMore = false;
  NotificationReadDelivery? readDelivery;

  SyncSourceDefinition listSource({bool onlyUnread = false}) =>
      SyncSourceDefinition(
        sourceKey: onlyUnread ? 'notifications-unread' : 'notifications',
        owner: 'Notifications',
        path: onlyUnread
            ? 'api/v1/notifications/?filter=unread'
            : 'api/v1/notifications/',
        projectionKind: onlyUnread ? unreadProjectionKind : listProjectionKind,
        category: SyncSourceCategory.collection,
        freshnessPolicy: listFreshness,
        parser: (response) {
          final payload = response.jsonObject();
          if (payload['results'] is! List || payload['count'] is! num) {
            throw const FormatException(
              'Expected Notifications owner collection contract.',
            );
          }
          return AcquiredProjection(
            schemaVersion: 1,
            payload: jsonDecode(jsonEncode(payload)) as Map<String, dynamic>,
          );
        },
        applier: applyProjectionSnapshot,
      );

  SyncSourceDefinition preferencesSource() => SyncSourceDefinition(
    sourceKey: 'notification-preferences',
    owner: 'Notifications',
    path: 'api/v1/accounts/notification-preferences/',
    projectionKind: preferencesProjectionKind,
    category: SyncSourceCategory.keyedDetail,
    freshnessPolicy: preferencesFreshness,
    parser: (response) => AcquiredProjection(
      schemaVersion: 1,
      payload:
          jsonDecode(jsonEncode(response.jsonObject())) as Map<String, dynamic>,
    ),
    applier: applyProjectionSnapshot,
  );

  Stream<StoredProjection?> watchList({bool onlyUnread = false}) => store
      .watchProjection(onlyUnread ? unreadProjectionKind : listProjectionKind);

  Future<StoredProjection?> readList({bool onlyUnread = false}) => store
      .readProjection(onlyUnread ? unreadProjectionKind : listProjectionKind);

  Stream<StoredProjection?> watchPreferences() =>
      store.watchProjection(preferencesProjectionKind);

  Future<StoredProjection?> readPreferences() =>
      store.readProjection(preferencesProjectionKind);

  Stream<OwnerSourceState> watchListSource({bool onlyUnread = false}) =>
      watchOwnerSourceState(
        database: database,
        profileId: profileId,
        sourceKey: onlyUnread ? 'notifications-unread' : 'notifications',
      );

  Future<OwnerSourceState> readListSource({bool onlyUnread = false}) =>
      readOwnerSourceState(
        database: database,
        profileId: profileId,
        sourceKey: onlyUnread ? 'notifications-unread' : 'notifications',
      );

  Future<void> refreshList({bool onlyUnread = false}) async {
    final engine = sync;
    if (engine == null) {
      throw StateError('Remote Notifications owner is not configured.');
    }
    await engine.pullSource(listSource(onlyUnread: onlyUnread));
  }

  Future<void> refreshPreferences() async {
    final engine = sync;
    if (engine == null) {
      throw StateError('Remote notification preferences are not configured.');
    }
    await engine.pullSource(preferencesSource());
  }

  /// Continue a previously acquired list without using a server URL as a transport target.
  /// Only an owner-issued cursor on the same API path is accepted.
  Future<bool> loadMore({bool onlyUnread = false}) async {
    if (_loadingMore) return false;
    final engine = sync;
    if (engine == null) {
      throw StateError('Remote Notifications owner is not configured.');
    }
    final original = await readList(onlyUnread: onlyUnread);
    final continuation = original?.payload['next'];
    if (continuation is! String || continuation.isEmpty) return false;
    final uri = Uri.tryParse(continuation);
    if (uri == null ||
        uri.path != '/api/v1/notifications/' ||
        !uri.queryParameters.containsKey('cursor') ||
        uri.queryParameters.keys.any(
          (key) => key != 'cursor' && key != 'filter',
        ) ||
        (onlyUnread && uri.queryParameters['filter'] != 'unread') ||
        (!onlyUnread && uri.queryParameters.containsKey('filter'))) {
      throw const FormatException('Invalid Notifications continuation.');
    }
    final cursor = uri.queryParameters['cursor'];
    if (cursor == null || cursor.isEmpty) {
      throw const FormatException('Missing Notifications cursor.');
    }

    _loadingMore = true;
    try {
      final answer = await engine.api.get(
        'api/v1/notifications/?cursor=${Uri.encodeQueryComponent(cursor)}'
        '${onlyUnread ? '&filter=unread' : ''}',
      );
      final page = answer.jsonObject();
      if (page['results'] is! List || page['count'] is! num) {
        throw const FormatException('Invalid Notifications page.');
      }
      final current = await readList(onlyUnread: onlyUnread);
      if (current == null ||
          current.payload['next'] != continuation ||
          !current.receivedAt.isAtSameMomentAs(original!.receivedAt)) {
        return false; // A refresh or read mutation won the race.
      }
      final existing = current.payload['results'];
      if (existing is! List) {
        throw const FormatException('Invalid cached Notifications page.');
      }
      final known = <String>{};
      final merged = <Object?>[];
      for (final row in [...existing, ...(page['results'] as List)]) {
        if (row is! Map || row['id'] == null) continue;
        if (known.add(row['id'].toString())) merged.add(row);
      }
      await store.putProjection(
        kind: onlyUnread ? unreadProjectionKind : listProjectionKind,
        schemaVersion: current.schemaVersion,
        payload: {...current.payload, ...page, 'results': merged},
        sourceGeneratedAt: current.sourceGeneratedAt,
        sourceUpdatedAt: current.sourceUpdatedAt,
        freshnessPolicyId: listFreshness.id,
      );
      return true;
    } finally {
      _loadingMore = false;
    }
  }

  Future<void> _reflectRead({
    String? id,
    String? ownerReadAt,
  }) => database.transaction(() async {
    // For a keyed receipt use the exact owner date, not the device clock.
    final now = ownerReadAt ?? DateTime.now().toUtc().toIso8601String();
    for (final onlyUnread in [false, true]) {
      if ((await readListSource(onlyUnread: onlyUnread)).invalidated) continue;
      final kind = onlyUnread ? unreadProjectionKind : listProjectionKind;
      final current = await store.readProjection(kind);
      final rows = current?.payload['results'];
      if (current == null || rows is! List) continue;
      var changed = 0;
      final nextRows = <Object?>[];
      for (final value in rows) {
        if (value is! Map || (id != null && value['id']?.toString() != id)) {
          nextRows.add(value);
          continue;
        }
        if (value['is_read'] == true) {
          if (!onlyUnread) nextRows.add(value);
          continue;
        }
        changed++;
        if (!onlyUnread) {
          nextRows.add({...value, 'is_read': true, 'read_at': now});
        }
      }
      final unread = current.payload['unread_count'];
      final count = current.payload['count'];
      await store.putProjection(
        kind: kind,
        schemaVersion: current.schemaVersion,
        payload: {
          ...current.payload,
          'results': nextRows,
          if (id == null) 'unread_count': 0,
          if (id != null && unread is num)
            'unread_count': (unread.toInt() - changed).clamp(0, 1 << 30),
          if (onlyUnread && id == null) 'count': 0,
          if (onlyUnread && id == null) 'next': null,
          if (onlyUnread && id != null && count is num)
            'count': (count.toInt() - changed).clamp(0, 1 << 30),
        },
        sourceGeneratedAt: current.sourceGeneratedAt,
        sourceUpdatedAt: current.sourceUpdatedAt,
        freshnessPolicyId: listFreshness.id,
      );
    }
  });

  Future<void> markRead(String id) async {
    final delivery = readDelivery;
    if (delivery != null) {
      await delivery.enqueue(id);
      return;
    }
    final engine = sync;
    if (engine == null) {
      throw StateError(
        'Une connexion est nécessaire pour marquer cette notification comme lue.',
      );
    }
    final answer = await engine.api.postForProfile(
      'api/v1/notifications/${Uri.encodeComponent(id)}/read/',
      expectedProfileId: profileId,
    );
    await _reflectOwnerRead(id, answer);
  }

  Future<bool> _hasKnownUnread(String id) async {
    for (final onlyUnread in [false, true]) {
      if ((await readListSource(onlyUnread: onlyUnread)).invalidated) continue;
      final rows = (await readList(onlyUnread: onlyUnread))?.payload['results'];
      if (rows is! List) continue;
      if (rows.any(
        (row) =>
            row is Map &&
            row['id']?.toString() == id &&
            row['is_read'] == false,
      )) {
        return true;
      }
    }
    return false;
  }

  Future<void> _reflectOwnerRead(String id, ApiResponse response) async {
    final receipt = response.jsonObject();
    final readAt = receipt['read_at'];
    if (receipt['id']?.toString() != id ||
        receipt['is_read'] != true ||
        readAt is! String ||
        DateTime.tryParse(readAt) == null) {
      throw const FormatException('Invalid Notifications owner read receipt');
    }
    await _reflectRead(id: id, ownerReadAt: readAt);
  }

  Future<void> markAllRead() async {
    final engine = sync;
    if (engine == null) {
      throw StateError(
        'Une connexion est nécessaire pour marquer les notifications comme lues.',
      );
    }
    await engine.api.postForProfile(
      'api/v1/notifications/read-all/',
      expectedProfileId: profileId,
    );
    await _reflectRead();
  }

  Future<void> updatePreferences(Map<String, dynamic> changes) async {
    final engine = sync;
    if (engine == null) {
      throw StateError(
        'Une connexion est nécessaire pour modifier ces préférences.',
      );
    }
    await engine.api.patch(
      'api/v1/accounts/notification-preferences/',
      body: changes,
      expectedProfileId: profileId,
    );
    await refreshPreferences();
  }
}

/// A read intent targets exactly one owner-issued Notification identity.
/// Unlike read-all, its meaning cannot expand to future unseen notifications.
/// Pending intent never changes the cached unread fact before owner receipt.
class NotificationReadDelivery {
  NotificationReadDelivery({
    required this.repository,
    required this.outbox,
    required this.tokens,
    required this.api,
  }) {
    if (outbox.profileId != repository.profileId ||
        !identical(outbox.database, repository.database)) {
      throw ArgumentError(
        'Notification read delivery must reuse the Profile outbox',
      );
    }
  }

  static const operationKind = 'notifications.mark_read';
  static const owner = 'Notifications';
  static const resourceKind = 'notification';
  static final _idShape = RegExp(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$',
  );

  final NotificationRepository repository;
  final OutboxRepository outbox;
  final TokenStore tokens;
  final MakoloApiClient api;
  Future<void> Function()? requestDispatch;

  Future<bool> _hasSession() async =>
      (await tokens.readSession())?.profileId == repository.profileId &&
      repository.sync?.isActive != false;

  Future<void> enqueue(String id) async {
    if (!_idShape.hasMatch(id) ||
        !await _hasSession() ||
        !await repository._hasKnownUnread(id)) {
      throw StateError('Notification read is not available in this Profile');
    }
    final device = await tokens.deviceInstanceId();
    if (!await _hasSession()) throw const MakoloRequestCancelled();
    // A specific notification can transition to read only once. Reopening
    // it while offline must not multiply intents or retry a terminal refusal.
    final intent = 'notification-read:$id';
    await outbox.enqueue(
      operationId: '$device:${repository.profileId}:$intent',
      deviceInstanceId: device,
      operationKind: operationKind,
      owner: owner,
      resourceKind: resourceKind,
      resourceId: id,
      payload: {'notification_id': id},
      intentId: intent,
      replayPolicy: ReplayPolicy.safe,
    );
    final dispatch = requestDispatch;
    if (dispatch != null) {
      unawaited(
        dispatch().catchError((Object _) {
          // Intent is durable, owner receipt is not yet established.
        }),
      );
    }
  }

  Future<OutboxResolution> handle(OutboxOperation operation) async {
    if (operation.profileId != repository.profileId ||
        operation.owner != owner ||
        operation.operationKind != operationKind ||
        operation.resourceKind != resourceKind ||
        operation.replayPolicy != ReplayPolicy.safe.wireValue) {
      return OutboxResolution.conflict;
    }
    final id = operation.resourceId;
    final payload = jsonDecode(operation.payloadJson);
    if (id == null ||
        !_idShape.hasMatch(id) ||
        payload is! Map ||
        payload.length != 1 ||
        payload['notification_id'] != id) {
      return OutboxResolution.conflict;
    }
    if (!await _hasSession()) return OutboxResolution.retryable;
    // The recorded ID is an intent, not permission. The owner still
    // evaluates membership of this Profile's inbox. Definitive refusal
    // is classified and kept terminal by OutboxProcessor.
    final response = await api.postForProfile(
      'api/v1/notifications/${Uri.encodeComponent(id)}/read/',
      expectedProfileId: repository.profileId,
    );
    if (!await _hasSession()) return OutboxResolution.retryable;
    await repository._reflectOwnerRead(id, response);
    return OutboxResolution.confirmed;
  }
}
