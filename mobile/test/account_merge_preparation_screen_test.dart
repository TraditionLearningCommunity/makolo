import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/settings/account_merge_preparation_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'fakes.dart';

class _MergeApi extends MakoloApiClient {
  _MergeApi(TokenStore tokens)
    : super(baseUri: Uri.parse('https://makolo.test/'), tokenStore: tokens);

  bool refused = false;
  bool withdrawn = false;
  Map<String, String>? sentHeaders;

  @override
  Future<ApiResponse> get(
    String path, {
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
  }) async => ApiResponse(
    200,
    jsonEncode({
      'preparations': [
        if (!withdrawn)
          {
            'status': 'open',
            'request_id': 'request-a',
            'is_destination': false,
            'all_consents_current': true,
            'participant_count': 2,
            'current_consent_count': 2,
            'execution_available': false,
          },
      ],
    }),
    const {},
  );

  @override
  Future<ApiResponse> post(
    String path, {
    Map<String, dynamic>? body,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
  }) async {
    expect(
      path,
      'api/v1/accounts/account/merge/preparation/request-a/withdraw/',
    );
    sentHeaders = headers;
    withdrawn = !refused;
    return ApiResponse(
      200,
      jsonEncode({'status': refused ? 'open' : 'declined'}),
      const {},
    );
  }
}

void main() {
  testWidgets('only the server can confirm preparation withdrawal', (
    tester,
  ) async {
    final tokens = MemoryTokenStore();
    await tokens.writeSession(
      const AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-a',
      ),
    );
    final api = _MergeApi(tokens);
    await tester.pumpWidget(
      MaterialApp(
        home: AccountMergePreparationScreen(
          api: api,
          tokens: tokens,
          profileId: 'profile-a',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(
      find.text('Consentements reçus. Fusion non disponible.'),
      findsOneWidget,
    );
    await tester.tap(find.text('Arrêter'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(TextButton, 'Arrêter').last);
    await tester.pumpAndSettle();
    expect(api.sentHeaders, {'X-Makolo-Profile': 'profile-a'});
    expect(find.text('Aucune préparation en cours.'), findsOneWidget);
  });
}
