import 'package:flutter/material.dart';

import '../../app/runtime/actor_context.dart';
import 'mark_repository.dart';

/// Optional, explicit read of Sharing's private receipts. This is a history
/// of accepted uploads, not a history of interpreted or completed actions.
class MarkRecentReceipts extends StatefulWidget {
  const MarkRecentReceipts({
    super.key,
    required this.repository,
    required this.actor,
    this.enabled = true,
  });

  final MarkRepository repository;
  final ActorContext actor;
  final bool enabled;

  @override
  State<MarkRecentReceipts> createState() => _MarkRecentReceiptsState();
}

class _MarkRecentReceiptsState extends State<MarkRecentReceipts> {
  bool _expanded = false;
  Future<List<Map<String, dynamic>>>? _receipts;

  void _load() {
    setState(() {
      _receipts = widget.repository.recentIntakeReceipts(actor: widget.actor);
    });
  }

  @override
  void didUpdateWidget(covariant MarkRecentReceipts oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.actor != widget.actor ||
        oldWidget.repository != widget.repository) {
      // Do not retain another actor's private receipts on a reused widget.
      _expanded = false;
      _receipts = null;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Align(
          alignment: Alignment.centerRight,
          child: TextButton.icon(
            onPressed: !widget.enabled
                ? null
                : () {
                    if (_expanded) {
                      setState(() => _expanded = false);
                    } else {
                      _expanded = true;
                      _load();
                    }
                  },
            icon: Icon(
              _expanded
                  ? Icons.expand_less_rounded
                  : Icons.receipt_long_outlined,
              size: 18,
            ),
            label: Text(
              _expanded ? 'Masquer les réceptions' : 'Mes réceptions',
            ),
          ),
        ),
        if (_expanded)
          FutureBuilder<List<Map<String, dynamic>>>(
            future: _receipts,
            builder: (context, snapshot) {
              if (snapshot.connectionState != ConnectionState.done) {
                return const Padding(
                  padding: EdgeInsets.all(12),
                  child: Center(child: CircularProgressIndicator()),
                );
              }
              if (snapshot.hasError || !snapshot.hasData) {
                return Row(
                  children: [
                    const Expanded(
                      child: Text('Impossible de vérifier les réceptions.'),
                    ),
                    TextButton(
                      onPressed: _load,
                      child: const Text('Réessayer'),
                    ),
                  ],
                );
              }
              final receipts = snapshot.data!;
              if (receipts.isEmpty) {
                return const Padding(
                  padding: EdgeInsets.all(12),
                  child: Text('Aucune réception confirmée.'),
                );
              }
              return Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  for (final receipt in receipts) _ReceiptRow(receipt: receipt),
                ],
              );
            },
          ),
      ],
    );
  }
}

class _ReceiptRow extends StatelessWidget {
  const _ReceiptRow({required this.receipt});

  final Map<String, dynamic> receipt;

  @override
  Widget build(BuildContext context) {
    final rows = receipt['captures'] as List;
    final filenames = <String>[
      for (final item in rows)
        if (item is Map &&
            item['kind'] == 'file' &&
            item['filename'] is String &&
            (item['filename'] as String).trim().isNotEmpty)
          item['filename'] as String,
    ];
    final date = receipt['received_at']?.toString();
    final label = date != null && date.length >= 10
        ? 'Reçue le ${date.substring(0, 10)}'
        : 'Réception confirmée';
    final expired = receipt['state'] == 'expired';
    final count = receipt['capture_count'] as int;
    final fileCount = receipt['file_count'] as int;
    final details = filenames.take(3).join(' · ');
    return ListTile(
      dense: true,
      contentPadding: const EdgeInsets.symmetric(horizontal: 8),
      leading: Icon(
        expired
            ? Icons.history_toggle_off_outlined
            : Icons.check_circle_outline,
        color: expired
            ? Theme.of(context).colorScheme.onSurfaceVariant
            : Theme.of(context).colorScheme.primary,
      ),
      title: Text(expired ? 'Réception expirée' : label),
      subtitle: Text(
        '$count élément(s) dont $fileCount fichier(s)'
        '${details.isEmpty ? '' : '\n$details'}'
        '\nAucune action encore confirmée.',
        maxLines: 4,
        overflow: TextOverflow.ellipsis,
      ),
    );
  }
}
