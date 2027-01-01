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
  bool switchDuringAuthorityRead = false;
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
      if (switchDuringAuthorityRead) {
        await tokens.writeSession(foreignSession);
      }
      return reply({
        'space': {'id': 'space-a', 'slug': 'atelier'},
        'authority': {'scope': 'space'},
        'modules': [
          {
            'key': 'partners',
            'scope': 'space',
            'contract_status': 'active',
            'capabilities': [
              'view',
              if (manage) 'manage_partners' else 'view_finance',
            ],
            'links': {
              'partners':
                  '/api/v1/partners/partners/?organization=${invalidLink ? 'other' : 'space-a'}&scope=space',
            },
          },
        ],
      });
    }
    if (path == '/api/v1/partners/partners/') {
      expect(request.url.queryParameters['organization'], 'space-a');
      expect(request.url.queryParameters['scope'], 'space');
      if (request.data == null) return reply(rows);
      posts++;
      expect(request.headers['Authorization'], 'Bearer access');
      expect(manage, isTrue);
      final body = jsonDecode(request.body) as Map;
      expect(body['organization_id'], 'space-a');
      expect(body['name'], 'Maison jeunesse');
      expect(body['kind'], 'ambassador');
      if (failWrite) return reply({'detail': 'unavailable'}, 503);
      final row = {
        'id': 'partner-confirmed',
        'organization': 'space-a',
        'organization_name': 'Atelier',
        'name': body['name'],
        'status': 'active',
      };
      rows.add(row);
      return reply(row, 201);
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
  await tester.tap(find.text('Ajouter un partenaire'));
  await tester.pumpAndSettle();
  await tester.enterText(
    find.widgetWithText(TextFormField, 'Nom du partenaire'),
    'Maison jeunesse',
  );
  await tester.pump();
}

Future<void> _submit(WidgetTester tester) async {
  await tester.tap(find.widgetWithText(FilledButton, 'Ajouter'));
  await tester.pumpAndSettle();
}

Future<void> _unmount(WidgetTester tester) async {
  await tester.pumpWidget(const SizedBox.shrink());
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('Empty collective Appuis adds one confirmed real partner', (
    tester,
  ) async {
    final owner = _Owner();
    await _mount(tester, owner);
    expect(find.text('Ajouter un partenaire'), findsOneWidget);
    await _openForm(tester);
    await _submit(tester);
    expect(owner.posts, 1);
    expect(owner.workspaceReads, greaterThanOrEqualTo(2));
    expect(find.text('Maison jeunesse'), findsOneWidget);
    expect(find.text('Partenaire ajouté.'), findsOneWidget);
    await _unmount(tester);
  });

  testWidgets(
    'A finance reader or foreign owner link cannot offer partner creation',
    (tester) async {
      final owner = _Owner()..manage = false;
      await _mount(tester, owner);
      expect(find.text('Ajouter un partenaire'), findsNothing);
      expect(owner.posts, 0);
      await _unmount(tester);
    },
  );

  testWidgets(
    'Partner authority is revalidated at submission, not carried by the dialog',
    (tester) async {
      final owner = _Owner();
      await _mount(tester, owner);
      await _openForm(tester);
      owner.manage = false;
      await _submit(tester);
      expect(owner.posts, 0);
      expect(find.text('Ajouter un partenaire'), findsNothing);
      expect(find.text('Maison jeunesse'), findsNothing);
      await _unmount(tester);
    },
  );

  testWidgets(
    'A foreign Partner owner link is rejected even with management capability',
    (tester) async {
      final owner = _Owner()..invalidLink = true;
      await _mount(tester, owner);
      expect(find.text('Ajouter un partenaire'), findsNothing);
      expect(owner.posts, 0);
      await _unmount(tester);
    },
  );

  testWidgets(
    'TokenStore changes Profile before owner POST without actor rebuild',
    (tester) async {
      final owner = _Owner();
      await _mount(tester, owner);
      await _openForm(tester);
      owner.switchDuringAuthorityRead = true;
      await _submit(tester);
      expect(owner.workspaceReads, greaterThanOrEqualTo(2));
      expect(owner.tokens.session?.profileId, 'foreign-viewer');
      expect(owner.posts, 0);
      expect(find.text('Maison jeunesse'), findsNothing);
      expect(find.text('Partenaire ajouté.'), findsNothing);
      expect(find.text('Ajouter un partenaire'), findsNothing);
      await _unmount(tester);
    },
  );

  testWidgets('TokenStore changes Profile while confirmation dialog is open', (
    tester,
  ) async {
    final owner = _Owner();
    await _mount(tester, owner);
    await _openForm(tester);
    final previousReads = owner.workspaceReads;
    await owner.tokens.writeSession(_Owner.foreignSession);
    await _submit(tester);
    expect(owner.workspaceReads, previousReads);
    expect(owner.posts, 0);
    expect(find.text('Partenaire ajouté.'), findsNothing);
    expect(find.text('Ajouter un partenaire'), findsNothing);
    await _unmount(tester);
  });

  testWidgets('A new login of the same Profile cannot reuse a partner form', (
    tester,
  ) async {
    final owner = _Owner();
    await _mount(tester, owner);
    await _openForm(tester);
    final previousReads = owner.workspaceReads;
    await owner.tokens.writeSession(
      const AuthSession(
        accessToken: 'new-access',
        refreshToken: 'new-refresh',
        profileId: 'viewer',
        localSessionId: 'new-lineage',
      ),
    );
    await _submit(tester);
    expect(owner.workspaceReads, previousReads);
    expect(owner.posts, 0);
    expect(find.text('Partenaire ajouté.'), findsNothing);
    expect(find.text('Maison jeunesse'), findsNothing);
    expect(find.text('Ajouter un partenaire'), findsNothing);
    await _unmount(tester);
  });

  testWidgets(
    'Uncertain partner creation never displays confirmation or silently resubmits',
    (tester) async {
      final owner = _Owner()..failWrite = true;
      await _mount(tester, owner);
      await _openForm(tester);
      await _submit(tester);
      expect(owner.posts, 1);
      expect(find.text('Maison jeunesse'), findsNothing);
      expect(find.text('Partenaire ajouté.'), findsNothing);
      expect(find.text('Ajouter un partenaire'), findsNothing);
      expect(find.textContaining('Création non confirmée'), findsOneWidget);
      await _unmount(tester);
    },
  );
}
