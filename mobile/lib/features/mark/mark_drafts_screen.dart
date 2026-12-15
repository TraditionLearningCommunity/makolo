import 'package:flutter/material.dart';

import '../../app/runtime/actor_context.dart';
import '../../repositories/draft_repository.dart';
import 'mark_repository.dart';

class MarkDraftsScreen extends StatefulWidget {
  const MarkDraftsScreen({
    super.key,
    required this.repository,
    required this.actor,
  });

  final MarkRepository repository;
  final ActorContext actor;

  @override
  State<MarkDraftsScreen> createState() => _MarkDraftsScreenState();
}

class _MarkDraftsScreenState extends State<MarkDraftsScreen> {
  late Future<List<StoredLocalDraft>> _drafts;
  bool _deleting = false;

  @override
  void initState() {
    super.initState();
    _drafts = widget.repository.archivedDrafts(widget.actor);
  }

  Future<void> _delete(StoredLocalDraft draft) async {
    if (_deleting) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Supprimer ce brouillon ?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Annuler'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Supprimer'),
          ),
        ],
      ),
    );
    if (!mounted || confirmed != true) return;
    setState(() => _deleting = true);
    try {
      await widget.repository.deleteArchivedDraft(widget.actor, draft.draftId);
      if (mounted) {
        setState(() {
          _drafts = widget.repository.archivedDrafts(widget.actor);
        });
      }
    } on Object {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Suppression impossible.')),
        );
      }
    } finally {
      if (mounted) setState(() => _deleting = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Brouillons')),
    body: SafeArea(
      child: FutureBuilder<List<StoredLocalDraft>>(
        future: _drafts,
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            return Center(
              child: TextButton(
                onPressed: () => setState(() {
                  _drafts = widget.repository.archivedDrafts(widget.actor);
                }),
                child: const Text('Réessayer'),
              ),
            );
          }
          if (!snapshot.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final rows = snapshot.data!;
          if (rows.isEmpty) {
            return const Center(child: Text('Aucun brouillon'));
          }
          return ListView.separated(
            itemCount: rows.length,
            separatorBuilder: (_, _) => const Divider(height: 1),
            itemBuilder: (context, index) {
              final draft = rows[index];
              final text = draft.payload['input']?.toString().trim() ?? '';
              final attachments = draft.payload['attachments'];
              final count = attachments is List ? attachments.length : 0;
              final date = MaterialLocalizations.of(context)
                  .formatShortDate(draft.updatedAt.toLocal());
              return ListTile(
                leading: const Icon(Icons.edit_note_outlined),
                title: Text(
                  text.isEmpty ? 'Pièces jointes' : text,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                ),
                subtitle: Text(count == 0 ? date : '$date · $count pièce(s)'),
                onTap: _deleting
                    ? null
                    : () => Navigator.pop(context, draft.draftId),
                trailing: IconButton(
                  tooltip: 'Supprimer le brouillon',
                  onPressed: _deleting ? null : () => _delete(draft),
                  icon: const Icon(Icons.delete_outline),
                ),
              );
            },
          );
        },
      ),
    ),
  );
}
