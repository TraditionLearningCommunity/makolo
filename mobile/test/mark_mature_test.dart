import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/features/mark/mark_repository.dart';
import 'package:makolo_mobile/features/mark/mark_screen.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/repositories/draft_repository.dart';
import 'package:makolo_mobile/sync/outbox/outbox_repository.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';

import 'fakes.dart';

void main() {
  test('offline submission remains an honest local draft', () async {
    final runtime = AppRuntime(
      tokens: MemoryTokenStore(),
      session: null,
      recovery: SessionRecoveryController(),
    );

    final result = await MarkRepository(runtime).submit(
      actor: const PersonalActorContext(),
      input: 'Retrouve mon billet.',
    );

    expect(result.state, 'offline_draft');
    expect(result.offline, isTrue);
    expect(result.message, contains('Enregistré sur cet appareil'));
  });

  test(
    'a local document is never represented as a server submission',
    () async {
      final runtime = AppRuntime(
        tokens: MemoryTokenStore(),
        session: null,
        recovery: SessionRecoveryController(),
      );
      final repository = MarkRepository(runtime);
      final result = await repository.submit(
        actor: const PersonalActorContext(),
        input: '',
        inputKind: 'document',
        attachments: [
          {'file_id': 'local-only', 'purpose': 'mark_intake'},
        ],
      );
      expect(result.state, 'local_attachments_only');
      expect(result.message, contains('Aucun fichier n’a été transmis'));
    },
  );

  test('newest Mark draft wins when autosaves overlap', () async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final drafts = DraftRepository(
      database: database,
      outbox: OutboxRepository(database, 'profile-serial'),
      profileId: 'profile-serial',
    );
    final runtime = AppRuntime(
      tokens: MemoryTokenStore(),
      session: null,
      recovery: SessionRecoveryController(),
      drafts: drafts,
    );
    final repository = MarkRepository(runtime);
    final first = repository.saveDraft(
      actor: const PersonalActorContext(),
      input: 'Première version',
      inputKind: 'text',
    );
    final second = repository.saveDraft(
      actor: const PersonalActorContext(),
      input: 'Version finale',
      inputKind: 'text',
    );
    await Future.wait([first, second]);
    final draft = await repository.readDraft(const PersonalActorContext());
    expect(draft?['input'], 'Version finale');
  });

  test('multiple Mark drafts preserve media and actor scope', () async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final drafts = DraftRepository(
      database: database,
      outbox: OutboxRepository(database, 'profile-drafts'),
      profileId: 'profile-drafts',
    );
    final runtime = AppRuntime(
      tokens: MemoryTokenStore(),
      session: null,
      recovery: SessionRecoveryController(),
      drafts: drafts,
    );
    final repository = MarkRepository(runtime);
    const actor = PersonalActorContext();
    await repository.saveDraft(
      actor: actor,
      input: 'Atelier',
      inputKind: 'document',
      attachments: [
        {'file_id': 'photo-1', 'name': 'a.png'},
        {'file_id': 'photo-2', 'name': 'b.png'},
        {'file_id': 'doc-1', 'name': 'notes.pdf'},
      ],
      submissionKey: 'retry-key',
      submissionFingerprint: 'retry-fingerprint',
    );
    await repository.archiveDraft(actor, 'one');
    expect(await repository.readDraft(actor), isNull);
    await repository.saveDraft(
      actor: actor,
      input: 'Formation',
      inputKind: 'text',
    );
    await repository.archiveDraft(actor, 'two');
    final archived = await repository.archivedDrafts(actor);
    expect(archived.length, 2);
    final workshop = archived.singleWhere(
      (row) => row.payload['input'] == 'Atelier',
    );
    final space = SpaceActorContext(
      space: SpaceActorIdentity(id: 'space-1', slug: 'space-1'),
    );
    expect(await repository.archivedDrafts(space), isEmpty);
    await expectLater(
      repository.resumeArchivedDraft(space, workshop.draftId, 'invalid'),
      throwsStateError,
    );
    await repository.resumeArchivedDraft(actor, workshop.draftId, 'three');
    final current = await repository.readDraft(actor);
    expect(current?['input'], 'Atelier');
    expect(current?['attachments'], hasLength(3));
    expect(current?['submission_key'], 'retry-key');
    expect(await repository.archivedDrafts(actor), hasLength(1));
    await repository.archiveDraft(actor, 'four');
    final rows = await repository.archivedDrafts(actor);
    expect(rows, hasLength(2));
    await repository.deleteArchivedDraft(actor, rows.first.draftId);
    expect(await repository.archivedDrafts(actor), hasLength(1));
  });

  test('a local URL is not treated as an interpreted reference', () async {
    final runtime = AppRuntime(
      tokens: MemoryTokenStore(),
      session: null,
      recovery: SessionRecoveryController(),
    );
    final result = await MarkRepository(runtime).submit(
      actor: const PersonalActorContext(),
      input: '',
      links: ['https://example.org/opportunity'],
    );
    expect(result.state, 'local_references_only');
    expect(result.message, contains('pas interprétés'));
  });

  testWidgets(
    'initial Mark keeps input dominant and exposes native intake actions',
    (tester) async {
      final runtime = AppRuntime(
        tokens: MemoryTokenStore(),
        session: null,
        recovery: SessionRecoveryController(),
      );

      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: MarkScreen(runtime: runtime),
        ),
      );
      await tester.pump();

      expect(find.text('Qu’est-ce que vous avez en tête ?'), findsOneWidget);
      expect(find.byType(TextField), findsOneWidget);
      expect(find.text('Joindre'), findsNothing);
      expect(find.text('Photo'), findsNothing);
      expect(find.text('Image'), findsNothing);
      expect(find.text('Lien'), findsNothing);
      expect(find.text('Voix'), findsNothing);
      expect(find.text('Continuer'), findsNothing);
      expect(find.byTooltip('Ajouter une pièce'), findsOneWidget);
      expect(find.byTooltip('Dicter ou enregistrer'), findsOneWidget);
      expect(find.byTooltip('Joindre un fichier'), findsNothing);
      expect(find.byTooltip('Prendre une photo'), findsNothing);
      expect(find.byTooltip('Choisir une image'), findsNothing);
      expect(find.byKey(const ValueKey('mark-submit')), findsOneWidget);
      expect(find.byKey(const ValueKey('mark-save')), findsOneWidget);
      expect(find.byTooltip('Brouillons'), findsOneWidget);
      expect(find.byTooltip('Brouillon'), findsOneWidget);
      expect(
        find.textContaining(
          'Pièces et liens conservés dans le brouillon local',
        ),
        findsNothing,
      );
      expect(find.textContaining('A1'), findsNothing);
      expect(find.textContaining('A2'), findsNothing);
    },
  );

  testWidgets('long voice transcripts remain editable as drafts', (
    tester,
  ) async {
    final runtime = AppRuntime(
      tokens: MemoryTokenStore(),
      session: null,
      recovery: SessionRecoveryController(),
    );
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: MarkScreen(runtime: runtime),
      ),
    );
    await tester.pump();
    final field = find.byType(TextField);
    expect(tester.widget<TextField>(field).maxLength, isNull);
    final longText = List.filled(125, 'parole').join(' ');
    await tester.enterText(field, longText);
    await tester.pump();
    expect(tester.widget<TextField>(field).controller!.text, longText);
    expect(find.byKey(const ValueKey('mark-save')), findsOneWidget);
  });

  testWidgets(
    'microphone is never presented as a successful capture without storage',
    (tester) async {
      final runtime = AppRuntime(
        tokens: MemoryTokenStore(),
        session: null,
        recovery: SessionRecoveryController(),
      );
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: MarkScreen(runtime: runtime),
        ),
      );
      await tester.pump();
      await tester.tap(find.byTooltip('Dicter ou enregistrer'));
      await tester.pumpAndSettle();
      expect(find.text('Enregistrer un audio'), findsNothing);
      expect(
        find.text('L’enregistrement n’est pas disponible dans cette session.'),
        findsOneWidget,
      );
    },
  );

  testWidgets('single add button reveals three native media sources', (
    tester,
  ) async {
    final runtime = AppRuntime(
      tokens: MemoryTokenStore(),
      session: null,
      recovery: SessionRecoveryController(),
    );
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: MarkScreen(runtime: runtime),
      ),
    );
    await tester.pump();
    await tester.tap(find.byTooltip('Ajouter une pièce'));
    await tester.pumpAndSettle();
    expect(find.text('Appareil photo'), findsOneWidget);
    expect(find.text('Photos'), findsOneWidget);
    expect(find.text('Fichiers'), findsOneWidget);
    expect(find.text('Lien'), findsNothing);
  });

  testWidgets('typed safe URL is recognized without a link tool', (
    tester,
  ) async {
    final runtime = AppRuntime(
      tokens: MemoryTokenStore(),
      session: null,
      recovery: SessionRecoveryController(),
    );
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: MarkScreen(runtime: runtime),
      ),
    );
    await tester.pump();
    await tester.enterText(
      find.byType(TextField),
      'Voir https://example.org/activity',
    );
    await tester.pump();
    expect(find.text('https://example.org/activity'), findsOneWidget);
    expect(find.text('Lien'), findsNothing);
    expect(find.text('Qu’est-ce que vous avez en tête ?'), findsNothing);
    expect(find.byKey(const ValueKey('mark-submit')), findsOneWidget);
  });

  testWidgets('Mark runtime switch does not display another Profile draft', (
    tester,
  ) async {
    final dbA = MakoloDatabase.memory();
    final dbB = MakoloDatabase.memory();
    addTearDown(dbA.close);
    addTearDown(dbB.close);

    DraftRepository makeDrafts(MakoloDatabase db, String profile) =>
        DraftRepository(
          database: db,
          outbox: OutboxRepository(db, profile),
          profileId: profile,
        );
    final draftsA = makeDrafts(dbA, 'profile-a');
    final draftsB = makeDrafts(dbB, 'profile-b');
    for (final entry in [
      (draftsA, 'Texte privé A'),
      (draftsB, 'Texte privé B'),
    ]) {
      await entry.$1.saveLocal(
        draftId: 'mark:personal',
        owner: 'profile',
        resourceKind: 'mark_intake',
        resourceId: 'mark:personal',
        payload: {'input': entry.$2, 'attachments': <Object>[]},
      );
    }
    AppRuntime runtime(String profile, DraftRepository drafts) => AppRuntime(
      tokens: MemoryTokenStore(),
      session: AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: profile,
      ),
      recovery: SessionRecoveryController(),
      drafts: drafts,
    );
    final first = runtime('profile-a', draftsA);
    final second = runtime('profile-b', draftsB);
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: MarkScreen(runtime: first),
      ),
    );
    await tester.pumpAndSettle();
    expect(
      tester.widget<TextField>(find.byType(TextField)).controller?.text,
      'Texte privé A',
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: MarkScreen(runtime: second),
      ),
    );
    await tester.pumpAndSettle();
    final editor = tester.widget<TextField>(find.byType(TextField));
    expect(editor.controller?.text, 'Texte privé B');
    expect(editor.controller?.text, isNot(contains('Texte privé A')));
    await tester.pumpWidget(const SizedBox.shrink());
  });

  testWidgets('Mark never renders a second Space design', (tester) async {
    final runtime = AppRuntime(
      tokens: MemoryTokenStore(),
      session: null,
      recovery: SessionRecoveryController(),
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: MarkScreen(runtime: runtime),
      ),
    );
    await tester.pump();

    expect(find.text('Makolo Mark'), findsNothing);
    expect(find.text('Agent'), findsNothing);
    expect(find.text('Thinking with AI'), findsNothing);
  });

  testWidgets('selected context is visible without granting authority', (
    tester,
  ) async {
    final runtime = AppRuntime(
      tokens: MemoryTokenStore(),
      session: null,
      recovery: SessionRecoveryController(),
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: MarkScreen(
          runtime: runtime,
          selectedContext: const {'kind': 'journey', 'id': '42'},
        ),
      ),
    );
    await tester.pump();

    expect(
      find.textContaining('Élément sélectionné pour cette demande'),
      findsOneWidget,
    );
  });
}
