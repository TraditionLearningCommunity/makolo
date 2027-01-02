import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/interoperability/push_device_controls.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

void main() {
  test('FCM registration, inventory and Z16 have distinct confirmations', () {
    expect(
      pushActivationConfirmation(
        devicesRefreshed: false,
        projectionRefreshed: false,
      ),
      contains('liste des appareils n’a pas pu être actualisée'),
    );
    expect(
      pushActivationConfirmation(
        devicesRefreshed: true,
        projectionRefreshed: false,
      ),
      contains('Actualisation encore nécessaire'),
    );
    expect(
      pushActivationConfirmation(
        devicesRefreshed: true,
        projectionRefreshed: true,
      ),
      contains('Notifications activées sur cet appareil'),
    );
  });

  testWidgets('owned push device can be revoked only through owner DELETE', (
    tester,
  ) async {
    var revoked = false;
    var mutations = 0;
    final requests = <String>[];
    final client = MockClient((request) async {
      requests.add(request.url.path);
      if (request.url.path.endsWith('/device-1/')) {
        expect(request.method, 'DELETE');
        expect(request.data, isNull);
        mutations++;
        revoked = true;
        return const MockResponse('', 204);
      }
      return MockResponse(
        jsonEncode({
          'results': revoked
              ? []
              : [
                  {
                    'id': 'device-1',
                    'provider': 'fcm',
                    'platform': 'android',
                    'device_name': 'Samsung Galaxy A54',
                    'active': true,
                    'app_version': '1.4',
                    'token_hint': 'NEVER-RENDER-HINT',
                  },
                ],
        }),
        200,
      );
    });
    final tokens = MemoryTokenStore(
      session: const AuthSession(
        accessToken: 'token',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
    );
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      dio: client.dio,
      tokenStore: tokens,
    );
    addTearDown(api.close);
    final runtime = AppRuntime(
      tokens: tokens,
      session: const AuthSession(
        accessToken: 'token',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
      recovery: SessionRecoveryController(),
      api: api,
    );
    var refreshed = false;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: PushDeviceControls(
            runtime: runtime,
            mutationsEnabled: true,
            onChanged: () async => refreshed = true,
          ),
        ),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.text('Samsung Galaxy A54'), findsOneWidget);
    expect(find.textContaining('NEVER-RENDER-HINT'), findsNothing);
    await tester.tap(find.text('Retirer'));
    await tester.pumpAndSettle();
    expect(find.text('Retirer cet appareil ?'), findsOneWidget);
    expect(mutations, 0);
    await tester.tap(find.text('Annuler'));
    await tester.pumpAndSettle();
    expect(mutations, 0);
    expect(find.text('Samsung Galaxy A54'), findsOneWidget);

    await tester.tap(find.text('Retirer'));
    await tester.pumpAndSettle();
    expect(mutations, 0);
    await tester.tap(find.widgetWithText(FilledButton, 'Retirer'));
    await tester.pumpAndSettle();
    expect(mutations, 1);
    expect(refreshed, isTrue);
    expect(find.text('Aucun appareil autorisé.'), findsOneWidget);
    expect(
      requests,
      contains('/api/v1/notifications/push/endpoints/device-1/'),
    );
  });

  testWidgets('owner denial does not confirm device removal', (tester) async {
    var deletes = 0;
    final client = MockClient((request) async {
      if (request.method == 'DELETE') {
        deletes++;
        return const MockResponse('{"detail":"Forbidden"}', 403);
      }
      return const MockResponse(
        '{"results":[{"id":"device-1","provider":"fcm",'
        '"platform":"android","active":true,"device_name":"Appareil A"}]}',
        200,
      );
    });
    const session = AuthSession(
      accessToken: 'token',
      refreshToken: 'refresh',
      profileId: 'profile-a',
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
    var changed = false;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: PushDeviceControls(
            runtime: runtime,
            mutationsEnabled: true,
            onChanged: () async => changed = true,
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Appareil A'), findsOneWidget);
    await tester.tap(find.text('Retirer'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, 'Retirer'));
    await tester.pumpAndSettle();
    expect(deletes, 1);
    expect(changed, isFalse);
    expect(find.text('Appareil A'), findsOneWidget);
    expect(find.text('Appareil retiré.'), findsNothing);
    expect(
      find.textContaining('Impossible de confirmer le retrait'),
      findsOneWidget,
    );
  });

  testWidgets('stale projection has read-only device actions', (tester) async {
    var mutations = 0;
    final client = MockClient((request) async {
      if (request.url.path.endsWith('/device-2/')) {
        mutations++;
        return const MockResponse('', 204);
      }
      return const MockResponse(
        '{"results":[{"id":"device-2","provider":"fcm",'
        '"platform":"ios","active":true,"app_version":""}]}',
        200,
      );
    });
    final tokens = MemoryTokenStore(
      session: const AuthSession(
        accessToken: 'token',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
    );
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      dio: client.dio,
      tokenStore: tokens,
    );
    addTearDown(api.close);
    final runtime = AppRuntime(
      tokens: tokens,
      session: const AuthSession(
        accessToken: 'token',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
      recovery: SessionRecoveryController(),
      api: api,
    );
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: PushDeviceControls(
            runtime: runtime,
            mutationsEnabled: false,
            onChanged: () async {},
          ),
        ),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.text('Appareil Apple'), findsOneWidget);
    final button = tester.widget<TextButton>(
      find.widgetWithText(TextButton, 'Retirer'),
    );
    expect(button.onPressed, isNull);
    await tester.tap(find.widgetWithText(TextButton, 'Retirer'));
    await tester.pumpAndSettle();
    expect(find.byType(AlertDialog), findsNothing);
    expect(mutations, 0);
  });

  for (final rebuildRuntime in [false, true]) {
    testWidgets(
      'account change during confirmation prevents DELETE (rebuild=$rebuildRuntime)',
      (tester) async {
        const originalSession = AuthSession(
          accessToken: 'token-a',
          refreshToken: 'refresh-a',
          profileId: 'profile-a',
        );
        const nextSession = AuthSession(
          accessToken: 'token-b',
          refreshToken: 'refresh-b',
          profileId: 'profile-b',
        );
        final tokens = MemoryTokenStore(session: originalSession);
        final deletes = <MockRequest>[];
        final client = MockClient((request) async {
          if (request.method == 'DELETE') {
            deletes.add(request);
            return const MockResponse('', 204);
          }
          final second = request.headers['Authorization'] == 'Bearer token-b';
          return MockResponse(
            jsonEncode({
              'results': [
                {
                  'id': second ? 'device-b' : 'device-a',
                  'provider': 'fcm',
                  'platform': 'android',
                  'device_name': second ? 'Appareil B' : 'Appareil A',
                  'active': true,
                },
              ],
            }),
            200,
          );
        });
        final api = MakoloApiClient(
          baseUri: Uri.parse('https://makolo.invalid/'),
          dio: client.dio,
          tokenStore: tokens,
        );
        addTearDown(api.close);
        AppRuntime runtime(AuthSession session) => AppRuntime(
          tokens: tokens,
          session: session,
          recovery: SessionRecoveryController(),
          api: api,
        );
        var activeRuntime = runtime(originalSession);
        var changed = 0;
        late StateSetter refresh;
        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: StatefulBuilder(
                builder: (_, setState) {
                  refresh = setState;
                  return PushDeviceControls(
                    runtime: activeRuntime,
                    mutationsEnabled: true,
                    onChanged: () async {
                      changed++;
                    },
                  );
                },
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('Appareil A'), findsOneWidget);
        await tester.tap(find.text('Retirer'));
        await tester.pumpAndSettle();
        expect(find.text('Retirer cet appareil ?'), findsOneWidget);
        await tokens.writeSession(nextSession);
        if (rebuildRuntime) {
          refresh(() => activeRuntime = runtime(nextSession));
          await tester.pumpAndSettle();
        }
        await tester.tap(find.widgetWithText(FilledButton, 'Retirer'));
        await tester.pumpAndSettle();
        expect(deletes, isEmpty);
        expect(changed, 0);
        expect(find.text('Appareil retiré.'), findsNothing);
        if (rebuildRuntime) {
          expect(find.text('Appareil A'), findsNothing);
          expect(find.text('Appareil B'), findsOneWidget);
        }
      },
    );
  }
}
