import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/me/personal_activities_screen.dart';
import 'package:makolo_mobile/features/me/personal_activity_owner.dart';
import 'package:makolo_mobile/features/me/personal_received_request_owner.dart';
import 'package:makolo_mobile/features/me/personal_received_requests_screen.dart';
import 'package:makolo_mobile/network/api_error.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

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
const _activity = '00000000-0000-0000-0000-000000000002';
const _journey = '00000000-0000-0000-0000-000000000003';
Map<String, dynamic> _item({
  String status = 'pending',
  bool decide = true,
  bool confirmed = false,
}) => {
  'id': _id,
  'status': status,
  'status_label': status == 'pending'
      ? 'En attente'
      : status == 'approved'
      ? 'Approuvée'
      : 'Rejetée',
  'purpose': 'registration',
  'purpose_label': 'Inscription',
  'message': 'Demande fictive',
  'submitted_at': '2027-01-03T08:00:00Z',
  'expires_at': null,
  'requester_name': 'Demandeur synthétique',
  'beneficiary_name': 'Bénéficiaire fictif',
  'activity': {'id': _activity, 'title': 'Activité fictive'},
  'journey': {
    'id': _journey,
    'state': status == 'pending' ? 'submitted' : status,
  },
  'capabilities': {'decide': decide},
  'links': {
    'detail': '/$personalReceivedRequestsPath$_id/',
    'web': '/not-used/',
  },
  if (confirmed) 'confirmed_by_owner': true,
};
MockResponse _response({
  String status = 'pending',
  bool decide = true,
  bool confirmed = false,
}) => MockResponse(
  jsonEncode(_item(status: status, decide: decide, confirmed: confirmed)),
  200,
);
MockResponse _page({List<Map<String, dynamic>>? items}) => MockResponse(
  jsonEncode({
    'meta': {
      'projection': 'personal.received_requests',
      'scope': 'authorized',
      'schema_version': 1,
    },
    'data': {
      'items': items ?? [_item()],
      'page': {'offset': 0, 'limit': 20, 'has_more': false},
    },
  }),
  200,
);
MockResponse _activities({String? requests}) => MockResponse(
  jsonEncode({
    'meta': {
      'projection': 'activity.personal',
      'scope': 'authorized',
      'schema_version': 1,
    },
    'data': {
      'items': [],
      'page': {'offset': 0, 'limit': 20, 'has_more': false},
      'links': {
        'self': '/api/v1/activities/personal/',
        'received_requests': ?requests,
      },
    },
  }),
  200,
);
AppRuntime _runtime(MemoryTokenStore tokens, MockHandler handler) => AppRuntime(
  tokens: tokens,
  session: _session,
  recovery: SessionRecoveryController(),
  api: MakoloApiClient(
    baseUri: Uri.parse('https://example.test/'),
    tokenStore: tokens,
    dio: MockClient(handler).dio,
  ),
);
Future<void> _confirm(WidgetTester tester, String button) async {
  await tester.ensureVisible(find.text(button));
  await tester.tap(find.text(button));
  await tester.pumpAndSettle();
  await tester.tap(find.text('Confirmer'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'received requests distinct from empty Activity and explicit owner decision',
    (tester) async {
      final requests = <MockRequest>[];
      bool approved = false;
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        requests.add(request);
        if (request.url.path == '/api/v1/activities/personal/') {
          return _activities(requests: '/$personalReceivedRequestsPath');
        }
        if (request.url.path == '/$personalReceivedRequestsPath') {
          return _page(items: approved ? [] : null);
        }
        if (request.url.path == '/$personalReceivedRequestsPath$_id/') {
          if (request.method == 'POST') {
            approved = true;
            return _response(
              status: 'approved',
              decide: false,
              confirmed: true,
            );
          }
          return _response();
        }
        fail('Unrelated endpoint not allowed');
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
                path: 'received-requests',
                builder: (context, state) =>
                    PersonalReceivedRequestsScreen(runtime: runtime),
                routes: [
                  GoRoute(
                    path: ':id',
                    builder: (context, state) => PersonalReceivedRequestScreen(
                      runtime: runtime,
                      id: state.pathParameters['id']!,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(MaterialApp.router(routerConfig: router));
      await tester.pumpAndSettle();
      expect(
        find.text('Aucune activité dans cette sélection.'),
        findsOneWidget,
      );
      await tester.tap(find.text('Demandes reçues'));
      await tester.pumpAndSettle();
      expect(requests.last.url.queryParameters, {
        'state': 'pending',
        'offset': '0',
        'limit': '20',
      });
      await tester.tap(find.text('Activité fictive'));
      await tester.pumpAndSettle();
      expect(find.text('Demandeur : Demandeur synthétique'), findsOneWidget);
      await _confirm(tester, 'Approuver');
      expect(find.text('Décision confirmée.'), findsOneWidget);
      expect(find.textContaining('ne confirme pas un accès'), findsOneWidget);
      expect(find.text('Approuver'), findsNothing);
      expect(requests.where((request) => request.method == 'POST').length, 1);
      expect(requests[requests.length - 2].method, 'GET');
      expect(jsonDecode(requests.last.body), {'decision': 'approve'});
      expect(requests.last.url.path, '/$personalReceivedRequestsPath$_id/');
      router.pop();
      await tester.pumpAndSettle();
      expect(find.text('Aucune demande dans cette sélection.'), findsOneWidget);
    },
  );
  testWidgets('view-only never exposes decision buttons', (tester) async {
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      expect(request.method, 'GET');
      return _response(decide: false);
    });
    await tester.pumpWidget(
      MaterialApp(
        home: PersonalReceivedRequestScreen(runtime: runtime, id: _id),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Activité fictive'), findsOneWidget);
    expect(find.text('Approuver'), findsNothing);
    expect(find.text('Refuser'), findsNothing);
  });
  testWidgets('revoked decision on fresh detail does not dispatch any POST', (
    tester,
  ) async {
    var gets = 0;
    var posts = 0;
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      if (request.method == 'POST') {
        posts++;
        return _response();
      }
      gets++;
      return _response(decide: gets == 1);
    });
    await tester.pumpWidget(
      MaterialApp(
        home: PersonalReceivedRequestScreen(runtime: runtime, id: _id),
      ),
    );
    await tester.pumpAndSettle();
    await _confirm(tester, 'Refuser');
    expect(gets, 2);
    expect(posts, 0);
    expect(find.text('Décision confirmée.'), findsNothing);
    expect(find.text('Refuser'), findsNothing);
  });
  testWidgets(
    'unconfirmed decision never auto-replays and explicit observation only',
    (tester) async {
      var posts = 0;
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        if (request.method == 'POST') {
          posts++;
          return const MockResponse('{}', 503);
        }
        return posts == 0
            ? _response()
            : _response(status: 'rejected', decide: false);
      });
      await tester.pumpWidget(
        MaterialApp(
          home: PersonalReceivedRequestScreen(runtime: runtime, id: _id),
        ),
      );
      await tester.pumpAndSettle();
      await _confirm(tester, 'Refuser');
      expect(find.textContaining('n’a pas été confirmée'), findsOneWidget);
      expect(find.text('Refuser'), findsNothing);
      expect(posts, 1);
      await tester.tap(find.text('Actualiser la demande'));
      await tester.pumpAndSettle();
      expect(find.textContaining('Rejetée'), findsOneWidget);
      expect(find.text('Décision confirmée.'), findsNothing);
      expect(posts, 1);
    },
  );
  test(
    'late fresh detail after Profile switch cannot dispatch decision',
    () async {
      final tokens = MemoryTokenStore(session: _session);
      final started = Completer<void>();
      final reply = Completer<MockResponse>();
      int calls = 0;
      final owner = PersonalReceivedRequestOwner(
        PersonalActivityOwner(
          _runtime(tokens, (request) async {
            calls++;
            expect(request.method, 'GET');
            started.complete();
            return reply.future;
          }),
        ),
      );
      final pending = owner.decide(
        PersonalReceivedRequest.fromJson(_item()),
        'approve',
        stillCurrent: () => true,
      );
      await started.future;
      tokens.session = _other;
      reply.complete(_response());
      await expectLater(pending, throwsA(isA<MakoloRequestCancelled>()));
      expect(calls, 1);
    },
  );
  test(
    '200 without authoritative owner marker cannot become confirmation',
    () async {
      final owner = PersonalReceivedRequestOwner(
        PersonalActivityOwner(
          _runtime(
            MemoryTokenStore(session: _session),
            (request) async => request.method == 'GET'
                ? _response()
                : _response(status: 'approved', decide: false),
          ),
        ),
      );
      await expectLater(
        owner.decide(
          PersonalReceivedRequest.fromJson(_item()),
          'approve',
          stillCurrent: () => true,
        ),
        throwsFormatException,
      );
    },
  );
  test(
    'absent or foreign handoff link cannot create a requests entry',
    () async {
      for (final link in [
        null,
        '/api/v1/activities/personal/',
        'https://outside.invalid/',
      ]) {
        final owner = PersonalActivityOwner(
          _runtime(
            MemoryTokenStore(session: _session),
            (request) async => _activities(requests: link),
          ),
        );
        expect(
          (await owner.list(
            query: '',
            state: '',
            offset: 0,
          )).hasReceivedRequests,
          isFalse,
        );
      }
    },
  );
  test(
    'explicit refusal is confirmed only by the expected owner result',
    () async {
      final requests = <MockRequest>[];
      final owner = PersonalReceivedRequestOwner(
        PersonalActivityOwner(
          _runtime(MemoryTokenStore(session: _session), (request) async {
            requests.add(request);
            return request.method == 'GET'
                ? _response()
                : _response(status: 'rejected', decide: false, confirmed: true);
          }),
        ),
      );
      final result = await owner.decide(
        PersonalReceivedRequest.fromJson(_item()),
        'reject',
        stillCurrent: () => true,
      );
      expect(result.status, 'rejected');
      expect(result.journeyState, 'rejected');
      expect(result.decide, isFalse);
      expect(jsonDecode(requests.last.body), {'decision': 'reject'});
    },
  );
  test('change during revalidation stops decision before dispatch', () async {
    final reply = Completer<MockResponse>();
    final started = Completer<void>();
    int calls = 0;
    bool current = true;
    final owner = PersonalReceivedRequestOwner(
      PersonalActivityOwner(
        _runtime(MemoryTokenStore(session: _session), (request) async {
          calls++;
          expect(request.method, 'GET');
          started.complete();
          return reply.future;
        }),
      ),
    );
    final pending = owner.decide(
      PersonalReceivedRequest.fromJson(_item()),
      'approve',
      stillCurrent: () => current,
    );
    await started.future;
    current = false;
    reply.complete(_response());
    await expectLater(pending, throwsA(isA<PersonalDecisionUnavailable>()));
    expect(calls, 1);
  });
}
