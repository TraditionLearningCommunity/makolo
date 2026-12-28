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
import 'package:makolo_mobile/features/space/space_repository.dart';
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
  bool manage = true;
  bool failWrite = false;
  bool invalidLink = false;
  int posts = 0;
  int workspaceReads = 0;
  late MemoryTokenStore tokens;
  bool switchDuringCollectionRead = false;
  static const foreignSession = AuthSession(
    accessToken: 'foreign-access',
    refreshToken: 'foreign-refresh',
    profileId: 'foreign-viewer',
  );
  final rows = <Map<String, dynamic>>[];

  MockResponse reply(Object value, [int status = 200]) =>
      MockResponse(jsonEncode(value), status);

  Future<MockResponse> handle(MockRequest request) async {
    final path = request.url.path;
    if (path == '/api/v1/organizations/workspaces/') {
      return reply([
        {
          'id': 'space-a',
          'slug': 'atelier',
          'name': 'Atelier',
          'archetype': 'commerce',
          'lifecycle': 'active',
          'limited_to_activities': false,
          'links': {'workspace': '/api/v1/organizations/workspaces/atelier/'},
        },
      ]);
    }
    if (path == '/api/v1/organizations/workspaces/atelier/') {
      workspaceReads++;
      return reply({
        'space': {'id': 'space-a', 'slug': 'atelier'},
        'authority': {'scope': 'space'},
        'modules': [
          {
            'key': 'loyalty',
            'scope': 'space',
            'contract_status': 'active',
            'capabilities': ['view', if (manage) 'manage' else 'finance'],
            'links': {
              'create_program':
                  '/api/v1/loyalty/programs/?organization=${invalidLink ? 'other' : 'space-a'}&scope=space',
            },
          },
        ],
      });
    }
    if (path == '/api/v1/loyalty/programs/') {
      expect(request.url.queryParameters['organization'], 'space-a');
      expect(request.url.queryParameters['scope'], 'space');
      if (request.data == null) {
        if (switchDuringCollectionRead) {
          await tokens.writeSession(foreignSession);
        }
        return reply(rows);
      }
      posts++;
      expect(request.headers['Authorization'], 'Bearer access');
      expect(manage, isTrue);
      final body = jsonDecode(request.body) as Map;
      expect(body['organization_id'], 'space-a');
      expect(body['name'], 'Club du Studio');
      expect(body['points_name'], 'points');
      expect(body['points_per_order'], 7);
      expect(body['points_per_ticket'], 5);
      expect(body['points_per_checkin'], 20);
      expect(body['is_active'], true);
      if (failWrite) return reply({'detail': 'unavailable'}, 503);
      final row = {
        ...Map<String, dynamic>.from(body),
        'id': 'program-confirmed',
        'organization_name': 'Atelier',
        'tiers': [],
        'membership_plans': [],
        'rewards': [],
      };
      rows.add(row);
      return reply(row, 201);
    }
    if (path == '/api/v1/loyalty/organizations/atelier/') {
      if (rows.isNotEmpty && rows.first['is_active'] == true) {
        return reply({
          'program': rows.first,
          'capabilities': ['create_tier', 'create_plan', 'create_reward'],
          'links': {
            'create_tier': '/api/v1/loyalty/tiers/',
            'create_plan': '/api/v1/loyalty/plans/',
            'create_reward': '/api/v1/loyalty/rewards/',
          },
        });
      }
      return reply({'detail': 'No active program'}, 404);
    }
    if (path.startsWith('/api/v1/partners/')) return reply([]);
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
  final repository = WorkspaceContextRepository(
    database: db,
    store: store,
    profileId: 'viewer',
    actorContext: actor,
    sync: sync,
  );
  // Inventory acquisition is a real Drift + mock transport operation.
  await tester.runAsync(repository.refreshInventory);
  await actor.selectSpace(SpaceActorIdentity(id: 'space-a', slug: 'atelier'));
  final runtime = AppRuntime(
    tokens: tokens,
    session: session,
    recovery: SessionRecoveryController(),
    actorContext: actor,
    api: api,
    space: repository,
    database: db,
    store: store,
    sync: sync,
  );
  await tester.pumpWidget(MaterialApp(home: MeSupportScreen(runtime: runtime)));
  await tester.pumpAndSettle();
}

Future<void> _openForm(WidgetTester tester) async {
  await tester.tap(find.text('Créer le programme de fidélité'));
  await tester.pumpAndSettle();
  await tester.enterText(
    find.widgetWithText(TextFormField, 'Nom du programme'),
    'Club du Studio',
  );
  final rate = find.widgetWithText(TextFormField, 'Points par commande');
  await tester.ensureVisible(rate);
  await tester.enterText(rate, '7');
  await tester.pumpAndSettle();
}

Future<void> _submit(WidgetTester tester) async {
  await tester.tap(find.widgetWithText(FilledButton, 'Créer'));
  await tester.pumpAndSettle();
}

Future<void> _unmount(WidgetTester tester) async {
  await tester.pumpWidget(const SizedBox.shrink());
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'Empty Space Appuis creates owner loyalty program then opens depth',
    (tester) async {
      final owner = _Owner();
      await _mount(tester, owner);
      expect(find.text('Créer le programme de fidélité'), findsOneWidget);
      await _openForm(tester);
      await _submit(tester);
      expect(owner.posts, 1);
      expect(find.text('Programme de fidélité créé.'), findsOneWidget);
      expect(find.text('Créer le programme de fidélité'), findsNothing);
      await tester.tap(find.text('Notre programme de fidélité'));
      await tester.pumpAndSettle();
      expect(find.text('Club du Studio'), findsWidgets);
      await _unmount(tester);
    },
  );

  testWidgets('Finance reader cannot create even with empty program', (
    tester,
  ) async {
    final owner = _Owner()..manage = false;
    await _mount(tester, owner);
    expect(find.text('Créer le programme de fidélité'), findsNothing);
    expect(owner.posts, 0);
    await _unmount(tester);
  });

  testWidgets('Inactive existing program prevents a second create', (
    tester,
  ) async {
    final owner = _Owner()
      ..rows.add({
        'id': 'inactive',
        'organization_id': 'space-a',
        'is_active': false,
      });
    await _mount(tester, owner);
    expect(find.text('Créer le programme de fidélité'), findsNothing);
    expect(owner.posts, 0);
    await _unmount(tester);
  });

  testWidgets('Revoked program management capability refuses write', (
    tester,
  ) async {
    final owner = _Owner();
    await _mount(tester, owner);
    await _openForm(tester);
    owner.manage = false;
    await _submit(tester);
    expect(owner.posts, 0);
    expect(find.text('Créer le programme de fidélité'), findsNothing);
    await _unmount(tester);
  });

  testWidgets('Foreign program collection cannot advertise creation', (
    tester,
  ) async {
    final owner = _Owner()..invalidLink = true;
    await _mount(tester, owner);
    expect(find.text('Créer le programme de fidélité'), findsNothing);
    expect(owner.posts, 0);
    await _unmount(tester);
  });

  testWidgets('Profile changes after empty owner collection read', (
    tester,
  ) async {
    final owner = _Owner();
    await _mount(tester, owner);
    await _openForm(tester);
    owner.switchDuringCollectionRead = true;
    await _submit(tester);
    expect(owner.posts, 0);
    expect(find.text('Programme de fidélité créé.'), findsNothing);
    await _unmount(tester);
  });

  testWidgets('Ambiguous write never confirms or silently retries', (
    tester,
  ) async {
    final owner = _Owner()..failWrite = true;
    await _mount(tester, owner);
    await _openForm(tester);
    await _submit(tester);
    expect(owner.posts, 1);
    expect(find.text('Programme de fidélité créé.'), findsNothing);
    expect(find.text('Créer le programme de fidélité'), findsNothing);
    await _unmount(tester);
  });
}
