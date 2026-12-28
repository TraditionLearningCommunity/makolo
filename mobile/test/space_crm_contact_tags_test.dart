import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/continuity/space_retrieval_owner_screen.dart';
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

class _Owner {
  bool manage = true;
  bool foreignLink = false;
  bool switchDuringRead = false;
  bool assigned = false;
  bool failWrite = false;
  int reads = 0;
  int posts = 0;
  int deletes = 0;
  late MemoryTokenStore tokens;
  static const suffix = '?organization=space-a&scope=space';
  static const root = '/api/v1/crm/contacts/contact-a/tags/';
  static const detail = '/api/v1/crm/contacts/contact-a/360/';
  static const tag = {
    'id': 'tag-a',
    'organization_id': 'space-a',
    'name': 'Suivi',
  };

  MockResponse reply(Object value, [int status = 200]) =>
      MockResponse(jsonEncode(value), status);

  Future<MockResponse> handle(MockRequest request) async {
    final path = request.url.path;
    expect(request.headers['Authorization'], 'Bearer access');
    if (path == '/api/v1/organizations/workspaces/atelier/relationships/') {
      expect(request.url.queryParameters, {
        'kind': 'crm_contact',
        'id': 'contact-a',
      });
      return reply({
        'authority': {'scope': 'space'},
        'selection': {
          'kind': 'crm_contact',
          'id': 'contact-a',
          'label': 'Client à suivre',
          'owner_identity': 'Client à suivre',
          'relation_type': 'Contact CRM',
          'links': {
            'owner_api':
                '$detail?organization=${foreignLink ? 'other-space' : 'space-a'}&scope=space',
          },
        },
      });
    }
    expect(request.url.queryParameters, {
      'organization': 'space-a',
      'scope': 'space',
    });
    if (path == detail) {
      reads++;
      if (switchDuringRead) {
        await tokens.writeSession(
          const AuthSession(
            accessToken: 'other-access',
            refreshToken: 'other-refresh',
            profileId: 'other-profile',
          ),
        );
      }
      return reply({
        'scope': {'kind': 'space', 'organization_id': 'space-a'},
        'contact': {
          'id': 'contact-a',
          'organization_id': 'space-a',
          'name': 'Client à suivre',
        },
        'assigned_tags': [
          if (assigned) {...tag, if (manage) 'remove': '${root}tag-a/$suffix'},
        ],
        'available_tags': [if (!assigned && manage) tag],
        'capabilities': [if (manage) 'manage_tags'],
        'links': {if (manage) 'assign_tag': '$root$suffix'},
      });
    }
    if (request.method == 'POST' && path == root) {
      posts++;
      expect(manage, isTrue);
      expect(jsonDecode(request.body), {'tag_id': 'tag-a'});
      if (failWrite) return reply({'detail': 'uncertain'}, 503);
      assigned = true;
      return reply({
        'contact': {'id': 'contact-a', 'organization_id': 'space-a'},
        'tag_id': 'tag-a',
        'assigned': true,
      });
    }
    if (request.method == 'DELETE' && path == '${root}tag-a/') {
      deletes++;
      expect(manage, isTrue);
      assigned = false;
      return const MockResponse('', 204);
    }
    return reply({'detail': 'not found'}, 404);
  }
}

Future<void> _mount(WidgetTester tester, _Owner owner) async {
  const session = AuthSession(
    accessToken: 'access',
    refreshToken: 'refresh',
    profileId: 'viewer',
  );
  final tokens = owner.tokens = MemoryTokenStore(session: session);
  final controller = await ActorContextController.restore(
    profileId: 'viewer',
    store: _ActorStore(),
  );
  addTearDown(controller.dispose);
  final api = MakoloApiClient(
    baseUri: Uri.parse('https://makolo.invalid/'),
    tokenStore: tokens,
    dio: MockClient(owner.handle).dio,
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
      home: SpaceRetrievalOwnerScreen(
        runtime: runtime,
        spaceActor: actor,
        kind: 'crm_contact',
        id: 'contact-a',
      ),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> _openAdd(WidgetTester tester) async {
  await tester.tap(
    find.widgetWithText(OutlinedButton, 'Ajouter une étiquette'),
  );
  await tester.pumpAndSettle();
  await tester.tap(find.text('Suivi'));
  await tester.pumpAndSettle();
}

Future<void> _confirm(WidgetTester tester) async {
  await tester.tap(find.widgetWithText(FilledButton, 'Confirmer'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'CRM contact owner adds and removes same tag, observes server result',
    (tester) async {
      final owner = _Owner();
      await _mount(tester, owner);
      expect(find.text('Client à suivre'), findsWidgets);
      expect(find.text('Aucune étiquette.'), findsOneWidget);
      await _openAdd(tester);
      await _confirm(tester);
      expect(owner.posts, 1);
      expect(find.text('Suivi'), findsOneWidget);
      expect(find.text('Étiquette ajoutée.'), findsOneWidget);
      await tester.tap(find.byTooltip('Retirer Suivi'));
      await tester.pumpAndSettle();
      await _confirm(tester);
      expect(owner.deletes, 1);
      expect(find.text('Aucune étiquette.'), findsOneWidget);
      expect(find.text('Étiquette retirée.'), findsOneWidget);
      expect(owner.reads, 5);
    },
  );

  testWidgets('Reader can see tags but no mutations', (tester) async {
    final owner = _Owner()
      ..manage = false
      ..assigned = true;
    await _mount(tester, owner);
    expect(find.text('Suivi'), findsOneWidget);
    expect(find.byTooltip('Retirer Suivi'), findsNothing);
    expect(find.text('Ajouter une étiquette'), findsNothing);
    expect(owner.posts, 0);
  });

  testWidgets('Stale management permission blocks write', (tester) async {
    final owner = _Owner();
    await _mount(tester, owner);
    await _openAdd(tester);
    owner.manage = false;
    await _confirm(tester);
    expect(owner.posts, 0);
    expect(find.text('Ajouter une étiquette'), findsNothing);
  });

  testWidgets(
    'Profile changes while fresh owner read completes; no wrong POST',
    (tester) async {
      final owner = _Owner();
      await _mount(tester, owner);
      await _openAdd(tester);
      owner.switchDuringRead = true;
      await _confirm(tester);
      expect(owner.posts, 0);
      expect(find.text('Étiquette ajoutée.'), findsNothing);
    },
  );

  testWidgets('Foreign contact owner handoff is not fetched', (tester) async {
    final owner = _Owner()..foreignLink = true;
    await _mount(tester, owner);
    expect(owner.reads, 0);
    expect(find.text('Ajouter une étiquette'), findsNothing);
    expect(find.text('Client à suivre'), findsNothing);
  });

  testWidgets('Uncertain owner write never claims success or retries', (
    tester,
  ) async {
    final owner = _Owner()..failWrite = true;
    await _mount(tester, owner);
    await _openAdd(tester);
    await _confirm(tester);
    expect(owner.posts, 1);
    expect(find.text('Aucune étiquette.'), findsOneWidget);
    expect(find.text('Étiquette ajoutée.'), findsNothing);
  });
}
