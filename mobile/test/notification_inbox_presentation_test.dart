import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/behavior_primitives.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/sync/sync_status.dart';
import 'package:makolo_mobile/notifications/notification_repository.dart';
import 'package:makolo_mobile/notifications/notification_screens.dart';

import 'support/presentation_harness.dart';

class _PendingInboxRepository extends NotificationRepository {
  _PendingInboxRepository({
    required super.database,
    required super.store,
    required super.profileId,
  }) : super(sync: null);

  final pending = Completer<void>();
  final requests = <bool>[];
  @override
  Future<void> refreshList({bool onlyUnread = false}) async {
    requests.add(onlyUnread);
    if (!onlyUnread) await pending.future;
  }
}

void main() {
  testWidgets('contextual inbox and empty unread stay readable', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final store = ProfileStore(database, 'profile-a');
    await store.putProjection(
      kind: NotificationRepository.listProjectionKind,
      schemaVersion: 1,
      payload: {
        'count': 1,
        'total_count': 1,
        'unread_count': 0,
        'next': null,
        'results': [
          {
            'id': 'journey-confirmed',
            'title': 'Confirmation Makolo',
            'message': 'Votre démarche pour « Louer un véhicule à Kolwezi » est confirmée.',
            'is_read': true,
          },
        ],
      },
    );
    await store.putProjection(
      kind: NotificationRepository.unreadProjectionKind,
      schemaVersion: 1,
      payload: {
        'count': 0,
        'total_count': 1,
        'unread_count': 0,
        'next': null,
        'results': <Object>[],
      },
    );
    final repository = NotificationRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
      sync: null,
    );
    await PresentationHarness.pump(
      tester,
      child: MediaQuery(
        data: const MediaQueryData(textScaler: TextScaler.linear(1.6)),
        child: NotificationInboxScreen(
          repository: repository,
          onOpenDestination: (_) async {},
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Louer un véhicule à Kolwezi'), findsOneWidget);
    expect(find.text('Votre démarche est confirmée.'), findsNothing);
    expect(find.text('Confirmée'), findsOneWidget);
    expect(tester.takeException(), isNull);
    await tester.tap(find.text('Non lues (0)'));
    await tester.pumpAndSettle();
    expect(find.text('Aucune notification non lue.'), findsOneWidget);
    expect(find.text('Toutes (1)'), findsOneWidget);
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(milliseconds: 1));
  });
  testWidgets('offline cached inbox uses only the slim network line', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final store = ProfileStore(database, 'profile-a');
    await store.putProjection(
      kind: NotificationRepository.listProjectionKind,
      schemaVersion: 1,
      payload: {
        'count': 1,
        'total_count': 1,
        'unread_count': 1,
        'next': null,
        'results': [
          {
            'id': 'notice-1',
            'title': 'Départ confirmé',
            'message': 'Votre réservation est confirmée.',
            'is_read': false,
          },
        ],
      },
    );
    final repository = NotificationRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
      sync: null,
    );
    await PresentationHarness.pump(
      tester,
      child: SyncStatusScope(
        status: const SyncStatus(state: SyncVisualState.offline),
        child: NotificationInboxScreen(
          repository: repository,
          onOpenDestination: (_) async {},
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Départ confirmé'), findsOneWidget);
    expect(find.byKey(const Key('network-state-cue')), findsOneWidget);
    expect(find.byType(MakoloNotice), findsNothing);
    expect(find.text('Actualisation indisponible.'), findsNothing);
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(milliseconds: 1));
  });
  testWidgets(
    'switching filter and Profile does not wait for a prior notification refresh',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final a = _PendingInboxRepository(
        database: database,
        store: ProfileStore(database, 'profile-a'),
        profileId: 'profile-a',
      );
      final b = _PendingInboxRepository(
        database: database,
        store: ProfileStore(database, 'profile-b'),
        profileId: 'profile-b',
      );
      for (final repo in [a, b]) {
        for (final unread in [false, true]) {
          await repo.store.putProjection(
            kind: unread
                ? NotificationRepository.unreadProjectionKind
                : NotificationRepository.listProjectionKind,
            schemaVersion: 1,
            payload: {
              'count': 1,
              'total_count': 1,
              'unread_count': 1,
              'next': null,
              'results': [
                {
                  'id': 'private',
                  'title': '${repo.profileId}-${unread ? "unread" : "all"}',
                  'message': 'Contenu privé',
                  'is_read': false,
                },
              ],
            },
          );
        }
      }
      Widget screen(NotificationRepository repository) => MaterialApp(
        theme: buildMakoloTheme(),
        home: NotificationInboxScreen(
          repository: repository,
          onOpenDestination: (_) async {},
        ),
      );
      await tester.pumpWidget(screen(a));
      await tester.pumpAndSettle();
      expect(find.text('profile-a-all'), findsOneWidget);
      expect(a.requests, [false]);
      await tester.tap(find.text('Non lues (1)'));
      await tester.pumpAndSettle();
      expect(a.requests, [false, true]);
      expect(find.text('profile-a-unread'), findsOneWidget);
      await tester.pumpWidget(screen(b));
      expect(find.text('profile-a-unread'), findsNothing);
      await tester.pumpAndSettle();
      expect(b.requests, [true]);
      expect(find.text('profile-b-unread'), findsOneWidget);
      a.pending.complete();
      b.pending.complete();
      await tester.pumpAndSettle();
      expect(find.text('profile-a-unread'), findsNothing);
      expect(find.text('profile-b-unread'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    },
  );
}
