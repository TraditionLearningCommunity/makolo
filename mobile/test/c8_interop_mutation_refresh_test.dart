import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/interoperability/connections_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/repositories/interoperability_repository.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

final _localTest = PresentationHarness.testWithLocalStorage;

void main() {
  _localTest('server commit with failed Z16 refresh is never optimistic', (
    tester,
  ) async {
    var z16Reads = 0;
    var posted = false;
    var postCount = 0;
    const privateKey = 'C8-PRIVATE-TEMPORARY-KEY';
    final client = MockClient((request) async {
      if (request.url.path == '/api/v1/me/interoperability/') {
        z16Reads++;
        if (z16Reads > 1) throw const SocketException('offline');
        return const MockResponse(
          '{"schema_version":"z16.v1","context":"profile",'
          '"providers":[],"connections":[],"actions":[],'
          '"extensions":[],"domain_integrations":[],"webhooks":[]}',
          200,
        );
      }
      if (request.url.path == '/api/v1/me/intelligence/connections/') {
        if (request.data != null) {
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          expect(body['api_key'], privateKey);
          expect(body['consent'], true);
          posted = true;
          postCount++;
          return const MockResponse('{"id":"connection-confirmed"}', 201);
        }
        return const MockResponse(
          '{"offers":[{"code":"tavily","label":"Tavily",'
          '"description":"Recherche avec clé personnelle",'
          '"requires_model":false,"can_connect":true,'
          '"capabilities":["web_research"]}]}',
          200,
        );
      }
      throw StateError('Unexpected owner request: ${request.url.path}');
    });
    final database = MakoloDatabase.memory();
    addTearDown(database.close);
    await tester.runAsync(() => database.customSelect('SELECT 1').getSingle());
    final session = const AuthSession(
      accessToken: 'access',
      refreshToken: 'refresh',
      profileId: 'c8-profile',
    );
    final tokens = MemoryTokenStore(session: session);
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      dio: client.dio,
      tokenStore: tokens,
    );
    addTearDown(api.close);
    final store = ProfileStore(database, 'c8-profile');
    final runtime = AppRuntime(
      tokens: tokens,
      session: session,
      api: api,
      recovery: SessionRecoveryController(),
      database: database,
      store: store,
      interoperability: ProfileInteroperabilityRepository(store),
      sync: SyncEngine(
        api: api,
        store: store,
        database: database,
        profileId: 'c8-profile',
      ),
    );
    await tester.pumpWidget(
      MaterialApp(home: ProfileConnectionsScreen(runtime: runtime)),
    );
    for (var frame = 0; frame < 120; frame++) {
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 10)),
      );
      await tester.pump(const Duration(milliseconds: 25));
      if (find.text('Tavily').evaluate().isNotEmpty) {
        break;
      }
    }
    expect(find.text('Tavily'), findsOneWidget);
    expect(z16Reads, 1);
    await tester.ensureVisible(find.text('Tavily'));
    await tester.tap(find.text('Tavily'));
    await tester.pumpAndSettle();
    final detail = find.byKey(const Key('connection-n3'));
    expect(detail, findsOneWidget);
    final fields = find.descendant(
      of: detail,
      matching: find.byType(TextField),
    );
    expect(fields, findsNWidgets(2));
    expect(tester.widget<TextField>(fields.last).obscureText, isTrue);
    await tester.enterText(fields.last, privateKey);
    await tester.pumpAndSettle();
    final consent = find.byType(CheckboxListTile);
    expect(tester.widget<CheckboxListTile>(consent).value, isFalse);
    expect(
      tester
          .widget<FilledButton>(find.widgetWithText(FilledButton, 'Connecter'))
          .onPressed,
      isNull,
    );
    await tester.ensureVisible(consent);
    await tester.pumpAndSettle();
    expect(consent.hitTestable(), findsOneWidget);
    await tester.tap(consent);
    await tester.pump();
    expect(tester.widget<CheckboxListTile>(consent).value, isTrue);
    expect(
      tester
          .widget<FilledButton>(find.widgetWithText(FilledButton, 'Connecter'))
          .onPressed,
      isNotNull,
    );
    await tester.runAsync(
      () => tester.tap(find.widgetWithText(FilledButton, 'Connecter')),
    );
    for (var frame = 0; frame < 120; frame++) {
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 10)),
      );
      await tester.pump(const Duration(milliseconds: 25));
      if (find
          .textContaining('Modification enregistrée sur le serveur, mais')
          .evaluate()
          .isNotEmpty) {
        break;
      }
    }
    await tester.pumpAndSettle();
    expect(detail, findsNothing);
    expect(posted, isTrue);
    expect(postCount, 1);
    expect(z16Reads, greaterThanOrEqualTo(2));
    expect(
      find.textContaining('Modification enregistrée sur le serveur, mais'),
      findsOneWidget,
    );
    final stored = await tester.runAsync(
      () => store.readProjection(
        ProfileInteroperabilityRepository.projectionKind,
      ),
    );
    expect(stored, isNotNull);
    expect(stored!.payload['connections'], isEmpty);
    expect(jsonEncode(stored.payload), isNot(contains(privateKey)));
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(milliseconds: 500));
  });
}
