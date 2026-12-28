import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/occurrence/occurrence_scanner_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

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
      await tester.ensureVisible(find.text('Vérifier ce code'));
      await tester.tap(find.text('Vérifier ce code'));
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
