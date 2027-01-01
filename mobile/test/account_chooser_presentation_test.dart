import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/auth/account_chooser_screen.dart';
import 'package:makolo_mobile/navigation/profile_avatar_image.dart';
import 'package:makolo_mobile/navigation/profile_portrait_store.dart';

import 'fakes.dart';

class _RetryingAccountStore extends MemoryTokenStore {
  int reads = 0;

  @override
  Future<List<DeviceAccount>> listAccounts() async {
    if (reads++ == 0) throw StateError('Synthetic local read failure');
    return super.listAccounts();
  }
}

Future<void> _pumpChooser(
  WidgetTester tester,
  MemoryTokenStore tokens, {
  ValueChanged<String>? onUsePassword,
  VoidCallback? onClose,
  VoidCallback? onAddAccount,
  double textScale = 1,
}) async {
  final runtime = AppRuntime(
    tokens: tokens,
    session: tokens.session,
    recovery: SessionRecoveryController(),
  );
  await tester.pumpWidget(
    ProviderScope(
      child: MaterialApp(
        theme: buildMakoloLightTheme(),
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context)
              .copyWith(textScaler: TextScaler.linear(textScale)),
          child: child!,
        ),
        home: DeviceAccountsScreen(
          runtime: runtime,
          onUsePassword: onUsePassword ?? (_) {},
          onAddAccount: onAddAccount ?? () {},
          onClose: onClose,
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

DeviceAccount _account(
  String id,
  String username,
  String name,
  DateTime date,
) => DeviceAccount(
  profileId: id,
  username: username,
  displayName: name,
  hasQuickAccess: false,
  lastUsedAt: date,
);

void main() {
  testWidgets(
    'remembered accounts prefer name initials and show only relevant status',
    (tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      const active = AuthSession(
        accessToken: 'synthetic-active',
        refreshToken: 'synthetic-active-refresh',
        profileId: 'a',
      );
      const remembered = AuthSession(
        accessToken: 'synthetic-remembered',
        refreshToken: 'synthetic-remembered-refresh',
        profileId: 'b',
      );
      final tokens = MemoryTokenStore(session: active);
      await tokens.saveAccount(
        _account('a', 'beta', 'Alain Kabeya', DateTime.utc(2026, 12, 31)),
        quickAccessSession: active,
      );
      await tokens.saveAccount(
        _account('b', 'bravo', '@bravo', DateTime.utc(2026, 12, 30)),
        quickAccessSession: remembered,
      );
      await tokens.saveAccount(
        _account('c', 'zulu', 'Grâce Ilunga', DateTime.utc(2026, 12, 29)),
      );
      String? loginRequested;
      var closed = false;
      await _pumpChooser(
        tester,
        tokens,
        onUsePassword: (id) => loginRequested = id,
        onClose: () => closed = true,
      );
      expect(find.text('AK'), findsOneWidget);
      expect(find.text('B'), findsOneWidget);
      expect(find.text('GI'), findsOneWidget);
      expect(find.text('Compte actuel'), findsOneWidget);
      expect(find.text('Accès rapide disponible'), findsNothing);
      expect(find.text('Mot de passe requis'), findsOneWidget);
      expect(tester.getTopLeft(find.text('Alain Kabeya')).dy, lessThan(245));
      await tester.ensureVisible(find.text('Grâce Ilunga'));
      await tester.tap(find.text('Grâce Ilunga'));
      await tester.pump();
      expect(loginRequested, 'zulu');
      expect(await tokens.readSession(), active);
      await tester.ensureVisible(find.byTooltip('Fermer'));
      await tester.tap(find.byTooltip('Fermer'));
      expect(closed, isTrue);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('large text keeps add account and password routes reachable', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(320, 568);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final tokens = MemoryTokenStore();
    for (var index = 0; index < 5; index++) {
      await tokens.saveAccount(
        _account(
          'p$index',
          'reader$index',
          'Lecteur Makolo $index',
          DateTime.utc(2026, 12, 20 + index),
        ),
      );
    }
    var added = false;
    String? requested;
    await _pumpChooser(
      tester,
      tokens,
      textScale: 2,
      onAddAccount: () => added = true,
      onUsePassword: (id) => requested = id,
    );
    final last = find.text('Lecteur Makolo 0');
    await tester.ensureVisible(last);
    await tester.tap(last);
    await tester.pump();
    expect(requested, 'reader0');
    final add = find.text('Ajouter un compte');
    await tester.ensureVisible(add);
    await tester.tap(add);
    expect(added, isTrue);
    expect(tester.takeException(), isNull);
  });

  testWidgets('local account read failure is retryable, never an empty claim', (
    tester,
  ) async {
    final tokens = _RetryingAccountStore();
    await _pumpChooser(tester, tokens);
    expect(
      find.text('Impossible de retrouver les comptes mémorisés.'),
      findsOneWidget,
    );
    expect(find.textContaining('Aucun autre compte'), findsNothing);
    await tester.tap(find.text('Réessayer'));
    await tester.pumpAndSettle();
    expect(tokens.reads, 2);
    expect(find.textContaining('Aucun autre compte'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    'Only the authenticated remembered Profile can read its private portrait',
    (tester) async {
      final root = Directory.systemTemp.createTempSync('remembered-portraits-');
      const paths = MethodChannel('plugins.flutter.io/path_provider');
      final messenger = tester.binding.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(paths, (_) async => root.path);
      addTearDown(() {
        messenger.setMockMethodCallHandler(paths, null);
        if (root.existsSync()) root.deleteSync(recursive: true);
      });
      final image = base64Decode(
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR1sAAAAASUVORK5CYII=',
      );
      await tester.runAsync(() async {
        await ProfilePortraitStore('a').save(image);
        await ProfilePortraitStore('b').save(image);
      });
      const a = AuthSession(
        accessToken: 'a',
        refreshToken: 'r',
        profileId: 'a',
        localSessionId: 'a1',
      );
      const b = AuthSession(
        accessToken: 'b',
        refreshToken: 's',
        profileId: 'b',
        localSessionId: 'b1',
      );
      final tokens = MemoryTokenStore(session: a);
      await tokens.saveAccount(
        _account('a', 'alain', 'Alain', DateTime.utc(2026, 12, 31)),
        quickAccessSession: a,
      );
      await tokens.saveAccount(
        _account('b', 'bravo', 'Bravo', DateTime.utc(2026, 12, 30)),
        quickAccessSession: b,
      );
      await _pumpChooser(tester, tokens);
      final avatar = find.byType(ProfileAvatarImage);
      expect(avatar, findsOneWidget);
      expect(tester.widget<ProfileAvatarImage>(avatar).profileId, 'a');
      for (
        var attempt = 0;
        attempt < 10 &&
            find
                .descendant(of: avatar, matching: find.byType(Image))
                .evaluate()
                .isEmpty;
        attempt++
      ) {
        await tester.runAsync(() async {
          await Future<void>.delayed(const Duration(milliseconds: 30));
        });
        await tester.pump();
      }
      expect(
        find.descendant(of: avatar, matching: find.byType(Image)),
        findsOneWidget,
      );
      await tokens.writeSession(b);
      await _pumpChooser(tester, tokens);
      expect(avatar, findsOneWidget);
      expect(tester.widget<ProfileAvatarImage>(avatar).profileId, 'b');
      await tokens.clearSession();
      await _pumpChooser(tester, tokens);
      expect(avatar, findsNothing);
      expect(find.text('Alain'), findsOneWidget);
      expect(find.text('Bravo'), findsOneWidget);
    },
  );

  testWidgets(
    'A remembered account removal confirmation cannot cross a runtime change',
    (tester) async {
      final a = MemoryTokenStore();
      final b = MemoryTokenStore();
      await a.saveAccount(
        _account('a', 'alain', 'Alain', DateTime.utc(2026, 12, 31)),
      );
      await b.saveAccount(
        _account('b', 'bravo', 'Bravo', DateTime.utc(2026, 12, 31)),
      );
      await _pumpChooser(tester, a);
      await tester.tap(find.byTooltip('Actions du compte'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Retirer de cet appareil'));
      await tester.pumpAndSettle();
      expect(find.text('Retirer ce compte de cet appareil ?'), findsOneWidget);
      await _pumpChooser(tester, b);
      expect(find.text('Retirer ce compte de cet appareil ?'), findsOneWidget);
      await tester.tap(find.widgetWithText(FilledButton, 'Retirer'));
      await tester.pumpAndSettle();
      expect((await a.listAccounts()).map((e) => e.profileId), ['a']);
      expect((await b.listAccounts()).map((e) => e.profileId), ['b']);
      expect(find.text('Bravo'), findsOneWidget);
      expect(find.text('Alain'), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );
}
