import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/continuity/project_invite_sheet.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

const _session = AuthSession(
  accessToken: 'access-a',
  refreshToken: 'refresh-a',
  profileId: 'a',
  localSessionId: 'initial',
);

class _Fixture {
  _Fixture(Future<MockResponse> Function(MockRequest) handle) {
    api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        calls.add(request);
        return handle(request);
      }).dio,
    );
  }
  final tokens = MemoryTokenStore(session: _session);
  late final MakoloApiClient api;
  final revision = ValueNotifier(0);
  final calls = <MockRequest>[];
  bool? result;
  int get posts => calls.where((r) => r.method == 'POST').length;
}

Future<void> _until(WidgetTester tester, bool Function() condition) async {
  for (var frame = 0; frame < 120; frame++) {
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 10)),
    );
    await tester.pump(const Duration(milliseconds: 25));
    if (condition()) return;
  }
  expect(condition(), isTrue, reason: 'Owner result did not arrive');
}

bool _shown(String label) => find.text(label).evaluate().isNotEmpty;

Future<void> _mount(
  WidgetTester tester,
  _Fixture f, {
  String? space = 'atelier',
  List<Map<String, dynamic>> roles = const [
    {'code': 'project-manager'},
  ],
}) async {
  await tester.pumpWidget(
    MaterialApp(
      home: Scaffold(
        body: Builder(
          builder: (context) => TextButton(
            onPressed: () async {
              f.result = await showModalBottomSheet<bool>(
                context: context,
                isScrollControlled: true,
                builder: (_) => ProjectInviteSheet(
                  api: f.api,
                  projectId: 'project-a',
                  spaceSlug: space,
                  roles: roles,
                  candidates: const [
                    {'id': 'local', 'label': 'Local candidate'},
                  ],
                  session: _session,
                  tokens: f.tokens,
                  contextRevision: f.revision,
                  isContextCurrent: () => f.revision.value == 0,
                ),
              );
            },
            child: const Text('Ouvrir invitation'),
          ),
        ),
      ),
    ),
  );
  await tester.tap(find.text('Ouvrir invitation'));
  await tester.pumpAndSettle();
}

MockResponse _ack({String status = 'pending', String role = 'Éditeur'}) =>
    MockResponse(
      jsonEncode({'id': 'invitation-a', 'status': status, 'role': role}),
      201,
    );

void main() {
  testWidgets(
    'owner offered role only, exact scoped receipt and keyboard footer',
    (tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1;
      tester.view.viewInsets = const FakeViewPadding(bottom: 280);
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      addTearDown(tester.view.resetViewInsets);
      final f = _Fixture((request) async {
        if (request.method == 'GET') return MockResponse('{"results":[]}', 200);
        return _ack();
      });
      await _mount(tester, f);
      expect(find.text('Lecteur'), findsNothing);
      await tester.enterText(find.byType(TextField), '@exact');
      await tester.pump();
      expect(
        tester.getBottomRight(find.widgetWithText(FilledButton, 'Inviter')).dy,
        lessThanOrEqualTo(520),
      );
      await tester.tap(find.widgetWithText(FilledButton, 'Inviter'));
      await _until(tester, () => f.result == true);
      expect(f.posts, 1);
      final request = f.calls.singleWhere((r) => r.method == 'POST');
      expect(
        request.url.path,
        '/api/v1/objectives/projects/project-a/invitations/',
      );
      expect(request.url.queryParameters, {
        'context': 'space',
        'space': 'atelier',
      });
      expect(jsonDecode(request.body), {
        'identity': 'exact',
        'role_code': 'project-manager',
      });
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'no offered role cannot dispatch and replaced session cannot borrow login',
    (tester) async {
      final empty = _Fixture((_) async => _ack());
      await _mount(tester, empty, roles: const []);
      await tester.enterText(find.byType(TextField), '@exact');
      await tester.pump();
      expect(
        tester
            .widget<FilledButton>(find.widgetWithText(FilledButton, 'Inviter'))
            .onPressed,
        isNull,
      );
      await tester.tap(find.text('Annuler'));
      await tester.pumpAndSettle();

      final f = _Fixture((_) async => _ack());
      await _mount(tester, f, space: null);
      await tester.enterText(find.byType(TextField), '@exact');
      f.tokens.session = _session.copyWith(localSessionId: 'new-login');
      await tester.pump();
      await tester.tap(find.widgetWithText(FilledButton, 'Inviter'));
      await _until(
        tester,
        () =>
            _shown('Le contexte a changé. Fermez puis reprenez cette action.'),
      );
      expect(f.posts, 0);
      expect(f.result, isNull);
    },
  );

  testWidgets('late search from former scope is hidden and cannot send', (
    tester,
  ) async {
    final answer = Completer<MockResponse>();
    final f = _Fixture((_) => answer.future);
    await _mount(tester, f);
    await tester.enterText(find.byType(TextField), 'Local');
    await tester.pump(const Duration(milliseconds: 350));
    await _until(tester, () => f.calls.any((r) => r.method == 'GET'));
    f.revision.value++;
    await tester.pump();
    await tester.pump();
    answer.complete(
      MockResponse('{"results":[{"id":"late","name":"Ancien résultat"}]}', 200),
    );
    await _until(
      tester,
      () => _shown('Le contexte a changé. Fermez puis reprenez cette action.'),
    );
    expect(find.text('Ancien résultat'), findsNothing);
    expect(find.text('Local candidate'), findsNothing);
    expect(
      tester
          .widget<FilledButton>(find.widgetWithText(FilledButton, 'Inviter'))
          .onPressed,
      isNull,
    );
    expect(f.posts, 0);
  });

  testWidgets('discordant receipt is not success and no automatic replay', (
    tester,
  ) async {
    final f = _Fixture((_) async => _ack(status: 'accepted'));
    await _mount(tester, f, space: null);
    await tester.enterText(find.byType(TextField), '@exact');
    await tester.pump();
    await tester.tap(find.widgetWithText(FilledButton, 'Inviter'));
    await _until(
      tester,
      () => _shown(
        'Invitation non confirmée. Fermez et vérifiez les invitations avant de réessayer.',
      ),
    );
    expect(f.result, isNull);
    expect(f.posts, 1);
    expect(
      tester
          .widget<FilledButton>(find.widgetWithText(FilledButton, 'Inviter'))
          .onPressed,
      isNull,
    );
  });

  testWidgets('owner denial suppresses cached candidates and dispatch', (
    tester,
  ) async {
    final f = _Fixture((_) async => MockResponse('{"detail":"refus"}', 403));
    await _mount(tester, f);
    await tester.enterText(find.byType(TextField), 'Local');
    await tester.pump(const Duration(milliseconds: 350));
    await _until(
      tester,
      () =>
          _shown('Les invitations ne sont plus disponibles dans ce contexte.'),
    );
    expect(find.text('Local candidate'), findsNothing);
    expect(
      tester
          .widget<FilledButton>(find.widgetWithText(FilledButton, 'Inviter'))
          .onPressed,
      isNull,
    );
    expect(f.posts, 0);
  });
}
