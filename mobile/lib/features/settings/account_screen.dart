import 'package:flutter/material.dart';

import '../../app/runtime/app_runtime.dart';
import '../../auth/token_store.dart';
import '../../design/makolo_theme.dart';
import '../../platform/links/legal_page_links.dart';
import 'email_verification_screen.dart';
import 'account_merge_preparation_screen.dart';

class AccountScreen extends StatelessWidget {
  const AccountScreen({
    super.key,
    required this.runtime,
    required this.onChangePassword,
    required this.onRememberedAccounts,
  });

  final AppRuntime runtime;
  final VoidCallback onChangePassword;
  final VoidCallback onRememberedAccounts;

  Future<DeviceAccount?> _currentAccount() async {
    final profileId = runtime.session?.profileId;
    if (profileId == null) return null;
    final accounts = await runtime.tokens.listAccounts();
    for (final account in accounts) {
      if (account.profileId == profileId) return account;
    }
    return null;
  }

  @override
  Widget build(BuildContext context) {
    final baseUri = runtime.api?.baseUri ?? runtime.config?.api.baseUri;
    return Scaffold(
      appBar: AppBar(title: const Text('Sécurité et appareils')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(
          MakoloSpacing.inner,
          MakoloSpacing.md,
          MakoloSpacing.inner,
          MakoloSpacing.xl,
        ),
        children: [
          Text(
            'Accès au compte',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          FutureBuilder<DeviceAccount?>(
            future: _currentAccount(),
            builder: (context, snapshot) {
              final account = snapshot.data;
              if (account == null) {
                return const ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(Icons.person_outline),
                  title: Text('Compte Makolo'),
                );
              }
              return ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.person_outline),
                title: Text(account.publicIdentifier),
              );
            },
          ),
          if (runtime.api != null)
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.email_outlined),
              title: const Text('Adresse e-mail'),
              subtitle: const Text('Récupération du compte'),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => Navigator.of(context).push<void>(
                MaterialPageRoute(
                  builder: (_) => EmailVerificationScreen(api: runtime.api!),
                ),
              ),
            ),
          ListTile(
            contentPadding: EdgeInsets.zero,
            leading: const Icon(Icons.key_outlined),
            title: const Text('Changer le mot de passe'),
            trailing: const Icon(Icons.chevron_right),
            onTap: onChangePassword,
          ),
          if (runtime.api != null && runtime.session?.profileId != null)
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.manage_accounts_outlined),
              title: const Text('Préparation de fusion'),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => Navigator.of(context).push<void>(
                MaterialPageRoute(
                  builder: (_) => AccountMergePreparationScreen(
                    api: runtime.api!,
                    tokens: runtime.tokens,
                    profileId: runtime.session!.profileId!,
                  ),
                ),
              ),
            ),
          const Divider(),
          Text('Appareil', style: Theme.of(context).textTheme.titleMedium),
          ListTile(
            contentPadding: EdgeInsets.zero,
            leading: const Icon(Icons.devices_outlined),
            title: const Text('Comptes mémorisés'),
            subtitle: const Text('Faciliter l’accès sur cet appareil.'),
            trailing: const Icon(Icons.chevron_right),
            onTap: onRememberedAccounts,
          ),
          if (baseUri != null) ...[
            const Divider(),
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.person_remove_outlined),
              title: Text(MakoloLegalPage.deletion.label),
              trailing: const Icon(Icons.open_in_new),
              onTap: () => openMakoloLegalPage(
                context,
                baseUri,
                MakoloLegalPage.deletion,
              ),
            ),
          ],
        ],
      ),
    );
  }
}
