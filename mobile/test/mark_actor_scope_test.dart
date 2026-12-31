import 'dart:io';

import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/mark/mark_screen.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/mark/mark_repository.dart';
import 'package:makolo_mobile/repositories/draft_repository.dart';
import 'package:makolo_mobile/sync/outbox/outbox_repository.dart';

import 'fakes.dart';

class _ActorStore implements ActorContextStore {
  ActorContext current = const PersonalActorContext();

  @override
  Future<ActorContext> readActorContext(String profileId) async => current;

  @override
  Future<void> writeActorContext(String profileId, ActorContext context) async {
    current = context;
  }

  @override
  Future<void> removeActorContext(String profileId) async {
    current = const PersonalActorContext();
  }
}

void main() {
  late MakoloDatabase database;
  late DraftRepository drafts;
  late ProfileStore store;
  late AppRuntime runtime;
  late MarkRepository repository;
  final identity = SpaceActorIdentity(id: 'synthetic-space', slug: 'fixture');
  final all = SpaceActorContext(space: identity);
  final first = all.copyWith(perspective: ActorPerspective.opaque('first'));
  final second = all.copyWith(perspective: ActorPerspective.opaque('second'));
  final reusedSlug = SpaceActorContext(
    space: SpaceActorIdentity(id: 'another-synthetic-space', slug: 'fixture'),
  );
  const personal = PersonalActorContext();

  setUp(() {
    database = MakoloDatabase.memory();
    drafts = DraftRepository(
      database: database,
      outbox: OutboxRepository(database, 'synthetic-profile'),
      profileId: 'synthetic-profile',
    );
    store = ProfileStore(database, 'synthetic-profile');
    runtime = AppRuntime(
      tokens: MemoryTokenStore(),
      session: null,
      recovery: SessionRecoveryController(),
      drafts: drafts,
      store: store,
    );
    repository = MarkRepository(runtime);
  });

  tearDown(() => database.close());

  Future<void> writeLegacy(Map<String, dynamic> payload) => drafts.saveLocal(
    draftId: 'mark:space:fixture',
    owner: 'space:fixture',
    resourceKind: 'mark_intake',
    resourceId: 'mark:space:fixture',
    payload: payload,
  );

  Future<StoredLocalDraft?> legacy() => drafts.read(
    owner: 'space:fixture',
    resourceKind: 'mark_intake',
    resourceId: 'mark:space:fixture',
  );

  test(
    'active drafts preserve separate contexts through interruption and return',
    () async {
      await repository.saveDraft(
        actor: first,
        input: 'Premier travail distinct',
        inputKind: 'document',
        selected: {'kind': 'synthetic', 'id': 'first-choice'},
        attachments: [
          {'file_id': 'first-attachment'},
        ],
        pendingConfirmationCode: 'first-code',
        pendingConfirmationKey: 'first-confirmation',
        submissionKey: 'first-submission',
        submissionFingerprint: 'first-fingerprint',
      );
      expect(await repository.readDraft(all), isNull);
      expect(await repository.readDraft(second), isNull);
      expect(await repository.readDraft(reusedSlug), isNull);
      await repository.saveDraft(
        actor: second,
        input: 'Second travail',
        inputKind: 'text',
      );
      await repository.saveDraft(
        actor: all,
        input: 'Travail commun',
        inputKind: 'text',
      );
      await repository.saveDraft(
        actor: personal,
        input: 'Travail personnel',
        inputKind: 'text',
      );
      final restored = MarkRepository(runtime);
      final reopened = await restored.readDraft(first);
      expect(reopened?['input'], 'Premier travail distinct');
      expect(reopened?['selected'], {
        'kind': 'synthetic',
        'id': 'first-choice',
      });
      expect(reopened?['attachments'], [
        {'file_id': 'first-attachment'},
      ]);
      expect(reopened?['pending_confirmation_key'], 'first-confirmation');
      expect(reopened?['submission_key'], 'first-submission');
      expect((await restored.readDraft(second))?['input'], 'Second travail');
      expect((await restored.readDraft(all))?['input'], 'Travail commun');
      expect(
        (await restored.readDraft(personal))?['input'],
        'Travail personnel',
      );
      await restored.clearDraft(second);
      expect(await restored.readDraft(second), isNull);
      expect(
        (await restored.readDraft(first))?['input'],
        'Premier travail distinct',
      );
    },
  );

  test('legacy draft migrates only from an exact recorded actor', () async {
    final payload = <String, dynamic>{
      'version': 1,
      'actor_context': ActorContextCodec.encode(first),
      'input': 'Ancien travail exact',
      'attachments': [
        {'file_id': 'fixture-legacy'},
      ],
      'submission_key': 'fixture-legacy-key',
      'pending_confirmation_key': 'fixture-confirmation',
    };
    await writeLegacy(payload);
    expect(await repository.readDraft(all), isNull);
    expect(await repository.readDraft(second), isNull);
    expect(await repository.readDraft(reusedSlug), isNull);
    expect((await legacy())?.payload, payload);
    expect(await repository.readDraft(first), payload);
    expect(await legacy(), isNull);
    expect(await MarkRepository(runtime).readDraft(first), payload);
  });

  test(
    'receipt pointers preserve exact context, including cumulative Space',
    () async {
      await repository.rememberReceipt(first, {'receipt_id': 'fixture-first'});
      expect(await repository.currentReceipt(all), isNull);
      expect(await repository.currentReceipt(second), isNull);
      expect(await repository.currentReceipt(reusedSlug), isNull);
      await repository.rememberReceipt(second, {
        'receipt_id': 'fixture-second',
      });
      await repository.rememberReceipt(all, {'receipt_id': 'fixture-all'});
      await repository.rememberReceipt(personal, {
        'receipt_id': 'fixture-personal',
      });
      final resumed = MarkRepository(runtime);
      expect(
        (await resumed.currentReceipt(first))?.raw['receipt_id'],
        'fixture-first',
      );
      expect(
        (await resumed.currentReceipt(second))?.raw['receipt_id'],
        'fixture-second',
      );
      expect(
        (await resumed.currentReceipt(all))?.raw['receipt_id'],
        'fixture-all',
      );
      expect(
        (await resumed.currentReceipt(personal))?.raw['receipt_id'],
        'fixture-personal',
      );
      await resumed.dismissReceipt(second);
      expect(await resumed.currentReceipt(second), isNull);
      expect(
        (await resumed.currentReceipt(first))?.raw['receipt_id'],
        'fixture-first',
      );
    },
  );

  test(
    'legacy collision retains both drafts and unknown legacy stays untouched',
    () async {
      await repository.saveDraft(
        actor: all,
        input: 'Travail actuel',
        inputKind: 'text',
      );
      final payload = <String, dynamic>{
        'version': 1,
        'actor_context': ActorContextCodec.encode(all),
        'input': 'Travail ancien distinct',
        'attachments': [
          {'file_id': 'old-fixture'},
        ],
      };
      await writeLegacy(payload);
      expect((await repository.readDraft(all))?['input'], 'Travail actuel');
      final archived = await repository.archivedDrafts(all);
      expect(archived.single.payload, payload);
      expect(await legacy(), isNull);
      expect(await repository.archivedDrafts(second), isEmpty);
      await expectLater(
        repository.resumeArchivedDraft(
          second,
          archived.single.draftId,
          'foreign',
        ),
        throwsStateError,
      );
      await repository.resumeArchivedDraft(
        all,
        archived.single.draftId,
        'current',
      );
      expect(await repository.readDraft(all), payload);
      expect(
        (await repository.archivedDrafts(all)).single.payload['input'],
        'Travail actuel',
      );

      final unknown = {'version': 1, 'input': 'Origine non établie'};
      await writeLegacy(unknown);
      await repository.clearDraft(all);
      expect(await repository.readDraft(all), isNull);
      expect((await legacy())?.payload, unknown);
    },
  );

  test('a legacy receipt without exact collective context is retained, not restored', () async {
    await store.putProjection(
      kind: 'mark.current_receipt',
      resourceKey: 'space:fixture',
      schemaVersion: 1,
      payload: {'receipt_id': 'legacy-unknown'},
    );
    await store.putProjection(
      kind: 'mark.current_receipt',
      resourceKey: 'profile',
      schemaVersion: 1,
      payload: {'receipt_id': 'legacy-personal'},
    );
    expect(await repository.currentReceipt(all), isNull);
    expect(await repository.currentReceipt(first), isNull);
    expect(
      (await repository.currentReceipt(personal))?.raw['receipt_id'],
      'legacy-personal',
    );
    await repository.rememberReceipt(all, {
      'receipt_id': 'new-expired',
      'expires_at': DateTime.now()
          .subtract(const Duration(days: 1))
          .toIso8601String(),
    });
    expect(await repository.currentReceipt(all), isNull);
    await repository.dismissReceipt(all);
    expect(
      (await store.readProjection(
        'mark.current_receipt',
        resourceKey: 'space:fixture',
      ))?.payload['receipt_id'],
      'legacy-unknown',
    );
  });

  testWidgets(
    'return between real cumulative actor contexts never reuses a previous route selection',
    (tester) async {
      final actors = await ActorContextController.restore(
        profileId: 'synthetic-profile',
        store: _ActorStore(),
      );
      addTearDown(actors.dispose);
      final testRuntime = AppRuntime(
        tokens: MemoryTokenStore(),
        session: null,
        recovery: SessionRecoveryController(),
        drafts: drafts,
        store: store,
        actorContext: actors,
      );
      await writeLegacy({
        'version': 1,
        'actor_context': ActorContextCodec.encode(first),
        'input': 'Brouillon de responsabilité antérieure',
      });
      await repository.saveDraft(
        actor: all,
        input: 'Travail du Space',
        inputKind: 'text',
      );
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: MarkScreen(
            runtime: testRuntime,
            selectedContext: const {
              'kind': 'journey',
              'id': 'fixture-personal',
            },
          ),
        ),
      );
      await tester.pumpAndSettle();
      final editor = find.byType(TextField);
      expect(
        find.text('Élément sélectionné pour cette demande'),
        findsOneWidget,
      );
      await tester.enterText(editor, 'Travail personnel isolé');
      await tester.pumpAndSettle();
      await actors.selectSpace(identity);
      await tester.pumpAndSettle();
      expect(
        tester.widget<TextField>(editor).controller?.text,
        'Travail du Space',
      );
      expect(find.text('Élément sélectionné pour cette demande'), findsNothing);
      expect(find.text('Brouillon de responsabilité antérieure'), findsNothing);
      await actors.selectPersonal();
      await tester.pumpAndSettle();
      expect(
        tester.widget<TextField>(editor).controller?.text,
        'Travail personnel isolé',
      );
      expect(
        find.text('Élément sélectionné pour cette demande'),
        findsOneWidget,
      );
      expect(
        (await legacy())?.payload['input'],
        'Brouillon de responsabilité antérieure',
      );
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );

  test('file-backed local storage preserves legacy and separate scopes across reopen', () async {
    final dir = await Directory.systemTemp.createTemp('mark-actor-synthetic-');
    addTearDown(() => dir.delete(recursive: true));
    final localFile = File('${dir.path}/fixture.sqlite3');
    var localDb = MakoloDatabase(NativeDatabase(localFile));
    DraftRepository localDrafts(MakoloDatabase db) => DraftRepository(
      database: db,
      outbox: OutboxRepository(db, 'disk-fixture'),
      profileId: 'disk-fixture',
    );
    MarkRepository localRepository(MakoloDatabase db) => MarkRepository(
      AppRuntime(
        tokens: MemoryTokenStore(),
        session: null,
        recovery: SessionRecoveryController(),
        drafts: localDrafts(db),
        store: ProfileStore(db, 'disk-fixture'),
      ),
    );
    final record = <String, dynamic>{
      'version': 1,
      'actor_context': ActorContextCodec.encode(first),
      'input': 'Travail ancien conservé',
      'attachments': [
        {'file_id': 'disk-fixture-photo'},
      ],
      'submission_key': 'disk-fixture-submission',
    };
    try {
      await localDrafts(localDb).saveLocal(
        draftId: 'mark:space:fixture',
        owner: 'space:fixture',
        resourceKind: 'mark_intake',
        resourceId: 'mark:space:fixture',
        payload: record,
      );
      final initial = localRepository(localDb);
      // A first write must not overwrite an unreviewed old exact draft.
      await Future.wait([
        initial.saveDraft(
          actor: first,
          input: 'Nouveau premier',
          inputKind: 'text',
        ),
        initial.saveDraft(
          actor: second,
          input: 'Nouveau second',
          inputKind: 'text',
        ),
      ]);
      await initial.rememberReceipt(first, {
        'receipt_id': 'disk-fixture-receipt',
      });
      await localDb.close();
      localDb = MakoloDatabase(NativeDatabase(localFile));
      final reopened = localRepository(localDb);
      expect((await reopened.readDraft(first))?['input'], 'Nouveau premier');
      expect((await reopened.readDraft(second))?['input'], 'Nouveau second');
      expect(await reopened.readDraft(all), isNull);
      expect((await reopened.archivedDrafts(first)).single.payload, record);
      expect(await reopened.archivedDrafts(second), isEmpty);
      expect(
        (await reopened.currentReceipt(first))?.raw['receipt_id'],
        'disk-fixture-receipt',
      );
      expect(await reopened.currentReceipt(second), isNull);
      expect(await reopened.currentReceipt(all), isNull);
    } finally {
      await localDb.close();
    }
  });
}
