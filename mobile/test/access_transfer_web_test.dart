import 'dart:convert';

import 'package:drift/drift.dart' show Value;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/access/access_detail_screen.dart';
import 'package:makolo_mobile/features/access/access_repository.dart';
import 'package:makolo_mobile/features/access/access_transfer_web.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

const accessId = '00000000-0000-0000-0000-000000000001';
const ticketPath = '/tickets/00000000-0000-0000-0000-000000000002/';
const session = AuthSession(
  accessToken: 'a',
  refreshToken: 'r',
  profileId: 'a',
);

Map<String, dynamic> data({
  String? path = ticketPath,
  String relationship = 'beneficiary',
}) => {
  'identity': {'kind': 'access', 'id': accessId},
  'activity': {'title': 'Billet synthétique'},
  'right': {'state': 'valid', 'single_use': true},
  'holder': {'relationship': relationship},
  'capabilities': [if (path != null) 'open_ticket_transfer_web'],
  'links': {'ticket_transfer_web': path},
};

MockResponse response(Map<String, dynamic> payload) => MockResponse(
  jsonEncode({
    'meta': {
      'projection': 'personal.access.detail',
      'scope': 'personal',
      'schema_version': 1,
    },
    'data': payload,
  }),
  200,
);

AppRuntime runtime(
  MemoryTokenStore tokens,
  MockHandler handler, {
  ActorContextController? actors,
}) => AppRuntime(
  tokens: tokens,
  session: session,
  recovery: SessionRecoveryController(),
  actorContext: actors,
  api: MakoloApiClient(
    baseUri: Uri.parse('https://example.test/'),
    tokenStore: tokens,
    dio: MockClient(handler).dio,
  ),
);

class _Actors implements ActorContextStore {
  @override
  Future<ActorContext> readActorContext(String profileId) async =>
      const PersonalActorContext();
  @override
  Future<void> writeActorContext(
    String profileId,
    ActorContext context,
  ) async {}
  @override
  Future<void> removeActorContext(String profileId) async {}
}

void main() {
  test('only an exact owner link for this beneficiary Access is accepted', () {
    expect(accessTransferWebPath(data(), accessId), ticketPath);
    expect(accessTransferWebPath(data(path: null), accessId), isNull);
    expect(
      accessTransferWebPath(
        data(relationship: 'purchased_for_other'),
        accessId,
      ),
      isNull,
    );
    expect(accessTransferWebPath(data(), 'other'), isNull);
    expect(
      accessTransferWebPath(data(path: '$ticketPath?x=1'), accessId),
      isNull,
    );
    expect(
      accessTransferWebPath(
        data(path: 'https://other.test$ticketPath'),
        accessId,
      ),
      isNull,
    );
  });

  for (final retained in [true, false]) {
    test('fresh owner read retained=$retained before opening Web', () async {
      final requests = <MockRequest>[];
      final opened = <Uri>[];
      final client = runtime(MemoryTokenStore(session: session), (
        request,
      ) async {
        requests.add(request);
        return response(data(path: retained ? ticketPath : null));
      });
      final result = await openAccessTransferWeb(
        runtime: client,
        accessId: accessId,
        observedPath: ticketPath,
        stillCurrent: () => true,
        opener: (uri) async {
          opened.add(uri);
          return true;
        },
      );
      expect(result, retained);
      expect(requests.map((request) => request.method), ['GET']);
      expect(requests.single.url.path, '/api/v1/me/accesses/$accessId/');
      expect(
        opened,
        retained ? [Uri.parse('https://example.test$ticketPath')] : isEmpty,
      );
    });
  }

  test('network failure cannot open stale Web handoff', () async {
    final client = runtime(
      MemoryTokenStore(session: session),
      (_) async => const MockResponse('{}', 503),
    );
    var opens = 0;
    expect(
      await openAccessTransferWeb(
        runtime: client,
        accessId: accessId,
        observedPath: ticketPath,
        stillCurrent: () => true,
        opener: (_) async {
          opens++;
          return true;
        },
      ),
      isFalse,
    );
    expect(opens, 0);
  });

  test(
    'actor context changed and restored while read is in flight is refused',
    () async {
      final actors = await ActorContextController.restore(
        profileId: 'a',
        store: _Actors(),
      );
      addTearDown(actors.dispose);
      final client = runtime(MemoryTokenStore(session: session), (_) async {
        await actors.selectSpace(
          SpaceActorIdentity(id: 'space', slug: 'space'),
        );
        await actors.selectPersonal();
        return response(data());
      }, actors: actors);
      var opens = 0;
      expect(
        await openAccessTransferWeb(
          runtime: client,
          accessId: accessId,
          observedPath: ticketPath,
          stillCurrent: () => true,
          opener: (_) async {
            opens++;
            return true;
          },
        ),
        isFalse,
      );
      expect(opens, 0);
    },
  );

  test(
    'changed Profile cannot open the observed beneficiary handoff',
    () async {
      final tokens = MemoryTokenStore(session: session);
      final client = runtime(tokens, (_) async {
        tokens.session = const AuthSession(
          accessToken: 'b',
          refreshToken: 'rb',
          profileId: 'b',
        );
        return response(data());
      });
      var opens = 0;
      expect(
        await openAccessTransferWeb(
          runtime: client,
          accessId: accessId,
          observedPath: ticketPath,
          stillCurrent: () => true,
          opener: (_) async {
            opens++;
            return true;
          },
        ),
        isFalse,
      );
      expect(opens, 0);
    },
  );

  for (final situation in ['online', 'offline', 'revoked']) {
    testWidgets('cached Ticket transfer respects observation $situation', (
      tester,
    ) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final store = ProfileStore(db, 'a');
      final repo = AccessRepository(database: db, store: store, profileId: 'a');
      await store.putProjection(
        kind: AccessRepository.projectionKind,
        resourceKey: accessId,
        schemaVersion: 1,
        payload: data(),
      );
      if (situation != 'offline') {
        await db
            .into(db.syncSources)
            .insert(
              SyncSourcesCompanion.insert(
                profileId: 'a',
                sourceKey: repo.sourceFor(accessId).sourceKey,
                route: 'api/v1/me/accesses/$accessId/',
                lastSuccessAt: Value(DateTime.now()),
              ),
            );
      }
      if (situation == 'revoked') {
        await db
            .into(db.syncSources)
            .insert(
              SyncSourcesCompanion.insert(
                profileId: 'a',
                sourceKey: repo.collectionSourceKey(
                  relationship: 'beneficiary',
                  offset: 0,
                ),
                route: 'api/v1/me/accesses/',
                invalidated: const Value(true),
              ),
            );
      }
      var opens = 0;
      await tester.pumpWidget(
        MaterialApp(
          home: AccessDetailScreen(
            accessId: accessId,
            repository: repo,
            onOpenDayOf: (_) {},
            onOpenTicketTransfer: (path, current) async {
              expect(path, ticketPath);
              expect(current(), isTrue);
              opens++;
              return true;
            },
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Billet synthétique'), findsOneWidget);
      final button = find.text('Gérer le transfert du billet (Web)');
      expect(button, situation == 'online' ? findsOneWidget : findsNothing);
      if (situation == 'online') {
        await tester.ensureVisible(button);
        await tester.tap(button);
        await tester.pumpAndSettle();
        expect(opens, 1);
      } else {
        expect(opens, 0);
      }
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    });
  }
}
