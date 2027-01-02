import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/design/action_controls.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/repositories/draft_repository.dart';
import 'package:makolo_mobile/sync/outbox/outbox_repository.dart';
import 'package:makolo_mobile/features/me/personal_activities_screen.dart';
import 'package:makolo_mobile/features/me/personal_activity_owner.dart';
import 'package:makolo_mobile/network/api_error.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

const _session = AuthSession(
  accessToken: 'a',
  refreshToken: 'r',
  profileId: 'profile-a',
);
const _other = AuthSession(
  accessToken: 'b',
  refreshToken: 's',
  profileId: 'profile-b',
);
const _id = '00000000-0000-0000-0000-000000000001';
const _otherId = '00000000-0000-0000-0000-000000000002';
Map<String, dynamic> _item({
  String id = _id,
  String title = 'Exercice synthétique',
  bool canEdit = true,
  bool owner = true,
  bool canPublish = false,
  String revision = '2026-12-31T12:00:00+00:00',
  bool published = false,
}) => {
  'kind': 'activity',
  'id': id,
  'title': title,
  'short_description': '',
  'description': '',
  'owner_profile_id': owner ? 'profile-a' : 'profile-b',
  'relationship': owner ? 'owner' : 'activity_mandate',
  'state': published ? 'published' : 'draft',
  'state_label': published ? 'Publiée' : 'Brouillon',
  if (canPublish) 'revision': revision,
  'visibility': 'private',
  'capabilities': [
    if (canEdit && !published) 'edit_draft',
    if (canPublish && !published) 'publish_draft',
  ],
  'links': {
    'detail': '/api/v1/activities/$id/',
    'draft': canEdit && !published
        ? '/api/v1/activities/personal/$id/draft/'
        : null,
    if (canPublish && !published)
      'publish': '/api/v1/activities/personal/$id/publish/',
    'web_draft': null,
  },
};
MockResponse _page(
  List<Map<String, dynamic>> items, {
  int offset = 0,
  bool more = false,
}) => MockResponse(
  jsonEncode({
    'meta': {
      'projection': 'activity.personal',
      'scope': 'authorized',
      'schema_version': 1,
    },
    'data': {
      'items': items,
      'page': {'offset': offset, 'limit': 20, 'has_more': more},
    },
  }),
  200,
);
AppRuntime _runtime(
  MemoryTokenStore tokens,
  MockHandler handler, {
  AuthSession session = _session,
  DraftRepository? drafts,
}) => AppRuntime(
  tokens: tokens,
  session: session,
  drafts: drafts,
  recovery: SessionRecoveryController(),
  api: MakoloApiClient(
    baseUri: Uri.parse('https://example.test/'),
    tokenStore: tokens,
    dio: MockClient(handler).dio,
  ),
);
const _durableSession = AuthSession(
  accessToken: 'old',
  refreshToken: 'refresh',
  profileId: 'profile-a',
  localSessionId: 'lineage-a',
);

class _FailingDraftRepository extends DraftRepository {
  _FailingDraftRepository(MakoloDatabase db)
    : super(
        database: db,
        outbox: OutboxRepository(db, 'profile-a'),
        profileId: 'profile-a',
      );
  bool failSave = false, failDelete = false;

  @override
  Future<void> saveLocal({
    required String draftId,
    required String owner,
    required String resourceKind,
    String? resourceId,
    required Map<String, dynamic> payload,
  }) async {
    if (failSave) throw StateError('Synthetic storage failure');
    await super.saveLocal(
      draftId: draftId,
      owner: owner,
      resourceKind: resourceKind,
      resourceId: resourceId,
      payload: payload,
    );
  }

  @override
  Future<int> delete({
    required String owner,
    required String resourceKind,
    required String resourceId,
  }) async {
    if (failDelete) throw StateError('Synthetic deletion failure');
    return super.delete(
      owner: owner,
      resourceKind: resourceKind,
      resourceId: resourceId,
    );
  }
}

PersonalActivityCreation _creation(PersonalActivityOwner owner) =>
    owner.prepareCreation(
      title: 'Exercice synthétique',
      shortDescription: '',
      description: '',
      visibility: 'private',
    );

void main() {
  test(
    'journal runtime forbids unreferenced save creation but keeps PATCH',
    () async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final drafts = _FailingDraftRepository(db);
      final requests = <MockRequest>[];
      final owner = PersonalActivityOwner(
        _runtime(
          MemoryTokenStore(session: _durableSession),
          (request) async {
            requests.add(request);
            return MockResponse(
              jsonEncode(_item()),
              request.method == 'PATCH' ? 200 : 201,
            );
          },
          session: _durableSession,
          drafts: drafts,
        ),
      );
      await expectLater(
        owner.save(
          title: 'Exercice synthétique',
          shortDescription: '',
          description: '',
          visibility: 'private',
        ),
        throwsStateError,
      );
      expect(requests, isEmpty);
      expect(await owner.pendingCreation(), isNull);
      final item = PersonalActivityItem.fromJson(_item(), 'profile-a');
      final patched = await owner.save(
        existing: item,
        title: item.title,
        shortDescription: item.shortDescription,
        description: item.description,
        visibility: item.visibility,
      );
      expect(patched.id, item.id);
      expect(requests.map((request) => request.method), ['PATCH']);
      expect(
        jsonDecode(requests.single.body).containsKey('creation_id'),
        isFalse,
      );
      expect(await owner.pendingCreation(), isNull);
      expect(await db.select(db.outboxOperations).get(), isEmpty);
    },
  );

  test(
    'durable creation survives a fresh runtime only via same-lineage review',
    () async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final drafts = _FailingDraftRepository(db);
      final posts = <MockRequest>[];
      Future<MockResponse> handler(MockRequest request) async {
        posts.add(request);
        final records = await drafts.listForOwner(
          owner: 'Activity',
          resourceKind: 'activity.personal.creation',
        );
        expect(records, hasLength(1));
        expect(records.single.payload.keys.toSet(), {
          'lineage',
          'state',
          'reference',
          'title',
          'short_description',
          'description',
          'visibility',
        });
        expect(
          records.single.payload['reference'],
          jsonDecode(request.body)['creation_id'],
        );
        expect(await db.select(db.outboxOperations).get(), isEmpty);
        return posts.length == 1
            ? const MockResponse('{}', 503)
            : MockResponse(jsonEncode(_item()), 200);
      }

      final tokens = MemoryTokenStore(session: _durableSession);
      final original = PersonalActivityOwner(
        _runtime(tokens, handler, session: _durableSession, drafts: drafts),
      );
      final intent = _creation(original);
      await expectLater(
        original.submitCreation(intent),
        throwsA(isA<MakoloApiError>()),
      );
      expect(posts, hasLength(1));
      final rotated = _durableSession.copyWith(
        accessToken: 'rotated',
        refreshToken: 'rotated-refresh',
      );
      tokens.session = rotated;
      final fresh = PersonalActivityOwner(
        _runtime(tokens, handler, session: rotated, drafts: drafts),
      );
      final pending = (await fresh.pendingCreation())!;
      expect(pending.canReview, isTrue);
      expect(pending.canRetry, isTrue);
      expect(posts, hasLength(1));
      await expectLater(
        fresh.submitCreation(intent, resume: true),
        throwsA(isA<MakoloRequestCancelled>()),
      );
      final reviewed = await fresh.reviewCreation(pending);
      expect(reviewed.reference, intent.reference);
      expect(reviewed.fields, intent.fields);
      expect(posts, hasLength(1));
      final item = await fresh.submitCreation(reviewed, resume: true);
      expect(item.id, _id);
      expect(jsonDecode(posts[0].body), jsonDecode(posts[1].body));
      expect(await fresh.pendingCreation(), isNull);
      expect(await db.select(db.outboxOperations).get(), isEmpty);
    },
  );

  test(
    'new login cannot read fields or replace an uncertain owner slot silently',
    () async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final drafts = _FailingDraftRepository(db);
      final tokens = MemoryTokenStore(session: _durableSession);
      int posts = 0;
      Future<MockResponse> handler(MockRequest request) async {
        posts++;
        return const MockResponse('{}', 503);
      }

      final original = PersonalActivityOwner(
        _runtime(tokens, handler, session: _durableSession, drafts: drafts),
      );
      final intent = _creation(original);
      await expectLater(
        original.submitCreation(intent),
        throwsA(isA<MakoloApiError>()),
      );
      final previous = (await original.pendingCreation())!;
      final newLogin = _durableSession.copyWith(localSessionId: 'new-login');
      tokens.session = newLogin;
      final fresh = PersonalActivityOwner(
        _runtime(tokens, handler, session: newLogin, drafts: drafts),
      );
      final blocked = (await fresh.pendingCreation())!;
      expect(blocked.canReview, isFalse);
      expect(blocked.canRetry, isFalse);
      await expectLater(
        fresh.reviewCreation(blocked),
        throwsA(isA<PersonalActivityJournalUnavailable>()),
      );
      final newIntent = _creation(fresh);
      await expectLater(
        fresh.submitCreation(newIntent),
        throwsA(isA<PersonalActivityJournalUnavailable>()),
      );
      expect(posts, 1);
      final foreign = DraftRepository(
        database: db,
        outbox: OutboxRepository(db, 'profile-b'),
        profileId: 'profile-b',
      );
      final foreignSession = _other.copyWith(localSessionId: 'lineage-b');
      final foreignOwner = PersonalActivityOwner(
        _runtime(
          MemoryTokenStore(session: foreignSession),
          handler,
          session: foreignSession,
          drafts: foreign,
        ),
      );
      expect(await foreignOwner.pendingCreation(), isNull);
      await expectLater(
        foreignOwner.withdrawCreation(previous),
        throwsA(isA<PersonalActivityJournalUnavailable>()),
      );
      await fresh.withdrawCreation(blocked);
      expect(await fresh.pendingCreation(), isNull);
      await expectLater(
        fresh.submitCreation(newIntent),
        throwsA(isA<MakoloApiError>()),
      );
      expect(posts, 2);
      await expectLater(
        fresh.withdrawCreation(previous),
        throwsA(isA<PersonalActivityJournalUnavailable>()),
      );
      expect((await fresh.pendingCreation())!.canRetry, isTrue);
    },
  );

  test('corrupted slot blocks mutation and exact withdrawal leaves other owner untouched', () async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final drafts = _FailingDraftRepository(db);
    await drafts.saveLocal(
      draftId: 'activity:personal:create:profile-a',
      owner: 'Activity',
      resourceKind: 'activity.personal.creation',
      resourceId: 'personal',
      payload: {
        'reference': 'not-a-uuid',
        'lineage': 'lineage-a',
        'state': 'pending',
      },
    );
    await drafts.saveLocal(
      draftId: 'other-owner',
      owner: 'Objectives',
      resourceKind: 'objective.creation',
      resourceId: 'personal',
      payload: {'title': 'Ne pas effacer'},
    );
    int posts = 0;
    final owner = PersonalActivityOwner(
      _runtime(
        MemoryTokenStore(session: _durableSession),
        (request) async {
          posts++;
          return MockResponse(jsonEncode(_item()), 201);
        },
        session: _durableSession,
        drafts: drafts,
      ),
    );
    final corrupted = (await owner.pendingCreation())!;
    expect(corrupted.canReview, isFalse);
    expect(corrupted.canRetry, isFalse);
    await expectLater(
      owner.reviewCreation(corrupted),
      throwsA(isA<PersonalActivityJournalUnavailable>()),
    );
    await expectLater(
      owner.submitCreation(_creation(owner)),
      throwsA(isA<PersonalActivityJournalUnavailable>()),
    );
    expect(posts, 0);
    await owner.withdrawCreation(corrupted);
    expect(
      (await drafts.read(
        owner: 'Objectives',
        resourceKind: 'objective.creation',
        resourceId: 'personal',
      ))!.payload['title'],
      'Ne pas effacer',
    );
    expect(await owner.pendingCreation(), isNull);
  });

  test('storage failure prevents POST; exact ACK remains confirmed if local purge fails', () async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final drafts = _FailingDraftRepository(db)..failSave = true;
    int posts = 0;
    final owner = PersonalActivityOwner(
      _runtime(
        MemoryTokenStore(session: _durableSession),
        (request) async {
          posts++;
          return MockResponse(jsonEncode(_item()), 201);
        },
        session: _durableSession,
        drafts: drafts,
      ),
    );
    final intent = _creation(owner);
    await expectLater(
      owner.submitCreation(intent),
      throwsA(isA<PersonalActivityJournalUnavailable>()),
    );
    expect(posts, 0);
    expect(await owner.pendingCreation(), isNull);
    drafts.failSave = false;
    drafts.failDelete = true;
    await expectLater(
      owner.submitCreation(intent),
      throwsA(
        isA<PersonalActivityReceiptRetained>().having(
          (error) => error.item.id,
          'owner ACK',
          _id,
        ),
      ),
    );
    expect(posts, 1);
    final pending = (await owner.pendingCreation())!;
    expect(pending.canReview, isTrue);
    expect(pending.canRetry, isFalse);
    final previous = await owner.reviewCreation(pending);
    await expectLater(
      owner.submitCreation(previous, resume: true),
      throwsA(isA<PersonalActivityJournalUnavailable>()),
    );
    expect(posts, 1);
    drafts.failDelete = false;
    await owner.withdrawCreation(pending);
    expect(await owner.pendingCreation(), isNull);
  });

  PresentationHarness.testWithLocalStorage(
    'cold editor offers explicit review, then exact resume and explicit local withdrawal',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final drafts = _FailingDraftRepository(db);
      final tokens = MemoryTokenStore(session: _durableSession);
      int posts = 0;
      final commands = <Map<String, dynamic>>[];
      Future<MockResponse> handler(MockRequest request) async {
        posts++;
        commands.add(
          Map<String, dynamic>.from(jsonDecode(request.body) as Map),
        );
        return MockResponse('{}', posts == 1 ? 503 : 409);
      }

      final firstRuntime = _runtime(
        tokens,
        handler,
        session: _durableSession,
        drafts: drafts,
      );
      final first = PersonalActivityOwner(firstRuntime);
      final intent = _creation(first);
      // Drift IO and Dio's timeout machinery must run outside FakeAsync.
      await tester.runAsync(() async {
        await expectLater(
          first.submitCreation(intent),
          throwsA(isA<MakoloApiError>()),
        );
      });
      // Wait on the UI condition, allowing real IO to progress between frames.
      // A zero-duration yield is a scheduler barrier, not a fixed wall wait.
      bool actionReady(String label) => find
          .byWidgetPredicate(
            (widget) =>
                widget is MakoloActionButton &&
                widget.label == label &&
                widget.onPressed != null,
          )
          .evaluate()
          .isNotEmpty;
      Future<void> settleAfter(bool Function() ready) async {
        for (int frame = 0; frame < 300; frame++) {
          await tester.runAsync(() => Future<void>.delayed(Duration.zero));
          await tester.pump(const Duration(milliseconds: 16));
          if (ready() &&
              find.byType(LinearProgressIndicator).evaluate().isEmpty) {
            return;
          }
        }
        expect(
          ready(),
          isTrue,
          reason: 'Owner operation did not reach its UI state',
        );
        expect(find.byType(LinearProgressIndicator), findsNothing);
      }

      final fresh = _runtime(
        tokens,
        handler,
        session: _durableSession,
        drafts: drafts,
      );
      await tester.pumpWidget(
        MaterialApp(home: PersonalActivityEditorScreen(runtime: fresh)),
      );
      await settleAfter(() => actionReady('Examiner la demande précédente'));
      expect(find.text('Exercice synthétique'), findsNothing);
      expect(find.text('Reprendre la même demande'), findsNothing);
      expect(posts, 1);
      await tester.runAsync(
        () => tester.tap(find.text('Examiner la demande précédente')),
      );
      await settleAfter(
        () => find.text('Exercice synthétique').evaluate().isNotEmpty,
      );
      expect(find.text('Exercice synthétique'), findsOneWidget);
      expect(posts, 1);
      final scrollable = find.byType(Scrollable).first;
      await tester.scrollUntilVisible(
        find.text('Reprendre la même demande'),
        180,
        scrollable: scrollable,
      );
      await tester.runAsync(
        () => tester.tap(find.text('Reprendre la même demande')),
      );
      // A transport request is not a completed local conflict transition.
      await settleAfter(
        () =>
            posts == 2 &&
            actionReady('Relire Mes activités') &&
            actionReady('Retirer la référence locale') &&
            !actionReady('Reprendre la même demande'),
      );
      expect(posts, 2);
      expect(commands[0], commands[1]);
      final blocked = await tester.runAsync(
        PersonalActivityOwner(fresh).pendingCreation,
      );
      expect(blocked, isNotNull);
      expect(blocked?.canReview, isTrue);
      expect(blocked?.canRetry, isFalse);
      await tester.scrollUntilVisible(
        find.text('Retirer la référence locale'),
        180,
        scrollable: scrollable,
      );
      expect(find.text('Reprendre la même demande'), findsNothing);
      await tester.runAsync(
        () => tester.tap(find.text('Retirer la référence locale')),
      );
      await settleAfter(
        () =>
            find.text('Retirer la référence locale ?').evaluate().isNotEmpty &&
            !tester.binding.hasScheduledFrame,
      );
      expect(find.text('Retirer la référence locale ?'), findsOneWidget);
      await tester.tap(find.text('Conserver'));
      await settleAfter(
        () =>
            find.text('Retirer la référence locale ?').evaluate().isEmpty &&
            actionReady('Retirer la référence locale') &&
            !tester.binding.hasScheduledFrame,
      );
      final retained = await tester.runAsync(
        PersonalActivityOwner(fresh).pendingCreation,
      );
      expect(retained, isNotNull);
      expect(retained!.canRetry, isFalse);
      await tester.runAsync(
        () => tester.tap(find.text('Retirer la référence locale')),
      );
      await settleAfter(
        () =>
            find.text('Retirer la référence locale ?').evaluate().isNotEmpty &&
            !tester.binding.hasScheduledFrame,
      );
      await tester.runAsync(() => tester.tap(find.text('Retirer')));
      await settleAfter(
        () =>
            actionReady('Enregistrer le brouillon') &&
            find.text('Retirer la référence locale ?').evaluate().isEmpty &&
            find.text('Retirer la référence locale').evaluate().isEmpty,
      );
      expect(
        await tester.runAsync(PersonalActivityOwner(fresh).pendingCreation),
        isNull,
      );
      expect(posts, 2);
      expect(
        await tester.runAsync(() => db.select(db.outboxOperations).get()),
        isEmpty,
      );
      expect(tester.takeException(), isNull);
    },
  );

  test('409 persists review-only state and cannot be automatically or explicitly replayed', () async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final drafts = _FailingDraftRepository(db);
    final tokens = MemoryTokenStore(session: _durableSession);
    int posts = 0;
    Future<MockResponse> handler(MockRequest request) async {
      posts++;
      return const MockResponse('{}', 409);
    }

    final owner = PersonalActivityOwner(
      _runtime(tokens, handler, session: _durableSession, drafts: drafts),
    );
    final intent = _creation(owner);
    await expectLater(
      owner.submitCreation(intent),
      throwsA(isA<MakoloApiError>()),
    );
    expect(posts, 1);
    final fresh = PersonalActivityOwner(
      _runtime(tokens, handler, session: _durableSession, drafts: drafts),
    );
    final pending = (await fresh.pendingCreation())!;
    expect(pending.canReview, isTrue);
    expect(pending.canRetry, isFalse);
    final reviewed = await fresh.reviewCreation(pending);
    expect(reviewed.reference, intent.reference);
    await expectLater(
      fresh.submitCreation(reviewed, resume: true),
      throwsA(isA<PersonalActivityJournalUnavailable>()),
    );
    expect(posts, 1);
  });

  test(
    'creation intent restores exact owner receipt with stable UUID',
    () async {
      final posts = <MockRequest>[];
      final tokens = MemoryTokenStore(session: _session);
      final owner = PersonalActivityOwner(
        _runtime(tokens, (request) async {
          posts.add(request);
          return MockResponse(
            jsonEncode(_item()),
            posts.length == 1 ? 201 : 200,
          );
        }),
      );
      final intent = owner.prepareCreation(
        title: 'Exercice synthétique',
        shortDescription: '',
        description: '',
        visibility: 'private',
      );
      final first = await owner.submitCreation(intent);
      final second = await owner.submitCreation(intent);
      expect(first.id, second.id);
      expect(jsonDecode(posts.first.body), jsonDecode(posts.last.body));
      expect(jsonDecode(posts.first.body)['creation_id'], intent.reference);
      expect(
        intent.reference,
        matches(
          RegExp(
            r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
          ),
        ),
      );
      expect(intent.reference, isNot(first.id));
      tokens.session = _other;
      await expectLater(
        owner.submitCreation(intent),
        throwsA(isA<MakoloRequestCancelled>()),
      );
      expect(posts.length, 2);
    },
  );

  test(
    'creation 401 refresh preserves the exact same command and session lineage',
    () async {
      const initial = AuthSession(
        accessToken: 'old',
        refreshToken: 'refresh',
        profileId: 'profile-a',
        localSessionId: 'lineage',
      );
      final tokens = MemoryTokenStore(session: initial);
      final commands = <MockRequest>[];
      int refreshes = 0;
      final owner = PersonalActivityOwner(
        _runtime(tokens, (request) async {
          if (request.url.path == '/api/v1/accounts/auth/refresh/') {
            refreshes++;
            return const MockResponse(
              '{"access":"rotated","refresh":"refresh-2"}',
              200,
            );
          }
          commands.add(request);
          return commands.length == 1
              ? const MockResponse('{}', 401)
              : MockResponse(jsonEncode(_item()), 201);
        }, session: initial),
      );
      final intent = owner.prepareCreation(
        title: 'Exercice synthétique',
        shortDescription: '',
        description: '',
        visibility: 'private',
      );
      final item = await owner.submitCreation(intent);
      expect(item.id, _id);
      expect(refreshes, 1);
      expect(commands.length, 2);
      expect(commands[0].url.path, commands[1].url.path);
      expect(jsonDecode(commands[0].body), jsonDecode(commands[1].body));
      expect(jsonDecode(commands.last.body)['creation_id'], intent.reference);
      expect(tokens.session!.sameLineage(initial), isTrue);
      expect(tokens.session!.accessToken, 'rotated');
    },
  );

  test('referenced creation rejects an incoherent 200 receipt', () async {
    final owner = PersonalActivityOwner(
      _runtime(
        MemoryTokenStore(session: _session),
        (request) async =>
            MockResponse(jsonEncode(_item(title: 'Autre titre')), 200),
      ),
    );
    final intent = owner.prepareCreation(
      title: 'Exercice synthétique',
      shortDescription: '',
      description: '',
      visibility: 'private',
    );
    await expectLater(owner.submitCreation(intent), throwsFormatException);
  });
  test('publication exact saved revision and explicit owner receipt', () async {
    final requests = <MockRequest>[];
    final owner = PersonalActivityOwner(
      _runtime(MemoryTokenStore(session: _session), (request) async {
        requests.add(request);
        return MockResponse(
          jsonEncode(
            _item(canPublish: true, published: request.method == 'POST'),
          ),
          200,
        );
      }),
    );
    final draft = await owner.draft(_id);
    final published = await owner.publishDraft(draft);
    expect(requests.map((r) => r.method), ['GET', 'POST']);
    expect(requests.last.url.path, '/api/v1/activities/personal/$_id/publish/');
    expect(jsonDecode(requests.last.body), {
      'revision': '2026-12-31T12:00:00+00:00',
      'confirm': true,
    });
    expect(published.state, 'published');
    expect(published.publish, isNull);
  });

  test('publication rejects foreign link, missing revision and wrong owner receipt', () async {
    final changed = _item(canPublish: true);
    (changed['links'] as Map)['publish'] =
        '/api/v1/activities/personal/$_otherId/publish/';
    expect(
      () => PersonalActivityItem.fromJson(changed, 'profile-a'),
      throwsFormatException,
    );
    changed['links']['publish'] = '/api/v1/activities/personal/$_id/publish/';
    changed.remove('revision');
    expect(
      () => PersonalActivityItem.fromJson(changed, 'profile-a'),
      throwsFormatException,
    );
    final owner = PersonalActivityOwner(
      _runtime(MemoryTokenStore(session: _session), (request) async {
        return MockResponse(
          jsonEncode(
            request.method == 'POST'
                ? _item(id: _otherId, published: true)
                : _item(canPublish: true),
          ),
          200,
        );
      }),
    );
    final draft = await owner.draft(_id);
    await expectLater(owner.publishDraft(draft), throwsFormatException);
  });

  testWidgets(
    'publication requires explicit saved-draft confirmation, 409 reloads only',
    (tester) async {
      int posts = 0, reads = 0;
      var revision = '2026-12-31T12:00:00+00:00';
      var title = 'Exercice synthétique';
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        if (request.method == 'POST') {
          posts++;
          revision = '2026-12-31T12:01:00+00:00';
          title = 'Titre relu';
          return const MockResponse('{}', 409);
        }
        reads++;
        return MockResponse(
          jsonEncode(_item(canPublish: true, revision: revision, title: title)),
          200,
        );
      });
      await tester.pumpWidget(
        MaterialApp(
          home: PersonalActivityEditorScreen(runtime: runtime, id: _id),
        ),
      );
      await tester.pumpAndSettle();
      final action = find.text('Publier le brouillon enregistré');
      await tester.ensureVisible(action);
      await tester.tap(action);
      for (var step = 0; step < 20; step++) {
        await tester.pump(const Duration(milliseconds: 100));
        if (find
            .text("Publier le brouillon enregistré ?")
            .hitTestable()
            .evaluate()
            .isNotEmpty) {
          break;
        }
      }
      expect(find.text("Publier le brouillon enregistré ?"), findsOneWidget);
      expect(posts, 0);
      expect(find.textContaining('Visibilité : Privée'), findsOneWidget);
      await tester.tap(find.text('Publier'));
      await tester.pumpAndSettle();
      expect(posts, 1);
      expect(reads, 3);
      expect(find.text('Titre relu'), findsOneWidget);
      expect(find.textContaining('confirmez à nouveau'), findsOneWidget);
      expect(find.text('Activité publiée.'), findsNothing);
    },
  );

  testWidgets(
    'exact publication acknowledgement shows only published activity',
    (tester) async {
      int posts = 0;
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        if (request.method == 'POST') {
          posts++;
          return MockResponse(jsonEncode(_item(published: true)), 200);
        }
        return MockResponse(jsonEncode(_item(canPublish: true)), 200);
      });
      await tester.pumpWidget(
        MaterialApp(
          home: PersonalActivityEditorScreen(runtime: runtime, id: _id),
        ),
      );
      await tester.pumpAndSettle();
      final action = find.text('Publier le brouillon enregistré');
      await tester.ensureVisible(action);
      await tester.tap(action);
      for (var step = 0; step < 20; step++) {
        await tester.pump(const Duration(milliseconds: 100));
        if (find
            .text("Publier le brouillon enregistré ?")
            .hitTestable()
            .evaluate()
            .isNotEmpty) {
          break;
        }
      }
      expect(find.text("Publier le brouillon enregistré ?"), findsOneWidget);
      expect(posts, 0);
      await tester.tap(find.text('Publier'));
      await tester.pumpAndSettle();
      expect(posts, 1);
      expect(find.text('Activité publiée.'), findsOneWidget);
      expect(find.text('Publier le brouillon enregistré'), findsNothing);
    },
  );

  testWidgets('publication does not borrow a later login of the same Profile', (
    tester,
  ) async {
    int posts = 0;
    final tokens = MemoryTokenStore(session: _session);
    final runtime = _runtime(tokens, (request) async {
      if (request.method == 'POST') posts++;
      return MockResponse(jsonEncode(_item(canPublish: true)), 200);
    });
    await tester.pumpWidget(
      MaterialApp(
        home: PersonalActivityEditorScreen(runtime: runtime, id: _id),
      ),
    );
    await tester.pumpAndSettle();
    final action = find.text('Publier le brouillon enregistré');
    await tester.ensureVisible(action);
    await tester.tap(action);
    for (var step = 0; step < 20; step++) {
      await tester.pump(const Duration(milliseconds: 100));
      if (find
          .text("Publier le brouillon enregistré ?")
          .hitTestable()
          .evaluate()
          .isNotEmpty) {
        break;
      }
    }
    expect(find.text("Publier le brouillon enregistré ?"), findsOneWidget);
    await tokens.writeSession(
      const AuthSession(
        accessToken: 'new-a',
        refreshToken: 'new-r',
        profileId: 'profile-a',
        localSessionId: 'new-lineage',
      ),
    );
    await tester.tap(find.text('Publier'));
    await tester.pumpAndSettle();
    expect(posts, 0);
    expect(find.text('Activité publiée.'), findsNothing);
    expect(find.text('Revenez à votre profil personnel.'), findsOneWidget);
  });

  testWidgets(
    'unsaved edits cannot publish the previously saved version silently',
    (tester) async {
      int posts = 0;
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        if (request.method == 'POST') posts++;
        return MockResponse(jsonEncode(_item(canPublish: true)), 200);
      });
      await tester.pumpWidget(
        MaterialApp(
          home: PersonalActivityEditorScreen(runtime: runtime, id: _id),
        ),
      );
      await tester.pumpAndSettle();
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Titre'),
        'Non enregistré',
      );
      await tester.pump();
      final action = find.text('Publier le brouillon enregistré');
      await tester.ensureVisible(action);
      expect(
        find.text('Enregistrez vos modifications avant de publier.'),
        findsOneWidget,
      );
      expect(
        tester
            .widget<MakoloActionButton>(
              find.ancestor(
                of: action,
                matching: find.byType(MakoloActionButton),
              ),
            )
            .onPressed,
        isNull,
      );
      expect(posts, 0);
    },
  );

  test('owner transport exact fields, explicit filter, server edit link and acknowledgement', () async {
    final requests = <MockRequest>[];
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      requests.add(request);
      if (request.method == 'GET' && request.url.path.endsWith('/personal/')) {
        return _page([
          _item(),
          _item(id: _otherId, canEdit: false, owner: false),
        ]);
      }
      if (request.method == 'POST') {
        return MockResponse(jsonEncode(_item()), 201);
      }
      return MockResponse(jsonEncode(_item(title: 'Modifié')), 200);
    });
    final owner = PersonalActivityOwner(runtime);
    final page = await owner.list(query: 'atelier', state: 'draft', offset: 0);
    expect(requests.single.url.queryParameters, {
      'q': 'atelier',
      'state': 'draft',
      'offset': '0',
      'limit': '20',
    });
    expect(page.items.last.relationship, 'activity_mandate');
    expect(page.items.last.draft, isNull);
    final created = await owner.save(
      title: 'Exercice synthétique',
      shortDescription: '',
      description: '',
      visibility: 'private',
    );
    expect(requests.last.method, 'POST');
    expect(jsonDecode(requests.last.body), {
      'title': 'Exercice synthétique',
      'short_description': '',
      'description': '',
      'visibility': 'private',
    });
    final draft = await owner.draft(created.id);
    final modified = await owner.save(
      existing: draft,
      title: 'Modifié',
      shortDescription: '',
      description: '',
      visibility: 'private',
    );
    expect(modified.title, 'Modifié');
    expect(requests.last.url.path, created.draft);
    expect(requests.last.method, 'PATCH');
  });
  test('late result and next command cannot borrow another Profile', () async {
    final tokens = MemoryTokenStore(session: _session);
    final reply = Completer<MockResponse>();
    final started = Completer<void>();
    int count = 0;
    final owner = PersonalActivityOwner(
      _runtime(tokens, (request) async {
        count++;
        started.complete();
        return reply.future;
      }),
    );
    final pending = owner.list(query: '', state: '', offset: 0);
    await started.future;
    tokens.session = _other;
    reply.complete(_page([_item()]));
    await expectLater(pending, throwsA(isA<MakoloRequestCancelled>()));
    await expectLater(
      owner.save(
        title: 'Ne doit pas partir',
        shortDescription: '',
        description: '',
        visibility: 'private',
      ),
      throwsA(isA<MakoloRequestCancelled>()),
    );
    expect(count, 1);
  });
  testWidgets(
    'creation confirmed once, list refreshed and owner vs mandate visible',
    (tester) async {
      final requests = <MockRequest>[];
      bool created = false;
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        requests.add(request);
        if (request.method == 'POST') {
          created = true;
          return MockResponse(jsonEncode(_item()), 201);
        }
        return _page([
          if (created) _item(),
          _item(
            id: _otherId,
            title: 'Mandat seul',
            owner: false,
            canEdit: false,
          ),
        ]);
      });
      final router = GoRouter(
        initialLocation: '/me/activities',
        routes: [
          GoRoute(
            path: '/me/activities',
            builder: (context, state) =>
                PersonalActivitiesScreen(runtime: runtime),
            routes: [
              GoRoute(
                path: 'new',
                builder: (context, state) =>
                    PersonalActivityEditorScreen(runtime: runtime),
              ),
            ],
          ),
        ],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(MaterialApp.router(routerConfig: router));
      await tester.pumpAndSettle();
      expect(find.text('Mandat seul'), findsOneWidget);
      expect(find.byTooltip('Modifier le brouillon'), findsNothing);
      await tester.tap(find.text('Créer une activité'));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Titre'),
        'Exercice synthétique',
      );
      await tester.ensureVisible(find.text('Enregistrer le brouillon'));
      await tester.tap(find.text('Enregistrer le brouillon'));
      await tester.pumpAndSettle();
      expect(find.text('Exercice synthétique'), findsOneWidget);
      expect(find.byTooltip('Modifier le brouillon'), findsOneWidget);
      expect(requests.where((request) => request.method == 'POST').length, 1);
      expect(requests.where((request) => request.method == 'GET').length, 2);
    },
  );
  testWidgets('ambiguous creation is never replayed or shown as confirmed', (
    tester,
  ) async {
    int posts = 0;
    final commands = <Map<String, dynamic>>[];
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      posts++;
      commands.add(Map<String, dynamic>.from(jsonDecode(request.body) as Map));
      return MockResponse('{}', posts == 1 ? 503 : 409);
    });
    await tester.pumpWidget(
      MaterialApp(home: PersonalActivityEditorScreen(runtime: runtime)),
    );
    await tester.pumpAndSettle();
    await tester.enterText(
      find.widgetWithText(TextFormField, 'Titre'),
      'Essai',
    );
    await tester.ensureVisible(find.text('Enregistrer le brouillon'));
    await tester.tap(find.text('Enregistrer le brouillon'));
    await tester.pumpAndSettle();
    expect(find.textContaining('n’a pas été confirmé'), findsOneWidget);
    expect(posts, 1);
    final scrollable = find.byType(Scrollable).first;
    await tester.scrollUntilVisible(
      find.text('Enregistrer le brouillon'),
      180,
      scrollable: scrollable,
    );
    expect(
      tester
          .widget<MakoloActionButton>(
            find.ancestor(
              of: find.text('Enregistrer le brouillon'),
              matching: find.byType(MakoloActionButton),
            ),
          )
          .onPressed,
      isNull,
    );
    await tester.scrollUntilVisible(
      find.text('Reprendre la même demande'),
      -180,
      scrollable: scrollable,
    );
    await tester.tap(find.text('Reprendre la même demande'));
    await tester.pumpAndSettle();
    expect(posts, 2);
    expect(commands[0], commands[1]);
    expect(commands[0]['creation_id'], isNotNull);
    await tester.scrollUntilVisible(
      find.text('Relire Mes activités'),
      180,
      scrollable: scrollable,
    );
    expect(find.text('Reprendre la même demande'), findsNothing);
    expect(find.text('Relire Mes activités'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.textContaining('Relisez Mes activités'),
      -180,
      scrollable: scrollable,
    );
    expect(find.textContaining('Relisez Mes activités'), findsOneWidget);
  });
  testWidgets('draft is loaded by owner and a revoked edit clears the form', (
    tester,
  ) async {
    final requests = <MockRequest>[];
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      requests.add(request);
      if (request.method == 'GET') {
        return MockResponse(jsonEncode(_item()), 200);
      }
      return const MockResponse('{"detail":"Refus"}', 403);
    });
    await tester.pumpWidget(
      MaterialApp(
        home: PersonalActivityEditorScreen(runtime: runtime, id: _id),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Exercice synthétique'), findsOneWidget);
    await tester.enterText(
      find.widgetWithText(TextFormField, 'Titre'),
      'Révision',
    );
    await tester.ensureVisible(find.text('Enregistrer le brouillon'));
    await tester.tap(find.text('Enregistrer le brouillon'));
    await tester.pumpAndSettle();
    expect(requests.map((request) => request.method), ['GET', 'PATCH']);
    expect(requests.last.url.path, '/api/v1/activities/personal/$_id/draft/');
    expect(find.text('Cette opération n’est plus autorisée.'), findsOneWidget);
    expect(find.text('Révision'), findsNothing);
    expect(find.text('Enregistrer le brouillon'), findsNothing);
  });
  test(
    'owner rejects forged edit destination and unconfirmed response',
    () async {
      final bad = _item();
      (bad['links'] as Map)['draft'] =
          '/api/v1/activities/personal/$_otherId/draft/';
      expect(
        () => PersonalActivityItem.fromJson(bad, 'profile-a'),
        throwsFormatException,
      );
      final owner = PersonalActivityOwner(
        _runtime(
          MemoryTokenStore(session: _session),
          (request) async => MockResponse(jsonEncode(_item()), 200),
        ),
      );
      await expectLater(
        owner.save(
          title: 'Test',
          shortDescription: '',
          description: '',
          visibility: 'private',
        ),
        throwsFormatException,
      );
    },
  );
}
