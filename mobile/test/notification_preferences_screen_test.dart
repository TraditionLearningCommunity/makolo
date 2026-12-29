import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/settings/notification_preferences_screen.dart';
import 'package:makolo_mobile/notifications/notification_repository.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';
import 'package:makolo_mobile/sync/sync_status.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

void main() {
  PresentationHarness.testWithLocalStorage(
    'offline notification settings show owner snapshot without mutation',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      await tester.runAsync(
        () => store.putProjection(
          kind: NotificationRepository.preferencesProjectionKind,
          schemaVersion: 1,
          payload: {
            'push_notifications': true,
            'email_notifications': true,
            'sms_notifications': false,
            'security_notifications': true,
            'event_notifications': true,
            'service_notifications': false,
            'opportunity_notifications': true,
            'marketing_notifications': false,
            'quiet_hours_enabled': false,
            'quiet_hours_start': null,
            'quiet_hours_end': null,
          },
        ),
      );
      final repository = NotificationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
        sync: null,
      );
      await tester.pumpWidget(
        MaterialApp(
          home: NotificationPreferencesScreen(repository: repository),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Préférences'), findsOneWidget);
      expect(find.text('E-mail'), findsOneWidget);
      expect(
        find.textContaining(
          'Vous pouvez consulter ces réglages, mais pas les modifier',
        ),
        findsOneWidget,
      );
      final email = tester.widget<SwitchListTile>(
        find.widgetWithText(SwitchListTile, 'E-mail'),
      );
      expect(email.value, isTrue);
      expect(email.onChanged, isNull);
      await tester.scrollUntilVisible(find.text('Heures calmes'), 200);
      expect(find.text('Heures calmes'), findsOneWidget);
    },
  );

  testWidgets('offline status blocks owner mutation even with a sync engine', (
    tester,
  ) async {
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    final store = ProfileStore(database, 'profile-a');
    await tester.runAsync(() async {
      await store.putProjection(
        kind: NotificationRepository.preferencesProjectionKind,
        schemaVersion: 1,
        payload: {
          'push_notifications': true,
          'email_notifications': true,
          'quiet_hours_enabled': false,
        },
      );
    });
    final tokens = MemoryTokenStore(
      session: const AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
    );
    final pendingPatch = Completer<MockResponse>();
    var patchRequests = 0;
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        if (request.method == 'PATCH') {
          patchRequests++;
          expect(
            request.url.path,
            '/api/v1/accounts/notification-preferences/',
          );
          expect(request.data, {'email_notifications': false});
          return pendingPatch.future;
        }
        expect(request.method, 'GET');
        return const MockResponse('{"email_notifications":true}', 200);
      }).dio,
    );
    addTearDown(api.close);
    final repository = NotificationRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
      sync: SyncEngine(
        api: api,
        store: store,
        database: database,
        profileId: 'profile-a',
      ),
    );
    final connectivity = ValueNotifier(SyncVisualState.offline);
    addTearDown(connectivity.dispose);
    final email = find.widgetWithText(SwitchListTile, 'E-mail');
    try {
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: ValueListenableBuilder<SyncVisualState>(
            valueListenable: connectivity,
            builder: (_, status, _) => SyncStatusScope(
              status: SyncStatus(state: status),
              child: NotificationPreferencesScreen(repository: repository),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(tester.widget<SwitchListTile>(email).onChanged, isNull);
      expect(tester.widget<SwitchListTile>(email).value, isTrue);
      await tester.tap(email);
      await tester.pump();
      expect(patchRequests, 0);

      connectivity.value = SyncVisualState.synced;
      await tester.pumpAndSettle();
      expect(tester.widget<SwitchListTile>(email).onChanged, isNotNull);
      await tester.tap(email);
      for (var frame = 0; frame < 80 && patchRequests == 0; frame++) {
        await tester.pump(const Duration(milliseconds: 25));
      }
      expect(patchRequests, 1);
      connectivity.value = SyncVisualState.offline;
      await tester.pump();
      pendingPatch.complete(const MockResponse('{"code":"server_error"}', 500));
      final error = find.textContaining(
        'La modification n’a pas été confirmée',
      );
      for (var frame = 0; frame < 80 && error.evaluate().isEmpty; frame++) {
        await tester.pump(const Duration(milliseconds: 25));
      }
      expect(error, findsOneWidget);
      expect(tester.widget<SwitchListTile>(email).value, isTrue);
      expect(tester.widget<SwitchListTile>(email).onChanged, isNull);
      expect(patchRequests, 1);
    } finally {
      if (!pendingPatch.isCompleted) {
        pendingPatch.complete(
          const MockResponse('{"code":"server_error"}', 500),
        );
      }
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(Duration.zero);
    }
  });
}
