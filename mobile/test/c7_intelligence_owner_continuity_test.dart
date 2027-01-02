import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/interoperability/intelligence_connection_controls.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/network/api_error.dart';

import 'dio_testing.dart';
import 'fakes.dart';

Map<String, Object?> offer(String code) => {
  'code': code,
  'label': code == 'tavily' ? 'Ancien propriétaire' : 'Nouveau propriétaire',
  'description': 'Fournisseur de test',
  'capabilities': ['web_research'],
  'requires_model': false,
  'can_connect': true,
};

void main() {
  testWidgets('catalog from previous owner cannot replace a newer catalog', (
    tester,
  ) async {
    final previous = Completer<MockResponse>();
    final sent = <String>[];
    final client = MockClient((request) async {
      sent.add(request.url.path);
      if (request.url.path == '/api/v1/me/intelligence/connections/') {
        return previous.future;
      }
      return MockResponse(
        jsonEncode({
          'offers': [offer('exa')],
        }),
        200,
      );
    });
    final session = const AuthSession(
      accessToken: 'token',
      refreshToken: 'refresh',
      profileId: 'p1',
    );
    final tokens = MemoryTokenStore(session: session);
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      dio: client.dio,
      tokenStore: tokens,
    );
    addTearDown(api.close);
    final runtime = AppRuntime(
      tokens: tokens,
      session: session,
      recovery: SessionRecoveryController(),
      api: api,
    );
    Widget screen(String path) => MaterialApp(
      home: Scaffold(
        body: IntelligenceConnectionControls(
          runtime: runtime,
          path: path,
          connections: const [],
          onChanged: () async {},
        ),
      ),
    );

    await tester.pumpWidget(screen('api/v1/me/intelligence/connections/'));
    await tester.pump();
    await tester.pumpWidget(
      screen('api/v1/organizations/workspaces/new/intelligence/connections/'),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.text('Nouveau propriétaire'), findsOneWidget);
    previous.complete(
      MockResponse(
        jsonEncode({
          'offers': [offer('tavily')],
        }),
        200,
      ),
    );
    await tester.pump(const Duration(milliseconds: 150));
    expect(find.text('Ancien propriétaire'), findsNothing);
    expect(find.text('Nouveau propriétaire'), findsOneWidget);
    expect(sent, contains('/api/v1/me/intelligence/connections/'));
    expect(
      sent,
      contains(
        '/api/v1/organizations/workspaces/new/intelligence/connections/',
      ),
    );
  });

  testWidgets(
    'owner scope change while consent dialog is open never sends key',
    (tester) async {
      await tester.binding.setSurfaceSize(const Size(800, 1000));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      var posted = false;
      final client = MockClient((request) async {
        if (request.data != null) {
          posted = true;
          return const MockResponse('{}', 201);
        }
        return MockResponse(
          jsonEncode({
            'offers': [offer('tavily')],
          }),
          200,
        );
      });
      final session = const AuthSession(
        accessToken: 'token',
        refreshToken: 'refresh',
        profileId: 'p1',
      );
      final tokens = MemoryTokenStore(session: session);
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        dio: client.dio,
        tokenStore: tokens,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        api: api,
      );
      final currentPath = ValueNotifier<String>(
        'api/v1/me/intelligence/connections/',
      );
      addTearDown(currentPath.dispose);
      await tester.pumpWidget(
        MaterialApp(
          home: ValueListenableBuilder<String>(
            valueListenable: currentPath,
            builder: (context, path, _) => Scaffold(
              body: IntelligenceConnectionControls(
                runtime: runtime,
                path: path,
                connections: const [],
                onChanged: () async {},
              ),
            ),
          ),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 150));
      await tester.tap(find.text('Ancien propriétaire'));
      await tester.pumpAndSettle();
      final detail = find.byKey(const Key('connection-n3'));
      expect(detail, findsOneWidget);
      expect(find.text('Relier ce service'), findsOneWidget);
      final fields = find.descendant(
        of: detail,
        matching: find.byType(TextField),
      );
      expect(fields, findsNWidgets(2));
      final secret = tester.widget<TextField>(fields.last).controller!;
      await tester.enterText(fields.last, 'SYNTHETIC-OLD-OWNER');
      await tester.pumpAndSettle();
      final consent = find.byType(CheckboxListTile);
      await tester.ensureVisible(consent);
      await tester.pumpAndSettle();
      expect(consent.hitTestable(), findsOneWidget);
      await tester.tap(consent);
      await tester.pump();
      expect(tester.widget<CheckboxListTile>(consent).value, isTrue);
      expect(secret.text, 'SYNTHETIC-OLD-OWNER');
      currentPath.value =
          'api/v1/organizations/workspaces/new/intelligence/connections/';
      await tester.pump();
      await tester.pumpAndSettle();
      expect(secret.text, isEmpty);
      expect(find.byType(TextFormField), findsNothing);
      expect(find.widgetWithText(FilledButton, 'Connecter'), findsNothing);
      expect(find.textContaining('Le contexte a changé'), findsOneWidget);
      expect(posted, false);
      expect(find.widgetWithText(Text, 'SYNTHETIC-OLD-OWNER'), findsNothing);
    },
  );
  testWidgets(
    'replacement login of same Profile clears transient key before submit',
    (tester) async {
      await tester.binding.setSurfaceSize(const Size(800, 1000));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      var posts = 0;
      final original = const AuthSession(
        accessToken: 'token',
        refreshToken: 'refresh',
        profileId: 'p1',
        localSessionId: 'one',
      );
      final tokens = MemoryTokenStore(session: original);
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.method != 'GET') {
            posts++;
            throw StateError('Former form must not transmit');
          }
          return MockResponse(
            jsonEncode({
              'offers': [offer('tavily')],
            }),
            200,
          );
        }).dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: original,
        recovery: SessionRecoveryController(),
        api: api,
      );
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: IntelligenceConnectionControls(
              runtime: runtime,
              path: 'api/v1/me/intelligence/connections/',
              connections: const [],
              onChanged: () async {},
            ),
          ),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 150));
      await tester.tap(find.text('Ancien propriétaire'));
      await tester.pumpAndSettle();
      final detail = find.byKey(const Key('connection-n3'));
      final fields = find.descendant(
        of: detail,
        matching: find.byType(TextField),
      );
      final secret = tester.widget<TextField>(fields.last).controller!;
      await tester.enterText(fields.last, 'SYNTHETIC-SESSION-KEY');
      await tester.pumpAndSettle();
      final consent = find.byType(CheckboxListTile);
      await tester.ensureVisible(consent);
      await tester.pumpAndSettle();
      expect(consent.hitTestable(), findsOneWidget);
      await tester.tap(consent);
      await tester.pump();
      expect(tester.widget<CheckboxListTile>(consent).value, isTrue);
      tokens.session = original.copyWith(localSessionId: 'two');
      final connect = find.widgetWithText(FilledButton, 'Connecter');
      await tester.ensureVisible(connect);
      await tester.pumpAndSettle();
      expect(connect.hitTestable(), findsOneWidget);
      await tester.tap(connect);
      await tester.pumpAndSettle();
      expect(posts, 0);
      expect(secret.text, isEmpty);
      expect(find.textContaining('Le contexte a changé'), findsOneWidget);
      expect(find.widgetWithText(FilledButton, 'Connecter'), findsNothing);
    },
  );

  test('DELETE bound to original session refuses replacement login', () async {
    final original = const AuthSession(
      accessToken: 'token',
      refreshToken: 'refresh',
      profileId: 'p1',
      localSessionId: 'one',
    );
    final tokens = MemoryTokenStore(
      session: original.copyWith(localSessionId: 'two'),
    );
    var dispatched = 0;
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        dispatched++;
        return const MockResponse('{}', 200);
      }).dio,
    );
    addTearDown(api.close);
    await expectLater(
      api.deleteForSession(
        'api/v1/me/intelligence/connections/test/',
        expectedSession: original,
      ),
      throwsA(isA<MakoloRequestCancelled>()),
    );
    expect(dispatched, 0);
  });
}
