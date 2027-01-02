import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/features/space/space_work_owner_actions.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/space/space_work_create_activity_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

final actor = SpaceActorContext(
  space: SpaceActorIdentity(id: 'space-a', slug: 'atelier'),
);

class _ActorStore implements ActorContextStore {
  @override
  Future<ActorContext> readActorContext(String profileId) async => actor;
  @override
  Future<void> writeActorContext(
    String profileId,
    ActorContext context,
  ) async {}
  @override
  Future<void> removeActorContext(String profileId) async {}
}

const session = AuthSession(
  accessToken: 'a',
  refreshToken: 'r',
  profileId: 'viewer',
  localSessionId: 'lineage',
);
const base =
    '/api/v1/organizations/workspaces/atelier/work/activities/act/draft/';
Map<String, dynamic> data(
  String title,
  String revision, {
  String status = 'draft',
  String archetype = 'generic',
}) => {
  'space': {'id': 'space-a', 'slug': 'atelier'},
  'archetype': archetype,
  'activity': {
    'id': 'act',
    'title': title,
    'short_description': '',
    'description': '',
    'visibility': 'private',
    'revision': revision,
    'status': status,
    'editable': status == 'draft',
  },
};
Future<(ActorContextController, MemoryTokenStore)> mount(
  WidgetTester tester,
  MockHandler handler,
) async {
  tester.view.physicalSize = const Size(900, 1600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  final tokens = MemoryTokenStore(session: session);
  final controller = await ActorContextController.restore(
    profileId: 'viewer',
    store: _ActorStore(),
  );
  addTearDown(controller.dispose);
  final api = MakoloApiClient(
    baseUri: Uri.parse('https://makolo.invalid/'),
    tokenStore: tokens,
    dio: MockClient(handler).dio,
  );
  addTearDown(api.close);
  final runtime = AppRuntime(
    tokens: tokens,
    session: session,
    actorContext: controller,
    recovery: SessionRecoveryController(),
    api: api,
  );
  await tester.pumpWidget(
    MaterialApp(
      home: SpaceWorkCreateActivityScreen(
        runtime: runtime,
        actor: actor,
        isCommunity: false,
        activityId: 'act',
      ),
    ),
  );
  await tester.pumpAndSettle();
  return (controller, tokens);
}

Future<void> tapVisible(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('draft handoff requires exact Activity and Space owner route', (
    tester,
  ) async {
    Map<String, dynamic> handoff(String path, String id) => {
      'channel': 'api',
      'intent': 'edit_activity_draft',
      'url': path,
      'owner': {'kind': 'activity', 'id': id},
    };
    final router = GoRouter(
      routes: [
        GoRoute(
          path: '/',
          builder: (_, _) => Scaffold(
            body: SpaceWorkOwnerActions(
              slug: 'atelier',
              sourceKind: 'activity',
              sourceId: 'act',
              archetype: 'generic',
              handoffs: [
                handoff(base.replaceFirst('atelier', 'other'), 'act'),
                handoff(base.replaceFirst('/act/', '/foreign/'), 'foreign'),
                handoff('https://other.invalid$base', 'act'),
                handoff(base, 'act'),
              ],
            ),
          ),
        ),
        GoRoute(
          path: '/space/atelier/work/activities/act/draft',
          builder: (_, _) => const Scaffold(body: Text('Brouillon owner')),
        ),
      ],
    );
    addTearDown(router.dispose);
    await tester.pumpWidget(MaterialApp.router(routerConfig: router));
    expect(find.text('Modifier le brouillon'), findsOneWidget);
    await tester.tap(find.text('Modifier le brouillon'));
    await tester.pumpAndSettle();
    expect(find.text('Brouillon owner'), findsOneWidget);
  });
  testWidgets(
    'edit same Activity and publish only the confirmed saved revision',
    (tester) async {
      int patch = 0, post = 0;
      await mount(tester, (req) async {
        expect(req.url.queryParameters['responsibility'], 'all');
        if (req.method == 'GET') {
          expect(req.url.path, base);
          return MockResponse(jsonEncode(data('Atelier', 'r1')), 200);
        }
        final body = jsonDecode(req.body) as Map;
        if (req.method == 'PATCH') {
          patch++;
          expect(req.url.path, base);
          expect(body['title'], 'Atelier corrigé');
          expect(body['revision'], 'r1');
          expect(body.containsKey('status'), false);
          return MockResponse(jsonEncode(data('Atelier corrigé', 'r2')), 200);
        }
        post++;
        expect(req.url.path, '${base}publish/');
        expect(body, {'revision': 'r2', 'confirm': true});
        return MockResponse(
          jsonEncode(data('Atelier corrigé', 'r3', status: 'published')),
          200,
        );
      });
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Nom de l’activité'),
        'Atelier corrigé',
      );
      await tester.pumpAndSettle();
      final publish = find.text('Publier l’activité');
      await tapVisible(tester, publish);
      expect(find.text('Publier cette activité ?'), findsNothing);
      expect(post, 0);
      await tapVisible(tester, find.text('Enregistrer le brouillon'));
      expect(patch, 1);
      await tapVisible(tester, publish);
      expect(find.text('Publier cette activité ?'), findsOneWidget);
      await tester.tap(find.text('Publier'));
      await tester.pumpAndSettle();
      expect(post, 1);
      expect(find.text('Activité publiée.'), findsOneWidget);
    },
  );

  testWidgets('Commerce generic owner opens the same draft confirmation', (
    tester,
  ) async {
    int posts = 0;
    await mount(tester, (req) async {
      if (req.method == 'GET') {
        return MockResponse(
          jsonEncode(data('Kits', 'r1', archetype: 'commerce')),
          200,
        );
      }
      posts++;
      expect(req.method, 'POST');
      expect(req.url.path, '${base}publish/');
      expect(jsonDecode(req.body), {'revision': 'r1', 'confirm': true});
      return MockResponse(
        jsonEncode(
          data('Kits', 'r2', status: 'published', archetype: 'commerce'),
        ),
        200,
      );
    });
    expect(find.text('Préparer l’activité commerciale'), findsWidgets);
    await tapVisible(tester, find.text('Publier l’activité'));
    expect(posts, 0);
    await tester.tap(find.text('Publier'));
    await tester.pumpAndSettle();
    expect(posts, 1);
    expect(find.text('Activité publiée.'), findsOneWidget);
  });

  testWidgets(
    'stale publication does not assert success or automatically retry; new login cancels old confirmation',
    (tester) async {
      int posts = 0, gets = 0;
      final (_, tokens) = await mount(tester, (req) async {
        if (req.method == 'GET') {
          gets++;
          return MockResponse(jsonEncode(data('Atelier', 'r$gets')), 200);
        }
        posts++;
        return const MockResponse('{"detail":"changed"}', 409);
      });
      final publish = find.text('Publier l’activité');
      await tapVisible(tester, publish);
      await tester.tap(find.text('Publier'));
      await tester.pumpAndSettle();
      expect(posts, 1);
      expect(find.textContaining('Résultat non confirmé'), findsOneWidget);
      expect(find.text('Activité publiée.'), findsNothing);
      await tapVisible(tester, find.text('Relire la version enregistrée'));
      expect(gets, 2);
      await tapVisible(tester, publish);
      await tokens.writeSession(
        const AuthSession(
          accessToken: 'new',
          refreshToken: 'new-r',
          profileId: 'viewer',
          localSessionId: 'new-lineage',
        ),
      );
      await tester.tap(find.text('Publier'));
      await tester.pumpAndSettle();
      expect(posts, 1);
      expect(find.text('Activité publiée.'), findsNothing);
      expect(find.text('Sélectionnez votre Espace autorisé.'), findsOneWidget);
    },
  );
}
