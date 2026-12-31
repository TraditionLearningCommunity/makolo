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

  @override
  Future<void> refresh(
    ObjectiveDepth kind,
    String id, {
    String? spaceSlug,
  }) async {}

  @override
  Future<void> refreshOrganizerPage(int offset, {String? spaceSlug}) async {}
}

void main() {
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
}
