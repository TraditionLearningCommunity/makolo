import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/space/space_repository.dart';
import 'package:makolo_mobile/features/space/space_work_create_activity_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';
import 'package:makolo_mobile/sync/sync_source.dart';

import 'dio_testing.dart';
import 'fakes.dart';

class _ActorStore implements ActorContextStore {
  _ActorStore(this.actor);
  ActorContext actor;
  @override
  Future<ActorContext> readActorContext(String profileId) async => actor;
  @override
  Future<void> writeActorContext(String profileId, ActorContext context) async {
    actor = context;
  }

  @override
  Future<void> removeActorContext(String profileId) async {
    actor = const PersonalActorContext();
  }
}

// Verify that the screen requests the canonical owner refresh, without
// coupling a UI navigation test to the synchronization engine's own tests.
class _WorkSync extends SyncEngine {
  _WorkSync({
    required super.api,
    required super.store,
    required super.database,
    required super.profileId,
  });

  final List<String> refreshed = [];
  @override
  Future<void> refreshSource(SyncSourceDefinition source) async {
    refreshed.add(source.path);
  }
}

void main() {
  testWidgets('Commercial draft uses exact owner response and reloads its depth', (
    tester,
  ) async {
    final actor = SpaceActorContext(
      space: SpaceActorIdentity(id: 'space-c', slug: 'commerce-c'),
    );
    final controller = await ActorContextController.restore(
      profileId: 'viewer',
      store: _ActorStore(actor),
    );
    addTearDown(controller.dispose);
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final store = ProfileStore(db, 'viewer');
    const session = AuthSession(
      accessToken: 'access',
      refreshToken: 'refresh',
      profileId: 'viewer',
    );
    final tokens = MemoryTokenStore(session: session);
    final requests = <MockRequest>[];
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        requests.add(request);
        return MockResponse(
          jsonEncode({
            'space': {'id': 'space-c', 'slug': 'commerce-c'},
            'archetype': 'commerce',
            'activity': {'id': 'draft-1', 'title': 'Kits', 'status': 'draft'},
          }),
          201,
        );
      }).dio,
    );
    addTearDown(api.close);
    final sync = _WorkSync(
      api: api,
      store: store,
      database: db,
      profileId: 'viewer',
    );
    final runtime = AppRuntime(
      tokens: tokens,
      session: session,
      recovery: SessionRecoveryController(),
      actorContext: controller,
      database: db,
      store: store,
      api: api,
      space: WorkspaceContextRepository(
        database: db,
        store: store,
        profileId: 'viewer',
        actorContext: controller,
        sync: sync,
      ),
    );
    final router = GoRouter(
      initialLocation: '/create',
      routes: [
        GoRoute(
          path: '/create',
          builder: (_, _) => SpaceWorkCreateActivityScreen(
            runtime: runtime,
            actor: actor,
            isCommunity: false,
            archetype: 'commerce',
          ),
        ),
        GoRoute(
          path: '/space/:slug/retrieval/:kind/:id',
          builder: (_, state) => Scaffold(
            body: Text(
              '${state.pathParameters['slug']}/${state.pathParameters['kind']}/'
              '${state.pathParameters['id']}:${state.uri.queryParameters['work_section']}',
            ),
          ),
        ),
      ],
    );
    addTearDown(router.dispose);
    await tester.pumpWidget(MaterialApp.router(routerConfig: router));
    await tester.pumpAndSettle();
    expect(find.text('Préparer une activité commerciale'), findsWidgets);
    await tester.enterText(find.byType(TextFormField).first, 'Kits');
    final submit = find.text('Créer en brouillon');
    await tester.scrollUntilVisible(
      submit,
      250,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(submit);
    await tester.pumpAndSettle();

    expect(requests.length, 1);
    expect(
      requests.single.url.path,
      '/api/v1/organizations/workspaces/commerce-c/work/activities/',
    );
    expect(jsonDecode(requests.single.body)['title'], 'Kits');
    expect(sync.refreshed.single, contains('/work/'));
    expect(
      find.text('commerce-c/activity/draft-1:preparation'),
      findsOneWidget,
    );
  });
}
