import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/space/space_request_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

final _actor = SpaceActorContext(
  space: SpaceActorIdentity(id: 'space-a', slug: 'atelier'),
);
const _session = AuthSession(
  accessToken: 'a',
  refreshToken: 'r',
  profileId: 'profile-a',
  localSessionId: 'one',
);

class _ActorStore implements ActorContextStore {
  @override
  Future<ActorContext> readActorContext(String profileId) async => _actor;
  @override
  Future<void> writeActorContext(
    String profileId,
    ActorContext context,
  ) async {}
  @override
  Future<void> removeActorContext(String profileId) async {}
}

MockResponse _owner(
  String id, {
  String status = 'pending',
  bool decide = true,
  String message = 'Message établi',
  bool ack = false,
  String responsibility = 'all',
}) => MockResponse(
  jsonEncode({
    'space': {'id': 'space-a', 'slug': 'atelier', 'name': 'Atelier'},
    'responsibility': responsibility,
    'request': {
      'id': id,
      'status': status,
      'purpose': 'registration',
      'purpose_label': 'Inscription',
      'message': message,
      'submitted_at': '2026-12-30T12:00:00Z',
      'expires_at': null,
      'activity': {'id': 'activity-$id', 'title': 'Activité $id'},
    },
    'capabilities': {'decide': decide},
    if (ack) 'confirmed_by_owner': true,
  }),
  200,
);

class _Fixture {
  _Fixture() : tokens = MemoryTokenStore(session: _session);
  final MemoryTokenStore tokens;
  final calls = <MockRequest>[];
  late final AppRuntime runtime;
  int get posts => calls.where((r) => r.method == 'POST').length;
  int get gets => calls.where((r) => r.method == 'GET').length;

  Future<void> prepare(
    Future<MockResponse> Function(MockRequest) handler,
  ) async {
    final actor = await ActorContextController.restore(
      profileId: 'profile-a',
      store: _ActorStore(),
    );
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((r) async {
        calls.add(r);
        return handler(r);
      }).dio,
    );
    runtime = AppRuntime(
      tokens: tokens,
      session: _session,
      recovery: SessionRecoveryController(),
      actorContext: actor,
      api: api,
    );
  }
}

String _id(MockRequest request) =>
    request.url.pathSegments.where((s) => s.isNotEmpty).last;
bool _shown(String value) => find.text(value).evaluate().isNotEmpty;

Future<void> _until(WidgetTester tester, bool Function() condition) async {
  for (var frame = 0; frame < 120; frame++) {
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 10)),
    );
    await tester.pump(const Duration(milliseconds: 25));
    if (condition()) return;
  }
  expect(condition(), isTrue, reason: 'Expected owner result did not arrive');
}

Future<void> _mount(WidgetTester tester, _Fixture f, String id) async {
  await tester.pumpWidget(
    MaterialApp(
      theme: buildMakoloLightTheme(),
      home: SpaceRequestScreen(
        runtime: f.runtime,
        actor: _actor,
        requestId: id,
      ),
    ),
  );
  await _until(tester, () => _shown('Activité $id'));
}

Future<void> _openConfirm(WidgetTester tester) async {
  final approve = find.text('Approuver');
  await tester.ensureVisible(approve);
  await tester.tap(approve);
  await _until(tester, () => _shown('Confirmer votre décision'));
  await tester.pumpAndSettle();
}

Future<void> _confirm(WidgetTester tester) async {
  await tester.tap(find.text('Confirmer').last);
  await tester.pump();
}

void main() {
  testWidgets('confirmation of first JourneyRequest cannot decide the second', (
    tester,
  ) async {
    final f = _Fixture();
    await f.prepare((request) async {
      if (request.method == 'POST') {
        throw StateError('Old confirmation dispatched');
      }
      return _owner(_id(request));
    });
    addTearDown(f.runtime.close);
    await _mount(tester, f, 'first');
    await _openConfirm(tester);
    await _mount(tester, f, 'second');
    expect(find.text('Confirmer votre décision'), findsOneWidget);
    await _confirm(tester);
    await tester.pumpAndSettle();
    expect(f.posts, 0);
    expect(find.text('Activité second'), findsOneWidget);
  });

  testWidgets('replacement login of same Profile cannot decide old request', (
    tester,
  ) async {
    final f = _Fixture();
    await f.prepare((request) async {
      if (request.method == 'POST') {
        throw StateError('Old confirmation dispatched');
      }
      return _owner(_id(request));
    });
    addTearDown(f.runtime.close);
    await _mount(tester, f, 'first');
    await _openConfirm(tester);
    f.tokens.session = _session.copyWith(localSessionId: 'two');
    await _confirm(tester);
    await _until(
      tester,
      () => _shown('Votre session a changé. Rouvrez cette demande.'),
    );
    expect(f.posts, 0);
    expect(find.text('Activité first'), findsNothing);
  });

  for (final changed in ['authority', 'message']) {
    testWidgets('fresh preflight blocks stale reviewed $changed', (
      tester,
    ) async {
      final f = _Fixture();
      var reads = 0;
      await f.prepare((request) async {
        if (request.method == 'POST') {
          throw StateError('Decision must not dispatch');
        }
        reads++;
        if (reads == 1) return _owner('first');
        return changed == 'authority'
            ? _owner('first', decide: false)
            : _owner('first', message: 'Message révisé');
      });
      addTearDown(f.runtime.close);
      await _mount(tester, f, 'first');
      await _openConfirm(tester);
      await _confirm(tester);
      await _until(
        tester,
        () => _shown(
          'La demande ou vos possibilités d’action ont changé. Examinez-la avant de décider.',
        ),
      );
      expect(f.posts, 0);
      expect(reads, 2);
      if (changed == 'authority') {
        expect(find.text('Approuver'), findsNothing);
      } else {
        expect(find.text('Message révisé'), findsOneWidget);
      }
    });
  }

  testWidgets(
    'ACK with different responsibility is uncertain, never successful',
    (tester) async {
      final f = _Fixture();
      await f.prepare((request) async {
        if (request.method == 'POST') {
          return _owner(
            'first',
            status: 'approved',
            decide: false,
            ack: true,
            responsibility: 'different-mandate',
          );
        }
        return _owner('first');
      });
      addTearDown(f.runtime.close);
      await _mount(tester, f, 'first');
      await _openConfirm(tester);
      await _confirm(tester);
      await _until(
        tester,
        () => _shown(
          'Impossible de vérifier la décision. Actualisez la demande avant de réessayer.',
        ),
      );
      expect(f.posts, 1);
      expect(f.gets, 2);
      expect(find.text('Décision confirmée.'), findsNothing);
      expect(find.text('Approuver'), findsNothing);
    },
  );

  testWidgets('exact ACK and owner reread confirm once; owner path unchanged', (
    tester,
  ) async {
    final f = _Fixture();
    var reads = 0;
    await f.prepare((request) async {
      expect(
        request.url.path,
        '/api/v1/organizations/workspaces/atelier/requests/first/',
      );
      if (request.method == 'POST') {
        expect(jsonDecode(request.body), {'decision': 'approve'});
        return _owner('first', status: 'approved', decide: false, ack: true);
      }
      reads++;
      return reads < 3
          ? _owner('first')
          : _owner('first', status: 'approved', decide: false);
    });
    addTearDown(f.runtime.close);
    await _mount(tester, f, 'first');
    await _openConfirm(tester);
    await _confirm(tester);
    await _until(tester, () => _shown('Décision confirmée.'));
    expect(f.posts, 1);
    expect(reads, 3);
    expect(find.text('Approuvée'), findsOneWidget);
    expect(find.text('Approuver'), findsNothing);
  });

  testWidgets('discordant post-ACK reread never enables duplicate decision', (
    tester,
  ) async {
    final f = _Fixture();
    await f.prepare((request) async {
      if (request.method == 'POST') {
        return _owner('first', status: 'approved', decide: false, ack: true);
      }
      return _owner('first');
    });
    addTearDown(f.runtime.close);
    await _mount(tester, f, 'first');
    await _openConfirm(tester);
    await _confirm(tester);
    await _until(
      tester,
      () => _shown(
        'Le propriétaire a répondu, mais l’état actualisé ne concorde pas. Actualisez avant toute nouvelle action.',
      ),
    );
    expect(f.posts, 1);
    expect(f.gets, 3);
    expect(find.text('Décision confirmée.'), findsNothing);
    expect(find.text('Approuver'), findsNothing);
  });

  testWidgets('late post-ACK read cannot notify another request', (
    tester,
  ) async {
    final f = _Fixture();
    final late = Completer<MockResponse>();
    var firstReads = 0;
    await f.prepare((request) async {
      final id = _id(request);
      if (request.method == 'POST') {
        return _owner(id, status: 'approved', decide: false, ack: true);
      }
      if (id == 'first' && ++firstReads == 3) return late.future;
      return _owner(id);
    });
    addTearDown(f.runtime.close);
    await _mount(tester, f, 'first');
    await _openConfirm(tester);
    await _confirm(tester);
    await _until(tester, () => firstReads == 3);
    await _mount(tester, f, 'second');
    late.complete(_owner('first', status: 'approved', decide: false));
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 50)),
    );
    await tester.pumpAndSettle();
    expect(f.posts, 1);
    expect(find.text('Activité second'), findsOneWidget);
    expect(find.text('Décision confirmée.'), findsNothing);
    expect(find.text('Activité first'), findsNothing);
  });
}
