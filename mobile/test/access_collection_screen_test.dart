import 'dart:async';

import 'package:drift/drift.dart' show Value;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/access/access_collection_screen.dart';
import 'package:makolo_mobile/features/access/access_repository.dart';
import 'package:makolo_mobile/features/access/access_selector.dart';

Map<String, dynamic> payload({
  required String relationship,
  String accessId = 'access-1',
  String title = 'Voyage Lubumbashi → Kolwezi',
  String? holder,
}) {
  return {
    'relationship': relationship,
    'items': [
      {
        'identity': {'kind': 'access', 'id': accessId},
        'relationship': relationship,
        'state': {'code': 'valid', 'label': 'Valide'},
        'activity': {'id': 'activity-1', 'title': title},
        'occurrence': {
          'id': 'occurrence-1',
          'timing': {'start_at': '2026-10-10T07:30:00+02:00'},
          'place': {'name': 'Gare centrale'},
        },
        'validity': {
          'from': '2026-10-10T05:30:00Z',
          'until': '2026-10-10T10:00:00Z',
        },
        'holder': holder == null
            ? null
            : {'kind': 'profile', 'display_name': holder},
        'credential': relationship == 'beneficiary'
            ? {'available': true, 'type': 'qr', 'presentable': true}
            : null,
        'capabilities': relationship == 'beneficiary'
            ? ['present_credential']
            : <String>[],
      },
    ],
    'page': {'count': 1, 'offset': 0, 'limit': 24, 'has_more': false},
  };
}

class _PendingAccessRepository extends AccessRepository {
  _PendingAccessRepository({
    required super.database,
    required super.store,
    required super.profileId,
  });

  final requests = <String>[];
  final pending = Completer<void>();
  @override
  Future<void> refreshCollectionPage({
    required String relationship,
    required int offset,
    int limit = AccessRepository.defaultCollectionLimit,
  }) async {
    requests.add('$relationship:$offset');
    if (relationship == 'beneficiary') await pending.future;
  }
}

Map<String, dynamic> _accessPage({
  required int offset,
  required bool hasMore,
  String? title,
  String accessId = 'access-1',
  String relationship = 'beneficiary',
}) => {
  ...payload(
    relationship: relationship,
    accessId: accessId,
    title: title ?? '',
  ),
  if (title == null) 'items': <Object>[],
  'page': {
    'offset': offset,
    'limit': AccessRepository.defaultCollectionLimit,
    'has_more': hasMore,
    'count': title == null ? 0 : 1,
  },
};

class _GapAccessRepository extends AccessRepository {
  _GapAccessRepository({
    required super.database,
    required super.store,
    required super.profileId,
  });

  final requests = <String>[];
  bool failOnce = true;

  @override
  Future<void> refreshCollectionPage({
    required String relationship,
    required int offset,
    int limit = AccessRepository.defaultCollectionLimit,
  }) async {
    requests.add('$relationship:$offset');
    if (relationship != 'beneficiary' || offset != 24) return;
    if (failOnce) {
      failOnce = false;
      throw StateError('Unavailable owner collection');
    }
    await store.putProjection(
      kind: AccessRepository.collectionProjectionKind,
      resourceKey: collectionResourceKey(
        relationship: relationship,
        offset: offset,
      ),
      schemaVersion: 1,
      payload: _accessPage(
        offset: 24,
        hasMore: false,
        title: 'Droit retrouvé',
        accessId: 'access-24',
      ),
    );
    await database
        .into(database.syncSources)
        .insertOnConflictUpdate(
          SyncSourcesCompanion.insert(
            profileId: profileId,
            sourceKey: collectionSourceKey(
              relationship: relationship,
              offset: offset,
            ),
            route: 'api/v1/me/accesses/',
            lastSuccessAt: Value(DateTime.now().toUtc()),
          ),
        );
  }
}

void main() {
  test(
    'owner window facts are observations, never reconstructed from local clock',
    () {
      final old = AccessRightDisplay.fromOwner(
        null,
        stateCode: 'valid',
        legacyLabel: 'Valide',
      );
      expect(old.label, 'Droit accordé');
      expect(old.windowLabel, isNull);
      for (final label in [
        'Période à venir',
        'Dans la période prévue',
        'Période terminée',
      ]) {
        final display = AccessRightDisplay.fromOwner({
          'label': 'Droit accordé',
          'window_label': label,
          'observed_at': '2026-12-30T12:00:00Z',
        }, stateCode: 'valid');
        expect(display.windowLabel, '$label · dernière lecture');
      }
      final revoked = AccessRightDisplay.fromOwner({
        'window_label': 'Dans la période prévue',
        'observed_at': '2026-12-30T12:00:00Z',
      }, stateCode: 'revoked');
      expect(revoked.label, 'Révoqué');
      expect(revoked.windowLabel, isNull);
    },
  );

  testWidgets(
    'future right is displayed with owner window and retains handoff',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      final repository = AccessRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
      );
      final data = payload(relationship: 'beneficiary');
      (data['items'] as List).first['right_presentation'] = {
        'label': 'Droit accordé',
        'window_code': 'upcoming',
        'window_label': 'Période à venir',
        'observed_at': '2026-10-09T12:00:00Z',
      };
      await store.putProjection(
        kind: AccessRepository.collectionProjectionKind,
        resourceKey: repository.collectionResourceKey(
          relationship: 'beneficiary',
          offset: 0,
        ),
        schemaVersion: 1,
        payload: data,
      );
      String? opened;
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: AccessCollectionScreen(
            repository: repository,
            onOpenAccess: (id) => opened = id,
          ),
        ),
      );
      await tester.pump();
      expect(find.text('Droit accordé'), findsOneWidget);
      expect(
        find.textContaining('Période à venir · dernière lecture'),
        findsOneWidget,
      );
      expect(find.textContaining('heure locale'), findsOneWidget);
      expect(find.text('Valide'), findsNothing);
      await tester.tap(find.text('Voyage Lubumbashi → Kolwezi'));
      await tester.pump();
      expect(opened, 'access-1');
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    },
  );

  testWidgets('Mes accès renders the right without exposing credential bytes', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final store = ProfileStore(database, 'profile-a');
    final repository = AccessRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
    );
    await store.putProjection(
      kind: AccessRepository.collectionProjectionKind,
      resourceKey: repository.collectionResourceKey(
        relationship: 'beneficiary',
        offset: 0,
      ),
      schemaVersion: 1,
      payload: payload(relationship: 'beneficiary'),
    );

    String? opened;
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: AccessCollectionScreen(
          repository: repository,
          onOpenAccess: (id) => opened = id,
        ),
      ),
    );
    await tester.pump();

    expect(find.text('Mes accès'), findsOneWidget);
    expect(find.text('Voyage Lubumbashi → Kolwezi'), findsOneWidget);
    expect(find.text('Droit accordé'), findsOneWidget);
    expect(find.text('Valide'), findsNothing);
    expect(find.textContaining('payload'), findsNothing);

    await tester.tap(find.text('Voyage Lubumbashi → Kolwezi'));
    await tester.pump();
    expect(opened, 'access-1');
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(milliseconds: 1));
  });

  testWidgets('purchased for other keeps the holder relationship explicit', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final store = ProfileStore(database, 'profile-a');
    final repository = AccessRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
    );
    await store.putProjection(
      kind: AccessRepository.collectionProjectionKind,
      resourceKey: repository.collectionResourceKey(
        relationship: 'purchased_for_other',
        offset: 0,
      ),
      schemaVersion: 1,
      payload: payload(
        relationship: 'purchased_for_other',
        accessId: 'access-other',
        title: 'Programme Comptabilité',
        holder: 'Benoît Mulumba',
      ),
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: AccessCollectionScreen(
          repository: repository,
          onOpenAccess: (_) {},
        ),
      ),
    );
    await tester.pump();

    await tester.tap(find.text('Pour une autre personne'));
    await tester.pump();

    expect(find.text('Programme Comptabilité'), findsOneWidget);
    expect(find.textContaining('Pour Benoît Mulumba'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(milliseconds: 1));
  });
  testWidgets(
    'a different relationship refreshes while the old request is pending',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final store = ProfileStore(db, 'profile-a');
      final repo = _PendingAccessRepository(
        database: db,
        store: store,
        profileId: 'profile-a',
      );
      for (final relationship in ['beneficiary', 'purchased_for_other']) {
        await store.putProjection(
          kind: AccessRepository.collectionProjectionKind,
          resourceKey: repo.collectionResourceKey(
            relationship: relationship,
            offset: 0,
          ),
          schemaVersion: 1,
          payload: payload(relationship: relationship, title: relationship),
        );
      }
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: AccessCollectionScreen(repository: repo, onOpenAccess: (_) {}),
        ),
      );
      await tester.pumpAndSettle();
      expect(repo.requests, ['beneficiary:0']);
      expect(find.text('beneficiary'), findsOneWidget);
      await tester.tap(find.text('Pour une autre personne'));
      await tester.pumpAndSettle();
      expect(repo.requests, ['beneficiary:0', 'purchased_for_other:0']);
      expect(find.text('purchased_for_other'), findsOneWidget);
      repo.pending.complete();
      await tester.pumpAndSettle();
      expect(find.text('beneficiary'), findsNothing);
      expect(find.text('purchased_for_other'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    },
  );

  testWidgets(
    'withdrawn relationship does not trap user or expose previous Profile',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final a = AccessRepository(
        database: db,
        store: ProfileStore(db, 'profile-a'),
        profileId: 'profile-a',
      );
      final b = AccessRepository(
        database: db,
        store: ProfileStore(db, 'profile-b'),
        profileId: 'profile-b',
      );
      for (final repo in [a, b]) {
        for (final relation in ['beneficiary', 'purchased_for_other']) {
          await repo.store.putProjection(
            kind: AccessRepository.collectionProjectionKind,
            resourceKey: repo.collectionResourceKey(
              relationship: relation,
              offset: 0,
            ),
            schemaVersion: 1,
            payload: payload(
              relationship: relation,
              title: '${repo.profileId}-$relation',
            ),
          );
        }
      }
      await db
          .into(db.syncSources)
          .insert(
            SyncSourcesCompanion.insert(
              profileId: a.profileId,
              sourceKey: a.collectionSourceKey(
                relationship: 'beneficiary',
                offset: 24,
              ),
              route: 'api/v1/me/accesses/',
              invalidated: const Value(true),
              lastErrorCode: const Value('permission_denied'),
            ),
          );
      Widget screen(AccessRepository repository) => MaterialApp(
        theme: buildMakoloTheme(),
        home: AccessCollectionScreen(
          repository: repository,
          onOpenAccess: (_) {},
        ),
      );
      await tester.pumpWidget(screen(a));
      await tester.pumpAndSettle();
      expect(find.text('profile-a-beneficiary'), findsNothing);
      expect(find.textContaining('autorité actuelle'), findsOneWidget);
      await tester.tap(find.text('Pour une autre personne'));
      await tester.pumpAndSettle();
      expect(find.text('profile-a-purchased_for_other'), findsOneWidget);
      await tester.pumpWidget(screen(b));
      expect(find.text('profile-a-purchased_for_other'), findsNothing);
      await tester.pumpAndSettle();
      expect(find.text('profile-b-purchased_for_other'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    },
  );
  testWidgets(
    'partial empty owner page is not a confirmed empty collection',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      final repo = AccessRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
      );
      Future<void> putPage(int offset, bool hasMore) => store.putProjection(
        kind: AccessRepository.collectionProjectionKind,
        resourceKey: repo.collectionResourceKey(
          relationship: 'beneficiary',
          offset: offset,
        ),
        schemaVersion: 1,
        payload: _accessPage(offset: offset, hasMore: hasMore),
      );
      await putPage(0, true);
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: AccessCollectionScreen(repository: repo, onOpenAccess: (_) {}),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Aucun accès disponible pour le moment.'), findsNothing);
      expect(
        find.text('Vos accès ne sont pas encore disponibles sur cet appareil.'),
        findsOneWidget,
      );
      expect(find.text('Réessayer'), findsOneWidget);
      expect(find.text('Vous avez tout vu'), findsNothing);
      await putPage(24, false);
      await tester.pumpAndSettle();
      expect(
        find.text('Aucun accès disponible pour le moment.'),
        findsOneWidget,
      );
      expect(find.text('Réessayer'), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    },
  );

  testWidgets(
    'a later cached Access page cannot skip the missing owner interval',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      final repo = _GapAccessRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
      );
      await store.putProjection(
        kind: AccessRepository.collectionProjectionKind,
        resourceKey: repo.collectionResourceKey(
          relationship: 'beneficiary',
          offset: 0,
        ),
        schemaVersion: 1,
        payload: _accessPage(offset: 0, hasMore: true),
      );
      await store.putProjection(
        kind: AccessRepository.collectionProjectionKind,
        resourceKey: repo.collectionResourceKey(
          relationship: 'beneficiary',
          offset: 48,
        ),
        schemaVersion: 1,
        payload: _accessPage(
          offset: 48,
          hasMore: false,
          title: 'Accès connu après intervalle',
          accessId: 'access-48',
        ),
      );
      String? opened;
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: AccessCollectionScreen(
            repository: repo,
            onOpenAccess: (id) => opened = id,
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(repo.requests, ['beneficiary:0', 'beneficiary:24']);
      expect(find.text('Accès connu après intervalle'), findsOneWidget);
      expect(find.text('Vous avez tout vu'), findsNothing);
      expect(find.byTooltip('Actualiser'), findsNothing);
      expect(find.text('Aucun accès disponible pour le moment.'), findsNothing);
      await tester.tap(find.text('Réessayer'));
      await tester.pumpAndSettle();
      expect(
        repo.requests,
        ['beneficiary:0', 'beneficiary:24', 'beneficiary:24'],
      );
      expect(find.text('Droit retrouvé'), findsOneWidget);
      expect(find.text('Accès connu après intervalle'), findsNothing);
      expect(find.text('Réessayer'), findsNothing);
      expect(find.text('Vous avez tout vu'), findsNothing);
      await tester.tap(find.text('Droit retrouvé'));
      await tester.pump();
      expect(opened, 'access-24');
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    },
  );
}
