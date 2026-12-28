import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/me/me_support_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';

class _ActorStore implements ActorContextStore {
  ActorContext value = const PersonalActorContext();
  @override
  Future<ActorContext> readActorContext(String profileId) async => value;
  @override
  Future<void> writeActorContext(String profileId, ActorContext context) async {
    value = context;
  }

  @override
  Future<void> removeActorContext(String profileId) async {
    value = const PersonalActorContext();
  }
}

class _Owner {
  late MemoryTokenStore tokens;
  int posts = 0;
  bool stale = false;
  bool switchOnRead = false;
  bool selecting = false;
  static const foreignSession = AuthSession(
    accessToken: 'foreign-access',
    refreshToken: 'foreign-refresh',
    profileId: 'foreign-viewer',
  );
  Map<String, dynamic> get reward => {
    'id': 'gift',
    'kind': 'other',
    'name': 'Avantage offert',
    'points_cost': stale && selecting ? 21 : 20,
    'self_eligible': false,
    'acceptance_required': true,
    'capabilities': ['gift_profile'],
    'links': {'gift_profile': '/api/v1/recognition/rewards/gift/redeem/'},
  };
  MockResponse reply(Object value, [int status = 200]) =>
      MockResponse(jsonEncode(value), status);
  Future<MockResponse> handle(MockRequest request) async {
    final path = request.url.path;
    if (path == '/api/v1/recognition/me/') {
      if (switchOnRead && selecting) await tokens.writeSession(foreignSession);
      return reply({
        'summary': {'available_credits': posts == 0 ? 100 : 80},
        'account': {'id': 'account', 'points_balance': posts == 0 ? 100 : 80},
        'rewards': [reward],
        'incoming': [],
        'redemptions': [],
      });
    }
    if (path == '/api/v1/sharing/recipients/') {
      expect(request.url.queryParameters['q'], 'Aline');
      selecting = true;
      return reply({
        'results': [
          {'id': 'public-a', 'name': 'Aline', 'username': 'aline'},
        ],
      });
    }
    if (path == '/api/v1/recognition/rewards/gift/redeem/') {
      posts++;
      expect(request.headers['Authorization'], 'Bearer access');
      final body = jsonDecode(request.body) as Map;
      expect(body['beneficiary_public_profile_id'], 'public-a');
      expect(body['expected_points_cost'], 20);
      expect(body['idempotency_key'], isNotEmpty);
      return reply({
        'id': 'redemption',
        'reward': {'id': 'gift'},
        'beneficiary_public_profile_id': 'public-a',
        'points_cost': 20,
        'status': 'requested',
        'consent_state': 'pending',
      }, 201);
    }
    if (path == '/api/v1/loyalty/me/' || path == '/api/v1/me/partners/') {
      return reply({});
    }
    return reply({'detail': 'not available'}, 404);
  }
}

Future<void> _mount(WidgetTester tester, _Owner owner) async {
  final db = MakoloDatabase.memory();
  addTearDown(db.close);
  final store = ProfileStore(db, 'viewer');
  const session = AuthSession(
    accessToken: 'access',
    refreshToken: 'refresh',
    profileId: 'viewer',
  );
  final tokens = owner.tokens = MemoryTokenStore(session: session);
  final actor = await ActorContextController.restore(
    profileId: 'viewer',
    store: _ActorStore(),
  );
  addTearDown(actor.dispose);
  final api = MakoloApiClient(
    baseUri: Uri.parse('https://makolo.invalid/'),
    tokenStore: tokens,
    dio: MockClient(owner.handle).dio,
  );
  addTearDown(api.close);
  final sync = SyncEngine(
    api: api,
    store: store,
    database: db,
    profileId: 'viewer',
  );
  final runtime = AppRuntime(
    tokens: tokens,
    session: session,
    recovery: SessionRecoveryController(),
    actorContext: actor,
    api: api,
    database: db,
    store: store,
    sync: sync,
  );
  await tester.pumpWidget(MaterialApp(home: MeSupportScreen(runtime: runtime)));
  await tester.pumpAndSettle();
}

Future<void> _select(WidgetTester tester) async {
  await tester.tap(find.text('Utiliser mes crédits'));
  await tester.pumpAndSettle();
  await tester.tap(find.text('Offrir'));
  await tester.pumpAndSettle();
  await tester.enterText(find.byType(TextField), 'Aline');
  await tester.tap(find.byTooltip('Rechercher'));
  await tester.pumpAndSettle();
  await tester.tap(find.widgetWithText(ListTile, 'Aline'));
  await tester.pumpAndSettle();
  expect(find.text('À Aline · @aline'), findsOneWidget);
  expect(
    find.text('Le bénéficiaire devra accepter cet avantage.'),
    findsOneWidget,
  );
}

Future<void> _unmount(WidgetTester tester) async {
  await tester.pumpWidget(const SizedBox.shrink());
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'Profile gift through actual Mes appuis screen refreshes owner balance only after receipt',
    (tester) async {
      final owner = _Owner();
      await _mount(tester, owner);
      await _select(tester);
      expect(owner.posts, 0);
      await tester.tap(find.text('Confirmer'));
      await tester.pumpAndSettle();
      expect(owner.posts, 1);
      expect(find.text('80 crédits'), findsOneWidget);
      expect(
        find.text('Proposition enregistrée, en attente du bénéficiaire.'),
        findsOneWidget,
      );
      await _unmount(tester);
    },
  );
  testWidgets('changed owner price requires renewed explicit confirmation', (
    tester,
  ) async {
    final owner = _Owner()..stale = true;
    await _mount(tester, owner);
    await _select(tester);
    await tester.tap(find.text('Confirmer'));
    await tester.pumpAndSettle();
    expect(owner.posts, 0);
    expect(find.text('100 crédits'), findsOneWidget);
    await _unmount(tester);
  });
  testWidgets(
    'Profile changed while checking reward never posts under foreign session',
    (tester) async {
      final owner = _Owner()..switchOnRead = true;
      await _mount(tester, owner);
      await _select(tester);
      await tester.tap(find.text('Confirmer'));
      await tester.pumpAndSettle();
      expect(owner.posts, 0);
      await _unmount(tester);
    },
  );
}
