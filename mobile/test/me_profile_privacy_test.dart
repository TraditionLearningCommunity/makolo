import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/me/me_profile_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/repositories/personal_repository.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

Finder _profileScroll(WidgetTester tester) {
  final list = tester.widget<ListView>(
    find.descendant(
      of: find.byType(MeProfileScreen),
      matching: find.byType(ListView),
    ),
  );
  return find.byWidgetPredicate(
    (widget) =>
        widget is Scrollable && identical(widget.controller, list.controller),
  );
}

Future<void> _goTo(WidgetTester tester, Finder target, double delta) async {
  await tester.scrollUntilVisible(
    target,
    delta,
    scrollable: _profileScroll(tester),
  );
  await tester.pumpAndSettle();
  expect(target.hitTestable(), findsOneWidget);
}

Future<void> _save(WidgetTester tester) async {
  // Simulate dismissing the keyboard before scrolling away from an editor.
  FocusManager.instance.primaryFocus?.unfocus();
  await tester.pumpAndSettle();
  final target = find.byKey(const Key('me-profile-save-action'));
  await _goTo(tester, target, 250);
  await tester.tap(target);
  await tester.pumpAndSettle();
}

void main() {
  PresentationHarness.testWithLocalStorage(
    'privacy deep link lands on canonical Passport visibility controls',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          profileId: 'profile-a',
          accessToken: 'access',
          refreshToken: 'refresh',
        ),
      );
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.url.path == '/api/v1/accounts/auth/me/') {
            return MockResponse(
              jsonEncode({
                'first_name': 'Amina',
                'last_name': 'M.',
                'language': 'fr',
                'profile': {'public_profile': false, 'searchable': false},
              }),
              200,
            );
          }
          throw StateError('Unexpected request');
        }).dio,
      );
      addTearDown(api.close);

      await tester.pumpWidget(
        MaterialApp(
          home: MeProfileScreen(
            api: api,
            personal: PersonalRepository(store),
            focusVisibility: true,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Confidentialité du Profil'), findsOneWidget);
      expect(find.text('Passeport public'), findsOneWidget);
      expect(find.text('Visible dans la recherche'), findsOneWidget);
      final visibility = tester.widget<SwitchListTile>(
        find.ancestor(
          of: find.text('Passeport public'),
          matching: find.byType(SwitchListTile),
        ),
      );
      expect(visibility.value, isFalse);
    },
  );
  PresentationHarness.testWithLocalStorage(
    'validation shows field error and retries save without losing edits',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-validation');
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          profileId: 'profile-validation',
          accessToken: 'access',
          refreshToken: 'refresh',
        ),
      );
      int attempts = 0;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.url.path == '/api/v1/accounts/auth/me/') {
            return MockResponse(
              jsonEncode({
                'first_name': 'Alex',
                'last_name': 'Exemple',
                'gender': 'unspecified',
                'bio': '',
                'language': 'en',
                'profile': {'public_profile': false, 'searchable': false},
              }),
              200,
            );
          }
          if (request.url.path == '/api/v1/accounts/auth/profile/update/') {
            final submitted = jsonDecode(request.body) as Map<String, dynamic>;
            expect(submitted['bio'], 'Ma présentation');
            expect(submitted.containsKey('language'), isFalse);
            attempts++;
            if (attempts == 1) {
              return const MockResponse(
                '{"bio":["Présentation à vérifier."]}',
                400,
              );
            }
            return MockResponse(
              jsonEncode({
                'message': 'Profil mis à jour.',
                'user': {
                  'first_name': 'Alex',
                  'last_name': 'Exemple',
                  'bio': 'Ma présentation',
                  'profile': {'public_profile': false, 'searchable': false},
                },
              }),
              200,
            );
          }
          if (request.url.path == '/api/v1/me/') {
            return MockResponse(
              jsonEncode({
                'meta': {
                  'projection': 'personal.me',
                  'schema_version': 1,
                  'scope': 'personal',
                  'generated_at': '2026-11-03T06:00:00Z',
                },
                'data': {
                  'actor': {'id': 'profile-validation'},
                  'identity': {'display_name': 'Alex Exemple'},
                },
              }),
              200,
            );
          }
          throw StateError('Unexpected request: ${request.url}');
        }).dio,
      );
      addTearDown(api.close);
      await tester.pumpWidget(
        MaterialApp(
          home: MeProfileScreen(api: api, personal: PersonalRepository(store)),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Langue'), findsNothing);
      final bioField = find.widgetWithText(TextField, 'À propos');
      await _goTo(tester, bioField, 220);
      await tester.enterText(bioField, 'Ma présentation');
      await _save(tester);
      expect(attempts, 1);
      await _goTo(tester, find.text('Corrigez les champs indiqués.'), -250);
      expect(find.text('Réessayer l’enregistrement'), findsNothing);
      await _goTo(tester, bioField, 220);
      expect(find.text('Présentation à vérifier.'), findsOneWidget);
      expect(
        tester.widget<TextField>(bioField).controller!.text,
        'Ma présentation',
      );
      await _save(tester);
      expect(attempts, 2);
      await _goTo(tester, find.text('Modifications enregistrées.'), -250);
      await _goTo(tester, bioField, 220);
      expect(
        tester.widget<TextField>(bioField).controller!.text,
        'Ma présentation',
      );
    },
  );

  PresentationHarness.testWithLocalStorage(
    'invalid local phone is blocked, HTTPS is normalized before PATCH',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-local-validation');
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          profileId: 'profile-local-validation',
          accessToken: 'access',
          refreshToken: 'refresh',
        ),
      );
      int patches = 0;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.url.path == '/api/v1/accounts/auth/me/') {
            return MockResponse(
              jsonEncode({
                'first_name': 'Amina',
                'last_name': 'Exemple',
                'phone': '',
                'website': '',
                'profile': {'public_profile': true, 'searchable': true},
              }),
              200,
            );
          }
          if (request.url.path == '/api/v1/accounts/auth/profile/update/') {
            patches++;
            final data = jsonDecode(request.body) as Map<String, dynamic>;
            expect(data['phone'], '+243 810 000 000');
            expect(data['website'], 'https://exemple.com');
            expect(data.containsKey('language'), isFalse);
            return MockResponse(
              jsonEncode({
                'user': {
                  'first_name': 'Amina',
                  'last_name': 'Exemple',
                  'phone': '+243 810 000 000',
                  'website': 'https://exemple.com',
                  'profile': {'public_profile': true, 'searchable': true},
                },
              }),
              200,
            );
          }
          if (request.url.path == '/api/v1/me/') {
            return MockResponse(
              jsonEncode({
                'meta': {
                  'projection': 'personal.me',
                  'schema_version': 1,
                  'scope': 'personal',
                  'generated_at': '2026-11-03T06:00:00Z',
                },
                'data': {
                  'actor': {'id': 'profile-local-validation'},
                  'identity': {'display_name': 'Amina Exemple'},
                },
              }),
              200,
            );
          }
          throw StateError('Unexpected request: ${request.url}');
        }).dio,
      );
      addTearDown(api.close);

      await tester.pumpWidget(
        MaterialApp(
          home: MeProfileScreen(api: api, personal: PersonalRepository(store)),
        ),
      );
      await tester.pumpAndSettle();

      await _goTo(tester, find.widgetWithText(TextField, 'Téléphone'), 220);
      await tester.enterText(
        find.widgetWithText(TextField, 'Téléphone'),
        '123456',
      );
      await _save(tester);
      expect(patches, 0);
      await _goTo(tester, find.text('Corrigez les champs indiqués.'), -250);
      expect(find.text('Réessayer l’enregistrement'), findsNothing);
      await _goTo(tester, find.widgetWithText(TextField, 'Téléphone'), 250);
      expect(find.text('7 à 15 chiffres.'), findsOneWidget);
      expect(find.text('Vérifier'), findsNothing);

      await tester.ensureVisible(find.widgetWithText(TextField, 'Téléphone'));
      await tester.enterText(
        find.widgetWithText(TextField, 'Téléphone'),
        '+243 810 000 000',
      );
      await _goTo(tester, find.text('Liens et réseaux sociaux'), 240);
      await tester.tap(find.text('Liens et réseaux sociaux'));
      await tester.pumpAndSettle();
      await _goTo(tester, find.widgetWithText(TextField, 'Site web'), 220);
      await tester.enterText(
        find.widgetWithText(TextField, 'Site web'),
        'https://https://exemple.com',
      );
      await _save(tester);
      expect(patches, 1);
      await _goTo(tester, find.text('Modifications enregistrées.'), -250);
      await _goTo(tester, find.widgetWithText(TextField, 'Site web'), 220);
      expect(
        tester
            .widget<TextField>(find.widgetWithText(TextField, 'Site web'))
            .controller!
            .text,
        'https://exemple.com',
      );
    },
  );

  PresentationHarness.testWithLocalStorage(
    'editor groups all Accounts fields and keeps email read-only',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-editor-groups');
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          profileId: 'profile-editor-groups',
          accessToken: 'access',
          refreshToken: 'refresh',
        ),
      );
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.url.path == '/api/v1/accounts/auth/me/') {
            return MockResponse(
              jsonEncode({
                'first_name': 'Amina',
                'last_name': 'Exemple',
                'username': 'amina-exemple',
                'email': 'amina@example.test',
                'email_verified': true,
                'phone': '+243800000000',
                'profession': 'Analyste',
                'profile': {
                  'profession': 'Analyste',
                  'public_profile': true,
                  'searchable': true,
                },
              }),
              200,
            );
          }
          throw StateError('Unexpected request: ${request.url}');
        }).dio,
      );
      addTearDown(api.close);

      await tester.pumpWidget(
        MaterialApp(
          home: MeProfileScreen(api: api, personal: PersonalRepository(store)),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Modifier le Passeport'), findsOneWidget);
      expect(find.text('Identifiant Makolo'), findsOneWidget);
      expect(find.text('amina-exemple'), findsOneWidget);
      await _goTo(tester, find.text('Contact'), 220);
      expect(find.text('Contact'), findsOneWidget);
      await _goTo(tester, find.byTooltip('Modifier Adresse e-mail'), 220);
      expect(find.text('Adresse e-mail'), findsOneWidget);
      expect(find.text('amina@example.test'), findsOneWidget);
      expect(find.widgetWithText(TextField, 'Adresse e-mail'), findsNothing);
      await _goTo(tester, find.text('Activité professionnelle'), 220);
      expect(find.text('Activité professionnelle'), findsOneWidget);
      expect(find.text('Activité et liens'), findsNothing);
      expect(find.text('Réseaux sociaux'), findsNothing);
      await _goTo(tester, find.text('Liens et réseaux sociaux'), 220);
      await tester.tap(find.text('Liens et réseaux sociaux'));
      await tester.pumpAndSettle();
      await _goTo(tester, find.widgetWithText(TextField, 'Site web'), 220);
      expect(find.text('Site web'), findsOneWidget);
      await _goTo(tester, find.widgetWithText(TextField, 'LinkedIn'), 220);
      expect(find.text('LinkedIn'), findsWidgets);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'identifier has a separate guarded Accounts action',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-identifier');
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          profileId: 'profile-identifier',
          accessToken: 'access',
          refreshToken: 'refresh',
        ),
      );
      int identifierPatches = 0;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.url.path == '/api/v1/accounts/auth/me/') {
            return MockResponse(
              jsonEncode({
                'first_name': 'Amina',
                'username': 'amina-actuelle',
                'email': 'amina@example.test',
                'email_verified': true,
                'profile': {'public_profile': false, 'searchable': false},
              }),
              200,
            );
          }
          if (request.url.path == '/api/v1/accounts/auth/identifier/') {
            final data = jsonDecode(request.body) as Map<String, dynamic>;
            expect(data, {'username': 'amina-nouvelle'});
            identifierPatches++;
            return MockResponse(
              jsonEncode({
                'message': 'Identifiant Makolo mis à jour.',
                'user': {'username': 'amina-nouvelle'},
              }),
              200,
            );
          }
          if (request.url.path == '/api/v1/me/') {
            return MockResponse(
              jsonEncode({
                'meta': {
                  'projection': 'personal.me',
                  'schema_version': 1,
                  'scope': 'personal',
                  'generated_at': '2026-11-03T06:00:00Z',
                },
                'data': {
                  'actor': {'id': 'profile-identifier'},
                  'identity': {'display_name': 'Amina'},
                },
              }),
              200,
            );
          }
          throw StateError('Unexpected request: ${request.url}');
        }).dio,
      );
      addTearDown(api.close);
      await tester.pumpWidget(
        MaterialApp(
          home: MeProfileScreen(api: api, personal: PersonalRepository(store)),
        ),
      );
      await tester.pumpAndSettle();
      final identifierAction = find.byTooltip('Modifier Identifiant Makolo');
      await tester.tap(identifierAction);
      await tester.pumpAndSettle();
      final usernameField = find.descendant(
        of: find.byType(AlertDialog),
        matching: find.byType(TextField),
      );
      await tester.enterText(usernameField, 'ne-pas-enregistrer');
      await tester.tap(find.text('Annuler'));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(identifierPatches, 0);
      expect(find.byType(AlertDialog), findsNothing);
      expect(find.text('amina-actuelle'), findsOneWidget);
      await tester.tap(identifierAction);
      await tester.pumpAndSettle();
      await tester.enterText(usernameField, 'admin');
      await tester.pumpAndSettle();
      await tester.tap(find.text('Modifier').last);
      await tester.pumpAndSettle();
      expect(identifierPatches, 0);
      expect(find.text('Identifiant réservé.'), findsOneWidget);
      expect(find.byType(AlertDialog), findsOneWidget);
      expect(find.text('Vérifier'), findsNothing);
      await tester.enterText(usernameField, '@Amina-Nouvelle');
      await tester.pumpAndSettle();
      await tester.tap(find.text('Modifier').last);
      await tester.pumpAndSettle();
      expect(identifierPatches, 1);
      expect(tester.takeException(), isNull);
      expect(find.byType(AlertDialog), findsNothing);
      expect(find.text('amina-nouvelle'), findsOneWidget);
      await _goTo(tester, find.byTooltip('Modifier Adresse e-mail'), 220);
      expect(find.text('amina@example.test'), findsOneWidget);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'Accounts gender and birth date are editable from Passport',
    (tester) async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-gender');
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          profileId: 'profile-gender',
          accessToken: 'access',
          refreshToken: 'refresh',
        ),
      );
      Map<String, dynamic>? submitted;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          if (request.url.path == '/api/v1/accounts/auth/me/') {
            return MockResponse(
              jsonEncode({
                'first_name': 'Alex',
                'last_name': 'Exemple',
                'gender': 'unspecified',
                'birth_date': null,
                'language': 'fr',
                'profile': {'public_profile': false, 'searchable': false},
              }),
              200,
            );
          }
          if (request.url.path == '/api/v1/accounts/auth/profile/update/') {
            submitted = jsonDecode(request.body) as Map<String, dynamic>;
            return MockResponse(
              jsonEncode({
                'message': 'Profil mis à jour.',
                'user': {
                  'first_name': 'Alex',
                  'last_name': 'Exemple',
                  'gender': submitted!['gender'],
                  'birth_date': submitted!['birth_date'],
                  'language': 'fr',
                  'profile': {'public_profile': false, 'searchable': false},
                },
              }),
              200,
            );
          }
          throw StateError('Unexpected request');
        }).dio,
      );
      addTearDown(api.close);
      await tester.pumpWidget(
        MaterialApp(
          home: MeProfileScreen(api: api, personal: PersonalRepository(store)),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Genre'), findsOneWidget);
      expect(find.text('Date de naissance'), findsOneWidget);
      await _goTo(tester, find.text('Non renseigné'), 220);
      await tester.tap(find.text('Non renseigné'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Femme').last);
      await tester.pumpAndSettle();

      await _save(tester);
      expect(submitted, isNotNull);
      expect(submitted!['gender'], 'female');
      expect(submitted!.containsKey('birth_date'), isFalse);
    },
  );
}
