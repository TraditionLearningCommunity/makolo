import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/journey/journey_detail_screen.dart';
import 'package:makolo_mobile/features/journey/journey_repository.dart';
import 'package:makolo_mobile/features/preparation/preparation_repository.dart';
import 'package:makolo_mobile/features/preparation/preparation_resource.dart';
import 'package:makolo_mobile/features/preparation/preparation_resources_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

const id = 'journey-a';
const link = '/api/v1/preparation/journeys/journey-a/resources/';
const four = [
  {
    'id': 'a',
    'title': 'Guide de préparation',
    'kind': 'text',
    'text': 'Lire le guide.',
  },
  {
    'id': 'b',
    'title': 'Instructions',
    'kind': 'text',
    'text': 'Première instruction.',
  },
  {
    'id': 'c',
    'title': 'Instructions',
    'kind': 'text',
    'text': 'Deuxième instruction.',
  },
  {
    'id': 'd',
    'title': 'Lien utile',
    'kind': 'url',
    'external_url': 'https://example.invalid/',
  },
];

Map<String, dynamic> detail(String title, {String? resourcePath = link}) => {
  'identity': {'id': id, 'workflow': 'registration'},
  'representation': {'title': title},
  'state': {'code': 'confirmed', 'label': 'Confirmée'},
  'readiness': {
    'state': 'ready',
    'ready': [],
    'actor_interventions': [],
    'waiting': [],
    'blockers': [],
  },
  'steps': [],
  'forms': [],
  'requirements': [],
  'capabilities': [],
  if (resourcePath != null) 'resources': {'link': resourcePath},
};

class Fixture {
  Fixture(this.db, this.profile, this.reply) {
    store = ProfileStore(db, profile);
    final tokens = MemoryTokenStore(
      session: AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: profile,
      ),
    );
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        expect(request.url.path, link);
        requests++;
        return reply(request);
      }).dio,
    );
    final sync = SyncEngine(
      api: api,
      store: store,
      database: db,
      profileId: profile,
    );
    journeys = JourneyRepository(
      database: db,
      store: store,
      profileId: profile,
    );
    resources = PreparationResourcesRepository(
      database: db,
      store: store,
      profileId: profile,
      sync: sync,
    );
  }

  final MakoloDatabase db;
  final String profile;
  final Future<MockResponse> Function(MockRequest) reply;
  late final ProfileStore store;
  late final JourneyRepository journeys;
  late final PreparationResourcesRepository resources;
  int requests = 0;

  Future<void> seed(
    String title, {
    Map<String, dynamic>? cached,
    String? resourcePath = link,
  }) async {
    await store.putProjection(
      kind: JourneyRepository.projectionKind,
      resourceKey: id,
      schemaVersion: 1,
      payload: detail(title, resourcePath: resourcePath),
    );
    if (cached != null) {
      await store.putProjection(
        kind: PreparationResourcesRepository.projectionKind,
        resourceKey: id,
        schemaVersion: 1,
        payload: cached,
      );
    }
  }

  Widget screen() => MaterialApp(
    home: Builder(
      builder: (context) => JourneyDetailScreen(
        journeyId: id,
        repository: journeys,
        resourcesRepository: resources,
        onOpenForm: (_) {},
        onOpenRequirement: (_) {},
        onOpenResources: (path) => Navigator.of(context).push(
          MaterialPageRoute<void>(
            builder: (_) => PreparationResourcesScreen(
              journeyId: id,
              resourcesPath: path,
              repository: resources,
              onOpenExternal: (_) async => false,
            ),
          ),
        ),
        onOpenActivity: (_) {},
        onOpenOccurrence: (_) {},
        onOpenAccess: (_) {},
        onOpenDayOf: (_) {},
        onOpenLive: (_) {},
      ),
    ),
  );
}

void main() {
  test('Profile and Space resource decoder agrees on identities and honest coverage', () {
    StoredProjection p(Map<String, dynamic> payload) => StoredProjection(
      kind: 'test',
      schemaVersion: 1,
      receivedAt: DateTime.now(),
      payload: payload,
    );
    final profile = PreparationResourceProjection.decode(p({'items': four}));
    final space = PreparationResourceProjection.decode(
      p({'resources': four}),
      itemsKey: 'resources',
    );
    expect(profile.complete, isTrue);
    expect(space.complete, isTrue);
    expect(profile.items.map((x) => x.id), space.items.map((x) => x.id));
    expect(profile.items.where((x) => x.title == 'Instructions'), hasLength(2));
    final partial = PreparationResourceProjection.decode(
      p({
        'items': [
          four.first,
          {
            'id': 'bad',
            'title': 'Version invalide',
            'kind': 'file',
            'version': false,
          },
          {'id': '', 'title': 'incomplet'},
        ],
      }),
    );
    expect(partial.items.map((x) => x.id), ['a']);
    expect(partial.complete, isFalse);
    expect(PreparationResourceProjection.decode(null).complete, isFalse);
    expect(
      PreparationResourceProjection.decode(p({'items': []})).complete,
      isTrue,
    );
  });

  PresentationHarness.testWithLocalStorage(
    'N3 acquires four resources before opening depth and depth reuses local owner list',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final fixture = Fixture(
        db,
        'profile-a',
        (_) async => MockResponse(jsonEncode(four), 200),
      );
      await tester.runAsync(() => fixture.seed('Inscription'));
      await tester.pumpWidget(fixture.screen());
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('journey-resource-preview')), findsOneWidget);
      expect(find.text('Voir les 4 ressources'), findsOneWidget);
      expect(fixture.requests, 1);
      await tester.scrollUntilVisible(
        find.text('Voir les 4 ressources'),
        150,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.tap(find.text('Voir les 4 ressources'));
      await tester.pumpAndSettle();
      expect(find.text('Documents et instructions'), findsOneWidget);
      expect(find.text('Guide de préparation'), findsOneWidget);
      expect(fixture.requests, 1);
      await tester.pageBack();
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('journey-resource-preview')), findsOneWidget);
      expect(fixture.requests, 1);
      expect(tester.takeException(), isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'partial offline cache preserves valid resources without false count or empty list',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final fixture = Fixture(
        db,
        'profile-a',
        (_) async => const MockResponse('{}', 503),
      );
      await tester.runAsync(
        () => fixture.seed(
          'Inscription',
          cached: {
            'items': [
              four.first,
              {'id': '', 'title': 'incomplet'},
            ],
          },
        ),
      );
      await tester.pumpWidget(fixture.screen());
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('journey-resource-preview')), findsOneWidget);
      expect(find.text('Voir les ressources'), findsOneWidget);
      expect(find.text('Voir la ressource'), findsNothing);
      expect(find.text('Aucun document à afficher'), findsNothing);
      expect(fixture.requests, 1);
      expect(tester.takeException(), isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'owner denial hides old resources while Journey survives and another Profile remains isolated',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final denied = Fixture(
        db,
        'profile-a',
        (_) async => const MockResponse('{}', 403),
      );
      final allowed = Fixture(
        db,
        'profile-b',
        (_) async => MockResponse(jsonEncode([four.last]), 200),
      );
      await tester.runAsync(() async {
        await denied.seed(
          'Démarche A',
          cached: {
            'items': [
              four.first,
              {'id': ''},
            ],
          },
        );
        await allowed.seed('Démarche B');
      });
      await tester.pumpWidget(denied.screen());
      await tester.pumpAndSettle();
      expect(find.text('Démarche A'), findsOneWidget);
      expect(find.text('Guide de préparation'), findsNothing);
      expect(find.byKey(const Key('journey-resource-preview')), findsNothing);
      await tester.pumpWidget(allowed.screen());
      await tester.pumpAndSettle();
      expect(find.text('Démarche B'), findsOneWidget);
      expect(find.text('Guide de préparation'), findsNothing);
      expect(find.text('Voir la ressource'), findsOneWidget);
      expect(allowed.requests, 1);
      expect(tester.takeException(), isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'missing or crossed owner handoff never acquires resources',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final fixture = Fixture(
        db,
        'profile-a',
        (_) async => const MockResponse('{}', 503),
      );
      await tester.runAsync(
        () => fixture.seed(
          'Démarche',
          resourcePath:
              '/api/v1/preparation/journeys/another-journey/resources/',
        ),
      );
      await tester.pumpWidget(fixture.screen());
      await tester.pumpAndSettle();
      expect(fixture.requests, 0);
      expect(find.byKey(const Key('journey-resource-preview')), findsNothing);
      expect(find.text('Consulter les ressources'), findsNothing);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'late Preparation response for old Profile cannot replace the current Journey preview',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      var entered = false;
      final pending = Completer<MockResponse>();
      final old = Fixture(db, 'profile-a', (_) async {
        entered = true;
        return pending.future;
      });
      final current = Fixture(
        db,
        'profile-b',
        (_) async => MockResponse(jsonEncode([four.last]), 200),
      );
      await tester.runAsync(() async {
        await old.seed('Démarche A');
        await current.seed('Démarche B');
      });
      await tester.pumpWidget(old.screen());
      for (var i = 0; i < 30 && !entered; i++) {
        await tester.pump(const Duration(milliseconds: 20));
      }
      expect(entered, isTrue);
      await tester.pumpWidget(current.screen());
      await tester.pumpAndSettle();
      pending.complete(MockResponse(jsonEncode([four.first]), 200));
      await tester.pumpAndSettle();
      expect(find.text('Démarche B'), findsOneWidget);
      expect(find.text('Guide de préparation'), findsNothing);
      expect(find.text('Voir la ressource'), findsOneWidget);
      expect(current.requests, 1);
      expect(tester.takeException(), isNull);
    },
  );

  test(
    'malformed owner list cannot overwrite an older usable owner projection',
    () async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final fixture = Fixture(
        db,
        'profile-a',
        (_) async => MockResponse(
          jsonEncode([
            {'id': '', 'title': 'malformed'},
          ]),
          200,
        ),
      );
      await fixture.store.putProjection(
        kind: PreparationResourcesRepository.projectionKind,
        resourceKey: id,
        schemaVersion: 1,
        payload: {
          'items': [four.first],
        },
        receivedAt: DateTime.now().subtract(const Duration(hours: 3)),
      );
      await fixture.resources.acquireIfNeeded(
        journeyId: id,
        resourcesPath: link,
      );
      final decoded = PreparationResourceProjection.decode(
        await fixture.resources.readResources(id),
      );
      expect(decoded.items.single.id, 'a');
      expect(
        (await fixture.resources.readSource(id)).lastErrorCode,
        'contract_error',
      );
      expect(fixture.requests, 1);
    },
  );
}
