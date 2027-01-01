import 'dart:async';
import 'dart:convert';

import 'package:drift/drift.dart' show Value;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/continuity/dossier_workspace_screen.dart';
import 'package:makolo_mobile/features/continuity/objective_repository.dart';
import 'package:makolo_mobile/features/continuity/project_workspace_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/owner_source_state.dart';

import 'dio_testing.dart';
import 'fakes.dart';

class _Actors implements ActorContextStore {
  @override
  Future<ActorContext> readActorContext(String profileId) async =>
      const PersonalActorContext();
  @override
  Future<void> writeActorContext(
    String profileId,
    ActorContext context,
  ) async {}
  @override
  Future<void> removeActorContext(String profileId) async {}
}

/// Fixture observations are deliberately separate per context. The real
/// screen handles selection, confirmation, actor change and HTTP dispatch.
class _FixtureRepository extends ObjectiveRepository {
  _FixtureRepository({required super.database, required super.store})
    : super(profileId: 'viewer');

  final refreshes = <String?>[];

  @override
  Future<void> refresh(
    ObjectiveDepth kind,
    String id, {
    String? spaceSlug,
  }) async {
    refreshes.add(spaceSlug);
  }

  @override
  Future<void> refreshOrganizerPage(int offset, {String? spaceSlug}) async {
    refreshes.add(spaceSlug);
  }
}

class _DelayedProjectRepository extends ObjectiveRepository {
  _DelayedProjectRepository({required super.database, required super.store})
    : super(profileId: 'other');

  final detailStream = StreamController<StoredProjection?>.broadcast();
  final sourceStream = StreamController<OwnerSourceState>.broadcast();

  @override
  Stream<StoredProjection?> watch(
    ObjectiveDepth kind,
    String id, {
    String? spaceSlug,
  }) => detailStream.stream;

  @override
  Stream<OwnerSourceState> watchSource(
    ObjectiveDepth kind,
    String id, {
    String? spaceSlug,
  }) => sourceStream.stream;

  @override
  Future<void> refresh(
    ObjectiveDepth kind,
    String id, {
    String? spaceSlug,
  }) async {}

  Future<void> closeStreams() async {
    await detailStream.close();
    await sourceStream.close();
  }
}

Map<String, dynamic> _projectPayload(String title, List<String> capabilities) =>
    {
      'identity': {'kind': 'project', 'id': 'project-same'},
      'horizon': {'title': title},
      'owner': {'kind': 'profile', 'label': 'Fixture'},
      'state': {'code': 'active'},
      'readiness': {'partial': false},
      'visible_dossiers': [],
      'assignments': [],
      'mandates': [],
      'capabilities': capabilities,
    };

void main() {
  testWidgets(
    'Project clears old projection and actions before new profile emits same id',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final firstStore = ProfileStore(db, 'viewer');
      final old = _FixtureRepository(database: db, store: firstStore);
      final next = _DelayedProjectRepository(
        database: db,
        store: ProfileStore(db, 'other'),
      );
      addTearDown(next.closeStreams);
      await firstStore.putProjection(
        kind: old.projectionKind(ObjectiveDepth.project),
        resourceKey: ObjectiveRepository.detailResourceKey('project-same'),
        schemaVersion: 1,
        payload: _projectPayload('Projet A privé', ['project.edit']),
      );
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: MemoryTokenStore(
          session: const AuthSession(
            accessToken: 'a',
            refreshToken: 'r',
            profileId: 'viewer',
          ),
        ),
        dio: MockClient((request) async => const MockResponse('{}', 200)).dio,
      );
      addTearDown(() => api.close(force: true));
      Widget screen(ObjectiveRepository repo) => MaterialApp(
        home: ProjectWorkspaceScreen(
          id: 'project-same',
          repository: repo,
          onOpenDossier: (_) {},
          api: api,
        ),
      );
      await tester.pumpWidget(screen(old));
      await tester.pumpAndSettle();
      expect(find.text('Projet A privé'), findsWidgets);
      expect(find.byTooltip('Actions du Projet'), findsOneWidget);
      await tester.pumpWidget(screen(next));
      await tester.pump();
      // The later Profile has not received its first owner observation.
      expect(find.text('Projet A privé'), findsNothing);
      expect(find.byTooltip('Actions du Projet'), findsNothing);
      next.sourceStream.add(OwnerSourceState(lastSuccessAt: DateTime.now()));
      next.detailStream.add(
        StoredProjection(
          kind: next.projectionKind(ObjectiveDepth.project),
          schemaVersion: 1,
          payload: _projectPayload('Projet B lecture seule', []),
          receivedAt: DateTime.now(),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Projet B lecture seule'), findsWidgets);
      expect(find.byTooltip('Actions du Projet'), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpAndSettle();
      await tester.pump(const Duration(milliseconds: 1));
    },
  );

  for (final kind in [ObjectiveDepth.dossier, ObjectiveDepth.project]) {
    final dossier = kind == ObjectiveDepth.dossier;
    final label = dossier ? 'Dossier' : 'Projet';
    final resource = dossier ? 'dossier' : 'project';
    for (final mode in [
      'personal',
      'space',
      'changed',
      'returned',
      'selection',
    ]) {
      testWidgets('$label lifecycle context $mode', (tester) async {
        final db = MakoloDatabase.memory();
        addTearDown(db.close);
        final store = ProfileStore(db, 'viewer');
        final repository = _FixtureRepository(database: db, store: store);
        final actors = await ActorContextController.restore(
          profileId: 'viewer',
          store: _Actors(),
        );
        addTearDown(actors.dispose);
        final collective = SpaceActorIdentity(
          id: 'space-id',
          slug: 'fixture-space',
        );
        if (mode == 'space') await actors.selectSpace(collective);
        for (final slug in <String?>[null, collective.slug]) {
          await store.putProjection(
            kind: repository.projectionKind(kind),
            resourceKey: ObjectiveRepository.detailResourceKey(
              'objective-1',
              spaceSlug: slug,
            ),
            schemaVersion: 1,
            payload: {
              'identity': {'kind': resource, 'id': 'objective-1'},
              'objective': {'title': 'Dossier synthétique'},
              'horizon': {'title': 'Projet synthétique'},
              'owner': {
                'kind': slug == null ? 'profile' : 'space',
                'label': 'Fixture',
              },
              'state': {'code': 'active'},
              'readiness': {'partial': false},
              'visible_journeys_complete': true,
              'visible_journeys': [],
              'visible_dependencies': [],
              'assignments': [],
              'mandates': [],
              'visible_dossiers': [],
              'capabilities': ['$resource.lifecycle'],
              'allowed_transitions': ['completed'],
            },
          );
          await db
              .into(db.syncSources)
              .insert(
                SyncSourcesCompanion.insert(
                  profileId: 'viewer',
                  sourceKey: repository.sourceKey(
                    kind,
                    'objective-1',
                    spaceSlug: slug,
                  ),
                  route: repository
                      .sourceFor(kind, 'objective-1', spaceSlug: slug)
                      .path,
                  lastSuccessAt: Value(DateTime.now()),
                ),
              );
        }
        final requests = <MockRequest>[];
        final api = MakoloApiClient(
          baseUri: Uri.parse('https://makolo.invalid/'),
          tokenStore: MemoryTokenStore(
            session: const AuthSession(
              accessToken: 'a',
              refreshToken: 'r',
              profileId: 'viewer',
            ),
          ),
          dio: MockClient((request) async {
            requests.add(request);
            return const MockResponse('{}', 200);
          }).dio,
        );
        addTearDown(() => api.close(force: true));
        await tester.pumpWidget(
          MaterialApp(
            home: dossier
                ? DossierWorkspaceScreen(
                    id: 'objective-1',
                    repository: repository,
                    onOpenJourney: (_) {},
                    actorContext: actors,
                    api: api,
                  )
                : ProjectWorkspaceScreen(
                    id: 'objective-1',
                    repository: repository,
                    onOpenDossier: (_) {},
                    actorContext: actors,
                    api: api,
                  ),
          ),
        );
        await tester.pumpAndSettle();
        await tester.tap(find.byTooltip('Actions du $label'));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Changer l’état'));
        await tester.pumpAndSettle();
        final transition = find.text('Terminé');
        expect(transition, findsOneWidget);
        if (mode == 'selection') {
          await actors.selectSpace(collective);
          await tester.pumpAndSettle();
        }
        await tester.tap(transition);
        await tester.pumpAndSettle();
        if (mode == 'selection') {
          expect(find.text('Changer l’état du $label ?'), findsNothing);
          expect(requests, isEmpty);
        } else {
          expect(find.text('Changer l’état du $label ?'), findsOneWidget);
          if (mode == 'changed' || mode == 'returned') {
            await actors.selectSpace(collective);
            if (mode == 'returned') await actors.selectPersonal();
            await tester.pumpAndSettle();
          }
          await tester.tap(find.text('Confirmer'));
          await tester.pumpAndSettle();
          if (mode == 'changed' || mode == 'returned') {
            expect(requests, isEmpty);
          } else {
            expect(requests, hasLength(1));
            expect(requests.single.method, 'POST');
            expect(
              requests.single.url.path,
              dossier
                  ? '/api/v1/objectives/dossiers/objective-1/actions/'
                  : '/api/v1/objectives/projects/objective-1/lifecycle/',
            );
            expect(
              requests.single.url.queryParameters['space'],
              mode == 'space' ? collective.slug : isNull,
            );
            expect(
              jsonDecode(requests.single.body),
              dossier
                  ? {'action': 'lifecycle', 'lifecycle': 'completed'}
                  : {'lifecycle': 'completed'},
            );
          }
        }
        await tester.pumpWidget(const SizedBox.shrink());
        await tester.pump(const Duration(milliseconds: 1));
      });
    }
  }

  for (final action in ['create', 'link', 'edit']) {
    for (final change in [
      'none',
      'actor',
      'session',
      if (action == 'link') 'late',
    ]) {
      testWidgets('Project $action retains opening context change=$change', (
        tester,
      ) async {
        final db = MakoloDatabase.memory();
        addTearDown(db.close);
        final store = ProfileStore(db, 'viewer');
        final repository = _FixtureRepository(database: db, store: store);
        final actors = await ActorContextController.restore(
          profileId: 'viewer',
          store: _Actors(),
        );
        addTearDown(actors.dispose);
        final other = SpaceActorIdentity(id: 'other', slug: 'other-space');
        const kind = ObjectiveDepth.project;
        for (final slug in <String?>[null, other.slug]) {
          await store.putProjection(
            kind: repository.projectionKind(kind),
            resourceKey: ObjectiveRepository.detailResourceKey(
              'project-1',
              spaceSlug: slug,
            ),
            schemaVersion: 1,
            payload: {
              'identity': {'kind': 'project', 'id': 'project-1'},
              'horizon': {'title': 'Projet initial'},
              'owner': {
                'kind': slug == null ? 'profile' : 'space',
                'label': 'Fixture',
              },
              'state': {'code': 'active'},
              'readiness': {'partial': false},
              'visible_dossiers': [],
              'visible_dossiers_complete': true,
              'link_candidates': [
                {'id': 'dossier-independent', 'title': 'Dossier indépendant'},
              ],
              'capabilities': [
                'project.dossier.create',
                'project.dossier.link',
                'project.edit',
              ],
            },
          );
          await db
              .into(db.syncSources)
              .insert(
                SyncSourcesCompanion.insert(
                  profileId: 'viewer',
                  sourceKey: repository.sourceKey(
                    kind,
                    'project-1',
                    spaceSlug: slug,
                  ),
                  route: repository
                      .sourceFor(kind, 'project-1', spaceSlug: slug)
                      .path,
                  lastSuccessAt: Value(DateTime.now()),
                ),
              );
        }
        const session = AuthSession(
          accessToken: 'a',
          refreshToken: 'r',
          profileId: 'viewer',
          localSessionId: 'lineage-1',
        );
        final tokens = MemoryTokenStore(session: session);
        final requests = <MockRequest>[];
        final pending = Completer<MockResponse>();
        final api = MakoloApiClient(
          baseUri: Uri.parse('https://makolo.invalid/'),
          tokenStore: tokens,
          dio: MockClient((request) async {
            requests.add(request);
            if (change == 'late') return pending.future;
            return const MockResponse('{}', 200);
          }).dio,
        );
        addTearDown(() => api.close(force: true));
        await tester.pumpWidget(
          MaterialApp(
            home: ProjectWorkspaceScreen(
              id: 'project-1',
              repository: repository,
              onOpenDossier: (_) {},
              actorContext: actors,
              api: api,
              session: session,
              tokens: tokens,
            ),
          ),
        );
        await tester.pumpAndSettle();
        if (action == 'create') {
          await tester.tap(find.byTooltip('Créer un dossier'));
          await tester.pumpAndSettle();
          await tester.enterText(
            find.byType(TextFormField).first,
            'Nouveau dossier',
          );
        } else {
          await tester.tap(find.byTooltip('Actions du Projet'));
          await tester.pumpAndSettle();
          await tester.tap(
            find.text(
              action == 'link' ? 'Rattacher un dossier' : 'Modifier le Projet',
            ),
          );
          await tester.pumpAndSettle();
          if (action == 'edit') {
            await tester.enterText(
              find.byType(TextFormField).first,
              'Projet modifié',
            );
          }
        }
        if (change == 'actor') {
          // The original actor may even become active again; the old choice
          // still belongs to the earlier context epoch.
          await actors.selectSpace(other);
          await actors.selectPersonal();
          await tester.pumpAndSettle();
        } else if (change == 'session') {
          await tokens.writeSession(
            const AuthSession(
              accessToken: 'b',
              refreshToken: 's',
              profileId: 'viewer',
              localSessionId: 'lineage-2',
            ),
          );
        }
        final confirm = find.text(switch (action) {
          'create' => 'Créer et rattacher',
          'link' => 'Dossier indépendant',
          _ => 'Enregistrer',
        });
        expect(confirm, findsOneWidget);
        if (change == 'late') {
          await tester.runAsync(() async {
            await tester.tap(confirm);
            await Future<void>.delayed(const Duration(milliseconds: 50));
          });
          for (var frame = 0; frame < 120 && requests.isEmpty; frame++) {
            await tester.pump(const Duration(milliseconds: 16));
            await tester.runAsync(() async {
              await Future<void>.delayed(const Duration(milliseconds: 5));
            });
          }
          expect(requests, hasLength(1));
          await actors.selectSpace(other);
          await tester.pumpAndSettle();
          final observed = repository.refreshes.length;
          pending.complete(const MockResponse('{}', 200));
          await tester.runAsync(() async {
            await Future<void>.delayed(const Duration(milliseconds: 50));
          });
          await tester.pumpAndSettle();
          expect(repository.refreshes, hasLength(observed));
          expect(find.text('Modification enregistrée.'), findsNothing);
        } else {
          await tester.tap(confirm);
          await tester.pumpAndSettle();
        }
        if (change == 'late') {
          expect(requests, hasLength(1));
        } else if (change != 'none') {
          expect(requests, isEmpty);
        } else {
          expect(requests, hasLength(1));
          expect(requests.single.method, action == 'edit' ? 'PATCH' : 'POST');
          expect(
            requests.single.url.path,
            action == 'edit'
                ? '/api/v1/objectives/projects/project-1/'
                : '/api/v1/objectives/projects/project-1/dossiers/',
          );
          expect(requests.single.url.queryParameters['space'], isNull);
          final body = jsonDecode(requests.single.body) as Map;
          if (action == 'link') {
            expect(body, {
              'action': 'link',
              'dossier_id': 'dossier-independent',
            });
          } else if (action == 'create') {
            expect(body['title'], 'Nouveau dossier');
            expect(body['action'], 'create');
          } else {
            expect(body['title'], 'Projet modifié');
          }
        }
        await tester.pumpWidget(const SizedBox.shrink());
        await tester.pump(const Duration(milliseconds: 1));
      });
    }
  }
}
