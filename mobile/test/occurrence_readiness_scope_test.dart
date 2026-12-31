import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/occurrence/occurrence_owner_depth_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

const _root = '/api/v1/operations/occurrences/occurrence/';
const _personal = 'Ma préparation';
const _collective = 'Préparation opérationnelle';
const _space = 'space-id';
const _session = AuthSession(
  accessToken: 'access',
  refreshToken: 'refresh',
  profileId: 'profile',
);

class _Store implements ActorContextStore {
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

MockResponse _response(Object data, [int status = 200]) =>
    MockResponse(jsonEncode(data), status);

Map<String, dynamic> _fact(String label) => {
  'label': label,
  'state': 'satisfied',
  'reason': 'technical_reason',
  'source': 'operations.checkpoint',
  'key': 'internal_key',
};

MockResponse _catalog({
  String? space,
  String territory = 'participant',
  bool scoped = true,
  String? badPath,
}) => _response({
  'data': {
    'identity': {'kind': 'occurrence', 'id': 'occurrence'},
    'context': {
      'occurrence': {'id': 'occurrence'},
      'actor_space_id': space,
      'viewer_profile_id': 'profile',
    },
    'surface': 'day_of',
    'sections': {
      'participant': {
        'readiness': {
          'state': 'ready',
          'ready': [_fact('Mon droit personnel')],
          'actor_interventions': [],
          'waiting': [],
          'blockers': [],
        },
      },
      'organizer': {
        'perspective': 'operator',
        'operational_readiness': {
          'state': 'ready',
          'contributors': [_fact('Autorité opérationnelle')],
        },
      },
    },
    'depths': [
      {
        'kind': 'readiness',
        'territory': territory,
        'label': territory == 'participant' ? _personal : _collective,
        'read_path': '${_root}readiness/',
        if (scoped)
          'scoped_read_path':
              badPath ??
              '${_root}readiness/?territory=$territory'
                  '${space == null ? '' : '&actor_space=$space'}',
      },
    ],
  },
});

MockResponse _readiness(String territory, {String? space}) => _response({
  'territory': territory,
  'actor_space_id': space,
  'perspective': territory == 'participant' ? 'participant' : 'operator',
  'state': 'ready',
  'contributors': [
    _fact(
      territory == 'participant'
          ? 'Mon droit personnel'
          : 'Autorité opérationnelle',
    ),
  ],
});

Future<ActorContextController> _actor({bool asSpace = false}) async {
  final context = await ActorContextController.restore(
    profileId: 'profile',
    store: _Store(),
  );
  if (asSpace) {
    await context.selectSpace(SpaceActorIdentity(id: _space, slug: 'espace'));
  }
  addTearDown(context.dispose);
  return context;
}

AppRuntime _runtime(MockClient transport, ActorContextController actor) {
  final tokens = MemoryTokenStore(session: _session);
  final api = MakoloApiClient(
    baseUri: Uri.parse('https://makolo.invalid/'),
    tokenStore: tokens,
    dio: transport.dio,
  );
  addTearDown(api.close);
  return AppRuntime(
    tokens: tokens,
    session: _session,
    recovery: SessionRecoveryController(),
    api: api,
    actorContext: actor,
  );
}

Widget _app(AppRuntime runtime, {String? space}) => MaterialApp(
  home: OccurrenceOwnerDepthScreen(
    runtime: runtime,
    occurrenceId: 'occurrence',
    kind: 'readiness',
    actorSpaceId: space,
  ),
);

void main() {
  for (final scoped in [false, true]) {
    testWidgets('participant cumulant les rôles, serveur scoped=$scoped', (
      tester,
    ) async {
      var reads = 0;
      final runtime = _runtime(
        MockClient((request) async {
          if (request.url.path.endsWith('/day-of/')) {
            return _catalog(scoped: scoped);
          }
          reads++;
          expect(request.url.queryParameters, {'territory': 'participant'});
          return _readiness('participant');
        }),
        await _actor(),
      );
      await tester.pumpWidget(_app(runtime));
      await tester.pumpAndSettle();
      expect(find.text(_personal), findsOneWidget);
      expect(find.text('Mon droit personnel'), findsOneWidget);
      expect(find.text('Condition remplie'), findsOneWidget);
      expect(find.textContaining('technical_reason'), findsNothing);
      expect(find.textContaining('operations.checkpoint'), findsNothing);
      expect(find.text('Autorité opérationnelle'), findsNothing);
      expect(reads, scoped ? 1 : 0);
    });
  }

  testWidgets('ancien serveur collectif: aucun appel readiness non scoped', (
    tester,
  ) async {
    var reads = 0;
    final runtime = _runtime(
      MockClient((request) async {
        if (request.url.path.endsWith('/day-of/')) {
          return _catalog(space: _space, scoped: false);
        }
        reads++;
        return _readiness('participant');
      }),
      await _actor(asSpace: true),
    );
    await tester.pumpWidget(_app(runtime, space: _space));
    await tester.pumpAndSettle();
    expect(reads, 0);
    expect(find.textContaining('ne peut pas être vérifiée'), findsOneWidget);
    expect(find.text('Mon droit personnel'), findsNothing);
    expect(find.text('Autorité opérationnelle'), findsNothing);
  });

  testWidgets('Space scoped puis révocation owner 404', (tester) async {
    var revoked = false;
    final runtime = _runtime(
      MockClient((request) async {
        if (request.url.path.endsWith('/day-of/')) {
          expect(request.url.queryParameters, {'actor_space': _space});
          return _catalog(space: _space, territory: 'organizer');
        }
        expect(request.url.queryParameters, {
          'territory': 'organizer',
          'actor_space': _space,
        });
        return revoked
            ? _response({}, 404)
            : _readiness('organizer', space: _space);
      }),
      await _actor(asSpace: true),
    );
    await tester.pumpWidget(_app(runtime, space: _space));
    await tester.pumpAndSettle();
    expect(find.text(_collective), findsOneWidget);
    expect(find.text('Autorité opérationnelle'), findsOneWidget);
    expect(find.text('Mon droit personnel'), findsNothing);
    revoked = true;
    await tester.tap(find.byTooltip('Actualiser et vérifier les mandats'));
    await tester.pumpAndSettle();
    expect(find.text('Autorité opérationnelle'), findsNothing);
    expect(find.textContaining('mandat a été retiré'), findsOneWidget);
  });

  testWidgets('lien scope divergent: aucun deuxième appel', (tester) async {
    var reads = 0;
    final runtime = _runtime(
      MockClient((request) async {
        if (request.url.path.endsWith('/day-of/')) {
          return _catalog(badPath: '${_root}readiness/?territory=organizer');
        }
        reads++;
        return _readiness('organizer');
      }),
      await _actor(),
    );
    await tester.pumpWidget(_app(runtime));
    await tester.pumpAndSettle();
    expect(reads, 0);
    expect(find.text('Vérifier à nouveau'), findsOneWidget);
  });

  testWidgets('réponse territoire ou Space incorrect: ne pas afficher', (
    tester,
  ) async {
    final runtime = _runtime(
      MockClient((request) async {
        if (request.url.path.endsWith('/day-of/')) {
          return _catalog(space: _space, territory: 'organizer');
        }
        return _readiness('organizer', space: 'other');
      }),
      await _actor(asSpace: true),
    );
    await tester.pumpWidget(_app(runtime, space: _space));
    await tester.pumpAndSettle();
    expect(find.text('Vérifier à nouveau'), findsOneWidget);
    expect(find.text('Autorité opérationnelle'), findsNothing);
  });

  testWidgets('changement acteur pendant lecture scoped tardive', (
    tester,
  ) async {
    final actor = await _actor(asSpace: true);
    final late = Completer<MockResponse>();
    final runtime = _runtime(
      MockClient((request) async {
        if (request.url.path.endsWith('/day-of/')) {
          return _catalog(space: _space, territory: 'organizer');
        }
        return late.future;
      }),
      actor,
    );
    await tester.pumpWidget(_app(runtime, space: _space));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    await actor.selectPersonal();
    late.complete(_readiness('organizer', space: _space));
    await tester.pumpAndSettle();
    expect(find.text('Autorité opérationnelle'), findsNothing);
    expect(find.textContaining('mandat a été retiré'), findsOneWidget);
  });
}
