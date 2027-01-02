import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/space/space_passport_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

class _Store implements ActorContextStore {
  ActorContext current = const PersonalActorContext();

  @override
  Future<ActorContext> readActorContext(String profileId) async => current;

  @override
  Future<void> writeActorContext(String profileId, ActorContext value) async {
    current = value;
  }

  @override
  Future<void> removeActorContext(String profileId) async {
    current = const PersonalActorContext();
  }
}

Map<String, dynamic> _source({bool many = false}) => {
  'subject_kind': 'space',
  'subject_id': 'space-1',
  'slug': 'atelier',
  'variant': 'complete',
  'public_profile_enabled': true,
  'public_path': '/atelier/',
  'public_url': 'https://public.makolo.test/atelier/',
  'identity': {
    'name': 'Atelier collectif',
    'headline': 'Organisation',
    'bio': 'Présentation collective.',
    'location': 'Lubumbashi, CD',
    'links': [
      {'label': 'Site web', 'url': 'https://atelier.example.test'},
    ],
    'owner_details': {
      'email': 'prive@atelier.example.test',
      'phone': '+243810000000',
    },
  },
  'activities': [
    if (many) ...[
      for (var i = 0; i < 8; i++)
        {'id': 'activity-$i', 'title': 'Date collective $i'},
      {'id': 'same-1', 'title': 'Homonyme'},
      {'id': 'same-2', 'title': 'Homonyme'},
    ],
    {
      'id': 'activity-public',
      'title': 'Atelier public',
      'status': 'Publié',
      'topic_codes': ['culture'],
    },
    {
      'id': 'activity-private',
      'title': 'Réunion interne',
      'status': 'Publié',
      'topic_codes': ['finance'],
    },
  ],
  'established': {'trust_verifications': const []},
  'issued': {'credential_summary': const []},
  'collectives': {
    'space_teams': ['Équipe interne'],
  },
  'topic_options': [
    {'code': 'culture', 'label': 'Culture'},
  ],
  'composition': {
    'schema_version': 1,
    'public_identity': {
      'name': 'Atelier collectif',
      'headline': 'Organisation',
      'bio': 'Présentation collective.',
      'location': 'Lubumbashi, CD',
      'links': [
        {'label': 'Site web', 'url': 'https://atelier.example.test'},
      ],
    },
    'public_ids': {
      'activities': [
        'activity-public',
        if (many) ...[
          for (var i = 0; i < 8; i++) 'activity-$i',
          'same-1',
          'same-2',
        ],
      ],
    },
    'public_trust': const [],
    'public_credentials': const [],
  },
};

void main() {
  testWidgets('Space Passport uses one owner fetch for all four variants', (
    tester,
  ) async {
    final store = _Store();
    final actor = await ActorContextController.restore(
      profileId: 'profile-1',
      store: store,
    );
    addTearDown(actor.dispose);
    await actor.selectSpace(SpaceActorIdentity(id: 'space-1', slug: 'atelier'));
    var fetches = 0;
    var published = true;
    final tokens = MemoryTokenStore(
      session: const AuthSession(
        profileId: 'profile-1',
        accessToken: 'access',
        refreshToken: 'refresh',
      ),
    );
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        if (request.url.path ==
            '/api/v1/organizations/workspaces/atelier/passport/') {
          fetches++;
          return MockResponse(
            jsonEncode({
              'meta': {
                'projection': 'space.passport',
                'schema_version': 1,
                'scope': 'space',
                'generated_at': '2026-11-03T08:00:00Z',
              },
              'data': {
                ..._source(),
                if (!published) ...{
                  'public_profile_enabled': false,
                  'public_path': null,
                  'public_url': null,
                },
              },
            }),
            200,
          );
        }
        throw StateError('Unexpected request');
      }).dio,
    );
    addTearDown(api.close);
    final runtime = AppRuntime(
      tokens: tokens,
      session: tokens.session,
      recovery: SessionRecoveryController(),
      actorContext: actor,
      api: api,
    );

    await tester.pumpWidget(
      MaterialApp(
        home: SpacePassportScreen(runtime: runtime, slug: 'atelier'),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Atelier collectif'), findsOneWidget);
    expect(find.byTooltip('Versions datées'), findsOneWidget);
    expect(find.byTooltip('PDF'), findsOneWidget);
    expect(fetches, 1);

    await tester.tap(find.text('Public'));
    await tester.pumpAndSettle();
    expect(find.text('Atelier collectif'), findsOneWidget);
    await tester.tap(find.text('Thématique'));
    await tester.pumpAndSettle();
    expect(find.text('Atelier collectif'), findsOneWidget);
    await tester.tap(find.text('Personnalisé'));
    await tester.pumpAndSettle();
    expect(fetches, 1);

    await tester.tap(find.byTooltip('Partager le Passeport'));
    await tester.pumpAndSettle();
    expect(find.text('Partager le PDF'), findsOneWidget);
    expect(find.text('Partager dans Makolo'), findsOneWidget);
    expect(find.text('Partager le lien public'), findsOneWidget);
    expect(find.text('Copier le lien du Passeport'), findsOneWidget);
    expect(find.text('Partager une ancienne version'), findsNothing);

    // The share actions are a modal bottom sheet, not an AppBar route.
    expect(await tester.binding.handlePopRoute(), isTrue);
    await tester.pumpAndSettle();
    expect(find.text('Partager le PDF'), findsNothing);
    expect(fetches, 1);
    await tester.tap(find.byTooltip('Partager le Passeport'));
    await tester.pumpAndSettle();
    published = false;
    await tester.tap(find.text('Partager le lien public'));
    await tester.pumpAndSettle();
    expect(fetches, 2);
    expect(find.text('Passeport public indisponible.'), findsOneWidget);
    await tester.tap(find.byTooltip('Partager le Passeport'));
    await tester.pumpAndSettle();
    expect(
      tester
          .widget<ListTile>(
            find.ancestor(
              of: find.text('Partager le lien public'),
              matching: find.byType(ListTile),
            ),
          )
          .enabled,
      isFalse,
    );
    await tester.binding.handlePopRoute();
    await tester.pumpAndSettle();
    await actor.selectPersonal();
    await tester.pumpAndSettle();
    expect(find.text('Atelier collectif'), findsNothing);
    expect(
      find.text(
        'Impossible de consulter le Passeport de cet Espace actuellement.',
      ),
      findsOneWidget,
    );
  });
  testWidgets(
    'Space custom selection keeps exact exclusions and resets on actor departure',
    (tester) async {
      final store = _Store();
      final actor = await ActorContextController.restore(
        profileId: 'profile-1',
        store: store,
      );
      addTearDown(actor.dispose);
      await actor.selectSpace(
        SpaceActorIdentity(id: 'space-1', slug: 'atelier'),
      );
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          profileId: 'profile-1',
          accessToken: 'access',
          refreshToken: 'refresh',
        ),
      );
      var fetches = 0;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          expect(request.method, 'GET');
          expect(
            request.url.path,
            '/api/v1/organizations/workspaces/atelier/passport/',
          );
          fetches++;
          return MockResponse(
            jsonEncode({
              'meta': {
                'projection': 'space.passport',
                'schema_version': 1,
                'scope': 'space',
                'generated_at': '2026-11-03T08:00:00Z',
              },
              'data': _source(many: true),
            }),
            200,
          );
        }).dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: tokens.session,
        recovery: SessionRecoveryController(),
        actorContext: actor,
        api: api,
      );
      await tester.pumpWidget(
        MaterialApp(
          home: SpacePassportScreen(runtime: runtime, slug: 'atelier'),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.text('Personnalisé'));
      await tester.pumpAndSettle();
      final group = find.byKey(const ValueKey('passport-selection-activities'));
      final heading = find.descendant(
        of: group,
        matching: find.text('Activités'),
      );
      await tester.ensureVisible(heading);
      expect(
        find.descendant(
          of: group,
          matching: find.text('11 sur 11 proposés inclus'),
        ),
        findsOneWidget,
      );
      await tester.tap(heading);
      await tester.pumpAndSettle();
      final query = find.byKey(
        const ValueKey('passport-selection-query-activities'),
      );
      await tester.ensureVisible(query);
      await tester.enterText(query, 'interne');
      await tester.pumpAndSettle();
      expect(
        find.byKey(
          const ValueKey('passport-choice-activities-activity-private'),
        ),
        findsNothing,
      );
      await tester.enterText(query, 'Homonyme');
      await tester.pumpAndSettle();
      final first = find.byKey(
        const ValueKey('passport-choice-activities-same-1'),
      );
      final second = find.byKey(
        const ValueKey('passport-choice-activities-same-2'),
      );
      await tester.ensureVisible(first);
      await tester.tap(first);
      await tester.pumpAndSettle();
      expect(tester.widget<CheckboxListTile>(first).value, isFalse);
      expect(tester.widget<CheckboxListTile>(second).value, isTrue);
      FocusManager.instance.primaryFocus?.unfocus();
      await tester.pumpAndSettle();
      await tester.ensureVisible(heading);
      await tester.pumpAndSettle();
      expect(heading.hitTestable(), findsOneWidget);
      await tester.tap(heading);
      await tester.pumpAndSettle();
      expect(
        find.descendant(
          of: group,
          matching: find.text('10 sur 11 proposés inclus'),
        ),
        findsOneWidget,
      );
      await tester.ensureVisible(heading);
      await tester.pumpAndSettle();
      expect(heading.hitTestable(), findsOneWidget);
      await tester.tap(heading);
      await tester.pumpAndSettle();
      await tester.ensureVisible(first);
      expect(tester.widget<CheckboxListTile>(first).value, isFalse);
      expect(fetches, 1);
      await actor.selectPersonal();
      await tester.pumpAndSettle();
      expect(group, findsNothing);
      await actor.selectSpace(
        SpaceActorIdentity(id: 'space-1', slug: 'atelier'),
      );
      await tester.pumpAndSettle();
      expect(group, findsNothing);
      // Departure retires the old route. Re-entering a Space requires a
      // normal new Passport opening, not reviving the previous editor.
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpAndSettle();
      await tester.pumpWidget(
        MaterialApp(
          home: SpacePassportScreen(runtime: runtime, slug: 'atelier'),
        ),
      );
      await tester.pumpAndSettle();
      expect(fetches, 2);
      await tester.tap(find.text('Personnalisé'));
      await tester.pumpAndSettle();
      await tester.ensureVisible(heading);
      expect(
        find.descendant(
          of: group,
          matching: find.text('11 sur 11 proposés inclus'),
        ),
        findsOneWidget,
      );
      expect(fetches, 2);
    },
  );
}
