import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/settings/account_screen.dart';
import 'package:makolo_mobile/features/settings/email_verification_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';

import 'fakes.dart';

void main() {
  testWidgets('account exposes supported access capabilities only', (
    tester,
  ) async {
    final tokens = MemoryTokenStore();
    await tokens.saveAccount(
      DeviceAccount(
        profileId: 'profile-a',
        username: 'amina',
        email: 'amina@example.com',
        displayName: 'Amina',
        hasQuickAccess: false,
        lastUsedAt: DateTime.utc(2026, 10, 9),
      ),
    );
    await tokens.writeSession(
      const AuthSession(
        profileId: 'profile-a',
        accessToken: 'access',
        refreshToken: 'refresh',
      ),
    );
    final runtime = AppRuntime(
      tokens: tokens,
      session: await tokens.readSession(),
      recovery: SessionRecoveryController(),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: AccountScreen(
          runtime: runtime,
          onChangePassword: () {},
          onRememberedAccounts: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Sécurité et appareils'), findsOneWidget);
    expect(find.text('@amina'), findsOneWidget);
    // A device account's remembered address is not a current recovery fact.
    // With no owner API, display the identifier without promising the action.
    expect(find.text('amina@example.com'), findsNothing);
    expect(find.text('Adresse e-mail'), findsNothing);
    expect(find.text('Préparation de fusion'), findsNothing);
    expect(find.text('Changer le mot de passe'), findsOneWidget);
    expect(find.text('Comptes mémorisés'), findsOneWidget);
    expect(find.text('Connexions'), findsNothing);
    expect(find.text('Abonnement & facturation'), findsNothing);
    expect(find.text('Passkey'), findsNothing);
    expect(find.text('2FA'), findsNothing);
    expect(find.text('Supprimer le compte'), findsNothing);
  });

  testWidgets('account recovery address comes from its server owner', (
    tester,
  ) async {
    const session = AuthSession(
      profileId: 'profile-a',
      accessToken: 'access',
      refreshToken: 'refresh',
    );
    final tokens = MemoryTokenStore(session: session);
    await tokens.saveAccount(
      DeviceAccount(
        profileId: 'profile-a',
        username: 'amina',
        email: 'old@example.com',
        displayName: 'Amina',
        hasQuickAccess: false,
        lastUsedAt: DateTime.utc(2026, 10, 9),
      ),
    );
    final requestedPaths = <String>[];
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        requestedPaths.add(request.url.path);
        return const MockResponse(
          '{"email":"current@example.com","email_verified":true,'
          '"has_password":true,"pending_email":null}',
          200,
        );
      }).dio,
    );
    final runtime = AppRuntime(
      tokens: tokens,
      session: session,
      recovery: SessionRecoveryController(),
      api: api,
    );
    await tester.pumpWidget(
      MaterialApp(
        home: AccountScreen(
          runtime: runtime,
          onChangePassword: () {},
          onRememberedAccounts: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('@amina'), findsOneWidget);
    expect(find.text('old@example.com'), findsNothing);
    expect(find.text('Adresse e-mail'), findsOneWidget);
    expect(find.text('Préparation de fusion'), findsOneWidget);
    expect(requestedPaths, isEmpty);
    await tester.tap(find.text('Adresse e-mail'));
    await tester.pumpAndSettle();

    expect(find.byType(EmailVerificationScreen), findsOneWidget);
    expect(requestedPaths, ['/api/v1/accounts/auth/email/']);
    expect(find.text('Adresse vérifiée'), findsOneWidget);
    expect(
      find.widgetWithText(ListTile, 'current@example.com'),
      findsOneWidget,
    );
    expect(find.text('old@example.com'), findsNothing);
    await tester.pumpWidget(const SizedBox.shrink());
    api.close();
  });
}
