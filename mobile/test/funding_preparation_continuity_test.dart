import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/discovery/discovery_selector.dart';
import 'package:makolo_mobile/features/funding/funding_contribution_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/presentation/possibilities/discovery_possibility_unit.dart';

import 'dio_testing.dart';
import 'fakes.dart';

void main() {
  testWidgets('Funding N2 conditions precede the exact owner action', (
    tester,
  ) async {
    String? opened;
    final item = DiscoveryItemPresentation(
      family: 'funding_activity',
      id: 'activity-1',
      candidateKey: 'funding_activity:activity-1',
      title: 'Collecte',
      summary: 'Une proposition',
      savedState: 'unknown',
      capabilities: const {'view'},
      links: const {},
      wire: const {
        'funding_context': {
          'activity_id': 'activity-1',
          'funding_id': 'funding-1',
          'currency': 'USD',
          'minimum_contribution': '5.00',
          'maximum_contribution': '25.00',
          'closes_at_label': '30/12/2026 14:00 +0200',
          'accepts_contributions': true,
        },
        'engagement': {
          'owner': 'funding',
          'state': 'owner_api',
          'capabilities': ['contribute'],
          'resource': {'kind': 'funding', 'id': 'funding-1'},
          'links': {
            'native': '/funding/funding-1/contribute',
            'contribute': '/api/v1/funding/funding-1/contributions/',
          },
          'primary_action': {
            'code': 'contribute',
            'label': 'Contribuer',
            'destination': {
              'kind': 'native',
              'path': '/funding/funding-1/contribute',
            },
          },
        },
      },
    );
    Future<void> pump({bool verified = true, bool collective = false}) =>
        tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: SingleChildScrollView(
                child: DiscoveryPossibilityUnit(
                  item: item,
                  onOpen: () {},
                  detailMode: true,
                  allowOwnerActions: verified,
                  collectiveReadOnly: collective,
                  shareAuthenticated: true,
                  onNativeAction: (path) => opened = path,
                ),
              ),
            ),
          ),
        );
    final action = find.byKey(const Key('discover-primary-n2'));
    await pump();
    expect(find.text('Minimum : 5.00 USD'), findsOneWidget);
    expect(find.text('Maximum : 25.00 USD'), findsOneWidget);
    expect(find.text('Clôture : 30/12/2026 14:00 +0200'), findsOneWidget);
    expect(
      tester.getTopLeft(action).dy,
      greaterThan(tester.getTopLeft(find.text('Minimum : 5.00 USD')).dy),
    );
    await tester.ensureVisible(action);
    await tester.tap(action);
    expect(opened, '/funding/funding-1/contribute');
    await pump(verified: false);
    expect(action, findsNothing);
    await pump(collective: true);
    expect(action, findsNothing);
  });

  testWidgets(
    'Funding owner confirms currency and rereads changed conditions before retry',
    (tester) async {
      const session = AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-1',
      );
      final tokens = MemoryTokenStore(session: session);
      var currency = 'USD';
      final refs = <String>[];
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          expect(
            request.headers.entries.any(
              (entry) => entry.key.toLowerCase() == 'authorization',
            ),
            isTrue,
          );
          if (request.url.path == '/api/v1/funding/public/funding-1/') {
            return MockResponse(
              jsonEncode({
                'id': 'funding-1',
                'title': 'Collecte',
                'operator_name': 'Porteur',
                'currency': currency,
                'minimum_contribution': '5.00',
                'maximum_contribution': '25.00',
                'raised_amount': '0.00',
                'target_amount': '100.00',
                'remaining_amount': '100.00',
                'closes_at_label': '30/12/2026 14:00 +0200',
                'accepts_contributions': true,
              }),
              200,
            );
          }
          if (request.method == 'GET') {
            return MockResponse(jsonEncode({'contribution': null}), 200);
          }
          final body = jsonDecode(request.body);
          refs.add(body['client_reference'] as String);
          expect(body['expected_currency'], currency);
          expect(body['amount'], '10');
          if (currency == 'USD') {
            currency = 'EUR';
            return MockResponse(
              jsonEncode({
                'expected_currency': ['La devise a changé.'],
              }),
              400,
            );
          }
          return MockResponse(
            jsonEncode({
              'id': 'contribution-1',
              'funding_id': 'funding-1',
              'amount': '10.00',
              'currency': 'EUR',
              'payment_obligation_id': 'obligation-1',
            }),
            201,
          );
        }).dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        api: api,
      );
      final router = GoRouter(
        routes: [
          GoRoute(
            path: '/',
            builder: (_, _) => FundingContributionScreen(
              runtime: runtime,
              fundingId: 'funding-1',
            ),
          ),
          GoRoute(
            path: '/payments/obligations/:id',
            builder: (_, state) => Scaffold(
              body: Text('Obligation ${state.pathParameters['id']}'),
            ),
          ),
        ],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(MaterialApp.router(routerConfig: router));
      await tester.pumpAndSettle();
      expect(find.text('Porté par Porteur'), findsOneWidget);
      expect(find.text('Reste à réunir : 100.00 USD'), findsOneWidget);
      expect(find.text('Clôture : 30/12/2026 14:00 +0200'), findsOneWidget);
      final field = find.byType(TextField);
      final action = find.text('Continuer vers le paiement');
      await tester.enterText(field, '10');
      await tester.ensureVisible(action);
      await tester.tap(action);
      await tester.pumpAndSettle();
      expect(
        find.text('Vérifiez les conditions et le montant avant de contribuer.'),
        findsOneWidget,
      );
      expect(find.text('Devise : EUR'), findsOneWidget);
      expect(find.text('Obligation obligation-1'), findsNothing);
      expect(tester.widget<TextField>(field).enabled, isTrue);
      await tester.ensureVisible(action);
      await tester.tap(action);
      await tester.pumpAndSettle();
      expect(find.text('Obligation obligation-1'), findsOneWidget);
      expect(refs.length, 2);
      expect(refs[0], isNot(refs[1]));
    },
  );

  testWidgets(
    'Foreign contribution response never opens a payment obligation',
    (tester) async {
      const session = AuthSession(
        accessToken: 'access',
        refreshToken: 'refresh',
        profileId: 'profile-1',
      );
      final tokens = MemoryTokenStore(session: session);
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.url.path == '/api/v1/funding/public/funding-1/') {
            return MockResponse(
              jsonEncode({
                'id': 'funding-1',
                'currency': 'USD',
                'accepts_contributions': true,
              }),
              200,
            );
          }
          if (request.method == 'GET') {
            return MockResponse(
              jsonEncode({
                'contribution': {
                  'funding_id': 'foreign',
                  'amount': '10.00',
                  'currency': 'USD',
                  'payment_obligation_id': 'foreign-obligation',
                },
              }),
              200,
            );
          }
          return MockResponse(
            jsonEncode({
              'funding_id': 'foreign',
              'amount': '10.00',
              'currency': 'USD',
              'payment_obligation_id': 'foreign-obligation',
            }),
            201,
          );
        }).dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        api: api,
      );
      final router = GoRouter(
        routes: [
          GoRoute(
            path: '/',
            builder: (_, _) => FundingContributionScreen(
              runtime: runtime,
              fundingId: 'funding-1',
            ),
          ),
          GoRoute(
            path: '/payments/obligations/:id',
            builder: (_, state) => Scaffold(
              body: Text('Obligation ${state.pathParameters['id']}'),
            ),
          ),
        ],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(MaterialApp.router(routerConfig: router));
      await tester.pumpAndSettle();
      expect(find.text('Réuni : 0 USD'), findsNothing);
      await tester.enterText(find.byType(TextField), '10');
      await tester.tap(find.text('Continuer vers le paiement'));
      await tester.pumpAndSettle();
      expect(find.text('Obligation foreign-obligation'), findsNothing);
      expect(
        find.text(
          'Contribution à vérifier. Réessayez sans changer le montant.',
        ),
        findsOneWidget,
      );
    },
  );
}
