import 'dart:async';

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
    extends State<AccountMergePreparationScreen>
    with WidgetsBindingObserver {
  static const _path = 'api/v1/accounts/account/merge/preparation/';
  List<Map<String, dynamic>>? _preparations;
  AuthSession? _snapshotSession;
  bool _busy = false;
  bool _confirming = false;
  bool get _working => _busy || _confirming;
  bool _refreshPending = false;
  int _generation = 0;
  String? _error;

  bool _active(int generation) => mounted && _generation == generation;
  Map<String, String> _headers(String profile) => {'X-Makolo-Profile': profile};

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    unawaited(_read());
  }

  @override
  void didUpdateWidget(covariant AccountMergePreparationScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.profileId != widget.profileId ||
        oldWidget.tokens != widget.tokens ||
        oldWidget.api != widget.api) {
      _generation++;
      _snapshotSession = null;
      _preparations = null;
      _error = null;
      _busy = false;
      _confirming = false;
      _refreshPending = false;
      unawaited(_read());
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) unawaited(_read());
  }

  @override
  void dispose() {
    _generation++;
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  void _finish(int generation) {
    if (!_active(generation)) return;
    final refresh = _refreshPending;
    setState(() {
      _busy = false;
      _confirming = false;
      _refreshPending = false;
    });
    if (refresh) unawaited(_read());
  }

  Future<void> _read() async {
    if (!mounted) return;
    if (_working) {
      _refreshPending = true;
      return;
    }
    final generation = ++_generation;
    final api = widget.api;
    final tokens = widget.tokens;
    final profile = widget.profileId;
    setState(() {
      _busy = true;
      _error = null;
      // A preparation is deliberately ephemeral security-sensitive state.
      // Do not carry the old confirmation surface into a new login.
      _preparations = null;
      _snapshotSession = null;
    });
    try {
      final session = await tokens.readSession();
      if (session == null || session.profileId != profile) {
        throw StateError('Compte modifié');
      }
      if (!_active(generation)) return;
      final response = (await api.get(
        _path,
        headers: _headers(profile),
        expectedProfileId: profile,
      )).jsonObject();
      final currentSession = await tokens.readSession();
      if (!_active(generation)) return;
      if (!session.sameLineage(currentSession)) {
        throw StateError('Compte modifié');
      }
      final values = response['preparations'];
      if (response['execution_available'] != false || values is! List) {
        throw const FormatException('Préparation non reconnue');
      }
      final preparations = <Map<String, dynamic>>[];
      for (final value in values) {
        if (value is! Map<String, dynamic> ||
            value['request_id'] is! String ||
            value['execution_available'] != false) {
          throw const FormatException('Préparation non reconnue');
        }
        // An owner request may have elapsed while its status was read.
        if (value['status'] == 'open') preparations.add(value);
      }
      setState(() {
        _preparations = preparations;
        _snapshotSession = currentSession;
      });
    } on Object {
      if (_active(generation)) {
        setState(() {
          _preparations = null;
          _snapshotSession = null;
          _error = 'Impossible de consulter la préparation. Réessayez.';
        });
      }
    } finally {
      _finish(generation);
    }
  }

  Future<void> _withdraw(String requestId) async {
    if (_working || !mounted) return;
    final generation = ++_generation;
    final api = widget.api;
    final tokens = widget.tokens;
    final profile = widget.profileId;
    // The visible owner state and the confirmation belong to this exact login,
    // not merely to an identical Profile after another login.
    final session = _snapshotSession;
    var dispatchStarted = false;
    setState(() {
      _confirming = true;
      _error = null;
    });
    try {
      if (session == null ||
          session.profileId != profile ||
          !session.sameLineage(await tokens.readSession())) {
        throw StateError('Compte modifié');
      }
      if (!mounted || !_active(generation)) return;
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
      if (!_active(generation)) return;
      if (!session.sameLineage(await tokens.readSession())) {
        throw StateError('Compte modifié');
      }
      if (!_active(generation) || confirmed != true) return;
      setState(() {
        _confirming = false;
        _busy = true;
      });
      dispatchStarted = true;
      final result = (await api.postForSession(
        '$_path$requestId/withdraw/',
        expectedSession: session,
        headers: _headers(profile),
      )).jsonObject();
      final currentSession = await tokens.readSession();
      if (!_active(generation)) return;
      if (!session.sameLineage(currentSession)) {
        throw StateError('Compte modifié');
      }
      if (result['request_id'] != requestId ||
          result['execution_available'] != false ||
          !const {'declined', 'cancelled'}.contains(result['status'])) {
        throw StateError('Arrêt non confirmé');
      }
      // The exact request was closed by Accounts. Re-read the current owner
      // list instead of inferring that there are no other preparations.
      setState(() {
        _preparations = null;
        _snapshotSession = null;
        _refreshPending = true;
      });
    } on Object {
      if (_active(generation)) {
        setState(() {
          _preparations = null;
          _snapshotSession = null;
          _error = dispatchStarted
              ? 'L’arrêt n’est pas confirmé. Vérifiez la demande.'
              : 'Votre compte a changé. Consultez à nouveau la préparation.';
        });
      }
    } finally {
      _finish(generation);
    }
  }

  Future<void> _openWeb() async {
    final generation = _generation;
    final base = widget.api.baseUri;
    final profile = widget.profileId;
    final tokens = widget.tokens;
    var opened = false;
    try {
      final current = await tokens.readSession();
      if (!_active(generation)) return;
      if (current?.profileId != profile) {
        unawaited(_read());
        return;
      }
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
    if (!opened && mounted && _active(generation)) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Impossible d’ouvrir Makolo sur le Web.')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final preparations = _preparations;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Préparation de fusion'),
        actions: [
          IconButton(
            tooltip: 'Actualiser la préparation',
            onPressed: _working ? null : _read,
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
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
              onPressed: _working ? null : _read,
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
                  onPressed: _working
                      ? null
                      : () => _withdraw(item['request_id'] as String),
                  child: const Text('Arrêter'),
                ),
              ),
          const SizedBox(height: 20),
          TextButton(
            onPressed: _working ? null : _openWeb,
            child: const Text('Gérer la préparation sur le Web'),
          ),
        ],
      ),
    );
  }
}
