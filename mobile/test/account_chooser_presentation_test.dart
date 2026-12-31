import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/auth/account_chooser_screen.dart';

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
}
