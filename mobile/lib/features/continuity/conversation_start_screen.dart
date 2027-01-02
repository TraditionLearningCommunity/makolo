import 'package:flutter/material.dart';

import 'conversation_repository.dart';

/// A new direct conversation is a personal owner operation, not a generic
/// context creation. Selection is explicit and preparation creates nothing.
class ConversationStartScreen extends StatefulWidget {
  const ConversationStartScreen({
    super.key,
    required this.repository,
    required this.scopeActive,
  });

  final ConversationRepository repository;
  final bool Function() scopeActive;

  @override
  State<ConversationStartScreen> createState() =>
      _ConversationStartScreenState();
}

class _ConversationStartScreenState extends State<ConversationStartScreen> {
  final _query = TextEditingController();
  final _message = TextEditingController();
  List<Map<String, dynamic>> _candidates = [];
  List<List<String>> _intents = [];
  List<List<String>> _pendingIntents = [];
  Map<String, dynamic>? _selected;
  String? _intent;
  String? _reference;
  bool _canOpen = false;
  bool _loading = false;
  bool _sending = false;
  bool _searched = false;
  String? _error;
  int _generation = 0;

  bool get _active => mounted && widget.scopeActive();

  @override
  void dispose() {
    ++_generation;
    _query.dispose();
    _message.dispose();
    super.dispose();
  }

  void _resetSelection() {
    _selected = null;
    _message.clear();
    _intents = [];
    _pendingIntents = [];
    _intent = null;
    _reference = null;
    _canOpen = false;
  }

  Future<void> _prepare({String? recipient}) async {
    if (!_active || _sending) return;
    final request = ++_generation;
    setState(() {
      _loading = true;
      _error = null;
      _resetSelection();
      if (recipient == null) _candidates = [];
    });
    FocusScope.of(context).unfocus();
    try {
      final payload = await widget.repository.preparePersonalContact(
        query: recipient == null ? _query.text.trim() : '',
        recipient: recipient ?? '',
      );
      if (!_active || request != _generation) return;
      final selected = payload['selected'];
      setState(() {
        _searched = true;
        if (recipient == null) {
          _candidates = [
            for (final row in payload['candidates'] as List)
              if (row is Map && row['kind'] == 'profile')
                Map<String, dynamic>.from(row),
          ];
        } else if (selected is Map &&
            selected['kind'] == 'profile' &&
            selected['identifier'] == recipient) {
          _selected = Map<String, dynamic>.from(selected);
          _canOpen = payload['can_open'] == true;
          final pending = payload['pending_intents'];
          _pendingIntents = [
            if (pending is List)
              for (final item in pending)
                if (item is List &&
                    item.length == 2 &&
                    item.every((v) => v is String))
                  List<String>.from(item),
          ];
          _intents = [
            for (final item in payload['contact_intents'] as List)
              if (item is List &&
                  item.length == 2 &&
                  item.every((v) => v is String) &&
                  !_pendingIntents.any((pending) => pending[0] == item[0]))
                List<String>.from(item),
          ];
        } else {
          _error = 'Cette personne n’est plus disponible.';
        }
      });
    } on Object {
      if (_active && request == _generation) {
        setState(
          () =>
              _error = 'Recherche non confirmée. Réessayez quand vous pouvez.',
        );
      }
    } finally {
      if (_active && request == _generation) setState(() => _loading = false);
    }
  }

  Future<void> _send() async {
    final identifier = _selected?['identifier'];
    if (!_active || _sending || _loading || identifier is! String) return;
    if (!_canOpen && (_intent == null || _message.text.trim().isEmpty)) return;
    setState(() {
      _sending = true;
      _error = null;
      if (!_canOpen) _reference ??= widget.repository.newContactReference();
    });
    try {
      final receipt = await widget.repository.startPersonalContact(
        recipient: identifier,
        open: _canOpen,
        intent: _intent,
        message: _message.text.trim(),
        reference: _reference,
      );
      if (mounted && _active) Navigator.of(context).pop(receipt);
    } on Object {
      if (_active) {
        setState(
          () => _error = 'Le contact n’a pas été confirmé. Vérifiez vos demandes envoyées ou réessayez sans modifier la demande.',
        );
      }
    } finally {
      if (_active) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (!widget.scopeActive()) return const SizedBox.shrink();
    return PopScope(
      canPop: !_sending,
      child: Scaffold(
        appBar: AppBar(title: const Text('Nouvelle conversation')),
        body: SafeArea(
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              TextField(
                key: const Key('conversation-contact-query'),
                controller: _query,
                enabled: !_sending && _reference == null,
                maxLength: 80,
                decoration: const InputDecoration(
                  labelText: 'Nom ou identifiant Makolo',
                  prefixIcon: Icon(Icons.search_rounded),
                ),
                onChanged: (_) {
                  ++_generation;
                  setState(() {
                    _resetSelection();
                    _candidates = [];
                    _loading = false;
                    _searched = false;
                    _error = null;
                  });
                },
                onSubmitted: (_) => _prepare(),
              ),
              OutlinedButton(
                key: const Key('conversation-contact-search'),
                onPressed:
                    _loading ||
                        _sending ||
                        _reference != null ||
                        _query.text.trim().length < 2
                    ? null
                    : () => _prepare(),
                child: const Text('Rechercher'),
              ),
              if (_loading) const LinearProgressIndicator(minHeight: 2),
              if (_error != null)
                Text(
                  _error!,
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
              if (_searched &&
                  !_loading &&
                  _error == null &&
                  _candidates.isEmpty &&
                  _selected == null)
                const Text('Aucun destinataire trouvé.'),
              for (final row in _candidates)
                ListTile(
                  key: Key(
                    'conversation-contact-candidate-${row['identifier']}',
                  ),
                  title: Text(row['label']?.toString() ?? 'Profil Makolo'),
                  subtitle: Text('@${row['identifier']}'),
                  selected: row['identifier'] == _selected?['identifier'],
                  onTap: _loading || _sending || _reference != null
                      ? null
                      : () => _prepare(recipient: row['identifier'].toString()),
                ),
              if (_selected != null) ...[
                const Divider(),
                Text(
                  _selected!['label']?.toString() ?? 'Profil Makolo',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                Text('@${_selected!['identifier']}'),
                if (!_canOpen) ...[
                  const Text(
                    'Cette personne doit accepter votre demande de contact avant d’ouvrir une conversation.',
                  ),
                  for (final item in _pendingIntents)
                    ListTile(
                      leading: const Icon(Icons.schedule),
                      title: Text(item[1]),
                      subtitle: const Text('Demande déjà envoyée · En attente'),
                    ),
                  if (_intents.isNotEmpty) ...[
                    DropdownButtonFormField<String>(
                      key: const Key('conversation-contact-intent'),
                      initialValue: _intent,
                      decoration: const InputDecoration(
                        labelText: 'Objet du contact',
                      ),
                      items: [
                        for (final item in _intents)
                          DropdownMenuItem(
                            value: item[0],
                            child: Text(item[1]),
                          ),
                      ],
                      onChanged: _sending || _reference != null
                          ? null
                          : (value) => setState(() => _intent = value),
                    ),
                    TextField(
                      key: const Key('conversation-contact-message'),
                      controller: _message,
                      enabled: !_sending && _reference == null,
                      maxLength: 500,
                      maxLines: 3,
                      decoration: const InputDecoration(
                        labelText: 'Votre demande',
                      ),
                      onChanged: (_) => setState(() {}),
                    ),
                  ],
                ],
                if (_canOpen || _intents.isNotEmpty)
                  FilledButton(
                    key: const Key('conversation-contact-submit'),
                    onPressed:
                        _sending ||
                            _loading ||
                            (!_canOpen &&
                                (_intent == null ||
                                    _message.text.trim().isEmpty))
                        ? null
                        : _send,
                    child: Text(
                      _sending
                          ? 'Confirmation…'
                          : _canOpen
                          ? 'Ouvrir la conversation'
                          : 'Envoyer la demande',
                    ),
                  ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
