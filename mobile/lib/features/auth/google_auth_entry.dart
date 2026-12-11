import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../app/providers.dart';
import '../../auth/auth_repository.dart';
import '../../design/makolo_theme.dart';
import '../../network/api_error.dart';
import 'auth_error_messages.dart';
import 'google_sign_in_button.dart';

class GoogleAuthEntry extends StatefulWidget {
  const GoogleAuthEntry({
    super.key,
    required this.runtime,
    required this.enabled,
    required this.onBusyChanged,
    required this.onAuthenticated,
  });

  final AppRuntime runtime;
  final bool enabled;
  final ValueChanged<bool> onBusyChanged;
  final VoidCallback onAuthenticated;

  @override
  State<GoogleAuthEntry> createState() => _GoogleAuthEntryState();
}

class _GoogleAuthEntryState extends State<GoogleAuthEntry> {
  static const _channel = MethodChannel('makolo/google_identity');
  late final Future<bool> _available = _checkAvailability();
  bool _busy = false;
  String? _error;

  Future<bool> _checkAvailability() async {
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) return false;
    final api = widget.runtime.api;
    if (api == null) return false;
    try {
      final response = await api.publicGet(
        'api/v1/accounts/auth/google/challenge/',
      );
      return response.jsonObject()['available'] == true;
    } on Object {
      return false;
    }
  }

  Future<void> _signIn() async {
    if (_busy || !widget.enabled) return;
    final api = widget.runtime.api;
    if (api == null) return;
    FocusManager.instance.primaryFocus?.unfocus();
    setState(() {
      _busy = true;
      _error = null;
    });
    widget.onBusyChanged(true);
    var authenticated = false;
    try {
      final challenge = (await api.publicPost(
        'api/v1/accounts/auth/google/challenge/',
      )).jsonObject();
      if (!mounted) return;
      final nonce = challenge['nonce'] as String;
      final token = await _channel.invokeMethod<String>('signIn', {
        'client_id': challenge['client_id'] as String,
        'nonce': nonce,
      });
      if (!mounted) return;
      if (token == null) {
        setState(
          () => _error =
              'Connexion Google interrompue. Réessayez ou choisissez un autre compte.',
        );
        return;
      }
      var result = (await api.publicPost(
        'api/v1/accounts/auth/google/exchange/',
        body: {'nonce': nonce, 'id_token': token},
      )).jsonObject();
      if (!mounted) return;
      if (result['link_required'] == true) {
        final linked = await showDialog<Map<String, dynamic>>(
          context: context,
          barrierDismissible: false,
          builder: (_) => _GoogleLinkDialog(
            exchange: (password) async => (await api.publicPost(
              'api/v1/accounts/auth/google/exchange/',
              body: {'nonce': nonce, 'id_token': token, 'password': password},
            )).jsonObject(),
          ),
        );
        if (!mounted || linked == null) return;
        result = linked;
      }
      if (result['identifier_required'] == true) {
        final ticket = result['setup_ticket'] as String;
        final completed = await showDialog<Map<String, dynamic>>(
          context: context,
          barrierDismissible: false,
          builder: (_) => _IdentifierDialog(
            runtime: widget.runtime,
            ticket: ticket,
            suggestion: result['suggested_username'] as String,
            firstName: result['first_name'] as String,
          ),
        );
        if (!mounted || completed == null) return;
        result = completed;
      }
      await AuthRepository(
        api,
        widget.runtime.tokens,
      ).acceptGoogleSession(result);
      authenticated = true;
    } on PlatformException {
      final offline = await deviceIsOffline();
      if (mounted) {
        setState(
          () => _error = offline
              ? deviceOfflineMessage
              : googleUnavailableMessage,
        );
      }
    } on Object catch (error) {
      final message = await resolvedGoogleErrorMessage(error);
      if (mounted) setState(() => _error = message.isEmpty ? null : message);
    } finally {
      if (mounted) {
        setState(() => _busy = false);
        widget.onBusyChanged(false);
        if (authenticated) widget.onAuthenticated();
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<bool>(
      future: _available,
      builder: (context, snapshot) {
        if (snapshot.data != true) return const SizedBox.shrink();
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            MakoloGoogleSignInButton(
              onPressed: widget.enabled && !_busy ? _signIn : null,
            ),
            if (_busy) const LinearProgressIndicator(),
            if (_error != null)
              Semantics(
                liveRegion: true,
                child: Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(
                    _error!,
                    style: const TextStyle(color: MakoloColors.danger),
                  ),
                ),
              ),
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 16),
              child: Row(
                children: [
                  Expanded(child: Divider(color: Color(0xFF8C859D))),
                  Padding(
                    padding: EdgeInsets.symmetric(horizontal: 12),
                    child: Text(
                      'ou',
                      style: TextStyle(color: MakoloColors.lightMuted),
                    ),
                  ),
                  Expanded(child: Divider(color: Color(0xFF8C859D))),
                ],
              ),
            ),
          ],
        );
      },
    );
  }
}

class _IdentifierDialog extends StatefulWidget {
  const _IdentifierDialog({
    required this.runtime,
    required this.ticket,
    required this.suggestion,
    required this.firstName,
  });

  final AppRuntime runtime;
  final String ticket;
  final String suggestion;
  final String firstName;

  @override
  State<_IdentifierDialog> createState() => _IdentifierDialogState();
}

class _IdentifierDialogState extends State<_IdentifierDialog> {
  late final _username = TextEditingController(text: widget.suggestion);
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _username.dispose();
    super.dispose();
  }

  Future<void> _complete() async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final response = await widget.runtime.api!.publicPost(
        'api/v1/accounts/auth/google/complete/',
        body: {
          'setup_ticket': widget.ticket,
          'username': _username.text.trim(),
        },
      );
      if (mounted) Navigator.of(context).pop(response.jsonObject());
    } on Object catch (error) {
      final message =
          error is MakoloApiError && error.fields.containsKey('username')
          ? 'Cet identifiant ne peut pas être utilisé. Choisissez-en un autre.'
          : error is MakoloApiError && error.statusCode == 401
          ? 'Cette demande a expiré. Reconnectez-vous avec Google.'
          : await resolvedAuthErrorMessage(
              error,
              fallback: 'Impossible de confirmer votre identifiant. Réessayez.',
            );
      if (mounted) setState(() => _error = message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return PopScope(
      canPop: !_busy,
      child: AlertDialog(
        title: Text(
          widget.firstName.isEmpty
              ? 'Bienvenue sur Makolo.'
              : 'Bienvenue, ${widget.firstName}.',
        ),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Text('Choisissez votre identifiant Makolo.'),
              const SizedBox(height: 16),
              TextField(
                controller: _username,
                enabled: !_busy,
                maxLength: 30,
                autocorrect: false,
                textCapitalization: TextCapitalization.none,
                decoration: InputDecoration(
                  labelText: 'Identifiant Makolo',
                  prefixText: '@',
                  errorText: _error,
                  errorMaxLines: 4,
                ),
              ),
              const Text(
                'C’est sous cet identifiant que les autres pourront vous retrouver.',
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: _busy ? null : () => Navigator.of(context).pop(),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: _busy ? null : _complete,
            child: const Text('Continuer'),
          ),
        ],
      ),
    );
  }
}

class _GoogleLinkDialog extends StatefulWidget {
  const _GoogleLinkDialog({required this.exchange});

  final Future<Map<String, dynamic>> Function(String password) exchange;

  @override
  State<_GoogleLinkDialog> createState() => _GoogleLinkDialogState();
}

class _GoogleLinkDialogState extends State<_GoogleLinkDialog> {
  final _password = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _password.dispose();
    super.dispose();
  }

  Future<void> _confirm() async {
    if (_busy || _password.text.isEmpty) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await widget.exchange(_password.text);
      if (result['link_required'] == true) {
        if (mounted)
          setState(() => _error = 'Confirmez votre mot de passe Makolo.');
        return;
      }
      if (mounted) Navigator.of(context).pop(result);
    } on Object catch (error) {
      final fields = error is MakoloApiError ? error.fields['password'] : null;
      final message = fields is List && fields.isNotEmpty
          ? fields.first.toString()
          : await resolvedAuthErrorMessage(
              error,
              fallback: 'Association impossible. Réessayez.',
            );
      if (mounted) setState(() => _error = message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return PopScope(
      canPop: !_busy,
      child: AlertDialog(
        title: const Text('Retrouvez votre compte Makolo'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Text(
                'Confirmez une seule fois votre mot de passe Makolo pour associer Google à votre compte existant.',
              ),
              const SizedBox(height: 16),
              TextField(
                controller: _password,
                enabled: !_busy,
                obscureText: true,
                autocorrect: false,
                enableSuggestions: false,
                decoration: InputDecoration(
                  labelText: 'Mot de passe Makolo',
                  errorText: _error,
                  errorMaxLines: 4,
                ),
                onSubmitted: (_) => _confirm(),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: _busy ? null : () => Navigator.of(context).pop(),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: _busy ? null : _confirm,
            child: const Text('Associer et continuer'),
          ),
        ],
      ),
    );
  }
}
