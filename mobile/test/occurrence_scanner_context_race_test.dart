import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/occurrence/occurrence_scanner_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/platform/scanner/code_scanner.dart';

import 'dio_testing.dart';
import 'fakes.dart';

MockResponse scannerContext(String occurrence) => MockResponse(
  jsonEncode({
    'data': {
      'identity': {'id': occurrence},
      'occurrence': {'label': occurrence},
      'capabilities': ['scan'],
      'links': {'scan': '/api/v1/scanner/occurrences/$occurrence/control/'},
    },
  }),
  200,
);

void main() {
  AppRuntime scannerRuntime(MockHandler handler) {
    const session = AuthSession(
      accessToken: 'access',
      refreshToken: 'refresh',
      profileId: 'scanner-profile',
    );
    final tokens = MemoryTokenStore(session: session);
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient(handler).dio,
    );
    addTearDown(api.close);
    return AppRuntime(
      tokens: tokens,
      session: session,
      api: api,
      recovery: SessionRecoveryController(),
    );
  }

  Widget scanner(
    AppRuntime runtime, {
    Key? key,
    Widget Function(ValueChanged<ScannedCode>)? cameraBuilder,
  }) => MaterialApp(
    home: OccurrenceScannerScreen(
      key: key,
      runtime: runtime,
      occurrenceId: 'occ-1',
      cameraBuilder: cameraBuilder,
    ),
  );

  Future<void> manual(WidgetTester tester) async {
    final field = find.byType(TextField);
    await tester.ensureVisible(field);
    await tester.enterText(field, 'synthetic-code');
    await tester.ensureVisible(find.text('Contrôler ce code'));
    await tester.tap(find.text('Contrôler ce code'));
    // The action has an indeterminate progress indicator while the dialog
    // awaits a decision; only advance the finite entrance transition.
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Confirmer le contrôle'), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, 'Contrôler'));
    await tester.pump();
  }

  const accepted = MockResponse(
    '{"accepted":true,"result":"accepted","message":"Accès accepté.","controlled_at":"2026-12-31T10:00:00Z"}',
    200,
  );

  testWidgets(
    'manual confirmation and known validation refusal differ from uncertainty',
    (tester) async {
      var posts = 0;
      final runtime = scannerRuntime((request) async {
        if (request.url.path.endsWith('/context/')) {
          return scannerContext('occ-1');
        }
        posts++;
        return const MockResponse('{"detail":"Code invalide"}', 400);
      });
      await tester.pumpWidget(scanner(runtime));
      await tester.pumpAndSettle();
      await manual(tester);
      await tester.pumpAndSettle();
      expect(posts, 1);
      expect(find.textContaining('Code refusé'), findsOneWidget);
      expect(find.text('Contrôle précédent vérifié : reprendre'), findsNothing);
    },
  );

  testWidgets('failed precheck is not a refused code or dispatched scan', (
    tester,
  ) async {
    var reads = 0;
    var posts = 0;
    final runtime = scannerRuntime((request) async {
      if (request.url.path.endsWith('/context/')) {
        return ++reads == 1
            ? scannerContext('occ-1')
            : const MockResponse('{"detail":"Indisponible"}', 503);
      }
      posts++;
      return accepted;
    });
    await tester.pumpWidget(scanner(runtime));
    await tester.pumpAndSettle();
    await manual(tester);
    await tester.pumpAndSettle();
    expect(posts, 0);
    expect(find.textContaining('Contrôle non envoyé'), findsOneWidget);
    expect(find.textContaining('Code refusé'), findsNothing);
    expect(find.text('Contrôle précédent vérifié : reprendre'), findsNothing);
  });

  testWidgets(
    'explicit camera gesture dispatches one owner control without manual modal',
    (tester) async {
      var posts = 0;
      final runtime = scannerRuntime((request) async {
        if (request.url.path.endsWith('/context/')) {
          return scannerContext('occ-1');
        }
        posts++;
        return accepted;
      });
      await tester.pumpWidget(
        scanner(
          runtime,
          cameraBuilder: (onCode) => TextButton(
            onPressed: () {
              onCode(const ScannedCode(value: 'synthetic-camera'));
              onCode(const ScannedCode(value: 'synthetic-camera'));
            },
            child: const Text('Émettre une lecture synthétique'),
          ),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.text('Scanner un QR'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Émettre une lecture synthétique'));
      await tester.pumpAndSettle();
      expect(posts, 1);
      expect(find.text('Confirmer le contrôle'), findsNothing);
      expect(find.text('Accès accepté.'), findsOneWidget);
    },
  );

  testWidgets(
    'uncertain result survives authorization refresh and route recreation',
    (tester) async {
      var posts = 0;
      final runtime = scannerRuntime((request) async {
        if (request.url.path.endsWith('/context/')) {
          return scannerContext('occ-1');
        }
        posts++;
        return const MockResponse('{"detail":"Indisponible"}', 503);
      });
      await tester.pumpWidget(scanner(runtime, key: const ValueKey('first')));
      await tester.pumpAndSettle();
      await manual(tester);
      await tester.pumpAndSettle();
      expect(posts, 1);
      expect(find.textContaining('Contrôle non confirmé'), findsWidgets);
      await tester.tap(find.byTooltip('Vérifier les autorisations'));
      await tester.pumpAndSettle();
      expect(
        find.text('Contrôle précédent vérifié : reprendre'),
        findsOneWidget,
      );
      await tester.pumpWidget(
        scanner(runtime, key: const ValueKey('reopened')),
      );
      await tester.pumpAndSettle();
      expect(
        find.text('Contrôle précédent vérifié : reprendre'),
        findsOneWidget,
      );
      expect(tester.widget<TextField>(find.byType(TextField)).enabled, isFalse);
      await tester.ensureVisible(
        find.text('Contrôle précédent vérifié : reprendre'),
      );
      await tester.tap(find.text('Contrôle précédent vérifié : reprendre'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Reprendre les contrôles'));
      await tester.pumpAndSettle();
      expect(find.text('Contrôle précédent vérifié : reprendre'), findsNothing);
      expect(posts, 1);
    },
  );

  testWidgets(
    'pause during dispatched POST preserves review hold even after late result',
    (tester) async {
      final pending = Completer<MockResponse>();
      var posts = 0;
      final runtime = scannerRuntime((request) async {
        if (request.url.path.endsWith('/context/')) {
          return scannerContext('occ-1');
        }
        posts++;
        return pending.future;
      });
      await tester.pumpWidget(scanner(runtime));
      await tester.pumpAndSettle();
      await manual(tester);
      await tester.pump(const Duration(milliseconds: 200));
      expect(posts, 1);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
      await tester.pump();
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pump();
      pending.complete(accepted);
      await tester.pumpAndSettle();
      expect(posts, 1);
      expect(find.text('Accès accepté.'), findsNothing);
      expect(
        find.text('Contrôle précédent vérifié : reprendre'),
        findsOneWidget,
      );
    },
  );

  testWidgets(
    'changing occurrence cancels a delayed pre-scan authority check',
    (tester) async {
      final delayed = Completer<MockResponse>();
      var reads = 0;
      var posts = 0;
      final transport = MockClient((request) async {
        if (request.url.path.endsWith('/control/')) {
          posts++;
          return const MockResponse(
            '{"accepted":true,"message":"Accès accepté."}',
            200,
          );
        }
        if (request.url.path.contains('/old/')) {
          reads++;
          if (reads == 2) return delayed.future;
          return scannerContext('old');
        }
        return scannerContext('new');
      });
      const session = AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'scanner-profile',
      );
      final tokens = MemoryTokenStore(session: session);
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: transport.dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        api: api,
        recovery: SessionRecoveryController(),
      );
      Widget app(String occurrence) => MaterialApp(
        home: OccurrenceScannerScreen(
          runtime: runtime,
          occurrenceId: occurrence,
        ),
      );
      await tester.pumpWidget(app('old'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), 'synthetic-code');
      await tester.ensureVisible(find.text('Contrôler ce code'));
      await tester.tap(find.text('Contrôler ce code'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));
      expect(find.text('Confirmer le contrôle'), findsOneWidget);
      await tester.tap(find.widgetWithText(FilledButton, 'Contrôler'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 200));
      expect(reads, 2);
      expect(posts, 0);

      await tester.pumpWidget(app('new'));
      await tester.pump();
      delayed.complete(scannerContext('old'));
      await tester.pumpAndSettle();

      expect(posts, 0);
      expect(find.text('new'), findsOneWidget);
      expect(find.text('Accès accepté.'), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );
}
