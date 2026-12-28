import 'package:flutter/material.dart';

import '../../auth/token_store.dart';
import '../../network/makolo_api_client.dart';
import '../../platform/links/external_url_opener.dart';

/// The server owns consent and withdrawal. Preparation is not execution.
/// Security-sensitive status is not persisted or queued offline.
class AccountMergePreparationScreen extends StatefulWidget {
  const AccountMergePreparationScreen({
    super.key,
    required this.api,
    required this.tokens,
    required this.profileId,
  });

  final MakoloApiClient api;
  final TokenStore tokens;
  final String profileId;

  @override
  State<AccountMergePreparationScreen> createState() =>
      _AccountMergePreparationScreenState();
}

class _AccountMergePreparationScreenState
    extends State<AccountMergePreparationScreen> {
  static const _path = 'api/v1/accounts/account/merge/preparation/';
  List<Map<String, dynamic>>? _preparations;
  bool _busy = false;
  String? _error;

  Map<String, String> get _headers => {'X-Makolo-Profile': widget.profileId};

  Future<bool> _currentProfile() async =>
      (await widget.tokens.readSession())?.profileId == widget.profileId;

  @override
  void initState() {
    super.initState();
    _read();
  }

  Future<void> _read() async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      if (!await _currentProfile()) throw StateError('Profil modifié');
      final response = (await widget.api.get(
        _path,
        headers: _headers,
      )).jsonObject();
      if (!await _currentProfile()) throw StateError('Profil modifié');
      final values = response['preparations'] as List<dynamic>;
      if (!mounted) return;
      setState(() {
        _preparations = values.cast<Map<String, dynamic>>();
      });
    } on Object {
      if (mounted) {
        setState(() {
          _preparations = null;
          _error = 'Impossible de consulter la préparation. Réessayez.';
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _withdraw(String requestId) async {
    if (_busy) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Arrêter la préparation ?'),
        content: const Text('La demande sera arrêtée pour tous les comptes.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Annuler'),
          ),
          TextButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Arrêter'),
          ),
        ],
      ),
    );
    if (!mounted || confirmed != true || _busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      if (!await _currentProfile()) throw StateError('Profil modifié');
      final result = (await widget.api.post(
        '$_path$requestId/withdraw/',
        headers: _headers,
      )).jsonObject();
      if (!await _currentProfile()) throw StateError('Profil modifié');
      if (result['status'] != 'declined' && result['status'] != 'cancelled') {
        throw StateError('Arrêt non confirmé');
      }
      if (!mounted) return;
      setState(() {
        _preparations = _preparations
            ?.where((item) => item['request_id'] != requestId)
            .toList();
      });
    } on Object {
      if (mounted) {
        setState(() {
          _preparations = null;
          _error = 'L’arrêt n’est pas confirmé. Vérifiez la demande.';
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _openWeb() async {
    final base = widget.api.baseUri;
    var opened = false;
    try {
      opened = await openExternalUrl(
        Uri(
          scheme: base.scheme,
          host: base.host,
          port: base.hasPort ? base.port : null,
          path: '/account/merge/preparation/',
        ),
      );
    } on Object {
      // Explicit action failure: offer a concrete recovery.
    }
    if (!opened && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Impossible d’ouvrir Makolo sur le Web.')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final preparations = _preparations;
    return Scaffold(
      appBar: AppBar(title: const Text('Préparation de fusion')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          const Text(
            'Aucun compte ni patrimoine n’est modifié pendant la préparation.',
          ),
          if (_busy) const LinearProgressIndicator(),
          if (_error != null) ...[
            Text(_error!),
            TextButton(
              onPressed: _busy ? null : _read,
              child: const Text('Réessayer'),
            ),
          ],
          if (preparations != null && preparations.isEmpty)
            const ListTile(title: Text('Aucune préparation en cours.')),
          if (preparations != null)
            for (final item in preparations)
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(
                  item['is_destination'] == true
                      ? 'Compte à conserver'
                      : 'Compte concerné',
                ),
                subtitle: Text(
                  item['all_consents_current'] == true
                      ? 'Consentements reçus. Fusion non disponible.'
                      : '${item['current_consent_count']} consentement(s) sur ${item['participant_count']}.',
                ),
                trailing: TextButton(
                  onPressed: _busy
                      ? null
                      : () => _withdraw(item['request_id'] as String),
                  child: const Text('Arrêter'),
                ),
              ),
          const SizedBox(height: 20),
          TextButton(
            onPressed: _openWeb,
            child: const Text('Préparer ou confirmer sur le Web'),
          ),
        ],
      ),
    );
  }
}
