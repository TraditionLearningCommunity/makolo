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
  bool wrongAcknowledgement = false;
  bool expired = false;
  String? readProfile;
  AuthSession? submittedSession;
  int reads = 0;
  int posts = 0;
  Map<String, String>? sentHeaders;

  @override
  Future<ApiResponse> get(
    String path, {
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
  }) async {
    reads++;
    readProfile = expectedProfileId;
    return ApiResponse(
      200,
      jsonEncode({
        'execution_available': false,
        'preparations': [
          if (!withdrawn)
            {
              'status': expired ? 'expired' : 'open',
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
  }

  @override
  Future<ApiResponse> postForSession(
    String path, {
    required AuthSession expectedSession,
    Map<String, dynamic>? body,
    Map<String, String>? headers,
  }) async {
    expect(expectedSession.profileId, 'profile-a');
    submittedSession = expectedSession;
    return post(path, body: body, headers: headers);
  }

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
    posts++;
    sentHeaders = headers;
    withdrawn = !refused;
    return ApiResponse(
      200,
      jsonEncode({
        'status': refused ? 'open' : 'declined',
        'request_id': wrongAcknowledgement ? 'different-request' : 'request-a',
        'execution_available': false,
      }),
      const {},
    );
  }
}

void main() {
  const sessionA = AuthSession(
    accessToken: 'access-a',
    refreshToken: 'refresh-a',
    profileId: 'profile-a',
    localSessionId: 'lineage-a',
  );
  Future<_MergeApi> open(WidgetTester tester, MemoryTokenStore tokens) async {
    await tokens.writeSession(sessionA);
    final api = _MergeApi(tokens);
    addTearDown(api.close);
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
    return api;
  }

  testWidgets(
    'Q07 return from Web refreshes exact preparation state without a mutation',
    (tester) async {
      final api = await open(tester, MemoryTokenStore());
      expect(api.reads, 1);
      expect(
        find.text('Consentements reçus. Fusion non disponible.'),
        findsOneWidget,
      );
      // Authoritative state changes while the native surface is in the background.
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
      api.withdrawn = true;
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();
      expect(api.reads, 2);
      expect(api.posts, 0);
      expect(find.text('Aucune préparation en cours.'), findsOneWidget);
    },
  );

  testWidgets(
    'Q07 does not reuse an earlier confirmation after a new login to the same Profile',
    (tester) async {
      final tokens = MemoryTokenStore();
      final api = await open(tester, tokens);
      await tester.tap(find.text('Arrêter'));
      await tester.pumpAndSettle();
      await tokens.writeSession(
        const AuthSession(
          accessToken: 'access-new',
          refreshToken: 'refresh-new',
          profileId: 'profile-a',
          localSessionId: 'lineage-new',
        ),
      );
      await tester.tap(find.widgetWithText(TextButton, 'Arrêter').last);
      await tester.pumpAndSettle();
      expect(api.posts, 0);
      expect(find.text('Aucune préparation en cours.'), findsNothing);
    },
  );

  testWidgets(
    'Q07 expired data from the owner is not actionable; another Profile clears prior status',
    (tester) async {
      final tokens = MemoryTokenStore();
      final api = await open(tester, tokens);
      expect(api.readProfile, 'profile-a');
      api.expired = true;
      await tester.tap(find.byTooltip('Actualiser la préparation'));
      await tester.pumpAndSettle();
      expect(find.text('Arrêter'), findsNothing);
      expect(find.text('Aucune préparation en cours.'), findsOneWidget);
      api.expired = false;
      await tester.tap(find.byTooltip('Actualiser la préparation'));
      await tester.pumpAndSettle();
      expect(find.text('Arrêter'), findsOneWidget);
      await tokens.writeSession(
        const AuthSession(
          accessToken: 'access-b',
          refreshToken: 'refresh-b',
          profileId: 'profile-b',
          localSessionId: 'lineage-b',
        ),
      );
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();
      expect(api.reads, 3);
      expect(api.posts, 0);
      expect(find.text('Arrêter'), findsNothing);
      expect(find.text('Aucune préparation en cours.'), findsNothing);
    },
  );

  testWidgets(
    'Q07 refused withdrawal remains uncertain, never a local success',
    (tester) async {
      final api = await open(tester, MemoryTokenStore());
      api.refused = true;
      await tester.tap(find.text('Arrêter'));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(TextButton, 'Arrêter').last);
      await tester.pumpAndSettle();
      expect(api.posts, 1);
      expect(api.submittedSession?.localSessionId, 'lineage-a');
      expect(find.text('Aucune préparation en cours.'), findsNothing);
      expect(find.textContaining('L’arrêt n’est pas confirmé'), findsOneWidget);
    },
  );

  testWidgets(
    'Q07 unrelated terminal acknowledgement cannot confirm withdrawal',
    (tester) async {
      final api = await open(tester, MemoryTokenStore());
      api.wrongAcknowledgement = true;
      await tester.tap(find.text('Arrêter'));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(TextButton, 'Arrêter').last);
      await tester.pumpAndSettle();
      expect(api.posts, 1);
      expect(find.text('Aucune préparation en cours.'), findsNothing);
      expect(find.textContaining('L’arrêt n’est pas confirmé'), findsOneWidget);
    },
  );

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
