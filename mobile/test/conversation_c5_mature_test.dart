import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/continuity/conversation_history_screen.dart';
import 'package:makolo_mobile/features/continuity/conversation_exchange_sheet.dart';
import 'package:makolo_mobile/features/continuity/conversation_repository.dart';
import 'package:makolo_mobile/features/continuity/conversation_screens.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

void main() {
  late MakoloDatabase database;
  late ProfileStore store;
  late List<ConversationRepository> repositories;

  setUp(() async {
    database = MakoloDatabase.memory();
    store = ProfileStore(database, 'profile-a');
    repositories = [];
    await database.customSelect('SELECT 1').getSingle();
  });
  tearDown(() async {
    for (final repository in repositories) {
      await repository.realtime?.dispose();
    }
    await database.close();
  });

  // Same lifecycle as conversation_mature_repository_test: end synthetic
  // repository realtime ownership before the fake-clock invariant check.
  void dbWidgets(
    String description,
    Future<void> Function(WidgetTester tester) exercise,
  ) {
    PresentationHarness.testWithLocalStorage(description, (tester) async {
      try {
        await exercise(tester);
      } finally {
        await tester.pumpWidget(const SizedBox.shrink());
        await tester.pump(Duration.zero);
        for (final repository in repositories) {
          await repository.realtime?.dispose();
        }
        repositories.clear();
        await tester.pump(Duration.zero);
      }
    });
  }

  ConversationRepository repositoryFor(
    Future<MockResponse> Function(MockRequest request) handler,
  ) {
    final tokens = MemoryTokenStore(
      session: const AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
    );
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient(handler).dio,
    );
    final repository = ConversationRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
      sync: SyncEngine(
        api: api,
        database: database,
        store: store,
        profileId: 'profile-a',
      ),
    );
    repositories.add(repository);
    return repository;
  }

  Map<String, dynamic> point(String id, {String? title}) => {
    'id': id,
    'title': title ?? 'Point $id',
    'kind': 'information',
    'body': 'Contenu accessible',
    'lifecycle': 'resolved',
    'resolution_summary': 'Résultat vérifié',
    'attachments': [],
  };

  test('C5: signed pagination preserves owner query and section', () async {
    final calls = <Uri>[];
    final repository = repositoryFor((request) async {
      calls.add(request.url);
      if (request.url.path == '/api/v1/conversations/conversation-1/points/') {
        final cursor = request.url.queryParameters['cursor'];
        if (cursor == null) {
          return MockResponse(
            jsonEncode({
              'results': [point('a')],
              'next_cursor': 'owner-signed-token',
              'section': 'all',
            }),
            200,
          );
        }
        expect(cursor, 'owner-signed-token');
        expect(request.url.queryParameters['q'], 'préparation');
        expect(request.url.queryParameters['section'], 'all');
        return MockResponse(
          jsonEncode({
            'results': [point('b')],
            'next_cursor': null,
            'section': 'all',
          }),
          200,
        );
      }
      throw StateError('Unexpected request ${request.url}');
    });
    final first = await repository.pointDepth(
      conversationId: 'conversation-1',
      section: 'all',
      query: 'préparation',
      limit: 1,
    );
    final second = await repository.pointDepth(
      conversationId: 'conversation-1',
      section: 'all',
      query: 'préparation',
      limit: 1,
      cursor: first['next_cursor']?.toString(),
    );
    expect((second['results'] as List).single['id'], 'b');
    expect(calls.length, 2);
  });

  test(
    'C5: explicit owner refusal erases cached Point depth and detail',
    () async {
      final repository = repositoryFor((request) async {
        if (request.url.path ==
            '/api/v1/conversations/conversation-1/points/') {
          return const MockResponse('{"detail":"Forbidden"}', 403);
        }
        throw StateError('Unexpected request ${request.url}');
      });
      await store.putProjection(
        kind: ConversationRepository.depthProjectionKind,
        resourceKey: 'conversation-1',
        schemaVersion: 1,
        payload: {
          'results': [point('private')],
          'next_cursor': null,
        },
      );
      await store.putProjection(
        kind: ConversationRepository.detailProjectionKind,
        resourceKey: 'conversation-1',
        schemaVersion: 1,
        payload: {
          'id': 'conversation-1',
          'title': 'Privé',
          'points': [point('private')],
        },
      );
      await expectLater(
        repository.pointDepth(conversationId: 'conversation-1'),
        throwsA(isA<Exception>()),
      );
      expect(await repository.readPointDepth('conversation-1'), isNull);
      expect(await repository.readDetail('conversation-1'), isNull);
    },
  );

  test(
    'C5: confirmed invitation is removed locally even if refresh fails',
    () async {
      final repository = repositoryFor((request) async {
        if (request.url.path.endsWith('/invitation-1/respond/')) {
          return const MockResponse(
            '{"id":"invitation-1","conversation_id":"conversation-1","status":"accepted"}',
            200,
          );
        }
        return const MockResponse('{"detail":"offline"}', 500);
      });
      await store.putProjection(
        kind: ConversationRepository.invitationsProjectionKind,
        schemaVersion: 1,
        payload: {
          'results': [
            {'id': 'invitation-1', 'status': 'pending'},
          ],
          'count': 1,
        },
      );
      final opened = await repository.respondToInvitation(
        invitationId: 'invitation-1',
        accept: true,
      );
      expect(opened, 'conversation-1');
      final after = await repository.readInvitations();
      expect(after!.payload['results'], isEmpty);
    },
  );

  test(
    'C5: confirmed personal state remains correct when next GET fails',
    () async {
      final repository = repositoryFor((request) async {
        if (request.url.path.endsWith('/personal-state/')) {
          return const MockResponse(
            '{"conversation_id":"conversation-1","muted":true,'
            '"hidden":false,"archived":true,"pinned":false,"revisit":false}',
            200,
          );
        }
        return const MockResponse('{"detail":"temporary"}', 500);
      });
      await store.putProjection(
        kind: ConversationRepository.detailProjectionKind,
        resourceKey: 'conversation-1',
        schemaVersion: 1,
        payload: {
          'id': 'conversation-1',
          'title': 'Coordination',
          'points': [],
          'personal_state': {'muted': false, 'archived': false},
        },
      );
      await store.putProjection(
        kind: ConversationRepository.listProjectionKind,
        schemaVersion: 1,
        payload: {
          'count': 1,
          'results': [
            {'id': 'conversation-1', 'title': 'Coordination'},
          ],
        },
      );
      await repository.updatePersonalState(
        conversationId: 'conversation-1',
        mute: true,
        archived: true,
      );
      final local = await repository.readDetail('conversation-1');
      expect((local!.payload['personal_state'] as Map)['muted'], true);
      expect((local.payload['personal_state'] as Map)['archived'], true);
      expect((await repository.readList())!.payload['results'], isEmpty);
    },
  );

  dbWidgets(
    'CONV-41: owner exchange directory opens on its exact section and keeps exchanges distinct',
    (tester) async {
      final requests = <Uri>[];
      final repository = repositoryFor((request) async {
        requests.add(request.url);
        if (request.url.path.endsWith('/points/')) {
          final isExchange =
              request.url.queryParameters['section'] == 'exchanges';
          return MockResponse(
            jsonEncode({
              'results': isExchange
                  ? [
                      {
                        ...point('e2', title: 'Discussion de préparation'),
                        'kind': 'exchange',
                        'conversation_id': 'conversation-1',
                      },
                      {
                        ...point('e1', title: 'Discussion de suivi'),
                        'kind': 'exchange',
                        'conversation_id': 'conversation-1',
                      },
                    ]
                  : [point('other', title: 'Un autre Point')],
              'next_cursor': null,
              'section': request.url.queryParameters['section'],
            }),
            200,
          );
        }
        throw StateError('Unexpected request ${request.url}');
      });
      await PresentationHarness.pump(
        tester,
        child: ConversationHistoryScreen(
          repository: repository,
          conversationId: 'conversation-1',
          initialSection: 'exchanges',
          onOpenPoint: (_) {},
        ),
      );
      await tester.pumpAndSettle();
      expect(
        requests.any((uri) => uri.queryParameters['section'] == 'exchanges'),
        isTrue,
      );
      expect(find.text('Discussion de préparation'), findsOneWidget);
      expect(find.text('Discussion de suivi'), findsOneWidget);
      expect(find.text('Un autre Point'), findsNothing);
    },
  );

  test('CONV-41: distinct directory cache, sanitized metadata, owner refusal purges both depths', () async {
    var denied = false;
    final repository = repositoryFor((request) async {
      expect(request.headers['X-Makolo-Profile'], 'profile-a');
      if (denied) return const MockResponse('{"detail":"Forbidden"}', 403);
      return MockResponse(
        jsonEncode({
          'section': 'exchanges',
          'next_cursor': 'next-owner',
          'results': [
            {
              ...point('exchange-1'),
              'kind': 'exchange',
              'conversation_id': 'conversation-1',
              'exchange_preview': [
                {'body': 'private preview'},
              ],
            },
          ],
        }),
        200,
      );
    });
    await store.putProjection(
      kind: ConversationRepository.depthProjectionKind,
      resourceKey: 'conversation-1',
      schemaVersion: 1,
      payload: {
        'results': [point('historic')],
        'next_cursor': null,
      },
    );
    await repository.pointDepth(
      conversationId: 'conversation-1',
      section: 'exchanges',
    );
    final cached = await repository.readPointDepth(
      'conversation-1',
      section: 'exchanges',
    );
    expect(cached!.payload['next_cursor'], 'next-owner');
    expect((cached.payload['results'] as List).single['id'], 'exchange-1');
    expect(
      (cached.payload['results'] as List).single['exchange_preview'],
      isNull,
    );
    expect(
      ((await repository.readPointDepth('conversation-1'))!.payload['results']
              as List)
          .single['id'],
      'historic',
    );
    denied = true;
    await expectLater(
      repository.pointDepth(
        conversationId: 'conversation-1',
        section: 'exchanges',
      ),
      throwsA(isA<Exception>()),
    );
    expect(
      await repository.readPointDepth('conversation-1', section: 'exchanges'),
      isNull,
    );
    expect(await repository.readPointDepth('conversation-1'), isNull);
  });

  dbWidgets(
    'CONV-41: directory row directly opens canonical Exchange and retains Space scope',
    (tester) async {
      final calls = <Uri>[];
      final repository = repositoryFor((request) async {
        calls.add(request.url);
        if (request.url.path.endsWith('/conversation-1/points/')) {
          return MockResponse(
            jsonEncode({
              'section': 'exchanges',
              'next_cursor': null,
              'results': [
                {
                  ...point('e1', title: 'Discussion de suivi'),
                  'kind': 'exchange',
                  'conversation_id': 'conversation-1',
                  'can_respond': true,
                  'timeline_compact': true,
                },
              ],
            }),
            200,
          );
        }
        if (request.url.path.endsWith('/entries/sync/')) {
          return const MockResponse(
            '{"viewer_profile_id":"profile-a","scope":"scope-a","point_id":"e1","next_version":0,"has_more":false,"results":[]}',
            200,
          );
        }
        if (request.url.path.endsWith('/entries/')) {
          return const MockResponse(
            '{"viewer_profile_id":"profile-a","point_id":"e1","results":[],"next_cursor":null}',
            200,
          );
        }
        return const MockResponse('{"detail":"Temporary"}', 503);
      });
      await tester.runAsync(
        () => store.putProjection(
          kind: ConversationRepository.detailProjectionKind,
          resourceKey: 'conversation-1',
          schemaVersion: 1,
          payload: {
            'id': 'conversation-1',
            'composer': {
              'representable_space_id': 'space-a',
              'media_kinds': ['image'],
            },
          },
        ),
      );
      String? opened;
      await PresentationHarness.pump(
        tester,
        child: ConversationHistoryScreen(
          repository: repository,
          conversationId: 'conversation-1',
          initialSection: 'exchanges',
          representedSpaceId: 'space-a',
          onOpenPoint: (id) => opened = id,
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('conversation-history-point-e1')));
      await tester.pumpAndSettle();
      final sheet = tester.widget<ConversationExchangeSheet>(
        find.byType(ConversationExchangeSheet),
      );
      expect(sheet.pointId, 'e1');
      expect(sheet.conversationId, 'conversation-1');
      expect(sheet.representedSpaceId, 'space-a');
      expect(sheet.canRespond, true);
      expect(opened, isNull);
      expect(
        calls.any((uri) => uri.path.contains('/points/e1/entries/')),
        isTrue,
      );
      Navigator.of(tester.element(find.byType(ConversationExchangeSheet)))
          .pop();
      await tester.pumpAndSettle();
      expect(find.text('Discussion de suivi'), findsOneWidget);
      expect(find.byType(ConversationExchangeSheet), findsNothing);
      await PresentationHarness.pump(
        tester,
        child: ConversationHistoryScreen(
          repository: repository,
          conversationId: 'conversation-1',
          initialSection: 'exchanges',
          representedSpaceId: 'space-b',
          onOpenPoint: (id) => opened = id,
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('conversation-history-point-e1')));
      await tester.pumpAndSettle();
      final readOnlySheet = tester.widget<ConversationExchangeSheet>(
        find.byType(ConversationExchangeSheet),
      );
      expect(readOnlySheet.representedSpaceId, 'space-b');
      expect(readOnlySheet.canRespond, false);
      expect(opened, isNull);
    },
  );

  dbWidgets(
    'CONV-41: offline known directory remains usable without false empty',
    (tester) async {
      final repository = repositoryFor(
        (_) async => const MockResponse('{"detail":"Offline"}', 503),
      );
      await tester.runAsync(
        () => store.putProjection(
          kind: ConversationRepository.exchangeDirectoryProjectionKind,
          resourceKey: 'conversation-1',
          schemaVersion: 1,
          payload: {
            'section': 'exchanges',
            'results': [
              {
                ...point('saved', title: 'Discussion conservée'),
                'kind': 'exchange',
                'conversation_id': 'conversation-1',
              },
            ],
            'next_cursor': null,
          },
        ),
      );
      await PresentationHarness.pump(
        tester,
        child: ConversationHistoryScreen(
          repository: repository,
          conversationId: 'conversation-1',
          initialSection: 'exchanges',
          onOpenPoint: (_) {},
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Discussion conservée'), findsOneWidget);
      expect(find.byKey(const Key('conversation-history-error')), findsNothing);
      expect(find.text('Dernière lecture connue'), findsNothing);
    },
  );

  dbWidgets(
    'CONV-41: recorded owner revocation hides and purges cached directory',
    (tester) async {
      final repository = repositoryFor(
        (_) async => const MockResponse('{"detail":"Forbidden"}', 403),
      );
      await tester.runAsync(() async {
        await store.putProjection(
          kind: ConversationRepository.exchangeDirectoryProjectionKind,
          resourceKey: 'conversation-1',
          schemaVersion: 1,
          payload: {
            'section': 'exchanges',
            'results': [
              {
                ...point('saved', title: 'Discussion retirée'),
                'kind': 'exchange',
                'conversation_id': 'conversation-1',
              },
            ],
            'next_cursor': null,
          },
        );
        await repository.refreshDetail('conversation-1');
      });
      await PresentationHarness.pump(
        tester,
        child: ConversationHistoryScreen(
          repository: repository,
          conversationId: 'conversation-1',
          initialSection: 'exchanges',
          onOpenPoint: (_) {},
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Discussion retirée'), findsNothing);
      expect(
        find.text('Cette conversation n’est plus accessible.'),
        findsOneWidget,
      );
      final cached = await tester.runAsync(
        () => repository.readPointDepth('conversation-1', section: 'exchanges'),
      );
      expect(cached, isNull);
    },
  );

  dbWidgets('CONV-41: compact conversation header has direct Exchange entry', (
    tester,
  ) async {
    var opened = 0;
    final repository = repositoryFor((request) async {
      if (request.url.path.endsWith('/conversation-1/')) {
        return const MockResponse(
          '{"id":"conversation-1","title":"Conversation de coordination","points":[],"essential":[],"composer":{"can_create":false,"media_kinds":[]}}',
          200,
        );
      }
      return const MockResponse('{"detail":"Temporary"}', 503);
    });
    await tester.runAsync(() => repository.refreshDetail('conversation-1'));
    await PresentationHarness.pump(
      tester,
      viewport: const Size(360, 800),
      textScale: 1.6,
      child: ConversationDetailScreen(
        id: 'conversation-1',
        repository: repository,
        onOpenHistory: () {},
        onOpenExchanges: () => opened++,
      ),
    );
    await tester.pumpAndSettle();
    final action = find.byKey(const Key('conversation-open-exchanges'));
    expect(action.hitTestable(), findsOneWidget);
    await tester.tap(action);
    expect(opened, 1);
    expect(tester.takeException(), isNull);
  });

  dbWidgets(
    'CONV-41: search and signed continuation remain confined to Exchange section',
    (tester) async {
      final calls = <Uri>[];
      final repository = repositoryFor((request) async {
        calls.add(request.url);
        final cursor = request.url.queryParameters['cursor'];
        final query = request.url.queryParameters['q'];
        final item = cursor != null
            ? 'older'
            : query != null
            ? 'found'
            : 'newest';
        return MockResponse(
          jsonEncode({
            'section': 'exchanges',
            'next_cursor': cursor == null && query == null
                ? 'signed-exchange-cursor'
                : null,
            'results': [
              {
                ...point(item, title: 'Échange $item'),
                'kind': 'exchange',
                'conversation_id': 'conversation-1',
              },
            ],
          }),
          200,
        );
      });
      await PresentationHarness.pump(
        tester,
        child: ConversationHistoryScreen(
          repository: repository,
          conversationId: 'conversation-1',
          initialSection: 'exchanges',
          onOpenPoint: (_) {},
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('conversation-history-more')));
      await tester.pumpAndSettle();
      expect(find.text('Échange older'), findsOneWidget);
      expect(find.text('Échange newest'), findsOneWidget);
      expect(calls.last.queryParameters['cursor'], 'signed-exchange-cursor');
      await tester.enterText(
        find.byKey(const Key('conversation-history-search')),
        'suivi',
      );
      await tester.pump();
      expect(
        find.text('Aucun échange accessible pour cette recherche.'),
        findsNothing,
      );
      await tester.pump(const Duration(milliseconds: 400));
      await tester.pumpAndSettle();
      expect(calls.last.queryParameters['q'], 'suivi');
      expect(calls.last.queryParameters['cursor'], isNull);
      expect(
        calls.every((uri) => uri.queryParameters['section'] == 'exchanges'),
        isTrue,
      );
      expect(find.text('Échange found'), findsOneWidget);
      expect(find.text('Échange older'), findsNothing);
    },
  );

  dbWidgets('C5: history cursor, search and focused Point remain usable', (
    tester,
  ) async {
    final requests = <Uri>[];
    String? opened;
    final repository = repositoryFor((request) async {
      requests.add(request.url);
      if (request.url.path == '/api/v1/conversations/conversation-1/points/') {
        if (request.url.queryParameters['q'] == 'résultat') {
          return MockResponse(
            jsonEncode({
              'results': [point('found', title: 'Résultat recherché')],
              'next_cursor': null,
            }),
            200,
          );
        }
        if (request.url.queryParameters['cursor'] == 'next-owned') {
          return MockResponse(
            jsonEncode({
              'results': [point('next')],
              'next_cursor': null,
            }),
            200,
          );
        }
        return MockResponse(
          jsonEncode({
            'results': [point('first')],
            'next_cursor': 'next-owned',
          }),
          200,
        );
      }
      throw StateError('Unexpected request ${request.url}');
    });
    await PresentationHarness.pump(
      tester,
      child: ConversationHistoryScreen(
        repository: repository,
        conversationId: 'conversation-1',
        onOpenPoint: (id) => opened = id,
      ),
    );
    await tester.pumpAndSettle();
    expect(
      find.byKey(const Key('conversation-history-point-first')),
      findsOneWidget,
    );
    await tester.tap(find.byKey(const Key('conversation-history-more')));
    await tester.pumpAndSettle();
    expect(
      requests.any((uri) => uri.queryParameters['cursor'] == 'next-owned'),
      true,
    );
    await tester.enterText(
      find.byKey(const Key('conversation-history-search')),
      'résultat',
    );
    await tester.pump(const Duration(milliseconds: 400));
    await tester.pumpAndSettle();
    expect(find.text('Résultat recherché'), findsOneWidget);
    await tester.tap(find.text('Résultat recherché'));
    expect(opened, 'found');
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump();
  });

  dbWidgets('C5: unavailable background refresh keeps known history quiet', (
    tester,
  ) async {
    final repository = repositoryFor(
      (request) async => const MockResponse('{"detail":"Offline"}', 503),
    );
    await tester.runAsync(
      () => store.putProjection(
        kind: ConversationRepository.depthProjectionKind,
        resourceKey: 'conversation-1',
        schemaVersion: 1,
        payload: {
          'results': [point('saved', title: 'Décision conservée')],
          'next_cursor': 'owner-cursor',
        },
      ),
    );
    await PresentationHarness.pump(
      tester,
      child: ConversationHistoryScreen(
        repository: repository,
        conversationId: 'conversation-1',
        onOpenPoint: (_) {},
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Décision conservée'), findsOneWidget);
    expect(find.byKey(const Key('conversation-history-error')), findsNothing);
    // A failed explicit continuation must still be reported.
    await tester.tap(find.byKey(const Key('conversation-history-more')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('conversation-history-error')), findsOneWidget);
    expect(find.text('Décision conservée'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
  });

  dbWidgets(
    'C5: history layout works compact, medium, wide, dark and text 1.6',
    (tester) async {
      final repository = repositoryFor((request) async {
        if (request.url.path.endsWith('/points/')) {
          return MockResponse(
            jsonEncode({
              'results': [
                point(
                  'one',
                  title: 'Départ pour une préparation partagée à Kolwezi',
                ),
              ],
              'next_cursor': null,
            }),
            200,
          );
        }
        throw StateError('Unexpected request ${request.url}');
      });
      for (final dimensions in <Size>[
        const Size(360, 800),
        const Size(430, 932),
        const Size(834, 1112),
        const Size(1440, 900),
      ]) {
        await PresentationHarness.pump(
          tester,
          viewport: dimensions,
          textScale: 1.6,
          brightness: dimensions.width > 800
              ? Brightness.dark
              : Brightness.light,
          reduceMotion: true,
          child: ConversationHistoryScreen(
            key: ValueKey('history-${dimensions.width}'),
            repository: repository,
            conversationId: 'conversation-1',
            onOpenPoint: (_) {},
          ),
        );
        await tester.pumpAndSettle();
        expect(
          tester.takeException(),
          isNull,
          reason:
              'History overflow at ${dimensions.width}x${dimensions.height}',
        );
        expect(
          find.byKey(const Key('conversation-history-search')),
          findsOneWidget,
        );
      }
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump();
    },
  );

  dbWidgets('Space inbox uses only the canonical owner context lookup', (
    tester,
  ) async {
    final paths = <String>[];
    final repository = repositoryFor((request) async {
      paths.add(request.url.path);
      if (request.url.path ==
          '/api/v1/conversations/by-context/space/space-a/') {
        return MockResponse(
          jsonEncode({
            'results': [
              {
                'id': 'context-conversation-a',
                'title': 'Coordination atelier',
                'context': {'kind': 'space', 'label': 'Atelier'},
                'updated_at': '2026-11-09T10:00:00Z',
              },
            ],
          }),
          200,
        );
      }
      throw StateError('A personal or foreign Conversation was requested');
    });
    String? opened;
    await PresentationHarness.pump(
      tester,
      child: ConversationListScreen(
        repository: repository,
        spaceId: 'space-a',
        onOpen: (id) => opened = id,
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Échanges liés à cet Espace'), findsOneWidget);
    expect(find.text('Coordination atelier'), findsOneWidget);
    expect(find.byKey(const Key('conversation-tab-all')), findsNothing);
    expect(paths, ['/api/v1/conversations/by-context/space/space-a/']);
    await tester.tap(find.text('Coordination atelier'));
    expect(opened, 'context-conversation-a');
  });

  dbWidgets('Space inbox permission failure never shows the personal cache', (
    tester,
  ) async {
    final repository = repositoryFor((request) async {
      if (request.url.path ==
          '/api/v1/conversations/by-context/space/space-a/') {
        return const MockResponse('{"detail":"Accès refusé"}', 403);
      }
      throw StateError('Unexpected personal request');
    });
    await tester.runAsync(
      () => store.putProjection(
        kind: ConversationRepository.listProjectionKind,
        schemaVersion: 1,
        payload: {
          'results': [
            {'id': 'personal-private', 'title': 'Privé personnel'},
          ],
          'count': 1,
        },
      ),
    );
    await PresentationHarness.pump(
      tester,
      child: ConversationListScreen(
        repository: repository,
        spaceId: 'space-a',
        onOpen: (_) {},
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Privé personnel'), findsNothing);
    expect(
      find.text('Conversations de cet Espace indisponibles.'),
      findsOneWidget,
    );
  });

  dbWidgets(
    'C5: archived conversations are accessible without fabricating unread counts',
    (tester) async {
      final repository = repositoryFor((request) async {
        if (request.url.path == '/api/v1/conversations/?' ||
            request.url.path == '/api/v1/conversations/') {
          if (request.url.queryParameters['tab'] == 'archived') {
            return MockResponse(
              jsonEncode({
                'results': [
                  {
                    'id': 'archived-1',
                    'title': 'Ancienne coordination',
                    'attention_count': 0,
                  },
                ],
                'count': 1,
              }),
              200,
            );
          }
          return const MockResponse('{"results":[],"count":0}', 200);
        }
        throw StateError('Unexpected request ${request.url}');
      });
      await tester.runAsync(repository.refreshList);
      await PresentationHarness.pump(
        tester,
        child: ConversationListScreen(repository: repository, onOpen: (_) {}),
      );
      await tester.tap(find.byKey(const Key('conversation-tab-archived')));
      await tester.pumpAndSettle();
      expect(find.text('Ancienne coordination'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump();
    },
  );

  dbWidgets(
    'C5: older owner action remains in chronological fil without attention banner',
    (tester) async {
      final repository = repositoryFor((request) async {
        if (request.url.path == '/api/v1/conversations/conversation-1/') {
          return const MockResponse(
            '{"id":"conversation-1","title":"Coordination",'
            '"points":[{"id":"point-1","title":"Action en cours",'
            '"kind":"question","response_mode":"free_text",'
            '"lifecycle":"open","can_respond":true,'
            '"attention_reason":"respond"}],'
            '"essential":[],"timeline":[],'
            '"composer":{"can_create":false,"media_kinds":[]}}',
            200,
          );
        }
        throw StateError('Unexpected request');
      });
      await tester.runAsync(() => repository.refreshDetail('conversation-1'));
      await PresentationHarness.pump(
        tester,
        child: ConversationDetailScreen(
          id: 'conversation-1',
          repository: repository,
          onOpenHistory: () {},
        ),
      );
      expect(find.textContaining('À présent'), findsNothing);
      expect(find.text('Action en cours'), findsOneWidget);
      expect(
        find.byKey(const Key('conversation-inline-answer-point-1')),
        findsOneWidget,
      );
      expect(tester.takeException(), isNull);
    },
  );

  dbWidgets('C5: closed Conversation does not display a composer', (
    tester,
  ) async {
    final repository = repositoryFor((request) async {
      if (request.url.path == '/api/v1/conversations/conversation-1/') {
        return const MockResponse(
          '{"id":"conversation-1","title":"Clôturée","lifecycle":"closed",'
          '"points":[],"essential":[],"composer":{"can_create":false,"media_kinds":[]}}',
          200,
        );
      }
      throw StateError('Unexpected request ${request.url}');
    });
    await tester.runAsync(() => repository.refreshDetail('conversation-1'));
    await PresentationHarness.pump(
      tester,
      child: ConversationDetailScreen(
        id: 'conversation-1',
        repository: repository,
        onOpenHistory: () {},
      ),
    );
    expect(find.byKey(const Key('conversation-compose-send')), findsNothing);
    expect(find.byKey(const Key('conversation-open-history')), findsOneWidget);
  });
  dbWidgets(
    'C5: confirmed publication reacquires and focuses a Point absent from summary groups',
    (tester) async {
      final requests = <Uri>[];
      var confirmed = false;
      final repository = repositoryFor((request) async {
        requests.add(request.url);
        if (request.url.path == '/api/v1/conversations/conv-focus/compose/') {
          confirmed = true;
          return const MockResponse(
            '{"kind":"point","id":"point-new","point_id":"point-new"}',
            200,
          );
        }
        if (request.url.path == '/api/v1/conversations/conv-focus/') {
          return MockResponse(
            jsonEncode({
              'id': 'conv-focus',
              'title': 'Coordination',
              'context': {'kind': 'activity', 'label': 'Départ'},
              'points': [],
              'essential': [],
              'elsewhere': [],
              'focused_point':
                  confirmed &&
                      request.url.queryParameters['focus_point'] == 'point-new'
                  ? {
                      'id': 'point-new',
                      'title': 'Point confirmé',
                      'kind': 'information',
                      'response_mode': 'none',
                      'lifecycle': 'open',
                      'can_respond': false,
                      'section': 'focus',
                      'options': [],
                    }
                  : null,
              'composer': {
                'can_create': true,
                'allowed_kinds': ['information'],
                'text_mode': 'information',
                'audience_selection_required': false,
                'audiences': [],
                'media_kinds': [],
              },
            }),
            200,
          );
        }
        if (request.url.path == '/api/v1/conversations/') {
          return const MockResponse('{"count":0,"results":[]}', 200);
        }
        throw StateError('Unexpected request ${request.url}');
      });
      await tester.runAsync(() => repository.refreshDetail('conv-focus'));
      await PresentationHarness.pump(
        tester,
        child: ConversationDetailScreen(
          id: 'conv-focus',
          repository: repository,
        ),
      );
      final editor = find.byKey(const Key('conversation-compose-text'));
      await tester.ensureVisible(editor);
      await tester.enterText(editor, 'Nouvel état confirmé');
      await tester.pump();
      final send = find.byKey(const Key('conversation-compose-send'));
      expect(tester.widget<IconButton>(send).onPressed, isNotNull);
      await tester.tap(send);
      for (var frame = 0; frame < 120; frame++) {
        await tester.pump(const Duration(milliseconds: 25));
        if (find.text('Point confirmé').evaluate().isNotEmpty) break;
      }
      expect(confirmed, isTrue, reason: 'Owner publication POST');
      expect(
        requests.any(
          (url) =>
              url.path == '/api/v1/conversations/conv-focus/' &&
              url.queryParameters['focus_point'] == 'point-new',
        ),
        isTrue,
      );
      expect(find.text('Point confirmé'), findsOneWidget);
    },
  );
  dbWidgets('C5: received invitations open from the Conversations header', (
    tester,
  ) async {
    final repository = repositoryFor((request) async {
      if (request.url.path == '/api/v1/conversations/invitations/') {
        return const MockResponse(
          '{"count":1,"results":[{"id":"invitation-1",'
          '"conversation_id":"conversation-1","status":"pending"}]}',
          200,
        );
      }
      if (request.url.path == '/api/v1/conversations/') {
        return const MockResponse('{"count":0,"results":[]}', 200);
      }
      throw StateError('Unexpected request ${request.url}');
    });
    await tester.runAsync(
      () => store.putProjection(
        kind: ConversationRepository.listProjectionKind,
        schemaVersion: 1,
        payload: {'count': 0, 'results': []},
      ),
    );
    await tester.runAsync(
      () => store.putProjection(
        kind: ConversationRepository.invitationsProjectionKind,
        schemaVersion: 1,
        payload: {
          'count': 1,
          'results': [
            {
              'id': 'invitation-1',
              'conversation_id': 'conversation-1',
              'status': 'pending',
              'invited_by': 'organisateur',
            },
          ],
        },
      ),
    );
    await PresentationHarness.pump(
      tester,
      child: ConversationListScreen(repository: repository, onOpen: (_) {}),
    );
    await tester.pump();
    final entry = find.byKey(const Key('conversation-invitations-open'));
    expect(entry, findsOneWidget);
    expect(find.byTooltip('Actualiser'), findsOneWidget);
    expect(find.text('Envoyée par @organisateur'), findsOneWidget);
    await tester.tap(entry);
    await tester.pumpAndSettle();
    expect(find.byTooltip('Actualiser les invitations'), findsOneWidget);
    expect(find.text('Accepter'), findsWidgets);
    expect(find.text('Refuser'), findsWidgets);
    final received = find.byKey(
      const Key('conversation-received-invitation-1'),
    );
    expect(received, findsOneWidget);
    expect(
      find.descendant(
        of: received,
        matching: find.text('Envoyée par @organisateur'),
      ),
      findsOneWidget,
    );
  });

  dbWidgets('C5: one inbox shows managed requests and sent invitations', (
    tester,
  ) async {
    var cancelled = false;
    final repository = repositoryFor((request) async {
      if (request.url.path ==
          '/api/v1/conversations/conv-1/invitations/sent-1/cancel/') {
        cancelled = true;
        return const MockResponse('{"id":"sent-1","status":"cancelled"}', 200);
      }
      if (request.url.path == '/api/v1/conversations/conv-1/') {
        return const MockResponse('{"id":"conv-1","points":[]}', 200);
      }
      if (request.url.path == '/api/v1/conversations/invitations/') {
        return MockResponse(
          jsonEncode({
            'count': 0,
            'results': [],
            'collective_results': [],
            'join_requests_to_decide': [
              {
                'id': 'join-1',
                'conversation_id': 'conv-1',
                'identifier': 'demandeur',
                'can_approve': false,
                'status': 'pending',
              },
            ],
            'sent_results': cancelled
                ? []
                : [
                    {
                      'id': 'sent-1',
                      'conversation_id': 'conv-1',
                      'identifier': 'destinataire',
                      'kind': 'profile',
                      'status': 'pending',
                    },
                  ],
            'my_join_requests': [],
          }),
          200,
        );
      }
      if (request.url.path == '/api/v1/conversations/') {
        return const MockResponse('{"count":0,"results":[]}', 200);
      }
      throw StateError('Unexpected request ${request.url}');
    });
    await tester.runAsync(
      () => store.putProjection(
        kind: ConversationRepository.listProjectionKind,
        schemaVersion: 1,
        payload: {'count': 0, 'results': []},
      ),
    );
    await tester.runAsync(
      () => store.putProjection(
        kind: ConversationRepository.invitationsProjectionKind,
        schemaVersion: 1,
        payload: {
          'count': 0,
          'results': [],
          'join_requests_to_decide': [
            {
              'id': 'join-1',
              'conversation_id': 'conv-1',
              'identifier': 'demandeur',
              'can_approve': false,
              'status': 'pending',
            },
          ],
          'sent_results': [
            {
              'id': 'sent-1',
              'conversation_id': 'conv-1',
              'identifier': 'destinataire',
              'kind': 'profile',
              'status': 'pending',
            },
          ],
          'my_join_requests': [],
        },
      ),
    );
    await PresentationHarness.pump(
      tester,
      child: ConversationListScreen(repository: repository, onOpen: (_) {}),
    );
    await tester.tap(find.byKey(const Key('conversation-invitations-open')));
    await tester.pumpAndSettle();
    expect(find.text('Demandes à examiner'), findsOneWidget);
    expect(find.text('@demandeur'), findsOneWidget);
    expect(find.text('Invitations envoyées'), findsOneWidget);
    expect(find.text('@destinataire'), findsOneWidget);
    // The requester lost eligibility: rejection remains possible but
    // approval is never advertised by the local presentation.
    expect(find.text('Accepter'), findsNothing);
    final cancel = find.text('Annuler l’invitation');
    await tester.ensureVisible(cancel);
    await tester.tap(cancel);
    await tester.pumpAndSettle();
    expect(cancelled, isTrue);
    expect(find.text('@destinataire'), findsNothing);
  });

  test(
    'C5: malformed invitation decision is never reported as accepted',
    () async {
      final repository = repositoryFor((request) async {
        if (request.url.path.endsWith('/invitation-1/respond/')) {
          return const MockResponse(
            '{"id":"invitation-1","status":"pending"}',
            200,
          );
        }
        throw StateError('Unexpected request ${request.url}');
      });
      await store.putProjection(
        kind: ConversationRepository.invitationsProjectionKind,
        schemaVersion: 1,
        payload: {
          'count': 1,
          'results': [
            {'id': 'invitation-1', 'status': 'pending'},
          ],
        },
      );
      await expectLater(
        repository.respondToInvitation(
          invitationId: 'invitation-1',
          accept: true,
        ),
        throwsA(isA<FormatException>()),
      );
      expect(
        (await repository.readInvitations())!.payload['results'],
        isNotEmpty,
      );
    },
  );

  dbWidgets('C5: my pending request can be withdrawn without detail access', (
    tester,
  ) async {
    var withdrawn = false;
    final repository = repositoryFor((request) async {
      if (request.url.path ==
          '/api/v1/conversations/join-requests/request-1/withdraw/') {
        withdrawn = true;
        return const MockResponse(
          '{"id":"request-1","status":"cancelled"}',
          200,
        );
      }
      if (request.url.path == '/api/v1/conversations/invitations/') {
        // A refresh failure cannot undo the confirmed withdrawal.
        return const MockResponse('{"detail":"temporary"}', 500);
      }
      if (request.url.path == '/api/v1/conversations/') {
        return const MockResponse('{"count":0,"results":[]}', 200);
      }
      throw StateError('Unexpected request ${request.url}');
    });
    await tester.runAsync(
      () => store.putProjection(
        kind: ConversationRepository.listProjectionKind,
        schemaVersion: 1,
        payload: {'count': 0, 'results': []},
      ),
    );
    await tester.runAsync(
      () => store.putProjection(
        kind: ConversationRepository.invitationsProjectionKind,
        schemaVersion: 1,
        payload: {
          'count': 0,
          'results': [],
          'my_join_requests': [
            {'id': 'request-1', 'conversation_id': null, 'status': 'pending'},
          ],
        },
      ),
    );
    await PresentationHarness.pump(
      tester,
      child: ConversationListScreen(repository: repository, onOpen: (_) {}),
    );
    await tester.tap(find.byKey(const Key('conversation-invitations-open')));
    await tester.pumpAndSettle();
    expect(find.text('Mes demandes d’entrée'), findsOneWidget);
    expect(find.text('Voir ma demande'), findsNothing);
    final withdraw = find.text('Retirer ma demande');
    await tester.ensureVisible(withdraw);
    await tester.tap(withdraw);
    await tester.pumpAndSettle();
    expect(withdrawn, isTrue);
    expect(find.text('Retirer ma demande'), findsNothing);
    expect(
      (await tester.runAsync(repository.readInvitations))!
          .payload['my_join_requests'],
      isEmpty,
    );
  });

  test(
    'C5: wrong join withdrawal ACK preserves unconfirmed local request',
    () async {
      final repository = repositoryFor((request) async {
        if (request.url.path.endsWith('/request-1/withdraw/')) {
          return const MockResponse(
            '{"id":"request-1","status":"pending"}',
            200,
          );
        }
        throw StateError('Unexpected request ${request.url}');
      });
      await store.putProjection(
        kind: ConversationRepository.invitationsProjectionKind,
        schemaVersion: 1,
        payload: {
          'count': 0,
          'results': [],
          'my_join_requests': [
            {'id': 'request-1', 'status': 'pending'},
          ],
        },
      );
      await expectLater(
        repository.withdrawJoinRequest('request-1'),
        throwsA(isA<FormatException>()),
      );
      expect(
        (await repository.readInvitations())!.payload['my_join_requests'],
        isNotEmpty,
      );
    },
  );
}
