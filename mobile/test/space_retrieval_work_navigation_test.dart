import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/continuity/space_retrieval_owner_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/presentation/contracts/space_presentation.dart';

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

String _occurrenceRoute({bool fromCollection = true}) => spaceWorkOwnerRoute(
  slug: 'atelier',
  kind: 'occurrence',
  id: 'occ-1',
  section: 'upcoming',
  fromCollection: fromCollection,
)!;

Future<GoRouter> _mount(
  WidgetTester tester, {
  required String initialLocation,
  bool denied = false,
}) async {
  const session = AuthSession(
    accessToken: 'access',
    refreshToken: 'refresh',
    profileId: 'viewer',
  );
  final tokens = MemoryTokenStore(session: session);
  final controller = await ActorContextController.restore(
    profileId: 'viewer',
    store: _ActorStore(),
  );
  addTearDown(controller.dispose);
  final api = MakoloApiClient(
    baseUri: Uri.parse('https://makolo.invalid/'),
    tokenStore: tokens,
    dio: MockClient((request) async {
      expect(request.method, 'GET');
      expect(
        request.url.path,
        '/api/v1/organizations/workspaces/atelier/work/',
      );
      final query = request.url.queryParameters;
      if (denied) return MockResponse(jsonEncode({'detail': 'not found'}), 404);
      final isOccurrence = query['kind'] == 'occurrence';
      expect(query['id'], isOccurrence ? 'occ-1' : 'act-1');
      return MockResponse(
        jsonEncode({
          'space': {'id': 'space-a'},
          'responsibility': 'all',
          'primary_business_label': 'Programmes',
          'archetype': 'generic',
          'selection': {
            'source': {'kind': query['kind'], 'id': query['id']},
            'title': isOccurrence ? 'Session lundi' : 'Programme du collectif',
            'context': {
              if (isOccurrence) 'owner_state_label': 'Réalisation prévue',
              if (isOccurrence)
                'activity': {'id': 'act-1', 'title': 'Programme lié'},
            },
            'state': 'active',
            'capabilities': [],
          },
        }),
        200,
      );
    }).dio,
  );
  addTearDown(api.close);
  final runtime = AppRuntime(
    tokens: tokens,
    session: session,
    actorContext: controller,
    recovery: SessionRecoveryController(),
    api: api,
  );
  final router = GoRouter(
    initialLocation: initialLocation,
    routes: [
      GoRoute(
        path: '/',
        builder: (_, _) => const Scaffold(body: Text('Racine')),
      ),
      GoRoute(
        path: '/space/work',
        builder: (_, _) => const Scaffold(body: Text('Métier principal')),
      ),
      GoRoute(
        path: '/space/:slug/work/:section',
        builder: (context, state) => Scaffold(
          body: Column(
            children: [
              Text('Collection ${state.pathParameters['section']}'),
              TextButton(
                onPressed: () => context.push(_occurrenceRoute()),
                child: const Text('Voir la session'),
              ),
            ],
          ),
        ),
      ),
      GoRoute(
        path: '/space/:slug/retrieval/:kind/:id',
        builder: (context, state) => SpaceRetrievalOwnerScreen(
          runtime: runtime,
          spaceActor: actor,
          kind: state.pathParameters['kind']!,
          id: state.pathParameters['id']!,
          workSection: state.uri.queryParameters['work_section'],
          fromWorkCollection:
              state.uri.queryParameters['work_collection'] == '1',
        ),
      ),
    ],
  );
  addTearDown(router.dispose);
  await tester.pumpWidget(MaterialApp.router(routerConfig: router));
  await tester.pumpAndSettle();
  return router;
}

void main() {
  testWidgets('Direct N3 has one contextual return to its Work collection', (
    tester,
  ) async {
    final router = await _mount(tester, initialLocation: _occurrenceRoute());
    expect(router.canPop(), isFalse);
    expect(find.widgetWithText(AppBar, 'Réalisation'), findsOneWidget);
    expect(find.text('Session lundi'), findsOneWidget);
    expect(find.text('Réalisation prévue'), findsOneWidget);
    expect(find.text('Retour à Métier'), findsNothing);
    expect(find.byTooltip('Navigation'), findsNothing);
    await tester.tap(find.byTooltip('Ouvrir la collection Métier'));
    await tester.pumpAndSettle();
    expect(find.text('Collection upcoming'), findsOneWidget);
  });

  testWidgets('Direct collection return preserves presentation-only criteria', (
    tester,
  ) async {
    final initial = spaceWorkOwnerRoute(
      slug: 'atelier',
      kind: 'occurrence',
      id: 'occ-1',
      section: 'upcoming',
      fromCollection: true,
      query: 'École',
      titleOnly: true,
    )!;
    final router = await _mount(tester, initialLocation: initial);
    await tester.tap(find.byTooltip('Ouvrir la collection Métier'));
    await tester.pumpAndSettle();
    final uri = router.routeInformationProvider.value.uri;
    expect(uri.path, '/space/atelier/work/upcoming');
    expect(uri.queryParameters, {'q': 'École', 'title_only': '1'});
  });

  testWidgets('Direct denied N3 still returns to canonical Work root', (
    tester,
  ) async {
    await _mount(
      tester,
      initialLocation: _occurrenceRoute(fromCollection: false),
      denied: true,
    );
    expect(
      find.text('Ce détail n’est plus autorisé dans ce contexte.'),
      findsOneWidget,
    );
    expect(find.text('Retour à Métier'), findsNothing);
    await tester.tap(find.byTooltip('Ouvrir Métier'));
    await tester.pumpAndSettle();
    expect(find.text('Métier principal'), findsOneWidget);
  });

  testWidgets('Nested N3 retains native back and distinct Work destination', (
    tester,
  ) async {
    final router = await _mount(
      tester,
      initialLocation: '/space/atelier/work/upcoming',
    );
    await tester.tap(find.text('Voir la session'));
    await tester.pumpAndSettle();
    expect(router.canPop(), isTrue);
    expect(find.byType(BackButton), findsOneWidget);
    expect(find.text('Retour à Métier'), findsNothing);
    await tester.tap(find.text('Programme lié'));
    await tester.pumpAndSettle();
    expect(find.widgetWithText(AppBar, 'Activité'), findsOneWidget);
    expect(find.text('Programme du collectif'), findsOneWidget);
    // Back retains the parent N3, not the Work collection.
    await tester.tap(find.byType(BackButton));
    await tester.pumpAndSettle();
    expect(find.text('Session lundi'), findsOneWidget);
    await tester.tap(find.text('Programme lié'));
    await tester.pumpAndSettle();
    // The explicit Work destination is not a duplicate back action.
    await tester.tap(find.byTooltip('Navigation'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Ouvrir la collection Métier'));
    await tester.pumpAndSettle();
    expect(find.text('Collection upcoming'), findsOneWidget);
    expect(router.canPop(), isFalse);
  });
}
