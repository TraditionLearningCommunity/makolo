import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/providers.dart';
import '../../auth/auth_repository.dart';

enum _AccountAction { switchAccount, logout }

Future<void> endMakoloAccountSession({
  required AppRuntime runtime,
  required VoidCallback onAuthenticationChanged,
}) async {
  final expected = runtime.session;
  final profileId = expected?.profileId;
  if (runtime.isClosed ||
      expected == null ||
      profileId == null ||
      !expected.sameLineage(await runtime.tokens.readSession()) ||
      runtime.isClosed) {
    return;
  }

  void localSessionEnded() {
    runtime.recovery.markLoggedOut();
    onAuthenticationChanged();
  }

  final receipt = runtime.sealPushRegistration();
  final api = runtime.api;
  if (api == null) {
    final closed = await closeLocalAccountSession(
      runtime.tokens,
      expectedProfileId: profileId,
      expectedSession: expected,
    );
    if (closed != null && await runtime.tokens.readSession() == null) {
      localSessionEnded();
    }
    return;
  }

  // Local credentials and runtime end without any wait on push transport.
  // On an older server or unobserved receipt, do not fall back to broad DELETE.
  await AuthRepository(api, runtime.tokens).logout(
    expectedProfileId: profileId,
    expectedSession: expected,
    pushRegistration: receipt,
    waitForServer: false,
    onLocalSessionEnded: localSessionEnded,
  );
}

class AccountActionsButton extends StatefulWidget {
  const AccountActionsButton({
    super.key,
    required this.runtime,
    required this.onAuthenticationChanged,
  });

  final AppRuntime runtime;
  final VoidCallback onAuthenticationChanged;

  @override
  State<AccountActionsButton> createState() => _AccountActionsButtonState();
}

class _AccountActionsButtonState extends State<AccountActionsButton> {
  bool _busy = false;

  Future<void> _handle(_AccountAction action) async {
    if (_busy) return;
    if (action == _AccountAction.switchAccount) {
      widget.runtime.recovery.markAccountSwitch();
      context.push('/accounts');
      return;
    }

    setState(() => _busy = true);
    try {
      await endMakoloAccountSession(
        runtime: widget.runtime,
        onAuthenticationChanged: widget.onAuthenticationChanged,
      );
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return PopupMenuButton<_AccountAction>(
      key: const Key('account-actions'),
      tooltip: 'Compte',
      enabled: !_busy,
      icon: const Icon(Icons.account_circle_outlined),
      onSelected: _handle,
      itemBuilder: (context) => const [
        PopupMenuItem(
          value: _AccountAction.switchAccount,
          child: ListTile(
            contentPadding: EdgeInsets.zero,
            leading: Icon(Icons.switch_account_outlined),
            title: Text('Changer de compte'),
          ),
        ),
        PopupMenuItem(
          value: _AccountAction.logout,
          child: ListTile(
            contentPadding: EdgeInsets.zero,
            leading: Icon(Icons.logout),
            title: Text('Se déconnecter'),
          ),
        ),
      ],
    );
  }
}
