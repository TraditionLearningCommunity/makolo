import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/discovery/discovery_selector.dart';
import 'package:makolo_mobile/features/obtention/obtention_choose_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/presentation/possibilities/discovery_n2_depth.dart';
import 'package:makolo_mobile/presentation/possibilities/discovery_possibility_unit.dart';

import 'dio_testing.dart';
import 'fakes.dart';

void main() {
  testWidgets(
    'Obtention conditions are published facts, not personal decisions',
    (tester) async {
      DiscoveryItemPresentation item(String activityId) =>
          DiscoveryItemPresentation(
            family: 'activity',
            id: 'activity-1',
            candidateKey: 'activity:activity-1',
            title: 'Kit',
            summary: 'Proposition',
            savedState: 'not_saved',
            capabilities: const {'view'},
            links: const {},
            wire: {
              'obtention_context': {
                'activity_id': activityId,
                'configuration_version': 1,
                'result_label': 'Kit remis',
                'requirements': [
                  {
                    'title': 'Identité confirmée',
                    'description': 'Présenter un justificatif.',
                    'is_mandatory': true,
                  },
                ],
              },
            },
          );
      Future<void> pump(String activityId) => tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SingleChildScrollView(
              child: DiscoveryN2DepthSection(item: item(activityId)),
            ),
          ),
        ),
      );
      await pump('activity-1');
      expect(find.text('Identité confirmée'), findsOneWidget);
      expect(
        find.text('Obligatoire · À confirmer dans la démarche'),
        findsOneWidget,
      );
      expect(find.text('Kit remis'), findsOneWidget);
      await pump('other-activity');
      expect(find.text('Identité confirmée'), findsNothing);
    },
  );

  testWidgets(
    'N2 owner action follows conditions and is never collective or stale',
    (tester) async {
      String? opened;
      final item = DiscoveryItemPresentation(
        family: 'activity',
        id: 'activity-1',
        candidateKey: 'activity:activity-1',
        title: 'Kit',
        summary: 'Proposition',
        savedState: 'unknown',
        capabilities: const {'view'},
        links: const {},
        wire: const {
          'engagement': {
            'owner': 'obtention',
            'state': 'owner_api',
            'capabilities': ['start_journey'],
            'resource': {'kind': 'obtention', 'id': 'obtention-1'},
            'links': {
              'native': '/obtention/obtention-1/choose',
              'start_journey': '/api/v1/obtention/obtention-1/journeys/',
            },
            'primary_action': {
              'code': 'start_journey',
              'label': 'Obtenir',
              'destination': {
                'kind': 'native',
                'path': '/obtention/obtention-1/choose',
              },
            },
          },
          'obtention_context': {
            'activity_id': 'activity-1',
            'configuration_version': 1,
            'requirements': [
              {'title': 'Justificatif exigé', 'is_mandatory': true},
            ],
          },
        },
      );
      Future<void> pump({bool verified = true, bool collective = false}) =>
          tester.pumpWidget(
            MaterialApp(
              home: Scaffold(
                body: SingleChildScrollView(
                  child: DiscoveryPossibilityUnit(
                    item: item,
                    onOpen: () {},
                    detailMode: true,
                    allowOwnerActions: verified,
                    collectiveReadOnly: collective,
                    shareAuthenticated: true,
                    onNativeAction: (path) => opened = path,
                  ),
                ),
              ),
            ),
          );
      final action = find.byKey(const Key('discover-primary-n2'));
      await pump();
      expect(find.text('Justificatif exigé'), findsOneWidget);
      expect(
        tester.getTopLeft(action).dy,
        greaterThan(tester.getTopLeft(find.text('Justificatif exigé')).dy),
      );
      await tester.ensureVisible(action);
      await tester.tap(action);
      expect(opened, '/obtention/obtention-1/choose');
      await pump(verified: false);
      expect(action, findsNothing);
      await pump(collective: true);
      expect(action, findsNothing);
    },
  );

  testWidgets(
    'mode selection checks conditions and uses current owner revision',
    (tester) async {
      const session = AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-1',
      );
      final tokens = MemoryTokenStore(session: session);
      var version = 1;
      final requests = <MockRequest>[];
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          requests.add(request);
          if (request.url.path == '/api/v1/obtention/obtention-1/') {
            return MockResponse(
              jsonEncode({
                'id': 'obtention-1',
                'activity': {
                  'id': 'activity-1',
                  'status': 'published',
                  'visibility': 'public',
                  'title': 'Kit',
                },
                'configuration': {
                  'version': version,
                  'result_label': 'Kit remis',
                  'targets': [
                    {'title': 'Sac', 'quantity': '1', 'unit': 'pièce'},
                  ],
                  'requirements': [
                    {
                      'title': version == 1
                          ? 'Identité confirmée'
                          : 'Nouvelle condition',
                      'is_mandatory': true,
                    },
                  ],
                  'modes': [
                    {'code': 'receive', 'label': 'Recevoir'},
                  ],
                },
              }),
              200,
            );
          }
          if (request.method == 'GET') {
            // A Journey for an unrelated occurrence must not be selected.
            return MockResponse(
              jsonEncode({
                'existing_journeys': [
                  {
                    'id': 'another-occurrence',
                    'mode': 'receive',
                    'occurrence_id': 'occurrence-2',
                  },
                ],
              }),
              200,
            );
          }
          final body = jsonDecode(request.body);
          expect(body['mode'], 'receive');
          expect(body['configuration_version'], version);
          if (version == 1) {
            version = 2;
            return MockResponse(
              jsonEncode({
                'configuration_version': ['La proposition a changé.'],
              }),
              400,
            );
          }
          return MockResponse(
            jsonEncode({
              'id': 'journey-1',
              'activity_id': 'activity-1',
              'beneficiary_id': 'profile-1',
              'mode': {'code': 'receive'},
            }),
            201,
          );
        }).dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        api: api,
      );
      final router = GoRouter(
        routes: [
          GoRoute(
            path: '/',
            builder: (_, _) => ObtentionChooseScreen(
              runtime: runtime,
              obtentionId: 'obtention-1',
            ),
          ),
          GoRoute(
            path: '/journeys/:id',
            builder: (_, state) =>
                Scaffold(body: Text('Journey ${state.pathParameters['id']}')),
          ),
        ],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(MaterialApp.router(routerConfig: router));
      await tester.pumpAndSettle();
      expect(find.text('Sac'), findsOneWidget);
      expect(find.text('Identité confirmée'), findsOneWidget);
      expect(find.text('Continuer ma démarche'), findsNothing);
      await tester.ensureVisible(find.text('Ouvrir ma démarche'));
      await tester.tap(find.text('Ouvrir ma démarche'));
      await tester.pumpAndSettle();
      expect(find.text('Nouvelle condition'), findsOneWidget);
      expect(find.text('Identité confirmée'), findsNothing);
      expect(
        find.text(
          'La proposition a changé. Relisez les conditions avant de commencer.',
        ),
        findsOneWidget,
      );
      expect(find.text('Journey journey-1'), findsNothing);
      await tester.ensureVisible(find.text('Ouvrir ma démarche'));
      await tester.tap(find.text('Ouvrir ma démarche'));
      await tester.pumpAndSettle();
      expect(find.text('Journey journey-1'), findsOneWidget);
      expect(requests.where((r) => r.method == 'POST').length, 2);
    },
  );
}
