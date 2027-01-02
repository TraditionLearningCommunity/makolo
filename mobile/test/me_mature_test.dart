import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/features/me/me_collectives_screen.dart';
import 'package:makolo_mobile/design/behavior_primitives.dart';
import 'package:makolo_mobile/design/presentation_layout.dart';
import 'package:makolo_mobile/design/surface_states.dart';
import 'package:makolo_mobile/features/me/me_screen.dart';
import 'package:makolo_mobile/features/me/me_selector.dart';
import 'package:makolo_mobile/presentation/possibilities/discovery_save_icon.dart';
import 'package:makolo_mobile/repositories/personal_repository.dart';
import 'package:makolo_mobile/sync/owner_source_state.dart';
import 'package:makolo_mobile/sync/sync_status.dart';

import 'support/presentation_harness.dart';

StoredProjection _projection(
  Map<String, dynamic> payload, {
  DateTime? freshUntil,
}) {
  return StoredProjection(
    kind: 'personal.me',
    schemaVersion: 1,
    payload: payload,
    receivedAt: DateTime.utc(2026, 10, 3, 12),
    sourceGeneratedAt: DateTime.utc(2026, 10, 3, 12),
    lastVerifiedOnlineAt: DateTime.utc(2026, 10, 3, 12),
    freshUntil: freshUntil,
    freshnessPolicyId: 'personal.me',
  );
}

Map<String, dynamic> _emptyBounded() => {
  'count': 0,
  'items': <Object>[],
  'has_more': false,
};

Map<String, dynamic> _fullPayload({bool supportAvailable = false}) {
  return {
    'identity': {
      'kind': 'profile',
      'id': 'profile-1',
      'display_name': 'Gilbert Bemwiz',
      'profession': 'Ingénieur',
      'bio': 'Construire ce qui facilite la suite.',
      'location': {'city': 'Lubumbashi', 'country': 'RDC'},
    },
    'passport': {
      'available': true,
      'links': {'api': '/api/v1/me/passport/'},
    },
    'considerations': {
      'interests': {
        'count': 1,
        'items': [
          {
            'id': 'interest-1',
            'topic': {'id': 'topic-1', 'code': 'tech', 'label': 'Technologie'},
          },
        ],
        'has_more': false,
      },
      'open_to': _emptyBounded(),
      'watches': _emptyBounded(),
      'bookmarks': _emptyBounded(),
      'followed_spaces': _emptyBounded(),
      'followed_profiles': _emptyBounded(),
    },
    'collectives': {
      'authorized_spaces': {
        'count': 1,
        'items': [
          {
            'kind': 'space',
            'id': 'space-1',
            'name': 'Espace Makolo',
            'relationship': 'authorized_context',
            'can_act': true,
          },
        ],
        'has_more': false,
      },
      'teams': {
        'count': 1,
        'items': [
          {
            'kind': 'team',
            'id': 'team-1',
            'name': 'Équipe terrain',
            'space': {'id': 'space-1', 'name': 'Espace Makolo'},
          },
        ],
        'has_more': false,
      },
      'groups': {
        'count': 1,
        'items': [
          {
            'kind': 'group',
            'id': 'group-1',
            'name': 'Groupe local',
            'owner': {
              'kind': 'space',
              'id': 'space-1',
              'name': 'Espace Makolo',
            },
          },
        ],
        'has_more': false,
      },
    },
    'resources': {
      'documents': {
        'count': 1,
        'items': [
          {
            'kind': 'personal_asset',
            'id': 'asset-1',
            'title': 'Passeport.pdf',
            'asset_kind_label': 'Document',
            'sensitivity_label': 'Privé',
          },
        ],
        'has_more': false,
      },
      'proofs': {
        'count': 1,
        'items': [
          {
            'kind': 'proof',
            'id': 'proof-1',
            'proof_type': 'attendance',
            'proof_type_label': 'Participation',
            'status_label': 'Établie',
          },
        ],
        'has_more': false,
      },
      'credentials': {
        'count': 1,
        'items': [
          {
            'kind': 'credential',
            'id': 'credential-1',
            'title': 'CCNA',
            'credential_type_label': 'Certification',
            'status_label': 'Valide',
          },
        ],
        'has_more': false,
      },
    },
    'support': {
      'recognition': {
        'available': supportAvailable,
        'needs_response': supportAvailable,
      },
      'loyalty': {'available': false},
      'partners': {'available': false},
    },
    'links': {
      'self': '/api/v1/me/',
      'passport': '/api/v1/me/passport/',
      'resources': '/api/v1/me/resources/',
      'accesses': '/api/v1/me/accesses/',
      'history': '/api/v1/me/history/',
    },
  };
}

Map<String, dynamic> _sparsePayload() {
  return {
    'identity': {
      'kind': 'profile',
      'id': 'profile-1',
      'display_name': 'Gilbert Bemwiz',
    },
    'passport': {
      'available': false,
      'links': {'api': '/api/v1/me/passport/'},
    },
    'considerations': {
      'interests': _emptyBounded(),
      'open_to': _emptyBounded(),
      'watches': _emptyBounded(),
      'bookmarks': _emptyBounded(),
      'followed_spaces': _emptyBounded(),
      'followed_profiles': _emptyBounded(),
    },
    'collectives': {
      'authorized_spaces': _emptyBounded(),
      'teams': _emptyBounded(),
      'groups': _emptyBounded(),
    },
    'resources': {
      'documents': _emptyBounded(),
      'proofs': _emptyBounded(),
      'credentials': _emptyBounded(),
    },
    'support': {
      'recognition': {'available': false},
      'loyalty': {'available': false},
      'partners': {'available': false},
    },
    'links': {'self': '/api/v1/me/'},
  };
}

void main() {
  const selector = MeSelector();
  final now = DateTime.utc(2026, 10, 3, 13);

  test('selector adapts the real personal.me shape without mixing owners', () {
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
    );

    expect(selection.presentation.identityLabel, 'Gilbert Bemwiz');
    expect(selection.identitySubtitle, 'Ingénieur · Lubumbashi, RDC');
    expect(
      selection.territories.map((territory) => territory.presentation.key),
      ['passport', 'accesses', 'considerations', 'collectives', 'resources'],
    );

    final resources = selection.territories.singleWhere(
      (territory) => territory.presentation.key == 'resources',
    );
    expect(resources.items.map((item) => item.destination.kind), [
      'resource_collection',
      'personal_asset',
      'proof',
      'credential',
    ]);
    expect(
      resources.items
          .where(
            (item) =>
                item.destination.kind == 'personal_asset' ||
                item.destination.kind == 'proof' ||
                item.destination.kind == 'credential',
          )
          .every((item) => item.canOpen),
      isTrue,
    );

    final collectives = selection.territories.singleWhere(
      (territory) => territory.presentation.key == 'collectives',
    );
    expect(collectives.items.map((item) => item.subtitle), [
      'Peut agir pour cet Espace',
      'Équipe · Espace Makolo',
      'Groupe · Espace Makolo',
    ]);
    expect(
      collectives.items
          .where(
            (item) =>
                item.destination.kind == 'team' ||
                item.destination.kind == 'group',
          )
          .map((item) => item.subtitle),
      isNot(contains('Peut agir pour cet Espace')),
    );
  });

  test('homonymous teams and proofs keep their canonical context', () {
    final payload = _fullPayload();
    final collectives = payload['collectives'] as Map<String, dynamic>;
    collectives['teams'] = {
      'count': 2,
      'items': [
        {
          'id': 'team-one',
          'name': 'Équipe principale',
          'space': {'id': 'space-one', 'name': 'Mulykap'},
        },
        {
          'id': 'team-two',
          'name': 'Équipe principale',
          'space': {'id': 'space-two', 'name': 'Fondation'},
        },
      ],
      'has_more': false,
    };
    final resources = payload['resources'] as Map<String, dynamic>;
    resources['proofs'] = {
      'count': 2,
      'items': [
        {
          'id': 'proof-one',
          'proof_type_label': 'Accès utilisé',
          'status_label': 'Établie',
          'activity': {'title': 'Rencontre à Luanda'},
        },
        {
          'id': 'proof-two',
          'proof_type_label': 'Accès utilisé',
          'status_label': 'Établie',
          'activity': {'title': 'Atelier à Cape Town'},
        },
      ],
      'has_more': false,
    };
    final selection = selector.select(
      projection: _projection(payload),
      now: now,
    );
    final teams = selection.territories
        .singleWhere((territory) => territory.presentation.key == 'collectives')
        .items
        .where((item) => item.destination.kind == 'team')
        .toList();
    expect(teams.map((item) => item.destination.id), ['team-one', 'team-two']);
    expect(teams.map((item) => item.subtitle), [
      'Équipe · Mulykap',
      'Équipe · Fondation',
    ]);
    final proofs = selection.territories
        .singleWhere((territory) => territory.presentation.key == 'resources')
        .items
        .where((item) => item.destination.kind == 'proof')
        .toList();
    expect(proofs.map((item) => item.subtitle), [
      'Rencontre à Luanda · Établie',
      'Atelier à Cape Town · Établie',
    ]);
    expect(proofs.map((item) => item.destination.kind), ['proof', 'proof']);
  });

  test('saved media requires an owner-backed recognition use', () {
    final payload = _fullPayload();
    final considerations = payload['considerations'] as Map<String, dynamic>;
    final bookmark = <String, dynamic>{
      'id': 'bookmark-1',
      'activity': <String, dynamic>{'id': 'activity-1', 'title': 'Formation'},
      'media_bindings': [
        {
          'purpose': 'RECOGNIZE',
          'target': {'kind': 'activity', 'id': 'activity-1'},
          'resource': {
            'kind': 'presentation_media_use',
            'id': 'use-1',
            'url': '/presentations/media/uses/use-1/file/',
            'mime_type': 'image/jpeg',
            'alt_text': 'Salle de formation',
          },
        },
      ],
    };
    considerations['bookmarks'] = {
      'count': 1,
      'items': [bookmark],
      'has_more': false,
    };
    MeItemPresentation savedItem() {
      final selected = selector.select(
        projection: _projection(payload),
        now: now,
      );
      return selected.territories
          .singleWhere(
            (section) => section.presentation.key == 'considerations',
          )
          .items
          .singleWhere((item) => item.destination.kind == 'activity');
    }

    expect(savedItem().mediaPath, '/presentations/media/uses/use-1/file/');
    expect(savedItem().mediaAlt, 'Salle de formation');
    expect(savedItem().canOpen, isTrue);
    (bookmark['activity'] as Map)['available'] = false;
    expect(savedItem().canOpen, isFalse);
    expect(savedItem().mediaPath, isNull);
    (bookmark['activity'] as Map)['available'] = true;

    (bookmark['media_bindings'] as List)[0]['target']['id'] = 'other-activity';
    expect(savedItem().mediaPath, isNull);
    (bookmark['media_bindings'] as List)[0]['target']['id'] = 'activity-1';
    (bookmark['media_bindings'] as List)[0]['resource']['url'] =
        'https://external.example/media.jpg';
    expect(savedItem().mediaPath, isNull);
    (bookmark['media_bindings'] as List)[0]['resource']['url'] =
        '/presentations/media/uses/use-1/file/';
    (bookmark['media_bindings'] as List)[0]['purpose'] = 'UNDERSTAND';
    expect(savedItem().mediaPath, isNull);
  });

  testWidgets(
    'Moi limits saved preview to three and opens the full collection',
    (tester) async {
      final payload = _fullPayload();
      final considerations = payload['considerations'] as Map<String, dynamic>;
      considerations['bookmarks'] = {
        'count': 5,
        'items': [
          for (var index = 0; index < 5; index++)
            {
              'id': 'bookmark-$index',
              'activity': {
                'id': 'activity-$index',
                'title': 'Possibilité $index',
              },
            },
        ],
        'has_more': false,
      };
      var opened = '';
      final selection = selector.select(
        projection: _projection(payload),
        now: now,
      );
      expect(
        selection.territories
            .singleWhere((t) => t.presentation.key == 'considerations')
            .savedCount,
        5,
      );
      await PresentationHarness.pump(
        tester,
        viewport: const Size(430, 932),
        child: MeView(
          selection: selection,
          onOpenDestination: (destination) {
            opened = destination.kind;
            return true;
          },
        ),
      );
      expect(find.text('Possibilité 0'), findsOneWidget);
      expect(find.text('Possibilité 1'), findsOneWidget);
      expect(find.text('Possibilité 2'), findsOneWidget);
      expect(find.text('Possibilité 3'), findsNothing);
      expect(find.text('Possibilité 4'), findsNothing);
      expect(find.text('Vous avez tout exploré'), findsNothing);
      await tester.ensureVisible(
        find.byKey(const Key('me-entry-saved_collection')),
      );
      await tester.tap(find.byKey(const Key('me-entry-saved_collection')));
      expect(opened, 'saved_collection');
    },
  );

  testWidgets('tapping personal choices heading opens its native owner', (
    tester,
  ) async {
    var kind = '';
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
    );
    await PresentationHarness.pump(
      tester,
      viewport: const Size(430, 932),
      child: MeView(
        selection: selection,
        onOpenDestination: (destination) {
          kind = destination.kind;
          return true;
        },
      ),
    );
    await tester.ensureVisible(find.text('Ce qui compte pour moi'));
    await tester.tap(find.text('Ce qui compte pour moi'));
    expect(kind, 'considerations');
  });

  test('N1 uses owner counts, not locally inferred item totals', () {
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
    );
    final byKey = {
      for (final territory in selection.territories)
        territory.presentation.key: territory,
    };
    expect(byKey['considerations']!.totalCount, 1);
    expect(byKey['collectives']!.totalCount, 3);
    expect(byKey['resources']!.totalCount, 3);
    expect(selection.identityAvatarUrl, isNull);
  });

  testWidgets('N1 avatar has a legible local-first fallback', (tester) async {
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
    );
    await PresentationHarness.pump(tester, child: MeView(selection: selection));
    expect(find.text('GB'), findsOneWidget);
    expect(find.text('Gilbert Bemwiz'), findsOneWidget);
  });

  testWidgets('wide large text stays in one readable territory column', (
    tester,
  ) async {
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
    );
    await PresentationHarness.pump(
      tester,
      viewport: const Size(900, 900),
      textScale: 1.6,
      child: MeView(selection: selection),
    );
    expect(find.byKey(const Key('me-navigation-hub')), findsOneWidget);
    expect(find.byKey(const Key('me-navigation-list')), findsOneWidget);
    expect(find.byType(MakoloContentFrame), findsNothing);
  });

  test('support is conditional on runtime availability', () {
    final withoutSupport = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
    );
    final withSupport = selector.select(
      projection: _projection(_fullPayload(supportAvailable: true)),
      now: now,
    );

    expect(
      withoutSupport.territories.any(
        (territory) => territory.presentation.key == 'support',
      ),
      isFalse,
    );
    expect(
      withSupport.territories.any(
        (territory) => territory.presentation.key == 'support',
      ),
      isTrue,
    );
    final support = withSupport.territories.singleWhere(
      (territory) => territory.presentation.key == 'support',
    );
    expect(support.items, hasLength(1));
    expect(support.items.single.destination.kind, 'support_collection');
    expect(support.items.single.destination.id, 'recognition');
    expect(support.items.single.canOpen, isTrue);
  });

  test('sparse remains section-first with local empty territories', () {
    final selection = selector.select(
      projection: _projection(_sparsePayload()),
      now: now,
    );

    expect(selection.presentation.identityLabel, 'Gilbert Bemwiz');
    expect(selection.territories, hasLength(4));
    expect(
      selection.territories.every(
        (territory) =>
            territory.presentation.state.availability ==
            MakoloAvailabilityCue.empty,
      ),
      isTrue,
    );
    expect(selection.state.availability, MakoloAvailabilityCue.content);
  });

  test('nested malformed data degrades only its territory', () {
    final payload = _fullPayload();
    final resources = payload['resources'] as Map<String, dynamic>;
    resources['documents'] = {
      'count': 1,
      'items': 'malformed',
      'has_more': false,
    };

    final selection = selector.select(
      projection: _projection(payload),
      now: now,
    );
    final resourceTerritory = selection.territories.singleWhere(
      (territory) => territory.presentation.key == 'resources',
    );
    final considerations = selection.territories.singleWhere(
      (territory) => territory.presentation.key == 'considerations',
    );

    expect(
      resourceTerritory.presentation.state.failure,
      MakoloFailureCue.blocking,
    );
    expect(considerations.presentation.state.failure, MakoloFailureCue.none);
    expect(selection.state.failure, MakoloFailureCue.none);
  });

  test('freshness remains source metadata driven', () {
    final selection = selector.select(
      projection: _projection(
        _fullPayload(),
        freshUntil: DateTime.utc(2026, 10, 3, 12, 30),
      ),
      now: now,
    );

    expect(selection.state.freshness, MakoloFreshnessCue.unknown);
    expect(
      selection.territories.first.presentation.state.freshness,
      MakoloFreshnessCue.refreshRecommended,
    );
  });

  testWidgets('first availability preserves section grammar', (tester) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final repository = _MeStreamRepository(
      store: ProfileStore(database, 'profile-1'),
      projection: Stream<StoredProjection?>.value(null),
      source: Stream<OwnerSourceState>.value(OwnerSourceState.unknown),
    );

    await PresentationHarness.pump(
      tester,
      child: SyncStatusScope(
        status: const SyncStatus(state: SyncVisualState.syncing),
        child: MeScreen(repository: repository, now: () => now),
      ),
    );

    expect(find.byKey(const Key('me-first-availability')), findsOneWidget);
    expect(find.text('Identité'), findsOneWidget);
    expect(find.text('Passeport Makolo'), findsOneWidget);
    expect(find.text('Mes démarches'), findsOneWidget);
    expect(find.text('Mes projets'), findsNothing);
    expect(find.text('Mes dossiers'), findsNothing);
    expect(find.text('Mon espace'), findsOneWidget);
    expect(find.byType(CircularProgressIndicator), findsNothing);
  });

  testWidgets('sparse renders human local empty copy', (tester) async {
    final selection = selector.select(
      projection: _projection(_sparsePayload()),
      now: now,
    );

    await PresentationHarness.pump(tester, child: MeView(selection: selection));

    expect(find.text('Aucun passeport disponible.'), findsOneWidget);
    expect(find.text('Ce qui compte pour moi'), findsOneWidget);
    expect(find.text('Mes collectifs'), findsOneWidget);
    expect(find.text('Mes ressources'), findsOneWidget);
    expect(find.text('Mes veilles'), findsOneWidget);
    expect(find.text('Mes suivis'), findsOneWidget);
    expect(find.byType(LinearProgressIndicator), findsNothing);
  });

  testWidgets('800 stays single territory', (tester) async {
    await _pumpFull(
      tester,
      selector: selector,
      now: now,
      viewport: const Size(800, 900),
    );

    expect(find.byKey(const Key('me-navigation-list')), findsOneWidget);
    expect(find.byKey(const Key('me-territories-wide')), findsNothing);
  });

  testWidgets('840 opens stable two-territory composition', (tester) async {
    await _pumpFull(
      tester,
      selector: selector,
      now: now,
      viewport: const Size(840, 900),
    );

    expect(find.byKey(const Key('me-navigation-hub')), findsOneWidget);
    expect(find.byType(MakoloContentFrame), findsOneWidget);
  });

  testWidgets('900 stays two-territory without dashboard expansion', (
    tester,
  ) async {
    await _pumpFull(
      tester,
      selector: selector,
      now: now,
      viewport: const Size(900, 900),
    );

    expect(find.byType(MakoloContentFrame), findsOneWidget);
    expect(find.byKey(const Key('me-navigation-list')), findsOneWidget);
  });

  testWidgets('sparse wide does not add cognitive depth for width alone', (
    tester,
  ) async {
    final selection = selector.select(
      projection: _projection(_sparsePayload()),
      now: now,
    );

    await PresentationHarness.pump(
      tester,
      viewport: const Size(900, 900),
      child: MeView(selection: selection),
    );

    expect(find.byKey(const Key('me-navigation-list')), findsOneWidget);
  });

  testWidgets(
    'owner handoff opens a real destination without a fake Moi depth',
    (tester) async {
      final selection = selector.select(
        projection: _projection(_fullPayload()),
        now: now,
      );
      String? openedKind;
      String? openedId;
      await PresentationHarness.pump(
        tester,
        viewport: const Size(430, 932),
        child: MeView(
          selection: selection,
          onOpenDestination: (destination) {
            openedKind = destination.kind;
            openedId = destination.id;
            return true;
          },
        ),
      );

      await tester.ensureVisible(find.text('Passeport.pdf'));
      await tester.pump();
      await tester.tap(find.text('Passeport.pdf'));
      await tester.pump();

      expect(openedKind, 'personal_asset');
      expect(openedId, isNotEmpty);
      expect(find.byKey(const Key('me-depth-scroll')), findsNothing);
      expect(find.byKey(const Key('me-navigation-list')), findsOneWidget);
    },
  );

  test('Passport and Group use explicit native owner destinations', () {
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
    );
    final passport = selection.territories.singleWhere(
      (t) => t.presentation.key == 'passport',
    );
    expect(passport.items.single.destination.kind, 'passport');
    expect(passport.items.single.canOpen, isTrue);

    final collectives = selection.territories.singleWhere(
      (t) => t.presentation.key == 'collectives',
    );
    final groups = collectives.items.where(
      (item) => item.destination.kind == 'group',
    );
    expect(groups, isNotEmpty);
    expect(groups.every((item) => item.canOpen), isTrue);
  });

  testWidgets(
    'compact Moi shows a single Passport card and concise saved items',
    (tester) async {
      final selection = selector.select(
        projection: _projection(_fullPayload()),
        now: now,
      );
      await PresentationHarness.pump(
        tester,
        viewport: const Size(430, 932),
        child: MeView(selection: selection, onOpenDestination: (_) => true),
      );
      expect(find.byKey(const Key('me-navigation-list')), findsOneWidget);
      final passport = find.byKey(const ValueKey('me-territory-passport'));
      expect(passport, findsOneWidget);
      expect(tester.getSize(passport).width, closeTo(430, 0.1));
      expect(find.text('Mon passeport'), findsOneWidget);
      expect(find.text('Enregistré'), findsNothing);
      expect(find.text('Passeport.pdf'), findsOneWidget);

      // No giant framed wrapper around the identity and territory content.
      expect(find.byType(Card), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('saved previews open their real Activity without a submenu', (
    tester,
  ) async {
    final payload = _fullPayload();
    final considerations = payload['considerations'] as Map<String, dynamic>;
    considerations['bookmarks'] = {
      'count': 1,
      'items': [
        {
          'id': 'bookmark-1',
          'activity': {'id': 'activity-1', 'title': 'Possibilité conservée'},
        },
      ],
      'has_more': false,
    };
    final selection = selector.select(
      projection: _projection(payload),
      now: now,
    );
    String? destination;
    await PresentationHarness.pump(
      tester,
      viewport: const Size(430, 932),
      child: MeView(
        selection: selection,
        onOpenDestination: (item) {
          destination = item.kind;
          return true;
        },
      ),
    );
    await tester.ensureVisible(find.text('Possibilité conservée'));
    await tester.tap(find.text('Possibilité conservée'));
    expect(destination, 'activity');
    expect(find.text('Enregistré'), findsNothing);
  });

  testWidgets(
    'Mes activités ouvre la collection personnelle sans changer les repères',
    (tester) async {
      final selection = selector.select(
        projection: _projection(_fullPayload()),
        now: now,
      );
      String? destination;
      await PresentationHarness.pump(
        tester,
        viewport: const Size(430, 932),
        child: MeView(
          selection: selection,
          onOpenDestination: (item) {
            destination = item.kind;
            return true;
          },
        ),
      );
      final collection = find.text('Mes activités');
      await tester.ensureVisible(collection);
      await tester.pumpAndSettle();
      expect(collection.hitTestable(), findsOneWidget);
      await tester.tap(collection);
      expect(destination, 'personal_activity_collection');
    },
  );

  testWidgets('Moi switches list/grid without losing its destinations', (
    tester,
  ) async {
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
    );
    var destination = '';
    await PresentationHarness.pump(
      tester,
      viewport: const Size(430, 932),
      child: MeView(
        selection: selection,
        onOpenDestination: (item) {
          destination = item.kind;
          return true;
        },
      ),
    );
    expect(find.byKey(const Key('me-navigation-list')), findsOneWidget);
    expect(find.byKey(const Key('me-shortcut-organizer')), findsOneWidget);
    expect(find.text('Projets, dossiers et démarches'), findsOneWidget);
    expect(
      find.byKey(const Key('me-shortcut-project_collection')),
      findsNothing,
    );
    expect(
      find.byKey(const Key('me-shortcut-dossier_collection')),
      findsNothing,
    );
    expect(find.text('Mes veilles'), findsOneWidget);
    expect(find.text('Mes suivis'), findsOneWidget);
    await tester.ensureVisible(find.byKey(const Key('me-layout-toggle')));
    expect(find.text('Liste'), findsNothing);
    expect(find.text('Grille'), findsNothing);
    await tester.tap(find.byTooltip('Grille'));
    await tester.pump();
    expect(find.byKey(const Key('me-navigation-grid')), findsOneWidget);
    expect(find.text('Passeport.pdf'), findsNothing);
    await tester.tap(find.byTooltip('Liste'));
    await tester.pump();
    expect(find.byKey(const Key('me-navigation-list')), findsOneWidget);
    await tester.ensureVisible(find.byKey(const Key('me-shortcut-organizer')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('me-shortcut-organizer')));
    expect(destination, 'organizer_collection');
  });

  testWidgets(
    'Moi grid centers its information and keeps Discover saved symbol',
    (tester) async {
      final selection = selector.select(
        projection: _projection(_fullPayload()),
        now: now,
      );
      await PresentationHarness.pump(
        tester,
        viewport: const Size(430, 932),
        child: MeView(selection: selection, onOpenDestination: (_) => true),
      );

      await tester.ensureVisible(find.byKey(const Key('me-layout-toggle')));
      await tester.tap(find.byTooltip('Grille'));
      await tester.pump();

      final saved = find.byKey(const Key('me-grid-saved_collection'));
      await tester.ensureVisible(saved);
      expect(
        find.descendant(
          of: saved,
          matching: find.byWidgetPredicate(
            (widget) => widget is DiscoveryOrbitIcon && widget.saved,
          ),
        ),
        findsOneWidget,
      );
      expect(
        find.descendant(of: saved, matching: find.text('À retrouver')),
        findsOneWidget,
      );

      final resources = find.byKey(const Key('me-grid-resource_collection'));
      await tester.ensureVisible(resources);
      expect(
        find.descendant(
          of: resources,
          matching: find.text('Documents, preuves et titres'),
        ),
        findsOneWidget,
      );
      expect(
        find.descendant(of: resources, matching: find.text('3 ressources')),
        findsOneWidget,
      );
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('list mode previews only locally received Access and History', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final store = ProfileStore(database, 'profile-1');
    await store.putProjection(
      kind: 'personal.accesses',
      resourceKey: 'beneficiary:0:24',
      schemaVersion: 1,
      payload: {
        'items': [
          {
            'identity': {'kind': 'access', 'id': 'right-1'},
            'activity': {'id': 'activity-1', 'title': 'Billet de formation'},
          },
        ],
        'page': {'offset': 0, 'limit': 24, 'has_more': false},
      },
    );
    await store.putProjection(
      kind: 'personal.history',
      resourceKey: 'offset:0:limit:24',
      schemaVersion: 1,
      payload: {
        'items': [
          {
            'source': {'kind': 'journey', 'id': 'journey-1'},
            'title': 'Formation accomplie',
          },
        ],
        'page': {'offset': 0, 'limit': 24, 'has_more': false},
      },
    );
    String? opened;
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
    );
    await PresentationHarness.pump(
      tester,
      viewport: const Size(430, 932),
      child: MeView(
        selection: selection,
        store: store,
        onOpenDestination: (destination) {
          opened = destination.kind;
          return true;
        },
      ),
    );
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.text('Billet de formation'), findsOneWidget);
    await tester.ensureVisible(find.text('Billet de formation'));
    await tester.tap(find.text('Billet de formation'));
    expect(opened, 'access');
    expect(find.text('Formation accomplie'), findsOneWidget);
    await tester.ensureVisible(find.text('Formation accomplie'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Formation accomplie'));
    expect(opened, 'journey');
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(milliseconds: 1));
  });

  testWidgets('identity edit uses an explicit owner destination', (
    tester,
  ) async {
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
    );
    String? kind;
    await PresentationHarness.pump(
      tester,
      child: MeView(
        selection: selection,
        onOpenDestination: (destination) {
          kind = destination.kind;
          return true;
        },
      ),
    );
    await tester.tap(find.byTooltip('Modifier mon profil'));
    await tester.pump();
    expect(kind, 'profile_self');
    expect(find.byKey(const Key('me-depth-scroll')), findsNothing);
  });

  testWidgets('unknown owner item cannot open an invented depth', (
    tester,
  ) async {
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
    );
    var invocations = 0;
    await PresentationHarness.pump(
      tester,
      child: MeView(
        selection: selection,
        onOpenDestination: (_) {
          invocations++;
          return true;
        },
      ),
    );
    await tester.ensureVisible(find.text('Technologie'));
    await tester.pump();
    await tester.tap(find.text('Technologie'));
    await tester.pump();
    expect(invocations, 0);
    expect(find.byKey(const Key('me-depth-scroll')), findsNothing);
  });

  testWidgets('body starts with identity without repeating Moi', (
    tester,
  ) async {
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
    );

    await PresentationHarness.pump(tester, child: MeView(selection: selection));

    expect(find.text('Gilbert Bemwiz'), findsOneWidget);
    expect(find.text('Moi'), findsNothing);
    expect(find.textContaining('projection utile'), findsNothing);
  });

  testWidgets('refresh keeps existing content visible', (tester) async {
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
      refreshing: true,
    );

    await PresentationHarness.pump(tester, child: MeView(selection: selection));

    expect(find.text('Gilbert Bemwiz'), findsOneWidget);
    expect(find.text('Mise à jour…'), findsNothing);
    expect(find.byType(MakoloNotice), findsNothing);
  });

  testWidgets('recoverable source failure preserves Moi grammar', (
    tester,
  ) async {
    final selection = selector.select(
      projection: _projection(_fullPayload()),
      now: now,
      reachability: MakoloReachabilityCue.temporarilyUnavailable,
      failure: MakoloFailureCue.recoverable,
    );

    await PresentationHarness.pump(tester, child: MeView(selection: selection));

    expect(find.text('Gilbert Bemwiz'), findsOneWidget);
    expect(find.text('Mes ressources'), findsOneWidget);
    expect(find.text('Mise à jour momentanément indisponible.'), findsNothing);
    expect(find.byType(MakoloNotice), findsNothing);
  });

  testWidgets('MeScreen consumes shared offline state with local snapshot', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final repository = _MeStreamRepository(
      store: ProfileStore(database, 'profile-1'),
      projection: Stream<StoredProjection?>.value(_projection(_fullPayload())),
      source: Stream<OwnerSourceState>.value(OwnerSourceState.unknown),
    );

    await PresentationHarness.pump(
      tester,
      viewport: const Size(430, 932),
      child: SyncStatusScope(
        status: const SyncStatus(state: SyncVisualState.offline),
        child: MeScreen(repository: repository, now: () => now),
      ),
    );
    await tester.pump();

    expect(find.text('Gilbert Bemwiz'), findsOneWidget);
    expect(
      find.text('Contenu déjà disponible sur cet appareil.'),
      findsNothing,
    );
    expect(find.byType(MakoloNotice), findsNothing);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(milliseconds: 1));
  });

  testWidgets(
    'collectives depth is contextual, scrollable and has no page control',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-1');
      await store.putProjection(
        kind: 'personal.me',
        schemaVersion: 1,
        payload: _fullPayload(),
        receivedAt: now,
        sourceGeneratedAt: now,
      );
      final api = MakoloApiClient(
        baseUri: Uri.parse('http://localhost/'),
        tokenStore: _UnusedMeTokenStore(),
      );
      addTearDown(() => api.close());
      await PresentationHarness.pump(
        tester,
        viewport: const Size(430, 932),
        child: MeCollectivesScreen(
          personal: PersonalRepository(store),
          api: api,
          onOpenDestination: (_) => true,
        ),
      );
      await tester.pump();
      expect(find.text('Équipe terrain'), findsOneWidget);
      expect(find.text('Équipe · Espace Makolo'), findsOneWidget);
      expect(find.text('Groupe · Espace Makolo'), findsOneWidget);
      expect(find.text('Afficher la suite'), findsNothing);
      expect(find.text('Vous avez tout vu'), findsNothing);
      expect(find.byKey(const Key('me-collectives-summary')), findsNothing);
      expect(
        find.byKey(const Key('me-collectives-title-count')),
        findsOneWidget,
      );
      expect(
        find.byKey(const Key('me-collectives-search-toggle')),
        findsOneWidget,
      );
      expect(find.byKey(const Key('me-collectives-sort')), findsOneWidget);
      await tester.tap(find.byKey(const Key('me-collectives-search-toggle')));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.byKey(const Key('me-collectives-search')),
        'introuvable',
      );
      await tester.pumpAndSettle();
      expect(
        find.text('Aucun collectif ne correspond à cette recherche.'),
        findsOneWidget,
      );
      await tester.tap(find.byKey(const Key('me-collectives-search-toggle')));
      await tester.pumpAndSettle();
      expect(find.text('Équipe terrain'), findsOneWidget);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    },
  );

  for (final scale in [1.0, 1.3, 1.6]) {
    testWidgets('textScale $scale keeps essential content available', (
      tester,
    ) async {
      final selection = selector.select(
        projection: _projection(_fullPayload()),
        now: now,
      );

      await PresentationHarness.pump(
        tester,
        viewport: const Size(430, 932),
        textScale: scale,
        child: MeView(selection: selection),
      );

      expect(find.text('Gilbert Bemwiz'), findsOneWidget);
      expect(find.text('Passeport Makolo'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  }
}

Future<void> _pumpFull(
  WidgetTester tester, {
  required MeSelector selector,
  required DateTime now,
  required Size viewport,
}) async {
  final selection = selector.select(
    projection: _projection(_fullPayload()),
    now: now,
  );

  await PresentationHarness.pump(
    tester,
    viewport: viewport,
    child: MeView(selection: selection),
  );
}

class _MeStreamRepository extends PersonalRepository {
  _MeStreamRepository({
    required ProfileStore store,
    required this._projection,
    required this._source,
  }) : super(store);

  final Stream<StoredProjection?> _projection;
  final Stream<OwnerSourceState> _source;

  @override
  Stream<StoredProjection?> watchMe() => _projection;

  @override
  Stream<OwnerSourceState> watchMeSource() => _source;
}

class _UnusedMeTokenStore implements TokenStore {
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}
