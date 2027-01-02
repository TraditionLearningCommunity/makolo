import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/me/personal_activities_screen.dart';
import 'package:makolo_mobile/features/me/personal_activity_owner.dart';
import 'package:makolo_mobile/features/me/personal_offer_owner.dart';
import 'package:makolo_mobile/features/space/space_work_offer_editor_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

const session = AuthSession(
  accessToken: 'a',
  refreshToken: 'r',
  profileId: 'profile-a',
);
const activityId = '00000000-0000-0000-0000-000000000001';
const offerId = '00000000-0000-0000-0000-000000000002';
const options = {
  'payment_modes': [
    ['none', 'Sans paiement'],
    ['external', 'Externe'],
  ],
  'statuses': [
    ['draft', 'Brouillon'],
  ],
};
const path = '/api/v1/activities/personal/$activityId/offers/';

AppRuntime runtime(MockHandler handler) {
  final tokens = MemoryTokenStore(session: session);
  return AppRuntime(
    tokens: tokens,
    session: session,
    recovery: SessionRecoveryController(),
    api: MakoloApiClient(
      baseUri: Uri.parse('https://example.test/'),
      tokenStore: tokens,
      dio: MockClient(handler).dio,
    ),
  );
}

Map<String, dynamic> offer({String name = 'Tarif synthétique', String? link}) =>
    {
      'id': offerId,
      'kind': 'offer',
      'status': 'draft',
      'name': name,
      'description': '',
      'unit_price': '0.00',
      'currency': 'USD',
      'payment_mode': 'none',
      'min_quantity': 1,
      'max_quantity': null,
      'links': {'draft': link ?? '$path$offerId/'},
    };
Map<String, dynamic> data({Map<String, dynamic>? row}) => {
  'activity': {'id': activityId, 'title': 'Activité synthétique'},
  'options': options,
  if (row != null)
    'offer': row
  else ...{
    'items': [offer()],
    'page': {'count': 1, 'offset': 0, 'limit': 20, 'has_more': false},
  },
};
const command = <String, dynamic>{
  'name': 'Tarif synthétique',
  'description': '',
  'unit_price': '0.00',
  'currency': 'USD',
  'payment_mode': 'none',
  'min_quantity': '1',
  'max_quantity': '',
};
MockResponse activities({required bool serviceLink, bool offerLink = false}) =>
    MockResponse(
      jsonEncode({
        'meta': {
          'projection': 'activity.personal',
          'scope': 'authorized',
          'schema_version': 1,
        },
        'data': {
          'links': {
            'web_service_cases': serviceLink
                ? personalServiceCasesWebPath
                : null,
          },
          'items': [
            {
              'kind': 'activity',
              'id': activityId,
              'title': 'Activité',
              'short_description': '',
              'description': '',
              'owner_profile_id': 'profile-a',
              'relationship': 'owner',
              'state': 'draft',
              'state_label': 'Brouillon',
              'visibility': 'private',
              'capabilities': ['edit_draft'],
              'links': {
                'detail': '/api/v1/activities/$activityId/',
                'draft': '/api/v1/activities/personal/$activityId/draft/',
                'offers': offerLink ? path : null,
              },
            },
          ],
          'page': {'offset': 0, 'limit': 20, 'has_more': false},
        },
      }),
      200,
    );

void main() {
  test(
    'personal Commerce revalidates exact owner collection before draft create',
    () async {
      final requests = <MockRequest>[];
      final owner = PersonalOfferOwner(
        PersonalActivityOwner(
          runtime((request) async {
            requests.add(request);
            return request.method == 'POST'
                ? MockResponse(
                    jsonEncode({'offer': offer(), 'options': options}),
                    201,
                  )
                : MockResponse(jsonEncode(data()), 200);
          }),
        ),
        activityId,
      );
      expect((await owner.read())['items'], hasLength(1));
      final result = await owner.save(
        body: command,
        previouslyObserved: null,
        stillCurrent: () => true,
      );
      expect(result, offerId);
      expect(requests.map((request) => request.method), ['GET', 'GET', 'POST']);
      expect(requests.last.url.path, path);
      expect(jsonDecode(requests.last.body), command);
    },
  );

  test('changed owner draft or revoked handoff prevents mutation', () async {
    final requests = <MockRequest>[];
    final owner = PersonalOfferOwner(
      PersonalActivityOwner(
        runtime((request) async {
          requests.add(request);
          return MockResponse(
            jsonEncode(data(row: offer(name: 'Modifié en parallèle'))),
            200,
          );
        }),
      ),
      activityId,
    );
    await expectLater(
      owner.save(
        offerId: offerId,
        body: {...command, 'status': 'draft'},
        previouslyObserved: offer(),
        stillCurrent: () => true,
      ),
      throwsA(isA<PersonalOfferChanged>()),
    );
    expect(requests.map((request) => request.method), ['GET']);
    final revoked = PersonalOfferOwner(
      PersonalActivityOwner(
        runtime(
          (request) async => MockResponse(
            jsonEncode(
              data(
                row: offer(link: '/api/v1/organizations/workspaces/foreign/'),
              ),
            ),
            200,
          ),
        ),
      ),
      activityId,
    );
    await expectLater(revoked.read(offerId: offerId), throwsFormatException);
  });

  testWidgets('personal handoff uses the shared MT5 form and owner choices', (
    tester,
  ) async {
    final client = runtime(
      (request) async => MockResponse(jsonEncode(data()), 200),
    );
    await tester.pumpWidget(
      MaterialApp(
        home: SpaceWorkOfferEditorScreen.personal(
          runtime: client,
          activityId: activityId,
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Nom de l’offre'), findsOneWidget);
    expect(find.text('Prix unitaire'), findsOneWidget);
    expect(find.text('État de l’offre'), findsNothing);
    await tester.scrollUntilVisible(
      find.text('Créer en brouillon'),
      240,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Créer en brouillon'), findsOneWidget);
  });

  for (final retained in [true, false]) {
    testWidgets('provider Web handoff fresh authorization retained=$retained', (
      tester,
    ) async {
      var reads = 0;
      final opened = <Uri>[];
      final client = runtime((request) async {
        reads++;
        return activities(serviceLink: reads == 1 || retained, offerLink: true);
      });
      await tester.pumpWidget(
        MaterialApp(
          home: PersonalActivitiesScreen(
            runtime: client,
            webOpener: (uri) async {
              opened.add(uri);
              return true;
            },
          ),
        ),
      );
      await tester.pumpAndSettle();
      final handoff = find.text('Dossiers de prestation (Web)');
      expect(handoff, findsOneWidget);
      await tester.ensureVisible(handoff);
      await tester.tap(handoff);
      await tester.pumpAndSettle();
      expect(reads, 2);
      if (retained) {
        expect(opened, [
          Uri.parse('https://example.test/services/operator/?context=personal'),
        ]);
      } else {
        expect(opened, isEmpty);
        expect(handoff, findsNothing);
      }
    });
  }
}
