import 'package:flutter/material.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../network/api_error.dart';
import '../../presentation/contracts/space_presentation.dart';
import '../../sync/sync_status.dart';

/// Owner-scoped classification of one CRM contact. Tagging does not grant
/// consent, change Profile identity, or send a campaign.
class SpaceCrmContactTags extends StatefulWidget {
  const SpaceCrmContactTags({
    super.key,
    required this.runtime,
    required this.actor,
    required this.profileId,
    required this.contactId,
    required this.detailPath,
    required this.initial,
  });

  final AppRuntime runtime;
  final SpaceActorContext actor;
  final String profileId;
  final String contactId;
  final String detailPath;
  final Map<String, dynamic> initial;

  @override
  State<SpaceCrmContactTags> createState() => _SpaceCrmContactTagsState();
}

class _SpaceCrmContactTagsState extends State<SpaceCrmContactTags> {
  late Map<String, dynamic> _owner = widget.initial;
  bool _busy = false;
  bool _denied = false;

  String get _suffix =>
      '?organization=${Uri.encodeQueryComponent(widget.actor.space.id)}&scope=space';
  String get _root =>
      '/api/v1/crm/contacts/${Uri.encodeComponent(widget.contactId)}/tags/';
  bool get _manageable =>
      !_denied &&
      _owner['capabilities'] is List &&
      (_owner['capabilities'] as List).contains('manage_tags') &&
      spaceMap(_owner['links'])?['assign_tag'] == '$_root$_suffix';

  List<Map<String, dynamic>> _items(Map<String, dynamic> owner, String key) {
    final rows = owner[key];
    if (rows is! List) return [];
    return rows
        .map(spaceMap)
        .whereType<Map<String, dynamic>>()
        .where(
          (row) =>
              row['organization_id'] == widget.actor.space.id &&
              spaceText(row['id']) != null &&
              spaceText(row['name']) != null,
        )
        .toList();
  }

  bool get _current =>
      mounted &&
      widget.runtime.session?.profileId == widget.profileId &&
      widget.runtime.actorContext?.value == widget.actor;

  Future<bool> _profileCurrent() async {
    if (!_current) return false;
    final active = await widget.runtime.tokens.readSession();
    return _current && active?.profileId == widget.profileId;
  }

  Future<Map<String, dynamic>> _read() async {
    final api = widget.runtime.api;
    if (api == null || !await _profileCurrent()) {
      throw StateError('Contexte changé');
    }
    final response = await api.get(
      widget.detailPath,
      expectedProfileId: widget.profileId,
    );
    final owner = response.jsonObject();
    if (!await _profileCurrent() ||
        spaceMap(owner['scope'])?['kind'] != 'space' ||
        spaceMap(owner['scope'])?['organization_id'] != widget.actor.space.id ||
        spaceMap(owner['contact'])?['organization_id'] !=
            widget.actor.space.id ||
        spaceMap(owner['contact'])?['id'] != widget.contactId) {
      throw const FormatException('Contact indisponible');
    }
    return owner;
  }

  void _message(String text) {
    if (!mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    messenger.clearSnackBars();
    messenger.showSnackBar(SnackBar(content: Text(text)));
  }

  Future<void> _choose() async {
    if (_busy || !_manageable) return;
    final rows = _items(_owner, 'available_tags');
    final selected = await showModalBottomSheet<Map<String, dynamic>>(
      context: context,
      showDragHandle: true,
      builder: (sheet) => SafeArea(
        child: ListView(
          shrinkWrap: true,
          children: [
            const ListTile(title: Text('Ajouter une étiquette')),
            for (final row in rows)
              ListTile(
                leading: const Icon(Icons.label_outline),
                title: Text(row['name'] as String),
                onTap: () => Navigator.pop(sheet, row),
              ),
          ],
        ),
      ),
    );
    if (selected != null && mounted) await _mutate(selected, remove: false);
  }

  Future<void> _mutate(Map<String, dynamic> tag, {required bool remove}) async {
    if (_busy ||
        !_manageable ||
        !await _profileCurrent() ||
        !mounted ||
        SyncStatusScope.maybeOf(context)?.state == SyncVisualState.offline) {
      return;
    }
    final id = spaceText(tag['id']);
    if (id == null) return;
    final accepted = await showDialog<bool>(
      context: context,
      builder: (dialog) => AlertDialog(
        title: Text(
          remove ? 'Retirer cette étiquette ?' : 'Ajouter cette étiquette ?',
        ),
        content: Text(
          '${tag['name']} · ${spaceMap(_owner['contact'])?['name'] ?? 'Contact'}',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialog, false),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialog, true),
            child: const Text('Confirmer'),
          ),
        ],
      ),
    );
    if (accepted != true || !await _profileCurrent() || _busy || !mounted) {
      return;
    }
    setState(() => _busy = true);
    try {
      final fresh = await _read();
      if (!_current) return;
      setState(() => _owner = fresh);
      if (!_manageable) {
        _message('Cette action n’est plus autorisée.');
        return;
      }
      final candidates = _items(
        fresh,
        remove ? 'assigned_tags' : 'available_tags',
      );
      final target = candidates.where((row) => row['id'] == id).firstOrNull;
      // Do not act on a stale or foreign target; the owner is the only authority.
      if (target == null || target['name'] != tag['name']) {
        _message('Cette étiquette a changé. Vérifiez les informations.');
        return;
      }
      final api = widget.runtime.api!;
      if (remove) {
        final path = '$_root${Uri.encodeComponent(id)}/$_suffix';
        if (target['remove'] != path) return;
        final receipt = await api.delete(
          path.substring(1),
          expectedProfileId: widget.profileId,
        );
        if (receipt.statusCode != 204) {
          throw const FormatException('Retrait non confirmé');
        }
      } else {
        final receipt = await api.postForProfile(
          '$_root$_suffix'.substring(1),
          expectedProfileId: widget.profileId,
          body: {'tag_id': id},
        );
        final body = receipt.jsonObject();
        if (receipt.statusCode != 200 ||
            spaceMap(body['contact'])?['id'] != widget.contactId ||
            spaceMap(body['contact'])?['organization_id'] !=
                widget.actor.space.id ||
            body['tag_id'] != id ||
            body['assigned'] != true) {
          throw const FormatException('Ajout non confirmé');
        }
      }
      final verified = await _read();
      if (!_current) return;
      setState(() => _owner = verified);
      final linked = _items(
        verified,
        'assigned_tags',
      ).any((row) => row['id'] == id);
      if (linked == remove) throw const FormatException('État non confirmé');
      _message(remove ? 'Étiquette retirée.' : 'Étiquette ajoutée.');
    } on MakoloRequestCancelled {
      // The active Profile changed: do not replay or retain the old tags.
      if (mounted) {
        setState(() {
          _denied = true;
          _owner = {};
        });
      }
    } on MakoloApiError catch (error) {
      if (!_current) return;
      if (const {401, 403, 404}.contains(error.statusCode)) {
        setState(() {
          _denied = true;
          _owner = {};
        });
        _message('Accès retiré ou non autorisé.');
      } else {
        _message('Résultat non confirmé. Vérifiez avant de recommencer.');
      }
    } on Object {
      if (!await _profileCurrent()) {
        if (mounted) {
          setState(() {
            _denied = true;
            _owner = {};
          });
        }
      } else {
        _message('Résultat non confirmé. Vérifiez avant de recommencer.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final offline =
        SyncStatusScope.maybeOf(context)?.state == SyncVisualState.offline;
    final assigned = _items(_owner, 'assigned_tags');
    final available = _items(_owner, 'available_tags');
    if (_denied) return const Text('Les étiquettes ne sont plus accessibles.');
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SizedBox(height: 16),
        Text('Étiquettes CRM', style: Theme.of(context).textTheme.titleMedium),
        if (assigned.isEmpty) const Text('Aucune étiquette.'),
        for (final row in assigned)
          ListTile(
            contentPadding: EdgeInsets.zero,
            leading: const Icon(Icons.label_outline),
            title: Text(row['name'] as String),
            trailing: _manageable && row['remove'] is String
                ? IconButton(
                    tooltip: 'Retirer ${row['name']}',
                    icon: const Icon(Icons.remove_circle_outline),
                    onPressed: offline || _busy
                        ? null
                        : () => _mutate(row, remove: true),
                  )
                : null,
          ),
        if (_manageable && available.isNotEmpty)
          Align(
            alignment: Alignment.centerLeft,
            child: OutlinedButton.icon(
              onPressed: offline || _busy ? null : _choose,
              icon: const Icon(Icons.add),
              label: const Text('Ajouter une étiquette'),
            ),
          ),
      ],
    );
  }
}
