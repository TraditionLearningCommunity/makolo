import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/router.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/space/space_transport_departure_operations_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

final _spaceActor = SpaceActorContext(
  space: SpaceActorIdentity(id: 'space', slug: 'transport'),
);

class _Store implements ActorContextStore {
  @override
  Future<ActorContext> readActorContext(String profileId) async => _spaceActor;
  @override
  Future<void> writeActorContext(
    String profileId,
    ActorContext context,
  ) async {}
  @override
  Future<void> removeActorContext(String profileId) async {}
}

class _Owner {
  bool canAssign = true;
  bool fail = false;
  bool assigned = false;
  bool unlimited = false;
  int writes = 0;
  int reads = 0;
  bool canPublish = false;
  bool draft = false;
  String? publicationRevision = 'rev-first';
  bool stalePublication = false;
  bool deniedPublication = false;
  bool ambiguousPublication = false;
  final publications = <Map<String, dynamic>>[];
  late MemoryTokenStore tokens;
  static const foreign = AuthSession(
    accessToken: 'foreign',
    refreshToken: 'foreign',
    profileId: 'foreign',
  );

  Map<String, dynamic> get payload => {
    'space': {'id': 'space', 'slug': 'transport'},
    'responsibility': 'all',
    'owner': {
      'kind': 'transport_departure',
      'id': 'departure',
      'occurrence_id': 'occurrence',
    },
    'title': 'Départ Lubumbashi',
    'status': draft ? 'draft' : 'scheduled',
    'timing': {
      'start_at': '2027-01-03T09:00:00+02:00',
      'timezone': 'Africa/Lubumbashi',
    },
    'vehicle': assigned ? {'id': 'minibus', 'label': 'Minibus'} : null,
    'capacity': {
      'total': unlimited
          ? null
          : assigned
          ? 6
          : 12,
      'consumed': 4,
      'remaining': unlimited
          ? null
          : assigned
          ? 2
          : 8,
      'sold_out': false,
      'basis': 'capacity_pool',
    },
    'actions': {
      'can_assign_vehicle': canAssign,
      'can_reschedule': false,
      'can_cancel': false,
      'can_publish': canPublish,
    },
    'publication_revision': publicationRevision,
    'vehicles': {
      'items': [
        if (canAssign)
          {'id': 'minibus', 'label': 'Minibus', 'physical_capacity': 6},
      ],
      'offset': 0,
      'limit': 60,
      'has_more': false,
    },
  };

  Future<MockResponse> handle(MockRequest request) async {
    expect(
      request.url.path,
      '/api/v1/organizations/workspaces/transport/work/g3/transport/departures/departure/operations/',
    );
    expect(request.headers['Authorization'], 'Bearer access');
    if (request.data != null) {
      writes++;
      final body = (jsonDecode(request.body) as Map).cast<String, dynamic>();
      if (body['action'] == 'publish') {
        publications.add(body);
        expect(body, {
          'action': 'publish',
          'confirmed': true,
          'revision': publicationRevision,
        });
        if (deniedPublication) {
          return const MockResponse('{"detail":"refus"}', 403);
        }
        if (stalePublication) {
          stalePublication = false;
          publicationRevision = 'rev-second';
          return const MockResponse('{"departure":{"revision":"stale"}}', 400);
        }
        if (ambiguousPublication) {
          return MockResponse(
            jsonEncode({...payload, 'confirmed_by_owner': true}),
            200,
          );
        }
        draft = false;
        canPublish = false;
        publicationRevision = null;
        return MockResponse(
          jsonEncode({...payload, 'confirmed_by_owner': true}),
          200,
        );
      }
      expect(body, {'action': 'assign_vehicle', 'vehicle': 'minibus'});
      if (fail) return const MockResponse('{"detail":"refus"}', 400);
      assigned = true;
      return MockResponse(
        jsonEncode({...payload, 'confirmed_by_owner': true}),
        200,
      );
    }
    reads++;
    return MockResponse(jsonEncode(payload), 200);
  }
}

Future<void> _mount(
  WidgetTester tester,
  _Owner owner, {
  String? routeSlug,
}) async {
  const session = AuthSession(
    accessToken: 'access',
    refreshToken: 'refresh',
    profileId: 'viewer',
  );
  final tokens = owner.tokens = MemoryTokenStore(session: session);
  final actor = await ActorContextController.restore(
    profileId: 'viewer',
    store: _Store(),
  );
  addTearDown(actor.dispose);
  final api = MakoloApiClient(
    baseUri: Uri.parse('https://makolo.invalid/'),
    tokenStore: tokens,
    dio: MockClient(owner.handle).dio,
  );
  addTearDown(api.close);
  final runtime = AppRuntime(
    tokens: tokens,
    session: session,
    recovery: SessionRecoveryController(),
    actorContext: actor,
    api: api,
  );
  if (routeSlug != null) {
    final router = createMakoloRouter(runtime, onAuthenticationChanged: () {});
    addTearDown(router.dispose);
    router.go('/space/$routeSlug/work/g3/departures/departure/operate');
    await tester.pumpWidget(
      MaterialApp.router(routerConfig: router, theme: buildMakoloTheme()),
    );
  } else {
    await tester.pumpWidget(
      MaterialApp(
        home: SpaceTransportDepartureOperationsScreen(
          runtime: runtime,
          actor: _spaceActor,
          departureId: 'departure',
        ),
      ),
    );
  }
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'assigned vehicle reflects actual capacity remaining after owner readback',
    (tester) async {
      final owner = _Owner();
      await _mount(tester, owner);
      expect(find.text('8 places disponibles sur 12'), findsOneWidget);
      await tester.tap(find.widgetWithText(ListTile, 'Minibus'));
      await tester.pumpAndSettle();
      expect(owner.writes, 0);
      await tester.tap(find.text('Confirmer'));
      await tester.pumpAndSettle();
      expect(owner.writes, 1);
      expect(find.text('2 places disponibles sur 6'), findsOneWidget);
      expect(find.text('6 places physiques'), findsOneWidget);
    },
  );
  testWidgets('changed Profile between confirmation and POST cannot assign', (
    tester,
  ) async {
    final owner = _Owner();
    await _mount(tester, owner);
    await tester.tap(find.widgetWithText(ListTile, 'Minibus'));
    await tester.pumpAndSettle();
    await owner.tokens.writeSession(_Owner.foreign);
    await tester.tap(find.text('Confirmer'));
    await tester.pumpAndSettle();
    expect(owner.writes, 0);
    expect(owner.assigned, false);
  });
  testWidgets('reader sees unbounded owner fact and no fleet action', (
    tester,
  ) async {
    final owner = _Owner()
      ..canAssign = false
      ..unlimited = true;
    await _mount(tester, owner);
    expect(find.text('Aucune limite renseignée'), findsOneWidget);
    expect(find.text('Affecter un véhicule'), findsNothing);
    expect(owner.writes, 0);
  });
  testWidgets(
    'reviewed draft is published only after explicit owner confirmation and readback',
    (tester) async {
      final owner = _Owner()
        ..draft = true
        ..canPublish = true
        ..canAssign = false;
      await _mount(tester, owner, routeSlug: 'transport');
      expect(
        find.byType(SpaceTransportDepartureOperationsScreen),
        findsOneWidget,
      );
      expect(find.text('État : À préparer'), findsOneWidget);
      await tester.tap(find.text('Publier ce départ'));
      await tester.pumpAndSettle();
      expect(find.text('Publier ce départ ?'), findsOneWidget);
      expect(owner.writes, 0);
      await tester.tap(find.text('Retour'));
      await tester.pumpAndSettle();
      expect(owner.writes, 0);
      await tester.tap(find.text('Publier ce départ'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Confirmer'));
      await tester.pumpAndSettle();
      expect(owner.publications, [
        {'action': 'publish', 'confirmed': true, 'revision': 'rev-first'},
      ]);
      expect(owner.reads, 2);
      expect(find.text('État : Prévu'), findsOneWidget);
      expect(find.text('Publier ce départ'), findsNothing);
    },
  );

  testWidgets(
    'stale publication reads current revision but never resubmits automatically',
    (tester) async {
      final owner = _Owner()
        ..draft = true
        ..canPublish = true
        ..canAssign = false
        ..stalePublication = true;
      await _mount(tester, owner);
      await tester.tap(find.text('Publier ce départ'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Confirmer'));
      await tester.pumpAndSettle();
      expect(owner.publications.single['revision'], 'rev-first');
      expect(owner.reads, 2);
      expect(find.text('État : À préparer'), findsOneWidget);
      expect(find.textContaining('Publication non confirmée'), findsOneWidget);
      await tester.tap(find.text('Publier ce départ'));
      await tester.pumpAndSettle();
      expect(owner.writes, 1);
      await tester.tap(find.text('Confirmer'));
      await tester.pumpAndSettle();
      expect(owner.publications.last['revision'], 'rev-second');
      expect(owner.writes, 2);
      expect(owner.reads, 3);
      expect(find.text('État : Prévu'), findsOneWidget);
    },
  );

  testWidgets('ownerflag and valid revision are both required', (tester) async {
    final owner = _Owner()
      ..draft = true
      ..canPublish = true
      ..publicationRevision = null
      ..canAssign = false;
    await _mount(tester, owner);
    expect(find.text('Publier ce départ'), findsNothing);
    owner.canPublish = false;
    owner.publicationRevision = 'cannot-grant';
    await tester.tap(find.text('Relire le départ'));
    await tester.pumpAndSettle();
    expect(find.text('Publier ce départ'), findsNothing);
    expect(owner.writes, 0);
  });

  testWidgets(
    'a different login of the same Profile cannot confirm the reviewed revision',
    (tester) async {
      final owner = _Owner()
        ..draft = true
        ..canPublish = true
        ..canAssign = false;
      await _mount(tester, owner);
      await tester.tap(find.text('Publier ce départ'));
      await tester.pumpAndSettle();
      await owner.tokens.writeSession(
        const AuthSession(
          accessToken: 'new-access',
          refreshToken: 'new-refresh',
          profileId: 'viewer',
        ),
      );
      await tester.tap(find.text('Confirmer'));
      await tester.pumpAndSettle();
      expect(owner.writes, 0);
      expect(find.text('Publier ce départ'), findsNothing);
      expect(
        find.text('La session a changé. Relisez le départ.'),
        findsOneWidget,
      );
    },
  );

  testWidgets(
    'owner refusal or ambiguous receipt cannot be rendered as published',
    (tester) async {
      final owner = _Owner()
        ..draft = true
        ..canPublish = true
        ..canAssign = false
        ..deniedPublication = true;
      await _mount(tester, owner);
      await tester.tap(find.text('Publier ce départ'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Confirmer'));
      await tester.pumpAndSettle();
      expect(owner.writes, 1);
      expect(find.text('État : Prévu'), findsNothing);
      expect(find.text('Publier ce départ'), findsNothing);
      expect(find.text('Actualiser les autorisations'), findsOneWidget);
      owner.deniedPublication = false;
      owner.ambiguousPublication = true;
      await tester.tap(find.text('Actualiser les autorisations'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Publier ce départ'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Confirmer'));
      await tester.pumpAndSettle();
      expect(owner.writes, 2);
      expect(find.text('État : Prévu'), findsNothing);
      expect(find.text('Publier ce départ'), findsNothing);
      expect(find.text('Actualiser les autorisations'), findsOneWidget);
    },
  );
  testWidgets(
    'canonical operations route refuses another Space before any owner read',
    (tester) async {
      final owner = _Owner()
        ..canPublish = true
        ..draft = true;
      await _mount(tester, owner, routeSlug: 'other-space');
      expect(
        find.byType(SpaceTransportDepartureOperationsScreen),
        findsNothing,
      );
      expect(find.text('Publier ce départ'), findsNothing);
      expect(owner.reads, 0);
      expect(owner.writes, 0);
    },
  );
}
