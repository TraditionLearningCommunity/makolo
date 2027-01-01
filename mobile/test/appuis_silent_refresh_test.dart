import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/me/me_support_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

Future<void> _mountAppuis(
  WidgetTester tester, {
  required int responseStatus,
  bool cached = false,
}) async {
  final database = MakoloDatabase.memory();
  addTearDown(database.close);
  final store = ProfileStore(database, 'profile-a');
  if (cached) {
    await store.putProjection(
      kind: 'appuis.loyalty',
      resourceKey: 'personal',
      schemaVersion: 1,
      payload: {
        'accounts': [
          {
            'id': 'account-one',
            'program': 'one',
            'program_name': 'Club connu',
            'points_balance': 0,
          },
        ],
        'memberships': <Object>[],
        'available_rewards': <Object>[],
        'rewards': <Object>[],
      },
    );
  }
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
      if (responseStatus == 200) {
        return MockResponse(
          request.url.path.contains('/partners/')
              ? '{"data":{"relationships":[]}}'
              : '{}',
          200,
        );
      }
      return MockResponse('{"detail":"unavailable"}', responseStatus);
    }).dio,
  );
  addTearDown(api.close);
  final runtime = AppRuntime(
    tokens: tokens,
    session: const AuthSession(
      accessToken: 'access',
      refreshToken: 'refresh',
      profileId: 'profile-a',
    ),
    recovery: SessionRecoveryController(),
    store: store,
    database: database,
    api: api,
  );
  await tester.pumpWidget(MaterialApp(home: MeSupportScreen(runtime: runtime)));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('Appuis keeps acquired content without three network warnings', (
    tester,
  ) async {
    await _mountAppuis(tester, responseStatus: 503, cached: true);
    expect(find.text('Mes avantages'), findsOneWidget);
    expect(find.text('Club connu'), findsNothing);
    await tester.tap(find.text('Mes avantages'));
    await tester.pumpAndSettle();
    expect(find.text('Club connu'), findsOneWidget);
    expect(find.textContaining('Actualisation impossible'), findsNothing);
    expect(find.textContaining('informations connues'), findsNothing);
    expect(find.textContaining('Données conservées'), findsNothing);
  });

  testWidgets('Appuis does not invent a confirmed empty state on outage', (
    tester,
  ) async {
    await _mountAppuis(tester, responseStatus: 503);
    expect(find.text('Appuis indisponibles.'), findsOneWidget);
    expect(find.textContaining('Aucun appui'), findsNothing);
    expect(find.textContaining('Actualisation impossible'), findsNothing);
  });

  testWidgets(
    'Appuis distinguishes a confirmed empty owner response from outage',
    (tester) async {
      await _mountAppuis(tester, responseStatus: 200);
      expect(find.text('Aucun appui à afficher.'), findsOneWidget);
      expect(find.text('Appuis indisponibles.'), findsNothing);
    },
  );

  testWidgets('Appuis refresh is not locked by a former profile request', (
    tester,
  ) async {
    final slow = Completer<MockResponse>();
    final oldStarted = Completer<void>();

    AppRuntime makeRuntime(String profileId, MockHandler handler) {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, profileId);
      final session = AuthSession(
        accessToken: 'access-$profileId',
        refreshToken: 'refresh-$profileId',
        profileId: profileId,
      );
      final tokens = MemoryTokenStore(session: session);
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient(handler).dio,
      );
      addTearDown(api.close);
      return AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        store: store,
        database: database,
        api: api,
      );
    }

    final former = makeRuntime('former', (request) {
      if (!oldStarted.isCompleted) oldStarted.complete();
      return slow.future;
    });
    final current = makeRuntime('current', (request) async {
      if (request.url.path.contains('/loyalty/')) {
        return MockResponse(
          jsonEncode({
            'accounts': [
              {
                'id': 'current-account',
                'program': 'one',
                'program_name': 'Nouveau club',
                'points_balance': 4,
              },
            ],
          }),
          200,
        );
      }
      return MockResponse('{"detail":"not authorized"}', 404);
    });

    await tester.pumpWidget(
      MaterialApp(home: MeSupportScreen(runtime: former)),
    );
    for (var attempt = 0; attempt < 30 && !oldStarted.isCompleted; attempt++) {
      await tester.pump(const Duration(milliseconds: 50));
    }
    expect(oldStarted.isCompleted, isTrue);
    await tester.pumpWidget(
      MaterialApp(home: MeSupportScreen(runtime: current)),
    );
    await tester.pumpAndSettle();
    expect(find.text('Mes avantages'), findsOneWidget);
    await tester.tap(find.text('Mes avantages'));
    await tester.pumpAndSettle();
    expect(find.text('Nouveau club'), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();
    slow.complete(MockResponse('{"summary":{"available_credits":99}}', 200));
    await tester.pumpAndSettle();
    expect(find.text('99'), findsNothing);
    await tester.tap(find.text('Mes avantages'));
    await tester.pumpAndSettle();
    expect(find.text('Nouveau club'), findsOneWidget);
  });

  testWidgets(
    'A late Appuis response cannot enter another login of the same Profile',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      const first = AuthSession(
        accessToken: 'old-access',
        refreshToken: 'old-refresh',
        profileId: 'profile-a',
        localSessionId: 'original-lineage',
      );
      final tokens = MemoryTokenStore(session: first);
      final started = Completer<void>();
      final delayed = Completer<MockResponse>();
      var reads = 0;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) {
          reads++;
          if (!started.isCompleted) started.complete();
          return delayed.future;
        }).dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: first,
        recovery: SessionRecoveryController(),
        store: store,
        database: database,
        api: api,
      );
      await tester.pumpWidget(
        MaterialApp(home: MeSupportScreen(runtime: runtime)),
      );
      for (var attempt = 0; attempt < 30 && !started.isCompleted; attempt++) {
        await tester.pump(const Duration(milliseconds: 50));
      }
      expect(started.isCompleted, isTrue);
      await tokens.writeSession(
        const AuthSession(
          accessToken: 'new-access',
          refreshToken: 'new-refresh',
          profileId: 'profile-a',
          localSessionId: 'new-lineage',
        ),
      );
      delayed.complete(
        MockResponse('{"summary":{"available_credits":99}}', 200),
      );
      await tester.pumpAndSettle();
      expect(reads, 1);
      expect(find.text('Ces appuis ne sont plus accessibles.'), findsOneWidget);
      expect(find.text('99'), findsNothing);
      final persisted = await tester.runAsync(
        () =>
            store.readProjection('appuis.recognition', resourceKey: 'personal'),
      );
      expect(persisted, isNull);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpAndSettle();
    },
  );

  testWidgets('Appuis reports revoked access once, not for each family', (
    tester,
  ) async {
    await _mountAppuis(tester, responseStatus: 403);
    expect(
      find.text('Certains appuis ne sont plus accessibles.'),
      findsOneWidget,
    );
    expect(find.textContaining('Actualisation impossible'), findsNothing);
  });
}
