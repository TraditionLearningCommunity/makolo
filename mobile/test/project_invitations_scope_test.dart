import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/continuity/project_invitations_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

Map<String, dynamic> _invitation(String id, String project, String title) => {
  'id': id,
  'project_id': project,
  'project_title': title,
  'invited_by': 'Une personne test',
  'role': 'Collaborateur',
};
MockResponse _list(List<Map<String, dynamic>> rows) =>
    MockResponse(jsonEncode({'results': rows}), 200);

MockResponse _ack(String invitation, String? project, {required bool accept}) =>
    MockResponse(
      jsonEncode({
        'id': invitation,
        'project_id': project,
        'status': accept ? 'accepted' : 'declined',
      }),
      200,
    );

class _Fixture {
  _Fixture(
    String profile,
    String lineage,
    Future<MockResponse> Function(MockRequest) handle,
  ) : session = AuthSession(
        accessToken: 'access-$profile-$lineage',
        refreshToken: 'refresh-$profile-$lineage',
        profileId: profile,
        localSessionId: lineage,
      ) {
    tokens = MemoryTokenStore(session: session);
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        calls.add(request);
        return handle(request);
      }).dio,
    );
    runtime = AppRuntime(
      tokens: tokens,
      session: session,
      recovery: SessionRecoveryController(),
      api: api,
    );
  }
  final AuthSession session;
  late final MemoryTokenStore tokens;
  late final AppRuntime runtime;
  final calls = <MockRequest>[];
  int get posts => calls.where((request) => request.method == 'POST').length;
  int get gets => calls.where((request) => request.method == 'GET').length;
}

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

bool _shown(String label) => find.text(label).evaluate().isNotEmpty;

Future<void> _mount(
  WidgetTester tester,
  _Fixture fixture,
  ValueChanged<String> open,
) async {
  await tester.pumpWidget(
    MaterialApp(
      home: ProjectInvitationsScreen(
        runtime: fixture.runtime,
        onOpenProject: open,
      ),
    ),
  );
  await tester.pump();
}

void main() {
  testWidgets(
    'late inbox from previous Profile never becomes a current invitation',
    (tester) async {
      final pending = Completer<MockResponse>();
      final a = _Fixture('a', 'one', (_) => pending.future);
      final b = _Fixture('b', 'two', (request) async {
        if (request.method == 'GET') {
          return _list([_invitation('invite-b', 'project-b', 'Projet B')]);
        }
        return _ack('invite-b', 'project-b', accept: true);
      });
      final opened = <String>[];
      await _mount(tester, a, opened.add);
      await _until(tester, () => a.gets == 1);
      await _mount(tester, b, opened.add);
      await _until(tester, () => _shown('Projet B'));
      pending.complete(
        _list([_invitation('invite-a', 'project-a', 'Projet A')]),
      );
      await _until(tester, () => a.gets == 1 && _shown('Projet B'));
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 40)),
      );
      await tester.pump();
      expect(find.text('Projet A'), findsNothing);
      expect(a.posts, 0);
      expect(opened, isEmpty);
    },
  );

  testWidgets(
    'same Profile with a new login cannot use the old invitation decision',
    (tester) async {
      final f = _Fixture('a', 'one', (request) async {
        if (request.method == 'GET') {
          return _list([_invitation('invite-a', 'project-a', 'Projet A')]);
        }
        return _ack('invite-a', 'project-a', accept: true);
      });
      final opened = <String>[];
      await _mount(tester, f, opened.add);
      await _until(tester, () => _shown('Projet A'));
      await f.tokens.writeSession(
        f.session.copyWith(localSessionId: 'new-login'),
      );
      await tester.tap(find.text('Accepter'));
      await _until(
        tester,
        () => _shown('Reconnectez-vous pour consulter vos invitations.'),
      );
      expect(f.posts, 0);
      expect(find.text('Projet A'), findsNothing);
      expect(opened, isEmpty);
    },
  );

  testWidgets(
    'discordant receipt cannot navigate and owner is re-read without replay',
    (tester) async {
      final retry = Completer<MockResponse>();
      var gets = 0;
      final f = _Fixture('a', 'one', (request) async {
        if (request.method == 'GET') {
          gets++;
          if (gets == 1) {
            return _list([_invitation('invite-a', 'project-a', 'Projet A')]);
          }
          return retry.future;
        }
        expect(jsonDecode(request.body), {'action': 'accept'});
        return _ack('invite-a', 'unrelated-project', accept: true);
      });
      final opened = <String>[];
      await _mount(tester, f, opened.add);
      await _until(tester, () => _shown('Projet A'));
      await tester.tap(find.text('Accepter'));
      await _until(tester, () => f.gets == 2);
      expect(opened, isEmpty);
      expect(f.posts, 1);
      final disabled = tester.widget<FilledButton>(
        find.widgetWithText(FilledButton, 'Accepter'),
      );
      expect(disabled.onPressed, isNull);
      retry.complete(_list([_invitation('invite-a', 'project-a', 'Projet A')]));
      await _until(
        tester,
        () =>
            tester
                .widget<FilledButton>(
                  find.widgetWithText(FilledButton, 'Accepter'),
                )
                .onPressed !=
            null,
      );
      expect(f.posts, 1);
      expect(opened, isEmpty);
    },
  );

  testWidgets(
    'decline waits for exact receipt and subsequent owner observation',
    (tester) async {
      final next = Completer<MockResponse>();
      var gets = 0;
      final f = _Fixture('a', 'one', (request) async {
        if (request.method == 'GET') {
          gets++;
          if (gets == 1) {
            return _list([_invitation('invite-a', 'project-a', 'Projet A')]);
          }
          if (gets == 2) return next.future;
          return const MockResponse('{"detail":"unavailable"}', 503);
        }
        expect(jsonDecode(request.body), {'action': 'decline'});
        return _ack('invite-a', null, accept: false);
      });
      final opened = <String>[];
      await _mount(tester, f, opened.add);
      await _until(tester, () => _shown('Projet A'));
      await tester.tap(find.text('Décliner'));
      await _until(tester, () => f.gets == 2);
      expect(find.text('Projet A'), findsNothing);
      expect(find.text('Aucune invitation en attente.'), findsNothing);
      expect(opened, isEmpty);
      next.complete(_list([]));
      await _until(tester, () => _shown('Aucune invitation en attente.'));
      await tester.tap(find.byTooltip('Actualiser les invitations'));
      await _until(
        tester,
        () => _shown('Les invitations ne sont pas actualisées.'),
      );
      expect(find.text('Aucune invitation en attente.'), findsNothing);
      expect(f.posts, 1);
    },
  );

  testWidgets('accepted exact owner receipt opens only the selected project', (
    tester,
  ) async {
    var reads = 0;
    final f = _Fixture('a', 'one', (request) async {
      if (request.method == 'GET') {
        reads++;
        return _list(
          reads == 1 ? [_invitation('invite-a', 'project-a', 'Projet A')] : [],
        );
      }
      expect(
        request.url.path,
        '/api/v1/objectives/projects/invitations/invite-a/respond/',
      );
      expect(jsonDecode(request.body), {'action': 'accept'});
      return _ack('invite-a', 'project-a', accept: true);
    });
    final opened = <String>[];
    await _mount(tester, f, opened.add);
    await _until(tester, () => _shown('Projet A'));
    await tester.tap(find.text('Accepter'));
    await _until(tester, () => opened.isNotEmpty && f.gets == 2);
    expect(opened, ['project-a']);
    expect(f.posts, 1);
  });

  testWidgets(
    'malformed inbox is unavailable and bounded owner list is not exhaustive',
    (tester) async {
      var reads = 0;
      final f = _Fixture('a', 'one', (_) async {
        reads++;
        if (reads == 1) return const MockResponse('{"results":[{}]}', 200);
        return _list(
          List.generate(100, (i) => _invitation('i-$i', 'p-$i', 'Projet $i')),
        );
      });
      await _mount(tester, f, (_) => fail('No acceptance'));
      await _until(tester, () => _shown('Invitations indisponibles.'));
      expect(find.text('Aucune invitation en attente.'), findsNothing);
      await tester.tap(find.text('Réessayer'));
      await _until(
        tester,
        () => _shown(
          'Premières invitations reçues. D’autres peuvent rester à consulter.',
        ),
      );
      expect(f.posts, 0);
    },
  );
}
