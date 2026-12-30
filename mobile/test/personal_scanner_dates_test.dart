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
import 'package:makolo_mobile/features/me/personal_scanner_dates_screen.dart';
import 'package:makolo_mobile/features/occurrence/occurrence_scanner_screen.dart';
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
Map<String, dynamic> _item({
  String status = 'scheduled',
  String context = '/api/v1/scanner/occurrences/$_id/context/',
}) => {
  'identity': {'kind': 'occurrence', 'id': _id},
  'activity': {
    'kind': 'activity',
    'id': _activity,
    'title': 'Contrôle synthétique',
  },
  'occurrence': {
    'kind': 'occurrence',
    'id': _id,
    'status': status,
    'label': 'Date fictive',
  },
  'timing': {
    'start_date': '2027-01-03',
    'start_time': null,
    'timing_kind': 'date_only',
    'timezone': 'Africa/Lubumbashi',
  },
  'assignment': null,
  'capabilities': ['open_scanner'],
  'links': {'context': context, 'web_scanner': '/not-used/'},
};
MockResponse _activities({String? scanner}) => MockResponse(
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
        if (scanner != null) 'scanner_occurrences': scanner,
      },
    },
  }),
  200,
);
MockResponse _dates({
  List<Map<String, dynamic>>? items,
  int offset = 0,
  bool more = false,
}) => MockResponse(
  jsonEncode({
    'meta': {
      'projection': 'personal.scanner.occurrences',
      'scope': 'authorized',
      'schema_version': 1,
    },
    'data': {
      'items': items ?? [_item()],
      'page': {'offset': offset, 'limit': 20, 'has_more': more},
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
void main() {
  testWidgets(
    'scanner-only empty Activity collection opens distinct dates and canonical Scanner rechecks denial',
    (tester) async {
      final requests = <MockRequest>[];
      bool revoked = false;
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        requests.add(request);
        if (request.url.path == '/api/v1/activities/personal/') {
          return _activities(
            scanner: revoked ? null : '/$personalScannerDatesPath',
          );
        }
        if (request.url.path == '/$personalScannerDatesPath') {
          return _dates(items: revoked ? [] : null);
        }
        if (request.url.path == '/api/v1/scanner/occurrences/$_id/context/') {
          revoked = true;
          return const MockResponse('{"detail":"Refus"}', 403);
        }
        fail('No other endpoint or control is allowed');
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
                path: 'scanner-dates',
                builder: (context, state) =>
                    PersonalScannerDatesScreen(runtime: runtime),
              ),
            ],
          ),
          GoRoute(
            path: '/occurrences/:id/scanner',
            builder: (context, state) => OccurrenceScannerScreen(
              runtime: runtime,
              occurrenceId: state.pathParameters['id']!,
            ),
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
      expect(find.text('Dates à contrôler'), findsOneWidget);
      await tester.tap(find.text('Dates à contrôler'));
      await tester.pumpAndSettle();
      expect(find.text('Contrôle synthétique'), findsOneWidget);
      expect(requests.last.url.queryParameters, {'offset': '0', 'limit': '20'});
      await tester.tap(find.text('Contrôle synthétique'));
      await tester.pumpAndSettle();
      expect(find.byType(OccurrenceScannerScreen), findsOneWidget);
      expect(
        find.text('Ce Scanner n’est plus autorisé dans le contexte actif.'),
        findsOneWidget,
      );
      expect(find.text('Vérifier ce code'), findsNothing);
      router.pop();
      await tester.pumpAndSettle();
      expect(find.text('Aucune date à contrôler.'), findsOneWidget);
      expect(find.text('Contrôle synthétique'), findsNothing);
      router.pop();
      await tester.pumpAndSettle();
      expect(find.text('Dates à contrôler'), findsNothing);
      expect(requests.every((request) => request.method == 'GET'), isTrue);
    },
  );
  test(
    'absent or malformed handoff links cannot invent scanner navigation',
    () async {
      for (final link in [
        null,
        '/api/v1/activities/personal/',
        'https://outside.invalid/',
      ]) {
        final owner = PersonalActivityOwner(
          _runtime(
            MemoryTokenStore(session: _session),
            (request) async => _activities(scanner: link),
          ),
        );
        final result = await owner.list(query: '', state: 'draft', offset: 0);
        expect(result.items, isEmpty);
        expect(result.hasScannerDates, isFalse);
      }
    },
  );
  test('mismatched and cancelled scanner dates fail closed', () {
    expect(
      () => PersonalScannerDate.fromJson(_item(status: 'cancelled')),
      throwsFormatException,
    );
    expect(
      () => PersonalScannerDate.fromJson(
        _item(context: '/api/v1/scanner/occurrences/$_activity/context/'),
      ),
      throwsFormatException,
    );
    final noCapability = _item()..['capabilities'] = [];
    expect(
      () => PersonalScannerDate.fromJson(noCapability),
      throwsFormatException,
    );
  });
  test('late page cannot be returned after Profile switch', () async {
    final tokens = MemoryTokenStore(session: _session);
    final started = Completer<void>();
    final reply = Completer<MockResponse>();
    int calls = 0;
    final owner = PersonalScannerDatesOwner(
      PersonalActivityOwner(
        _runtime(tokens, (request) async {
          calls++;
          started.complete();
          return reply.future;
        }),
      ),
    );
    final pending = owner.list(0);
    await started.future;
    tokens.session = _other;
    reply.complete(_dates());
    await expectLater(pending, throwsA(isA<MakoloRequestCancelled>()));
    await expectLater(owner.list(20), throwsA(isA<MakoloRequestCancelled>()));
    expect(calls, 1);
  });
  testWidgets(
    'pagination advances owner offset even if revoked row was omitted',
    (tester) async {
      final offsets = <String?>[];
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        offsets.add(request.url.queryParameters['offset']);
        return offsets.length == 1
            ? _dates(items: [], more: true)
            : _dates(offset: 20);
      });
      await tester.pumpWidget(
        MaterialApp(home: PersonalScannerDatesScreen(runtime: runtime)),
      );
      await tester.pumpAndSettle();
      expect(find.text('Aucune date à contrôler.'), findsNothing);
      await tester.tap(find.text('Afficher davantage'));
      await tester.pumpAndSettle();
      expect(find.text('Contrôle synthétique'), findsOneWidget);
      expect(offsets, ['0', '20']);
    },
  );
  testWidgets(
    'backgrounded Activity scanner handoff is cleared and resume revalidates',
    (tester) async {
      var calls = 0;
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        calls++;
        return _activities(
          scanner: calls == 1 ? '/$personalScannerDatesPath' : null,
        );
      });
      await tester.pumpWidget(
        MaterialApp(home: PersonalActivitiesScreen(runtime: runtime)),
      );
      await tester.pumpAndSettle();
      expect(find.text('Dates à contrôler'), findsOneWidget);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.hidden);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
      await tester.pump();
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.hidden);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();
      expect(find.text('Dates à contrôler'), findsNothing);
      expect(calls, 2);
    },
  );
  testWidgets('allowed handoff still waits for Scanner owner confirmation', (
    tester,
  ) async {
    final contextReply = Completer<MockResponse>();
    final requests = <MockRequest>[];
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      requests.add(request);
      if (request.url.path.endsWith('/context/')) {
        return contextReply.future;
      }
      return _dates();
    });
    final router = GoRouter(
      initialLocation: '/me/activities/scanner-dates',
      routes: [
        GoRoute(
          path: '/me/activities/scanner-dates',
          builder: (context, state) =>
              PersonalScannerDatesScreen(runtime: runtime),
        ),
        GoRoute(
          path: '/occurrences/:id/scanner',
          builder: (context, state) => OccurrenceScannerScreen(
            runtime: runtime,
            occurrenceId: state.pathParameters['id']!,
          ),
        ),
      ],
    );
    addTearDown(router.dispose);
    await tester.pumpWidget(MaterialApp.router(routerConfig: router));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Contrôle synthétique'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.byType(OccurrenceScannerScreen), findsOneWidget);
    expect(
      find.text('Autorisation confirmée pour cette Occurrence.'),
      findsNothing,
    );
    expect(find.text('Vérifier ce code'), findsNothing);
    contextReply.complete(
      MockResponse(
        jsonEncode({
          'data': {
            'identity': {'id': _id},
            'occurrence': {'label': 'Date fictive'},
            'capabilities': ['scan'],
            'links': {'scan': '/api/v1/scanner/occurrences/$_id/control/'},
          },
        }),
        200,
      ),
    );
    await tester.pumpAndSettle();
    expect(
      find.text('Autorisation confirmée pour cette Occurrence.'),
      findsOneWidget,
    );
    expect(requests.map((request) => request.method), ['GET', 'GET']);
  });
}
