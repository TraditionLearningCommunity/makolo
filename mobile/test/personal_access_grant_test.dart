import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/me/personal_activities_screen.dart';
import 'package:makolo_mobile/features/me/personal_activity_owner.dart';
import 'package:makolo_mobile/features/me/personal_access_grant_owner.dart';
import 'package:makolo_mobile/features/me/personal_access_grant_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

const _session = AuthSession(
  accessToken: 'a',
  refreshToken: 'r',
  profileId: 'p',
);
const _activityId = '00000000-0000-0000-0000-000000000001';

AppRuntime _runtime(
  MemoryTokenStore tokens,
  MockHandler handler, {
  ActorContextController? actors,
}) => AppRuntime(
  tokens: tokens,
  session: _session,
  recovery: SessionRecoveryController(),
  actorContext: actors,
  api: MakoloApiClient(
    baseUri: Uri.parse('https://example.test/'),
    tokenStore: tokens,
    dio: MockClient(handler).dio,
  ),
);

MockResponse _activityPage({String? grantLink}) => MockResponse(
  jsonEncode({
    'meta': {
      'projection': 'activity.personal',
      'scope': 'authorized',
      'schema_version': 1,
    },
    'data': {
      'items': [
        {
          'kind': 'activity',
          'id': _activityId,
          'title': 'Activité de recette',
          'short_description': '',
          'description': '',
          'owner_profile_id': 'p',
          'relationship': 'owner',
          'state': 'published',
          'state_label': 'Publiée',
          'visibility': 'private',
          'capabilities': [],
          'links': {
            'detail': '/api/v1/activities/$_activityId/',
            'grant_access': grantLink,
          },
        },
      ],
      'page': {'offset': 0, 'limit': 20, 'has_more': false},
    },
  }),
  200,
);

const _recipient = 'visible_handle';
const _dateId = '00000000-0000-0000-0000-000000000002';
const _rightId = '00000000-0000-0000-0000-000000000003';
const _otherSession = AuthSession(
  accessToken: 'b',
  refreshToken: 's',
  profileId: 'other',
);
final _version = List.filled(64, 'a').join();

Map<String, dynamic> _candidate() => {
  'kind': 'profile',
  'identifier': _recipient,
  'label': 'Profil Makolo',
  'description': '@$_recipient',
};
Map<String, dynamic> _date() => {
  'id': _dateId,
  'label': 'Date sans horaire',
  'date': '2027-01-06',
  'time': null,
  'timezone': 'Africa/Lubumbashi',
};
Map<String, dynamic> _activity() => {
  'id': _activityId,
  'title': 'Activité de recette',
};

MockResponse _options(String query) => MockResponse(
  jsonEncode({
    'activity': _activity(),
    'query': query,
    'candidates': [if (query.isNotEmpty) _candidate()],
    'occurrences': [_date()],
    'page': {'number': 1, 'count': 1, 'pages': 1, 'has_more': false},
  }),
  200,
);

MockResponse _preview({String? occurrenceId = _dateId}) => MockResponse(
  jsonEncode({
    'preview': {
      'activity': _activity(),
      'recipient': _candidate(),
      'occurrence': occurrenceId == null ? null : _date(),
      'reason': '',
      'expected_version': _version,
    },
  }),
  200,
);

MockResponse _receipt({
  String receiver = _recipient,
  String date = '2027-01-06',
}) => MockResponse(
  jsonEncode({
    'confirmed_by_owner': true,
    'recipient_identifier': receiver,
    'access': {
      'id': _rightId,
      'activity': _activity(),
      'holder_name': _recipient,
      'status': 'valid',
      'status_label': 'Valide',
      'occurrence': {..._date(), 'date': date, 'start_at': null},
      'valid_from': null,
      'valid_until': null,
      'single_use': true,
    },
  }),
  201,
);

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

Future<void> _tap(WidgetTester tester, String label) async {
  final target = find.text(label);
  await tester.ensureVisible(target);
  await tester.tap(target);
  await tester.pumpAndSettle();
}

Future<void> _choose(WidgetTester tester) async {
  await tester.enterText(
    find.widgetWithText(TextField, 'Destinataire Makolo'),
    _recipient,
  );
  await tester.tap(find.byTooltip('Rechercher'));
  await tester.pumpAndSettle();
  await _tap(tester, '@$_recipient');
  await _tap(tester, 'Date sans horaire · 06/01/2027');
  await _tap(tester, 'Préparer la délivrance');
  expect(find.text('Confirmer la délivrance'), findsOneWidget);
  expect(find.text('Date sans horaire · 06/01/2027'), findsOneWidget);
  expect(find.textContaining('00:00'), findsNothing);
}

void main() {
  testWidgets('a real owner grant link opens the personal capability', (
    tester,
  ) async {
    final requests = <MockRequest>[];
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      requests.add(request);
      if (request.url.path.endsWith('/accesses/grant/')) {
        return _options(request.url.queryParameters['q'] ?? '');
      }
      return _activityPage(
        grantLink: '/${personalAccessGrantPath(_activityId)}',
      );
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
              path: ':id/grant-access',
              builder: (context, state) => PersonalAccessGrantScreen(
                runtime: runtime,
                activityId: state.pathParameters['id']!,
              ),
            ),
          ],
        ),
      ],
    );
    addTearDown(router.dispose);
    await tester.pumpWidget(MaterialApp.router(routerConfig: router));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Accorder un accès'));
    await tester.pumpAndSettle();
    expect(find.text('Destinataire Makolo'), findsOneWidget);
    expect(requests.last.url.path, '/${personalAccessGrantPath(_activityId)}');
  });

  test('unknown grant URL is rejected, not opened as a destination', () async {
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      return _activityPage(grantLink: '/api/v1/activities/other/grant/');
    });
    final owner = PersonalActivityOwner(runtime);
    await expectLater(
      owner.list(query: '', state: '', offset: 0),
      throwsFormatException,
    );
  });

  testWidgets(
    'explicit chosen handle and date-only prepare, confirm, and owner receipt without email',
    (tester) async {
      final requests = <MockRequest>[];
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        requests.add(request);
        if (request.method == 'GET') {
          return _options(request.url.queryParameters['q'] ?? '');
        }
        final body = jsonDecode(request.body) as Map;
        return body['action'] == 'prepare' ? _preview() : _receipt();
      });
      await tester.pumpWidget(
        MaterialApp(
          home: PersonalAccessGrantScreen(
            runtime: runtime,
            activityId: _activityId,
          ),
        ),
      );
      await tester.pumpAndSettle();
      await _choose(tester);
      expect(requests.where((r) => r.method == 'POST').length, 1);
      final prepared = jsonDecode(
        requests.where((r) => r.method == 'POST').first.body,
      );
      expect(prepared, {
        'action': 'prepare',
        'handle': _recipient,
        'occurrence_id': _dateId,
        'reason': '',
      });
      expect(find.text('Accès accordé.'), findsNothing);
      await _tap(tester, 'Confirmer la délivrance');
      expect(find.text('Accès accordé.'), findsOneWidget);
      expect(find.text('@$_recipient · Valide'), findsOneWidget);
      final posts = requests.where((r) => r.method == 'POST').toList();
      expect(posts.length, 2);
      expect(jsonDecode(posts.last.body), {
        'action': 'confirm',
        'handle': _recipient,
        'occurrence_id': _dateId,
        'reason': '',
        'expected_version': _version,
        'confirmed': true,
      });
      expect(posts.last.url.path, '/${personalAccessGrantPath(_activityId)}');
    },
  );

  test(
    'receipt for a different identifier does not confirm the selected grant',
    () async {
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        if (request.method == 'GET') {
          return _options(request.url.queryParameters['q'] ?? '');
        }
        final body = jsonDecode(request.body) as Map;
        return body['action'] == 'prepare'
            ? _preview()
            : _receipt(receiver: 'different_handle');
      });
      final owner = PersonalAccessGrantOwner(
        PersonalActivityOwner(runtime),
        _activityId,
      );
      final options = await owner.options(_recipient, 1);
      final preview = await owner.prepare(
        recipient: options.candidates.single,
        occurrence: options.occurrences.single,
        reason: '',
        stillCurrent: () => true,
      );
      await expectLater(
        owner.confirm(preview, stillCurrent: () => true),
        throwsFormatException,
      );
    },
  );

  testWidgets('refused stale owner grant never shows success or retries', (
    tester,
  ) async {
    final requests = <MockRequest>[];
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      requests.add(request);
      if (request.method == 'GET') {
        return _options(request.url.queryParameters['q'] ?? '');
      }
      final body = jsonDecode(request.body) as Map;
      return body['action'] == 'prepare'
          ? _preview()
          : MockResponse(jsonEncode({'detail': 'La situation a changé.'}), 409);
    });
    await tester.pumpWidget(
      MaterialApp(
        home: PersonalAccessGrantScreen(
          runtime: runtime,
          activityId: _activityId,
        ),
      ),
    );
    await tester.pumpAndSettle();
    await _choose(tester);
    await _tap(tester, 'Confirmer la délivrance');
    expect(find.text('La situation a changé.'), findsOneWidget);
    expect(find.text('Accès accordé.'), findsNothing);
    expect(find.text('Confirmer la délivrance'), findsNothing);
    expect(requests.where((r) => r.method == 'POST').length, 2);
  });

  testWidgets('uncertain acknowledgement only offers consultation, no repeat', (
    tester,
  ) async {
    final requests = <MockRequest>[];
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      requests.add(request);
      if (request.method == 'GET') {
        return _options(request.url.queryParameters['q'] ?? '');
      }
      final body = jsonDecode(request.body) as Map;
      return body['action'] == 'prepare'
          ? _preview()
          : MockResponse(jsonEncode({'detail': 'Indisponible'}), 503);
    });
    await tester.pumpWidget(
      MaterialApp(
        home: PersonalAccessGrantScreen(
          runtime: runtime,
          activityId: _activityId,
        ),
      ),
    );
    await tester.pumpAndSettle();
    await _choose(tester);
    await _tap(tester, 'Confirmer la délivrance');
    expect(find.textContaining('n’a pas été confirmée'), findsOneWidget);
    expect(find.text('Consulter les accès'), findsOneWidget);
    expect(find.text('Accès accordé.'), findsNothing);
    expect(find.text('Préparer la délivrance'), findsNothing);
    expect(requests.where((r) => r.method == 'POST').length, 2);
  });

  testWidgets('actor switch clears selected recipient and prepared command', (
    tester,
  ) async {
    final actors = await ActorContextController.restore(
      profileId: 'p',
      store: _ActorStore(),
    );
    addTearDown(actors.dispose);
    final requests = <MockRequest>[];
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      requests.add(request);
      if (request.method == 'GET') {
        return _options(request.url.queryParameters['q'] ?? '');
      }
      return _preview();
    }, actors: actors);
    await tester.pumpWidget(
      MaterialApp(
        home: PersonalAccessGrantScreen(
          runtime: runtime,
          activityId: _activityId,
        ),
      ),
    );
    await tester.pumpAndSettle();
    await _choose(tester);
    await actors.selectSpace(
      SpaceActorIdentity(id: 'synthetic-space', slug: 'fixture'),
    );
    await tester.pumpAndSettle();
    expect(find.textContaining('@$_recipient'), findsNothing);
    expect(find.text('Confirmer la délivrance'), findsNothing);
    await actors.selectPersonal();
    await tester.pumpAndSettle();
    expect(find.text('Destinataire Makolo'), findsOneWidget);
    expect(find.textContaining('@$_recipient'), findsNothing);
    expect(find.text('Confirmer la délivrance'), findsNothing);
    expect(requests.where((r) => r.method == 'POST').length, 1);
  });

  testWidgets(
    'different token session after preview cannot send confirmation',
    (tester) async {
      final tokens = MemoryTokenStore(session: _session);
      final requests = <MockRequest>[];
      final runtime = _runtime(tokens, (request) async {
        requests.add(request);
        if (request.method == 'GET') {
          return _options(request.url.queryParameters['q'] ?? '');
        }
        return _preview();
      });
      await tester.pumpWidget(
        MaterialApp(
          home: PersonalAccessGrantScreen(
            runtime: runtime,
            activityId: _activityId,
          ),
        ),
      );
      await tester.pumpAndSettle();
      await _choose(tester);
      tokens.session = _otherSession;
      await _tap(tester, 'Confirmer la délivrance');
      expect(find.text('Accès accordé.'), findsNothing);
      expect(find.textContaining('@$_recipient'), findsNothing);
      expect(find.textContaining('n’est plus disponible'), findsOneWidget);
      expect(requests.where((r) => r.method == 'POST').length, 1);
    },
  );

  test(
    'changed date in owner receipt is not an exact confirmed selection',
    () async {
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        if (request.method == 'GET') {
          return _options(request.url.queryParameters['q'] ?? '');
        }
        final body = jsonDecode(request.body) as Map;
        return body['action'] == 'prepare'
            ? _preview()
            : _receipt(date: '2027-01-07');
      });
      final owner = PersonalAccessGrantOwner(
        PersonalActivityOwner(runtime),
        _activityId,
      );
      final options = await owner.options(_recipient, 1);
      final preview = await owner.prepare(
        recipient: options.candidates.single,
        occurrence: options.occurrences.single,
        reason: '',
        stillCurrent: () => true,
      );
      await expectLater(
        owner.confirm(preview, stillCurrent: () => true),
        throwsFormatException,
      );
    },
  );
}
