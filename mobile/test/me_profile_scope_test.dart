import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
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

const _alice = AuthSession(
  profileId: 'profile-a',
  accessToken: 'access-a',
  refreshToken: 'refresh-a',
);
const _bob = AuthSession(
  profileId: 'profile-b',
  accessToken: 'access-b',
  refreshToken: 'refresh-b',
);
const _editor = 'personal.me.account_editor';
const _email = 'personal.me.account_email';

String? _bearer(MockRequest request) {
  for (final entry in request.headers.entries) {
    if (entry.key.toLowerCase() == 'authorization') {
      return entry.value?.toString();
    }
  }
  return null;
}

MockResponse _account(String profile) {
  final a = profile == _alice.profileId;
  final label = a ? 'Alice' : 'Bob';
  return MockResponse(
    jsonEncode({
      'id': profile,
      'first_name': label,
      'last_name': 'Fictif',
      'username': a ? 'alice-owner' : 'bob-owner',
      'email': a ? 'alice@example.test' : 'bob@example.test',
      'email_verified': true,
      'bio': a
          ? 'Présentation Alice synthétique'
          : 'Présentation Bob synthétique',
      'profile': {'public_profile': false, 'searchable': false},
    }),
    200,
  );
}

String _profileFor(MockRequest request) =>
    _bearer(request) == 'Bearer access-a' ? _alice.profileId! : _bob.profileId!;

MockResponse _me(String profile) => MockResponse(
  jsonEncode({
    'meta': {
      'projection': 'personal.me',
      'schema_version': 1,
      'scope': 'personal',
      'generated_at': '2026-11-03T06:00:00Z',
    },
    'data': {
      'actor': {'id': profile},
      'identity': {'display_name': profile},
    },
  }),
  200,
);

Finder _profileScrollable(WidgetTester tester) {
  final list = tester.widget<ListView>(
    find.descendant(
      of: find.byType(MeProfileScreen),
      matching: find.byType(ListView),
    ),
  );
  return find.byWidgetPredicate(
    (w) => w is Scrollable && identical(w.controller, list.controller),
  );
}

Future<void> _goTo(WidgetTester tester, Finder target) async {
  await tester.scrollUntilVisible(
    target,
    250,
    scrollable: _profileScrollable(tester),
  );
  await tester.pumpAndSettle();
  expect(target.hitTestable(), findsOneWidget);
}

Future<void> _tapSave(WidgetTester tester, {bool settle = true}) async {
  FocusManager.instance.primaryFocus?.unfocus();
  await tester.pumpAndSettle();
  final save = find.byKey(const Key('me-profile-save-action'));
  await _goTo(tester, save);
  await tester.tap(save);
  if (settle) {
    await tester.pumpAndSettle();
  } else {
    await tester.pump();
  }
}

Future<void> _until(WidgetTester tester, bool Function() condition) async {
  for (var i = 0; i < 30 && !condition(); i++) {
    await tester.pump(const Duration(milliseconds: 30));
  }
  expect(condition(), isTrue);
}

class _Fixture {
  _Fixture({AuthSession initial = _alice})
    : tokens = MemoryTokenStore(session: initial);
  final MakoloDatabase database = MakoloDatabase.memory();
  final MemoryTokenStore tokens;
  late final PersonalRepository alice = PersonalRepository(
    ProfileStore(database, _alice.profileId!),
  );
  late final PersonalRepository bob = PersonalRepository(
    ProfileStore(database, _bob.profileId!),
  );
  late final MakoloApiClient api;

  void connect(MockHandler handler) {
    api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient(handler).dio,
    );
    addTearDown(api.close);
    addTearDown(database.close);
  }

  Widget screen(PersonalRepository personal) => MaterialApp(
    home: MeProfileScreen(api: api, personal: personal),
  );
}

void main() {
  PresentationHarness.testWithLocalStorage(
    'stale Profile editor cannot read or cache foreign Accounts owner',
    (tester) async {
      final f = _Fixture(initial: _bob);
      final reads = <String?>[];
      f.connect((r) async {
        if (r.url.path == '/api/v1/accounts/auth/me/') {
          reads.add(_bearer(r));
          return _account(_profileFor(r));
        }
        throw StateError('Unexpected path: ${r.url.path}');
      });
      await tester.pumpWidget(f.screen(f.alice));
      await tester.pumpAndSettle();
      final editor = await f.alice.store.readProjection(_editor);
      final email = await f.alice.store.readProjection(_email);
      expect(
        {
          'foreign_reads': reads,
          'stored_editor': editor?.payload,
          'stored_email': email?.payload,
          'foreign_first_name_visible': find.text('Bob').evaluate().isNotEmpty,
        },
        {
          'foreign_reads': isEmpty,
          'stored_editor': isNull,
          'stored_email': isNull,
          'foreign_first_name_visible': false,
        },
      );
      expect(f.tokens.session?.sameCredentials(_bob), isTrue);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'switch before saving Alice edit must never PATCH Bob credentials',
    (tester) async {
      final f = _Fixture();
      final mutations = <String?>[];
      final followups = <String?>[];
      f.connect((r) async {
        switch (r.url.path) {
          case '/api/v1/accounts/auth/me/':
            return _account(_profileFor(r));
          case '/api/v1/accounts/auth/profile/update/':
            mutations.add(_bearer(r));
            expect(
              jsonDecode(r.body),
              containsPair('bio', 'Brouillon Alice non soumis'),
            );
            return _account(_profileFor(r));
          case '/api/v1/me/':
            followups.add(_bearer(r));
            return _me(_profileFor(r));
          default:
            throw StateError('Unexpected path: ${r.url.path}');
        }
      });
      await tester.pumpWidget(f.screen(f.alice));
      await tester.pumpAndSettle();
      final bio = find.widgetWithText(TextField, 'À propos');
      await _goTo(tester, bio);
      await tester.enterText(bio, 'Brouillon Alice non soumis');
      f.tokens.session = _bob;
      await _tapSave(tester);
      final old = await f.alice.store.readProjection(_editor);
      expect(
        {
          'mutations': mutations,
          'followups': followups,
          'cached_bio': old?.payload['bio'],
          'foreign_credentials_preserved': f.tokens.session?.sameCredentials(
            _bob,
          ),
        },
        {
          'mutations': isEmpty,
          'followups': isEmpty,
          'cached_bio': 'Présentation Alice synthétique',
          'foreign_credentials_preserved': true,
        },
      );
      expect(find.text('Modifications enregistrées.'), findsNothing);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'switch during an identifier dialog must never PATCH Bob or confirm old edit',
    (tester) async {
      final f = _Fixture();
      final mutations = <String?>[];
      f.connect((r) async {
        if (r.url.path == '/api/v1/accounts/auth/me/') {
          return _account(_profileFor(r));
        }
        if (r.url.path == '/api/v1/accounts/auth/identifier/') {
          mutations.add(_bearer(r));
          expect(jsonDecode(r.body), {'username': 'alice-nouvelle'});
          return const MockResponse(
            '{"user":{"username":"alice-nouvelle"}}',
            200,
          );
        }
        if (r.url.path == '/api/v1/me/') return _me(_profileFor(r));
        throw StateError('Unexpected path: ${r.url.path}');
      });
      await tester.pumpWidget(f.screen(f.alice));
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('Modifier Identifiant Makolo'));
      await tester.pumpAndSettle();
      final field = find.descendant(
        of: find.byType(AlertDialog),
        matching: find.byType(TextField),
      );
      await tester.enterText(field, 'alice-nouvelle');
      f.tokens.session = _bob;
      await tester.tap(find.text('Modifier').last);
      await tester.pumpAndSettle();
      expect(
        {
          'mutations': mutations,
          'old_edit_confirmed': find
              .text('alice-nouvelle')
              .evaluate()
              .isNotEmpty,
          'foreign_credentials_preserved': f.tokens.session?.sameCredentials(
            _bob,
          ),
        },
        {
          'mutations': isEmpty,
          'old_edit_confirmed': false,
          'foreign_credentials_preserved': true,
        },
      );
    },
  );

  PresentationHarness.testWithLocalStorage(
    'rebinding to Bob removes the old owner identifier overlay',
    (tester) async {
      final f = _Fixture();
      final mutations = <String?>[];
      f.connect((r) async {
        if (r.url.path == '/api/v1/accounts/auth/me/') {
          return _account(_profileFor(r));
        }
        if (r.url.path == '/api/v1/accounts/auth/identifier/') {
          mutations.add(_bearer(r));
          return const MockResponse('{}', 200);
        }
        throw StateError('Unexpected path');
      });
      await tester.pumpWidget(f.screen(f.alice));
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('Modifier Identifiant Makolo'));
      await tester.pumpAndSettle();
      expect(find.byType(AlertDialog), findsOneWidget);
      final field = find.descendant(
        of: find.byType(AlertDialog),
        matching: find.byType(TextField),
      );
      expect(tester.widget<TextField>(field).controller!.text, 'alice-owner');
      f.tokens.session = _bob;
      await tester.pumpWidget(f.screen(f.bob));
      await tester.pumpAndSettle();
      expect(find.byType(AlertDialog), findsNothing);
      expect(tester.takeException(), isNull);
      expect(find.text('bob-owner'), findsOneWidget);
      expect(find.text('alice-owner'), findsNothing);
      expect(mutations, isEmpty);
      expect(f.tokens.session?.sameCredentials(_bob), isTrue);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'late Alice Accounts read cannot populate Bob editor or cache after rebind',
    (tester) async {
      final f = _Fixture();
      final a = Completer<MockResponse>();
      final reads = <String?>[];
      f.connect((r) async {
        if (r.url.path != '/api/v1/accounts/auth/me/') {
          throw StateError('Unexpected path');
        }
        reads.add(_bearer(r));
        if (_profileFor(r) == _alice.profileId) return a.future;
        return _account(_bob.profileId!);
      });
      await tester.pumpWidget(f.screen(f.alice));
      await _until(tester, () => reads.length == 1);
      f.tokens.session = _bob;
      await tester.pumpWidget(f.screen(f.bob));
      await tester.pump(Duration.zero);
      a.complete(_account(_alice.profileId!));
      await tester.pumpAndSettle();
      final editor = await f.bob.store.readProjection(_editor);
      final email = await f.bob.store.readProjection(_email);
      expect(
        {
          'reads': reads,
          'bob_cache': editor?.payload['first_name'],
          'bob_email': email?.payload['email'],
          'render_alice': find.text('Alice').evaluate().isNotEmpty,
          'render_bob': find.text('Bob').evaluate().isNotEmpty,
        },
        {
          'reads': ['Bearer access-a', 'Bearer access-b'],
          'bob_cache': 'Bob',
          'bob_email': 'bob@example.test',
          'render_alice': false,
          'render_bob': true,
        },
      );
    },
  );

  PresentationHarness.testWithLocalStorage(
    'late confirmed Alice PATCH does not write Alice editor or refresh Bob scope',
    (tester) async {
      final f = _Fixture();
      final saved = Completer<MockResponse>();
      final mutations = <String?>[];
      final refreshes = <String?>[];
      f.connect((r) async {
        if (r.url.path == '/api/v1/accounts/auth/me/') {
          return _account(_profileFor(r));
        }
        if (r.url.path == '/api/v1/accounts/auth/profile/update/') {
          mutations.add(_bearer(r));
          expect(
            jsonDecode(r.body),
            containsPair('bio', 'Edit Alice confirmé'),
          );
          return saved.future;
        }
        if (r.url.path == '/api/v1/me/') {
          refreshes.add(_bearer(r));
          return _me(_profileFor(r));
        }
        throw StateError('Unexpected path');
      });
      await tester.pumpWidget(f.screen(f.alice));
      await tester.pumpAndSettle();
      final bio = find.widgetWithText(TextField, 'À propos');
      await _goTo(tester, bio);
      await tester.enterText(bio, 'Edit Alice confirmé');
      await _tapSave(tester, settle: false);
      await _until(tester, () => mutations.isNotEmpty);
      f.tokens.session = _bob;
      await tester.pumpWidget(f.screen(f.bob));
      await tester.pump(Duration.zero);
      saved.complete(_account(_alice.profileId!));
      await tester.pumpAndSettle();
      final editor = await f.bob.store.readProjection(_editor);
      expect(
        {
          'mutations': mutations,
          'refreshes': refreshes,
          'bob_cache': editor?.payload['bio'],
          'old_confirmation': find
              .text('Modifications enregistrées.')
              .evaluate()
              .isNotEmpty,
          'bob_session': f.tokens.session?.sameCredentials(_bob),
        },
        {
          'mutations': ['Bearer access-a'],
          'refreshes': isEmpty,
          'bob_cache': 'Présentation Bob synthétique',
          'old_confirmation': false,
          'bob_session': true,
        },
      );
    },
  );

  PresentationHarness.testWithLocalStorage(
    'switch while photo confirmation is open must not upload Alice file as Bob',
    (tester) async {
      final f = _Fixture();
      final uploads = <String?>[];
      f.connect((r) async {
        if (r.url.path == '/api/v1/accounts/auth/me/') {
          return _account(_profileFor(r));
        }
        if (r.url.path == '/api/v1/accounts/auth/profile/update/') {
          uploads.add(_bearer(r));
          return _account(_profileFor(r));
        }
        if (r.url.path == '/api/v1/me/') return _me(_profileFor(r));
        throw StateError('Unexpected path');
      });
      final temp = Directory.systemTemp.createTempSync('makolo-scope-');
      addTearDown(() => temp.deleteSync(recursive: true));
      final file = File('${temp.path}/photo.png');
      file.writeAsBytesSync(
        base64Decode(
          'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aP1sAAAAASUVORK5CYII=',
        ),
      );
      const picker = MethodChannel('plugins.flutter.io/image_picker');
      final messenger =
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(picker, (call) async {
        expect(call.method, 'pickImage');
        return file.path;
      });
      addTearDown(() => messenger.setMockMethodCallHandler(picker, null));
      await tester.pumpWidget(f.screen(f.alice));
      await tester.pumpAndSettle();
      await _goTo(tester, find.text('Modifier la photo'));
      await tester.tap(find.text('Modifier la photo'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Choisir une photo'));
      // The real file validation awaits Dart IO; allow it to complete outside
      // the fake clock while keeping all UI actions on the widget test clock.
      for (
        var i = 0;
        i < 30 && find.text('Confirmer').evaluate().isEmpty;
        i++
      ) {
        await tester.runAsync(
          () => Future<void>.delayed(const Duration(milliseconds: 20)),
        );
        await tester.pump(const Duration(milliseconds: 30));
      }
      expect(find.text('Confirmer'), findsOneWidget);
      f.tokens.session = _bob;
      await tester.tap(find.text('Confirmer'));
      for (var i = 0; i < 20; i++) {
        await tester.runAsync(
          () => Future<void>.delayed(const Duration(milliseconds: 20)),
        );
        await tester.pump(const Duration(milliseconds: 30));
      }
      await tester.pumpAndSettle();
      expect(
        {
          'uploads': uploads,
          'bob_session': f.tokens.session?.sameCredentials(_bob),
        },
        {'uploads': isEmpty, 'bob_session': true},
      );
    },
  );
}
