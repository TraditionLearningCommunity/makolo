import 'package:flutter/material.dart';

import '../../network/api_error.dart';
import '../../network/makolo_api_client.dart';

/// Owner action, not part of the Profile draft or the sign-up gate.
class EmailVerificationScreen extends StatefulWidget {
  const EmailVerificationScreen({super.key, required this.api});

  final MakoloApiClient api;

  @override
  State<EmailVerificationScreen> createState() =>
      _EmailVerificationScreenState();
}

class _EmailVerificationScreenState extends State<EmailVerificationScreen>
    with WidgetsBindingObserver {
  static const _path = 'api/v1/accounts/auth/email/';
  final _email = TextEditingController();
  final _password = TextEditingController();
  Map<String, dynamic>? _state;
  bool _busy = false;
  String? _error;
  String? _notice;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _email.addListener(_inputChanged);
    _read();
  }

  void _inputChanged() {
    if (mounted) setState(() {});
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed && !_busy) {
      _read();
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _email.removeListener(_inputChanged);
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _read({bool explicit = false}) async {
    if (_busy) return;
    setState(() => _busy = true);
    try {
      final response = await widget.api.get(_path);
      final value = response.jsonObject();
      if (!mounted) return;
      final initial = _state == null;
      setState(() {
        _state = value;
        _error = null;
        if (value['email_verified'] == true && value['pending_email'] == null) {
          _notice = null;
        } else if (explicit) {
          _notice = 'Votre adresse n’est pas encore confirmée.';
        }
      });
      if (initial) {
        _email.text = (value['pending_email'] ?? value['email'] ?? '')
            .toString();
      }
    } on Object {
      if (mounted && (_state == null || explicit)) {
        setState(
          () => _error = 'Impossible de consulter votre adresse. Réessayez.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  String _message(Object error) {
    if (error is MakoloApiError) {
      final field = error.fields['email'];
      if (field is List && field.isNotEmpty) return field.first.toString();
      if (error.statusCode == 429) {
        return 'Patientez avant de demander un nouveau lien.';
      }
    }
    return 'Le lien n’a pas pu être envoyé. Réessayez.';
  }

  Future<void> _send() async {
    if (_busy || _state == null) return;
    final email = _email.text.trim().toLowerCase();
    if (email.isEmpty || !email.contains('@')) {
      setState(() => _error = 'Indiquez une adresse e-mail valide.');
      return;
    }
    FocusManager.instance.primaryFocus?.unfocus();
    setState(() {
      _busy = true;
      _error = null;
      _notice = null;
    });
    try {
      final result = (await widget.api.post(
        _path,
        body: {
          'email': email,
          if (email != _state?['email']) 'password': _password.text,
        },
      )).jsonObject();
      if (!mounted) return;
      _password.clear();
      setState(() {
        _state = result;
        _notice = result['email_delivery'] == 'external'
            ? 'Lien envoyé. Consultez votre boîte e-mail.'
            : 'Aucun e-mail n’a été envoyé à votre boîte. L’envoi réel n’est pas configuré.';
      });
    } on Object catch (error) {
      if (mounted) setState(() => _error = _message(error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = _state;
    final current = state?['email'] as String?;
    final verified = state?['email_verified'] == true;
    final pending = state?['pending_email'] as String?;
    final changing = _email.text.trim().toLowerCase() != current;
    final hasPassword = state?['has_password'] == true;
    return Scaffold(
      appBar: AppBar(title: const Text('Adresse e-mail')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          if (state == null) ...[
            if (_busy) const LinearProgressIndicator(),
            if (_error != null) ...[
              Text(_error!),
              TextButton(
                onPressed: _busy ? null : () => _read(explicit: true),
                child: const Text('Réessayer'),
              ),
            ],
          ] else ...[
            if (current != null)
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(current),
                subtitle: Text(
                  verified ? 'Adresse vérifiée' : 'Adresse non vérifiée',
                ),
                leading: Icon(
                  verified ? Icons.verified_outlined : Icons.email_outlined,
                ),
              ),
            if (!verified)
              const Text(
                'Une adresse vérifiée vous permet de récupérer votre compte si vous oubliez votre mot de passe.',
              ),
            if (pending != null)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Text(
                  'Confirmation en attente pour $pending. Votre adresse actuelle reste inchangée.',
                ),
              ),
            const SizedBox(height: 20),
            TextField(
              controller: _email,
              enabled: !_busy,
              keyboardType: TextInputType.emailAddress,
              autocorrect: false,
              decoration: const InputDecoration(
                labelText: 'Adresse e-mail',
                border: OutlineInputBorder(),
              ),
            ),
            if (changing && hasPassword) ...[
              const SizedBox(height: 12),
              TextField(
                controller: _password,
                enabled: !_busy,
                obscureText: true,
                enableSuggestions: false,
                autocorrect: false,
                decoration: const InputDecoration(
                  labelText: 'Mot de passe actuel',
                  border: OutlineInputBorder(),
                ),
              ),
            ],
            if (changing && !hasPassword)
              const Padding(
                padding: EdgeInsets.only(top: 12),
                child: Text(
                  'Pour changer d’adresse, définissez d’abord un mot de passe depuis la récupération du compte.',
                ),
              ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 12),
                child: Semantics(
                  liveRegion: true,
                  child: Text(
                    _error!,
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.error,
                    ),
                  ),
                ),
              ),
            if (_notice != null)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 12),
                child: Semantics(liveRegion: true, child: Text(_notice!)),
              ),
            const SizedBox(height: 12),
            if (changing || !verified)
              FilledButton(
                onPressed: _busy || (changing && !hasPassword) ? null : _send,
                child: Text(
                  pending == null
                      ? 'Envoyer le lien de confirmation'
                      : 'Renvoyer le lien',
                ),
              ),
            if (pending != null)
              TextButton(
                onPressed: _busy ? null : () => _read(explicit: true),
                child: const Text('J’ai confirmé mon adresse'),
              ),
            if (_busy) const LinearProgressIndicator(),
          ],
        ],
      ),
    );
  }
}
