import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/me/personal_activities_screen.dart';
import 'package:makolo_mobile/features/me/personal_activity_owner.dart';
import 'package:makolo_mobile/features/me/personal_access_owner.dart';
import 'package:makolo_mobile/features/me/personal_managed_accesses_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

const _session = AuthSession(
  accessToken: 'a',
  refreshToken: 'r',
  profileId: 'profile-a',
);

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

MockResponse _activities({String? ownerLink}) => MockResponse(
  jsonEncode({
    'meta': {
      'projection': 'activity.personal',
      'scope': 'authorized',
      'schema_version': 1,
    },
    'data': {
      'items': [],
      'page': {'offset': 0, 'limit': 20, 'has_more': false},
      'links': {'managed_accesses': ownerLink},
    },
  }),
  200,
);

const _id = '00000000-0000-0000-0000-000000000001';
const _otherId = '00000000-0000-0000-0000-000000000002';
const _activityId = '00000000-0000-0000-0000-000000000003';
const _occurrenceId = '00000000-0000-0000-0000-000000000004';
const _otherSession = AuthSession(
  accessToken: 'b',
  refreshToken: 's',
  profileId: 'profile-b',
);
final _revision = List.filled(64, 'a').join();

Map<String, dynamic> _right({
  String id = _id,
  String status = 'valid',
  bool revocable = true,
  bool oldOccurrence = false,
  String? actionPath,
}) => {
  'id': id,
  'activity': {'id': _activityId, 'title': 'Atelier synthétique'},
  'holder_name': id == _id ? 'Titulaire visible' : 'Autre titulaire',
  'status': status,
  'status_label': switch (status) {
    'valid' => 'Valide',
    'used' => 'Utilisé',
    'revoked' => 'Révoqué',
    _ => 'En attente',
  },
  'occurrence': {
    'id': _occurrenceId,
    'start_at': null,
    if (!oldOccurrence) 'date': '2027-01-03',
    if (!oldOccurrence) 'time': null,
    if (!oldOccurrence) 'timezone': 'Africa/Lubumbashi',
    if (!oldOccurrence) 'label': 'Séance sans heure',
  },
  'valid_from': null,
  'valid_until': null,
  'single_use': true,
  if (revocable)
    'revocation': {
      'expected_version': _revision,
      'api_url': actionPath ?? '/$personalManagedAccessesPath$id/revoke/',
    },
};

MockResponse _managedPage(
  List<Map<String, dynamic>> items, {
  int offset = 0,
  bool more = false,
}) => MockResponse(
  jsonEncode({
    'meta': {
      'projection': 'personal.managed_accesses',
      'scope': 'authorized',
      'schema_version': 1,
    },
    'data': {
      'items': items,
      'page': {
        'offset': offset,
        'limit': 20,
        'count': items.length,
        'has_more': more,
      },
    },
  }),
  200,
);

MockResponse _ack() => MockResponse(
  jsonEncode({
    ..._right(status: 'revoked', revocable: false),
    'confirmed_by_owner': true,
  }),
  200,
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

void main() {
  testWidgets(
    'only the real personal Access owner handoff appears and opens owner collection',
    (tester) async {
      final requests = <MockRequest>[];
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        requests.add(request);
        if (request.url.path.endsWith('/personal/accesses/')) {
          return _managedPage([_right()]);
        }
        return _activities(ownerLink: '/$personalManagedAccessesPath');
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
                path: 'managed-accesses',
                builder: (context, state) =>
                    PersonalManagedAccessesScreen(runtime: runtime),
              ),
            ],
          ),
        ],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(MaterialApp.router(routerConfig: router));
      await tester.pumpAndSettle();
      expect(find.text('Accès des activités'), findsOneWidget);
      await _tap(tester, 'Accès des activités');
      expect(find.text('Titulaire visible · Valide'), findsOneWidget);
      expect(requests.last.url.path, '/$personalManagedAccessesPath');
      expect(requests.last.url.queryParameters, {
        'state': '',
        'offset': '0',
        'limit': '20',
      });
    },
  );

  testWidgets('no owner projection means no management entry', (tester) async {
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      return _activities(ownerLink: '/api/v1/activities/another-owner/');
    });
    await tester.pumpWidget(
      MaterialApp(home: PersonalActivitiesScreen(runtime: runtime)),
    );
    await tester.pumpAndSettle();
    expect(find.text('Accès des activités'), findsNothing);
  });

  test(
    'owner refuses incoherent action and never derives it from a valid label',
    () async {
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        return _managedPage([_right(actionPath: '/api/v1/activities/other/')]);
      });
      final owner = PersonalManagedAccessOwner(PersonalActivityOwner(runtime));
      await expectLater(owner.list('', 0), throwsFormatException);
      expect(
        PersonalManagedAccess.fromJson(_right(revocable: false)).canRevoke,
        isFalse,
      );
      expect(
        PersonalManagedAccess.fromJson(_right(oldOccurrence: true)).canRevoke,
        isFalse,
      );
    },
  );

  testWidgets(
    'date-only owner confirmation is explicit, cancelling writes nothing and confirmed revoke refreshes',
    (tester) async {
      final requests = <MockRequest>[];
      bool revoked = false;
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        requests.add(request);
        if (request.method == 'POST') {
          revoked = true;
          return _ack();
        }
        return _managedPage([
          _right(status: revoked ? 'revoked' : 'valid', revocable: !revoked),
          _right(id: _otherId, status: 'used', revocable: false),
        ]);
      });
      await tester.pumpWidget(
        MaterialApp(home: PersonalManagedAccessesScreen(runtime: runtime)),
      );
      await tester.pumpAndSettle();
      expect(find.text('Séance sans heure · 03/01/2027'), findsWidgets);
      expect(find.textContaining('00:00'), findsNothing);
      expect(find.text('Révoquer cet accès'), findsOneWidget);
      await _tap(tester, 'Révoquer cet accès');
      expect(find.text('Titulaire visible · Valide'), findsOneWidget);
      expect(find.text('Séance sans heure · 03/01/2027'), findsOneWidget);
      expect(find.textContaining('remboursement'), findsOneWidget);
      await _tap(tester, 'Annuler');
      expect(requests.where((r) => r.method == 'POST'), isEmpty);
      await _tap(tester, 'Révoquer cet accès');
      await _tap(tester, 'Confirmer la révocation');
      expect(find.text('Accès révoqué.'), findsOneWidget);
      expect(find.text('Titulaire visible · Révoqué'), findsOneWidget);
      expect(find.text('Révoquer cet accès'), findsNothing);
      final sent = requests.where((r) => r.method == 'POST').single;
      expect(sent.url.path, '/$personalManagedAccessesPath$_id/revoke/');
      expect(jsonDecode(sent.body), {
        'expected_version': _revision,
        'confirmed': true,
      });
      expect(requests.where((r) => r.method == 'GET').length, 2);
    },
  );

  testWidgets('owner conflict clears stale action and no replay occurs', (
    tester,
  ) async {
    final requests = <MockRequest>[];
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      requests.add(request);
      if (request.method == 'POST') {
        return MockResponse(jsonEncode({'detail': 'Droit modifié'}), 409);
      }
      return _managedPage([_right()]);
    });
    await tester.pumpWidget(
      MaterialApp(home: PersonalManagedAccessesScreen(runtime: runtime)),
    );
    await tester.pumpAndSettle();
    await _tap(tester, 'Révoquer cet accès');
    await _tap(tester, 'Confirmer la révocation');
    expect(find.textContaining('Ce droit a changé'), findsOneWidget);
    expect(find.text('Accès révoqué.'), findsNothing);
    expect(find.text('Titulaire visible · Valide'), findsNothing);
    expect(requests.where((r) => r.method == 'POST').length, 1);
    await _tap(tester, 'Actualiser');
    expect(find.text('Titulaire visible · Valide'), findsOneWidget);
    expect(requests.where((r) => r.method == 'POST').length, 1);
  });

  testWidgets(
    'uncertain acknowledgement requires an explicit read, never a retry',
    (tester) async {
      final requests = <MockRequest>[];
      bool revoked = false;
      final runtime = _runtime(MemoryTokenStore(session: _session), (
        request,
      ) async {
        requests.add(request);
        if (request.method == 'POST') {
          revoked = true;
          return MockResponse(jsonEncode({'detail': 'Indisponible'}), 503);
        }
        return _managedPage([
          _right(status: revoked ? 'revoked' : 'valid', revocable: !revoked),
        ]);
      });
      await tester.pumpWidget(
        MaterialApp(home: PersonalManagedAccessesScreen(runtime: runtime)),
      );
      await tester.pumpAndSettle();
      await _tap(tester, 'Révoquer cet accès');
      await _tap(tester, 'Confirmer la révocation');
      expect(find.textContaining('n’a pas été confirmée'), findsOneWidget);
      expect(find.text('Accès révoqué.'), findsNothing);
      expect(requests.where((r) => r.method == 'GET').length, 1);
      await _tap(tester, 'Actualiser');
      expect(find.text('Titulaire visible · Révoqué'), findsOneWidget);
      expect(requests.where((r) => r.method == 'POST').length, 1);
    },
  );

  testWidgets('actor switch clears private owner data and confirmation', (
    tester,
  ) async {
    final actors = await ActorContextController.restore(
      profileId: 'profile-a',
      store: _ActorStore(),
    );
    addTearDown(actors.dispose);
    final requests = <MockRequest>[];
    final runtime = _runtime(MemoryTokenStore(session: _session), (
      request,
    ) async {
      requests.add(request);
      return _managedPage([_right()]);
    }, actors: actors);
    await tester.pumpWidget(
      MaterialApp(home: PersonalManagedAccessesScreen(runtime: runtime)),
    );
    await tester.pumpAndSettle();
    await _tap(tester, 'Révoquer cet accès');
    await actors.selectSpace(
      SpaceActorIdentity(id: 'synthetic-space', slug: 'fixture'),
    );
    await tester.pumpAndSettle();
    expect(find.text('Titulaire visible · Valide'), findsNothing);
    expect(find.text('Confirmer la révocation'), findsNothing);
    await actors.selectPersonal();
    await tester.pumpAndSettle();
    expect(find.text('Titulaire visible · Valide'), findsOneWidget);
    expect(find.text('Confirmer la révocation'), findsNothing);
    expect(requests.where((r) => r.method == 'POST'), isEmpty);
  });

  testWidgets(
    'new token session before confirmation cannot send owner mutation',
    (tester) async {
      final requests = <MockRequest>[];
      final tokens = MemoryTokenStore(session: _session);
      final runtime = _runtime(tokens, (request) async {
        requests.add(request);
        return _managedPage([_right()]);
      });
      await tester.pumpWidget(
        MaterialApp(home: PersonalManagedAccessesScreen(runtime: runtime)),
      );
      await tester.pumpAndSettle();
      await _tap(tester, 'Révoquer cet accès');
      tokens.session = _otherSession;
      await _tap(tester, 'Confirmer la révocation');
      expect(find.text('Titulaire visible · Valide'), findsNothing);
      expect(find.text('Accès révoqué.'), findsNothing);
      expect(requests.where((r) => r.method == 'POST'), isEmpty);
    },
  );
}
