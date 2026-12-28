import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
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
    'status': 'scheduled',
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
    },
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
      expect(jsonDecode(request.body), {
        'action': 'assign_vehicle',
        'vehicle': 'minibus',
      });
      if (fail) return const MockResponse('{"detail":"refus"}', 400);
      assigned = true;
      return MockResponse(
        jsonEncode({...payload, 'confirmed_by_owner': true}),
        200,
      );
    }
    return MockResponse(jsonEncode(payload), 200);
  }
}

Future<void> _mount(WidgetTester tester, _Owner owner) async {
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
  await tester.pumpWidget(
    MaterialApp(
      home: SpaceTransportDepartureOperationsScreen(
        runtime: runtime,
        actor: _spaceActor,
        departureId: 'departure',
      ),
    ),
  );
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
}
