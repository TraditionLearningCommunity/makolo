import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/settings/email_verification_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'fakes.dart';

class _EmailApi extends MakoloApiClient {
  _EmailApi()
    : super(
        baseUri: Uri.parse('https://makolo.test/'),
        tokenStore: MemoryTokenStore(),
      );

  Map<String, dynamic> state = {
    'email': 'amina@example.com',
    'email_verified': false,
    'pending_email': null,
    'has_password': true,
    'email_delivery': 'external',
  };
  Map<String, dynamic>? sentBody;

  ApiResponse _response() => ApiResponse(200, jsonEncode(state), const {});

  @override
  Future<ApiResponse> get(
    String path, {
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
  }) async => _response();

  @override
  Future<ApiResponse> post(
    String path, {
    Map<String, dynamic>? body,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
  }) async {
    sentBody = body;
    state['pending_email'] = body?['email'];
    return _response();
  }
}

void main() {
  testWidgets(
    'email status remains unverified until the owner read confirms it',
    (tester) async {
      final api = _EmailApi();
      await tester.pumpWidget(
        MaterialApp(home: EmailVerificationScreen(api: api)),
      );
      await tester.pumpAndSettle();
      expect(find.text('Adresse non vérifiée'), findsOneWidget);
      await tester.tap(find.text('Envoyer le lien de confirmation'));
      await tester.pumpAndSettle();
      expect(api.sentBody, {'email': 'amina@example.com'});
      expect(find.text('Adresse non vérifiée'), findsOneWidget);
      expect(find.text('Adresse vérifiée'), findsNothing);
      api.state['email_verified'] = true;
      api.state['pending_email'] = null;
      await tester.tap(find.text('J’ai confirmé mon adresse'));
      await tester.pumpAndSettle();
      expect(find.text('Adresse vérifiée'), findsOneWidget);
      expect(find.text('Renvoyer le lien'), findsNothing);
    },
  );

  testWidgets('local test delivery never claims an external email was sent', (
    tester,
  ) async {
    final api = _EmailApi()..state['email_delivery'] = 'local_only';
    await tester.pumpWidget(
      MaterialApp(home: EmailVerificationScreen(api: api)),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Envoyer le lien de confirmation'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Aucun e-mail'), findsOneWidget);
    expect(find.text('Adresse vérifiée'), findsNothing);
  });
}
