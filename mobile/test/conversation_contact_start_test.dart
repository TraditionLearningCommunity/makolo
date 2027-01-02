import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/continuity/conversation_repository.dart';
import 'package:makolo_mobile/features/continuity/conversation_screens.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';

void main() {
  late MakoloDatabase db;
  late ProfileStore store;
  late MemoryTokenStore tokens;
  late List<ConversationRepository> repositories;

  setUp(() async {
    db = MakoloDatabase.memory();
    await db.customSelect('SELECT 1').getSingle();
    store = ProfileStore(db, 'profile-a');
    tokens = MemoryTokenStore(
      session: const AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
    );
    repositories = [];
  });
  tearDown(() async {
    for (final repo in repositories) {
      await repo.realtime?.dispose();
    }
    await db.close();
  });

  void dbWidgets(String name, Future<void> Function(WidgetTester) fn) {
    testWidgets(name, (tester) async {
      try {
        await fn(tester);
      } finally {
        await tester.pumpWidget(const SizedBox.shrink());
        await tester.pump(Duration.zero);
        for (final repo in repositories) {
          await repo.realtime?.dispose();
        }
        repositories.clear();
        await tester.pump(Duration.zero);
      }
    });
  }

  ConversationRepository repoFor(MockHandler handler) {
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient(handler).dio,
    );
    final repo = ConversationRepository(
      database: db,
      store: store,
      profileId: 'profile-a',
      sync: SyncEngine(
        api: api,
        store: store,
        database: db,
        profileId: 'profile-a',
      ),
    );
    repositories.add(repo);
    return repo;
  }

  MockResponse response(Map<String, dynamic> data, [int status = 200]) =>
      MockResponse(jsonEncode(data), status);

  const candidate = {
    'kind': 'profile',
    'identifier': 'marie',
    'label': 'Marie',
  };
  Map<String, dynamic> prepared({
    required bool direct,
    required bool selected,
  }) => {
    'viewer_profile_id': 'profile-a',
    'candidates': selected ? [] : [candidate],
    'selected': selected ? candidate : null,
    'can_open': direct && selected,
    'contact_intents': selected
        ? [
            ['question', 'Demander une information'],
          ]
        : [],
  };
  Map<String, dynamic> invitations({bool pending = false, bool sent = false}) =>
      {
        'viewer_profile_id': 'profile-a',
        'count': 0,
        'results': [],
        'collective_results': [],
        'join_requests_to_decide': [],
        'sent_results': [],
        'my_join_requests': [],
        'contact_requests': pending
            ? [
                {
                  'id': 'contact-1',
                  'sender': 'marie',
                  'status': 'pending',
                  'message': 'Question de Marie',
                  'intent': 'Information',
                },
              ]
            : [],
        'more_received': false,
        'more_collective': false,
        'more_join_requests': false,
        'more_sent': false,
        'more_my_requests': false,
        'more_contact_requests': false,
        'more_sent_contact_requests': false,
        'sent_contact_requests': sent
            ? [
                {
                  'id': 'contact-1',
                  'recipient': 'marie',
                  'status': 'pending',
                  'message': 'Question réelle',
                },
              ]
            : [],
      };
  Future<void> settle(WidgetTester tester) async {
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 40)),
    );
    await tester.pumpAndSettle();
  }

  test(
    'new contact transport binds actor and rejects mismatched owner receipt',
    () async {
      var calls = 0;
      final repo = repoFor((request) async {
        calls++;
        if (request.method == 'GET') {
          expect(request.headers['X-Makolo-Profile'], 'profile-a');
          return response({
            ...prepared(direct: true, selected: true),
            'viewer_profile_id': 'profile-b',
          });
        }
        return response({
          'viewer_profile_id': 'profile-b',
          'kind': 'conversation',
          'conversation_id': 'thread',
        });
      });
      await expectLater(
        repo.preparePersonalContact(recipient: 'marie'),
        throwsFormatException,
      );
      await expectLater(
        repo.startPersonalContact(recipient: 'marie', open: true),
        throwsFormatException,
      );
      tokens.session = const AuthSession(
        accessToken: 'other',
        refreshToken: 'other-refresh',
        profileId: 'profile-b',
      );
      await expectLater(
        repo.startPersonalContact(recipient: 'marie', open: true),
        throwsA(anything),
      );
      expect(calls, 2);
      expect(await repo.readList(), isNull);
    },
  );

  test('contact continuation selects only one actor-owned page', () async {
    var wrongActor = false;
    final repo = repoFor((request) async {
      expect(request.headers['X-Makolo-Profile'], 'profile-a');
      expect(request.url.queryParameters['limit'], '50');
      expect(request.url.queryParameters['contacts_sent'], 'signed+/=');
      expect(
        request.url.queryParameters.containsKey('contacts_received'),
        isFalse,
      );
      return response({
        ...invitations(pending: true),
        'viewer_profile_id': wrongActor ? 'profile-b' : 'profile-a',
        'sent_contact_requests': [
          {'id': 'later', 'recipient': 'marie', 'status': 'pending'},
        ],
        'sent_contact_requests_next': null,
      });
    });
    final page = await repo.readContactPage(sent: true, cursor: 'signed+/=');
    expect(page.rows.single['id'], 'later');
    expect(page.next, isNull);
    expect(await repo.readInvitations(), isNull);
    wrongActor = true;
    await expectLater(
      repo.readContactPage(sent: true, cursor: 'signed+/='),
      throwsFormatException,
    );
  });

  dbWidgets('pending intent is visible but unavailable for duplicate send', (
    tester,
  ) async {
    final repo = repoFor((request) async {
      if (request.url.path.endsWith('/contact-start/')) {
        final selected = request.url.queryParameters['recipient'] == 'marie';
        expect(request.method, 'GET');
        return response({
          ...prepared(direct: false, selected: selected),
          'pending_intents': selected
              ? [
                  ['question', 'Demander une information'],
                ]
              : [],
        });
      }
      if (request.url.path.endsWith('/invitations/')) {
        return response(invitations());
      }
      return response({'count': 0, 'results': []});
    });
    await tester.pumpWidget(
      MaterialApp(
        home: ConversationListScreen(repository: repo, onOpen: (_) {}),
      ),
    );
    await settle(tester);
    await tester.tap(find.byKey(const Key('conversation-contact-start')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('conversation-contact-query')),
      'Marie',
    );
    await tester.pump();
    await tester.tap(find.byKey(const Key('conversation-contact-search')));
    await settle(tester);
    await tester.tap(
      find.byKey(const Key('conversation-contact-candidate-marie')),
    );
    await settle(tester);
    expect(find.text('Demande déjà envoyée · En attente'), findsOneWidget);
    expect(find.byKey(const Key('conversation-contact-submit')), findsNothing);
  });

  dbWidgets(
    'received continuation retains sent section and current page on temporary failure',
    (tester) async {
      var pages = 0;
      final repo = repoFor((request) async {
        if (request.url.path.endsWith('/invitations/')) {
          final cursor = request.url.queryParameters['contacts_received'];
          if (cursor != null) {
            pages++;
            if (pages == 1) return response({'detail': 'Unavailable'}, 503);
            return response({
              ...invitations(sent: false),
              'contact_requests': [
                {
                  'id': 'later',
                  'sender': 'alice',
                  'status': 'pending',
                  'can_accept': false,
                },
              ],
              'contact_requests_next': null,
            });
          }
          return response({
            ...invitations(pending: true, sent: true),
            'more_contact_requests': true,
            'contact_requests_next': 'page2',
          });
        }
        return response({'count': 0, 'results': []});
      });
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationListScreen(repository: repo, onOpen: (_) {}),
        ),
      );
      await settle(tester);
      await tester.tap(find.byKey(const Key('conversation-invitations-open')));
      await settle(tester);
      final next = find.byKey(const Key('contacts-received-next'));
      await tester.ensureVisible(next);
      await tester.tap(next);
      await settle(tester);
      expect(find.text('Question de Marie'), findsOneWidget);
      expect(
        find.text('Suite non confirmée. Actualisez ou réessayez.'),
        findsOneWidget,
      );
      await tester.ensureVisible(next);
      await tester.tap(next);
      await settle(tester);
      expect(find.text('@alice'), findsOneWidget);
      expect(find.text('Question de Marie'), findsNothing);
      expect(find.text('Demandes de contact envoyées'), findsOneWidget);
      final accept = tester.widget<FilledButton>(
        find.widgetWithText(FilledButton, 'Accepter'),
      );
      expect(accept.onPressed, isNull);
      expect(find.text('Premières demandes'), findsOneWidget);
      expect(
        find.text('Aucune invitation ou demande en attente.'),
        findsNothing,
      );
    },
  );

  dbWidgets('personal list opens owner-selected direct thread, not Space', (
    tester,
  ) async {
    final posts = <Map>[];
    final opened = <String>[];
    final repo = repoFor((request) async {
      if (request.url.path.endsWith('/contact-start/')) {
        if (request.method == 'GET') {
          return response(
            prepared(
              direct: true,
              selected: request.url.queryParameters['recipient'] == 'marie',
            ),
          );
        }
        posts.add(request.data as Map);
        return response({
          'viewer_profile_id': 'profile-a',
          'kind': 'conversation',
          'conversation_id': 'thread',
        });
      }
      if (request.url.path.endsWith('/invitations/')) {
        return response(invitations());
      }
      return response({'count': 0, 'results': [], 'can_ensure': false});
    });
    await tester.pumpWidget(
      MaterialApp(
        home: ConversationListScreen(repository: repo, onOpen: opened.add),
      ),
    );
    await settle(tester);
    await tester.tap(find.byKey(const Key('conversation-contact-start')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('conversation-contact-query')),
      'Marie',
    );
    await tester.pump();
    await tester.tap(find.byKey(const Key('conversation-contact-search')));
    await settle(tester);
    expect(posts, isEmpty);
    await tester.tap(
      find.byKey(const Key('conversation-contact-candidate-marie')),
    );
    await settle(tester);
    await tester.pump();
    await tester.tap(find.byKey(const Key('conversation-contact-submit')));
    await settle(tester);
    expect(posts.single['recipient'], 'marie');
    expect(posts.single['context'], 'profile');
    expect(posts.single['viewer_profile_id'], 'profile-a');
    expect(posts.single['action'], 'open');
    expect(opened, ['thread']);
    await tester.pumpWidget(
      MaterialApp(
        home: ConversationListScreen(
          repository: repo,
          onOpen: opened.add,
          spaceId: 'space-1',
        ),
      ),
    );
    await settle(tester);
    expect(find.byKey(const Key('conversation-contact-start')), findsNothing);
  });

  dbWidgets(
    'request sends exact retry reference, keeps draft on failure and never opens fictitious thread',
    (tester) async {
      final posts = <Map>[];
      final opened = <String>[];
      final repo = repoFor((request) async {
        if (request.url.path.endsWith('/contact-start/')) {
          if (request.method == 'GET') {
            return response(
              prepared(
                direct: false,
                selected: request.url.queryParameters['recipient'] == 'marie',
              ),
            );
          }
          posts.add(request.data as Map);
          if (posts.length == 1) {
            return response({'detail': 'Unavailable'}, 503);
          }
          return response({
            'viewer_profile_id': 'profile-a',
            'kind': 'contact_request',
            'id': 'contact-1',
            'status': 'pending',
          });
        }
        if (request.url.path.endsWith('/invitations/')) {
          return response(invitations(sent: posts.length >= 2));
        }
        return response({'count': 0, 'results': []});
      });
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationListScreen(repository: repo, onOpen: opened.add),
        ),
      );
      await settle(tester);
      await tester.tap(find.byKey(const Key('conversation-contact-start')));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.byKey(const Key('conversation-contact-query')),
        'Marie',
      );
      await tester.pump();
      await tester.tap(find.byKey(const Key('conversation-contact-search')));
      await settle(tester);
      await tester.tap(
        find.byKey(const Key('conversation-contact-candidate-marie')),
      );
      await settle(tester);
      await tester.tap(find.byKey(const Key('conversation-contact-intent')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Demander une information').last);
      await tester.pumpAndSettle();
      await tester.enterText(
        find.byKey(const Key('conversation-contact-message')),
        'Question réelle',
      );
      await tester.pump();
      await tester.ensureVisible(
        find.byKey(const Key('conversation-contact-submit')),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('conversation-contact-submit')));
      await settle(tester);
      expect(
        find.textContaining('Le contact n’a pas été confirmé'),
        findsOneWidget,
      );
      expect(
        tester
            .widget<TextField>(
              find.byKey(const Key('conversation-contact-message')),
            )
            .controller!
            .text,
        'Question réelle',
      );
      expect(opened, isEmpty);
      await tester.pump();
      await tester.ensureVisible(
        find.byKey(const Key('conversation-contact-submit')),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('conversation-contact-submit')));
      await settle(tester);
      expect(posts.length, 2);
      expect(posts[0]['client_reference'], posts[1]['client_reference']);
      expect(posts[0]['message'], posts[1]['message']);
      expect(posts[0]['action'], 'request');
      expect(opened, isEmpty);
      expect(find.text('Demande de contact envoyée.'), findsOneWidget);
      await tester.tap(find.byKey(const Key('conversation-invitations-open')));
      await settle(tester);
      expect(find.text('Demandes de contact envoyées'), findsOneWidget);
      expect(find.text('Question réelle · En attente'), findsOneWidget);
      expect(find.text('Accepter'), findsNothing);
    },
  );

  dbWidgets('offline search is not a false empty or a new thread', (
    tester,
  ) async {
    final opened = <String>[];
    var writes = 0;
    final repo = repoFor((request) async {
      if (request.url.path.endsWith('/contact-start/')) {
        if (request.method == 'POST') writes++;
        return response({'detail': 'Unavailable'}, 503);
      }
      if (request.url.path.endsWith('/invitations/')) {
        return response(invitations());
      }
      return response({'count': 0, 'results': []});
    });
    await tester.pumpWidget(
      MaterialApp(
        home: ConversationListScreen(repository: repo, onOpen: opened.add),
      ),
    );
    await settle(tester);
    await tester.tap(find.byKey(const Key('conversation-contact-start')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('conversation-contact-query')),
      'Marie',
    );
    await tester.pump();
    await tester.tap(find.byKey(const Key('conversation-contact-search')));
    await settle(tester);
    expect(find.textContaining('Recherche non confirmée'), findsOneWidget);
    expect(find.text('Aucun destinataire trouvé.'), findsNothing);
    expect(find.byKey(const Key('conversation-contact-submit')), findsNothing);
    expect(writes, 0);
    expect(opened, isEmpty);
  });

  for (final accept in [true, false]) {
    dbWidgets(
      'recipient decision ${accept ? 'accepts' : 'declines'} in existing inbox',
      (tester) async {
        var pending = true;
        final posts = <Map>[];
        final opened = <String>[];
        final repo = repoFor((request) async {
          if (request.url.path.endsWith(
            '/contact-requests/contact-1/respond/',
          )) {
            posts.add(request.data as Map);
            pending = false;
            return response({
              'viewer_profile_id': 'profile-a',
              'kind': 'contact_request',
              'id': 'contact-1',
              'status': accept ? 'accepted' : 'declined',
              if (accept) 'conversation_id': 'thread',
            });
          }
          if (request.url.path.endsWith('/invitations/')) {
            return response(invitations(pending: pending));
          }
          return response({'count': 0, 'results': []});
        });
        await tester.pumpWidget(
          MaterialApp(
            home: ConversationListScreen(repository: repo, onOpen: opened.add),
          ),
        );
        await settle(tester);
        await tester.tap(
          find.byKey(const Key('conversation-invitations-open')),
        );
        await settle(tester);
        expect(find.text('Question de Marie'), findsOneWidget);
        await tester.tap(find.text(accept ? 'Accepter' : 'Refuser'));
        await settle(tester);
        expect(posts.single['decision'], accept ? 'accept' : 'decline');
        expect(opened, accept ? ['thread'] : []);
        expect(find.text('Question de Marie'), findsNothing);
      },
    );
  }
}
