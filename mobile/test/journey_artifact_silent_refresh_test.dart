import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/journey/journey_artifact_repository.dart';
import 'package:makolo_mobile/features/journey/journey_artifact_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';

void main() {
  testWidgets(
    'private pieces are usable during timeout, hidden on owner refusal',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      await store.putProjection(
        kind: JourneyArtifactRepository.projectionKind,
        resourceKey: JourneyArtifactRepository.resourceKey('journey-a'),
        schemaVersion: 1,
        payload: {
          'owner': {'kind': 'journey', 'id': 'journey-a'},
          'beneficiary': {'kind': 'profile', 'id': 'profile-a'},
          'artifacts': [
            {
              'id': 'piece-a',
              'title': 'Pièce connue',
              'version': 1,
              'status': 'draft',
            },
          ],
          'capabilities': {'upload': false},
        },
      );
      var status = 503;
      final client = MockClient((request) async {
        expect(request.url.path, '/api/v1/me/journeys/journey-a/artifacts/');
        return MockResponse('{"detail":"Unavailable"}', status);
      });
      const session = AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      );
      final tokens = MemoryTokenStore(session: session);
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: client.dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        api: api,
        database: database,
        store: store,
        sync: SyncEngine(
          api: api,
          store: store,
          database: database,
          profileId: 'profile-a',
        ),
      );
      await tester.pumpWidget(
        MaterialApp(
          home: JourneyArtifactScreen(runtime: runtime, journeyId: 'journey-a'),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Pièce connue'), findsOneWidget);
      expect(find.textContaining('Actualisation indisponible'), findsNothing);

      status = 403;
      await tester.tap(find.byTooltip('Actualiser'));
      await tester.pumpAndSettle();
      expect(find.text('Pièce connue'), findsNothing);
      expect(
        find.text('Ce dossier n’est plus accessible dans ce contexte.'),
        findsOneWidget,
      );
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );
}
