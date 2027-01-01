import 'dart:async';

import 'package:flutter/material.dart';

import '../../data/local/profile_store.dart';
import '../../platform/sharing/share_gateway.dart';
import 'conversation_attachment_viewer.dart';
import 'conversation_list_tile.dart';
import 'conversation_media_sheet_layout.dart';
import 'conversation_repository.dart';

/// A Conversation is the coordination around an object, not a generic group.
/// This page only consumes server-approved projections and personal actions.
class ConversationDetailsScreen extends StatefulWidget {
  const ConversationDetailsScreen({
    super.key,
    required this.repository,
    required this.conversationId,
    this.onOpenHistory,
    this.onOpenConversation,
    this.onAccessEnded,
    this.onOpenSubject,
    this.shareGateway = const SystemShareGateway(),
  });

  final ConversationRepository repository;
  final String conversationId;
  final VoidCallback? onOpenHistory;
  final VoidCallback? onOpenConversation;
  final VoidCallback? onAccessEnded;
  final ValueChanged<String>? onOpenSubject;
  final ShareGateway shareGateway;

  @override
  State<ConversationDetailsScreen> createState() =>
      _ConversationDetailsScreenState();
}

class _ConversationDetailsScreenState extends State<ConversationDetailsScreen> {
  String? _busy;
  String? _error;
  bool _leaveUncertain = false;
  bool? _accessAfterLeave;
  Map<String, dynamic>? _removedParticipation;

  @override
  void initState() {
    super.initState();
    unawaited(_refresh());
  }

  @override
  void didUpdateWidget(covariant ConversationDetailsScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.repository != widget.repository ||
        oldWidget.conversationId != widget.conversationId) {
      _busy = null;
      _error = null;
      _leaveUncertain = false;
      _accessAfterLeave = null;
      _removedParticipation = null;
      unawaited(_refresh());
    }
  }

  Future<void> _refresh() async {
    final repository = widget.repository;
    final id = widget.conversationId;
    try {
      if (_leaveUncertain) {
        await repository.verifyParticipationDetail(id);
        if (mounted &&
            repository == widget.repository &&
            id == widget.conversationId) {
          setState(() {
            _leaveUncertain = false;
            _error = null;
          });
        }
      } else {
        await repository.refreshDetail(id);
      }
    } on Object {
      // An unconfirmed owner action remains uncertain until a real read.
    }
  }

  Future<void> _leaveExplicit(Map<String, dynamic> participation) async {
    if (_busy != null || _leaveUncertain) return;
    final repository = widget.repository;
    final conversationId = widget.conversationId;
    final id = participation['id'];
    final joinedAt = participation['joined_at'];
    if (id is! String ||
        id.isEmpty ||
        joinedAt is! String ||
        joinedAt.isEmpty) {
      return;
    }
    setState(() {
      _busy = 'leave';
      _error = null;
    });
    bool current() =>
        mounted &&
        repository == widget.repository &&
        conversationId == widget.conversationId;
    var attempted = false;
    try {
      final session = await repository.tokens?.readSession();
      if (!mounted || !current()) return;
      if (session == null || session.profileId != repository.profileId) {
        throw StateError('Compte non disponible');
      }
      final confirmed = await showDialog<bool>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          title: const Text('Retirer votre participation explicite ?'),
          content: const Text(
            'Cette action retire uniquement votre participation à cette '
            'conversation. Vos accès liés à un Groupe, une Activity ou une '
            'responsabilité restent régis par leurs propres règles.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(false),
              child: const Text('Annuler'),
            ),
            FilledButton(
              onPressed: () => Navigator.of(dialogContext).pop(true),
              child: const Text('Retirer'),
            ),
          ],
        ),
      );
      if (confirmed != true || !current()) return;
      if (!session.sameLineage(await repository.tokens?.readSession()) ||
          !current()) {
        throw StateError('Compte modifié');
      }
      attempted = true;
      final remains = await repository.conversationSelfEntry(
        conversationId: conversationId,
        action: 'leave',
        expectedParticipationId: id,
        expectedJoinedAt: joinedAt,
        expectedSession: session,
      );
      if (!current()) return;
      if (remains == null) throw const FormatException('Retrait non confirmé');
      setState(() {
        _removedParticipation = {'id': id, 'joined_at': joinedAt};
        _accessAfterLeave = remains;
      });
      if (!remains) widget.onAccessEnded?.call();
    } on Object {
      if (current()) {
        setState(() {
          _leaveUncertain = attempted;
          _error = attempted
              ? 'Retrait non confirmé. Actualisez avant de réessayer.'
              : 'Votre compte doit être vérifié pour retirer la participation.';
        });
      }
    } finally {
      if (current()) setState(() => _busy = null);
    }
  }

  Future<void> _toggle(String action, Map<String, dynamic> state) async {
    if (_busy != null) return;
    setState(() {
      _busy = action;
      _error = null;
    });
    try {
      switch (action) {
        case 'mute':
          await widget.repository.updatePersonalState(
            conversationId: widget.conversationId,
            mute: state['muted'] != true,
          );
          break;
        case 'pin':
          await widget.repository.updatePersonalState(
            conversationId: widget.conversationId,
            pinned: state['pinned'] != true,
          );
          break;
        case 'archive':
          await widget.repository.updatePersonalState(
            conversationId: widget.conversationId,
            archived: state['archived'] != true,
          );
          break;
        case 'hide':
          await widget.repository.updatePersonalState(
            conversationId: widget.conversationId,
            hidden: state['hidden'] != true,
          );
          break;
        case 'revisit':
          await widget.repository.updatePersonalState(
            conversationId: widget.conversationId,
            revisit: state['revisit'] != true,
          );
          break;
      }
    } on Object {
      if (mounted) setState(() => _error = 'Modification non confirmée.');
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  Future<void> _share(Map<String, dynamic> data) async {
    final path = data['share_path']?.toString();
    final base = widget.repository.sync?.api.baseUri;
    // The existing login-protected Django detail route, not a permission
    // grant or a new Sharing token. No URL for an unconfigured environment.
    if (base == null || path != '/conversations/${widget.conversationId}/') {
      return;
    }
    final uri = base.resolve(path!);
    if (uri.scheme != 'https' && uri.scheme != 'http') return;
    try {
      await widget.shareGateway.shareText(uri.toString());
    } on Object {
      if (mounted) setState(() => _error = 'Partage indisponible.');
    }
  }

  Future<void> _openAttachment(
    Map<String, dynamic> attachment, {
    List<Map<String, dynamic>> gallery = const [],
  }) async {
    await showModalBottomSheet<void>(
      context: context,
      useSafeArea: true,
      isScrollControlled: true,
      builder: (_) => FractionallySizedBox(
        heightFactor: .88,
        child: ConversationAttachmentViewer(
          repository: widget.repository,
          attachment: attachment,
          gallery: gallery,
          initialIndex: gallery.indexWhere(
            (item) => item['id'] == attachment['id'],
          ),
        ),
      ),
    );
  }

  Widget _subjectImage(BuildContext context, Map<String, dynamic> subject) {
    final kind = subject['kind']?.toString() ?? '';
    final url = subject['image_url']?.toString();
    final uri = widget.repository.publicContextImageUri(url);
    final color = Theme.of(context).colorScheme;
    final fallback = Container(
      height: 112,
      width: 112,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        color: color.primaryContainer,
      ),
      child: Icon(
        ConversationListTile.contextIcon(kind),
        color: color.onPrimaryContainer,
        size: 48,
      ),
    );
    if (uri == null) return fallback;
    return ClipOval(
      child: Image.network(
        uri.toString(),
        width: 112,
        height: 112,
        fit: BoxFit.cover,
        excludeFromSemantics: true,
        errorBuilder: (_, _, _) => fallback,
      ),
    );
  }

  Widget _hero(BuildContext context, Map<String, dynamic> data) {
    final subject = _map(data['subject']);
    final contextData = _map(data['context']);
    final title = data['title']?.toString() ?? 'Conversation';
    final subjectLabel =
        subject['label']?.toString() ?? contextData['label']?.toString() ?? '';
    final purpose = data['purpose']?.toString().trim() ?? '';
    final heading = subjectLabel.trim().isEmpty
        ? title.trim()
        : subjectLabel.trim();
    final secondaryTitle = title.trim();
    final kind =
        subject['kind']?.toString() ?? contextData['kind']?.toString() ?? '';
    final type = switch (kind) {
      'direct' => 'Profil',
      'space' => 'Espace',
      'group' => 'Groupe',
      'activity' => 'Activité',
      'occurrence' => 'Occurrence',
      'journey' => 'Démarche',
      'project' => 'Projet',
      'dossier' => 'Dossier',
      'action_proposal' => 'Proposition',
      _ => 'Contexte',
    };
    final theme = Theme.of(context);
    final shareEnabled =
        widget.repository.sync?.api.baseUri != null &&
        data['share_path'] == '/conversations/${widget.conversationId}/';
    final subjectRoute = subject['route']?.toString();
    final canOpenSubject =
        subjectRoute != null &&
        subjectRoute.startsWith('/') &&
        widget.onOpenSubject != null;
    return Column(
      children: [
        const SizedBox(height: 16),
        _subjectImage(context, subject),
        const SizedBox(height: 14),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24),
          child: Text(
            heading,
            maxLines: 3,
            textAlign: TextAlign.center,
            style: theme.textTheme.headlineSmall?.copyWith(
              fontWeight: FontWeight.w700,
            ),
          ),
        ),
        const SizedBox(height: 5),
        Text(
          type,
          style: theme.textTheme.bodyMedium?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
        if (secondaryTitle.isNotEmpty && secondaryTitle != heading) ...[
          const SizedBox(height: 8),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 20),
            child: Text(
              secondaryTitle,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
              style: theme.textTheme.titleMedium,
            ),
          ),
        ],
        if (purpose.isNotEmpty &&
            purpose != heading &&
            purpose != secondaryTitle) ...[
          const SizedBox(height: 10),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 24),
            child: Text(
              purpose,
              maxLines: 5,
              textAlign: TextAlign.center,
              style: theme.textTheme.bodyMedium,
            ),
          ),
        ],
        const SizedBox(height: 20),
        Wrap(
          alignment: WrapAlignment.center,
          spacing: 8,
          runSpacing: 8,
          children: [
            _heroAction(
              icon: Icons.forum_outlined,
              label: 'Discussion',
              onTap: widget.onOpenConversation == null
                  ? () => Navigator.of(context).pop()
                  : widget.onOpenConversation!,
            ),
            if (widget.onOpenHistory != null) ...[
              _heroAction(
                icon: Icons.manage_search_rounded,
                label: 'Rechercher',
                onTap: widget.onOpenHistory!,
              ),
            ],
            if (canOpenSubject) ...[
              _heroAction(
                icon: Icons.open_in_new_rounded,
                label: 'Voir l’objet',
                onTap: () => widget.onOpenSubject!(subjectRoute),
              ),
            ],
            if (shareEnabled)
              _heroAction(
                icon: Icons.share_outlined,
                label: 'Partager',
                onTap: () => _share(data),
              ),
          ],
        ),
        const SizedBox(height: 12),
      ],
    );
  }

  Widget _heroAction({
    required IconData icon,
    required String label,
    required VoidCallback onTap,
  }) {
    final colors = Theme.of(context).colorScheme;
    return Semantics(
      button: true,
      label: label,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(18),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
          child: Column(
            children: [
              Container(
                width: 60,
                height: 52,
                decoration: BoxDecoration(
                  color: colors.surfaceContainerHigh,
                  borderRadius: BorderRadius.circular(18),
                ),
                child: Icon(icon, color: colors.primary, size: 24),
              ),
              const SizedBox(height: 5),
              Text(label, style: Theme.of(context).textTheme.labelMedium),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _inviteByIdentifier({required bool allowCollectives}) async {
    if (_busy != null) return;
    final repository = widget.repository;
    final conversationId = widget.conversationId;
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      builder: (_) => _ConversationInvitationSheet(
        repository: repository,
        conversationId: conversationId,
        allowCollectives: allowCollectives,
        onInvite: (kind, identifier) async {
          if (!mounted ||
              widget.repository != repository ||
              widget.conversationId != conversationId ||
              _busy != null) {
            throw StateError('Invitation non disponible.');
          }
          setState(() => _busy = 'invite');
          try {
            final result = await repository.inviteIdentifier(
              conversationId: conversationId,
              kind: kind,
              identifier: identifier,
            );
            if (mounted &&
                widget.repository == repository &&
                widget.conversationId == conversationId) {
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(
                  content: Text(
                    result['status'] == 'active' ? 'Participation confirmée.' : 'Invitation enregistrée. Une acceptation est nécessaire.',
                  ),
                ),
              );
            }
          } on Object {
            if (mounted &&
                widget.repository == repository &&
                widget.conversationId == conversationId) {
              ScaffoldMessenger.of(context).showSnackBar(
                const SnackBar(
                  content: Text(
                    'Invitation non confirmée. Vérifiez les invitations avant de réessayer.',
                  ),
                ),
              );
            }
            rethrow;
          } finally {
            if (mounted &&
                widget.repository == repository &&
                widget.conversationId == conversationId) {
              setState(() => _busy = null);
            }
          }
        },
      ),
    );
  }

  Future<void> _manageParticipant(String operation, String resourceId) async {
    if (_busy != null) return;
    final approved = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(switch (operation) {
          'remove' => 'Retirer cette personne ?',
          'cancel' => 'Annuler cette invitation ?',
          'revoke' => 'Retirer cet accès collectif ?',
          _ => 'Confirmer ?',
        }),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(false),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(dialogContext).pop(true),
            child: const Text('Confirmer'),
          ),
        ],
      ),
    );
    if (!mounted || approved != true) return;
    setState(() {
      _busy = operation;
      _error = null;
    });
    try {
      await widget.repository.manageConversationParticipant(
        conversationId: widget.conversationId,
        operation: operation,
        resourceId: resourceId,
      );
    } on Object {
      if (mounted) {
        setState(
          () => _error = 'Action non confirmée. Actualisez les participants.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  Future<void> _openJoinRequests() async {
    if (_busy != null) return;
    List<Map<String, dynamic>> entries;
    try {
      entries = await widget.repository.conversationJoinRequests(
        widget.conversationId,
      );
    } on Object {
      if (mounted) setState(() => _error = 'Demandes d’entrée indisponibles.');
      return;
    }
    if (!mounted) return;
    String? pendingDecisionId;
    String? decisionError;

    Future<void> decide(
      Map<String, dynamic> row,
      bool approve,
      StateSetter refresh,
      BuildContext sheetContext,
    ) async {
      if (pendingDecisionId != null) return;
      refresh(() {
        pendingDecisionId = row['id']?.toString();
        decisionError = null;
      });
      try {
        await widget.repository.decideJoinRequest(
          conversationId: widget.conversationId,
          requestId: row['id'].toString(),
          approve: approve,
        );
        if (!sheetContext.mounted) return;
        refresh(() => entries.remove(row));
      } on Object {
        if (sheetContext.mounted) {
          refresh(() => decisionError = 'Décision non confirmée.');
        }
      } finally {
        if (sheetContext.mounted) refresh(() => pendingDecisionId = null);
      }
    }

    await showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      useSafeArea: true,
      builder: (sheetContext) => StatefulBuilder(
        builder: (sheetContext, refresh) => ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(
              'Demandes d’entrée',
              style: Theme.of(sheetContext).textTheme.titleLarge,
            ),
            if (decisionError != null)
              Text(
                decisionError!,
                style: TextStyle(
                  color: Theme.of(sheetContext).colorScheme.error,
                ),
              ),
            for (final row in entries)
              ListTile(
                title: Text('@${row['identifier'] ?? ''}'),
                subtitle: Text(
                  row['can_approve'] == false
                      ? 'Entrée non éligible. Vous pouvez refuser.'
                      : 'Demande en attente de décision',
                ),
                trailing: Wrap(
                  spacing: 6,
                  children: [
                    TextButton(
                      onPressed: pendingDecisionId != null
                          ? null
                          : () => unawaited(
                              decide(row, false, refresh, sheetContext),
                            ),
                      child: const Text('Refuser'),
                    ),
                    if (row['can_approve'] == true)
                      FilledButton(
                        onPressed: pendingDecisionId != null
                            ? null
                            : () => unawaited(
                                decide(row, true, refresh, sheetContext),
                              ),
                        child: const Text('Accepter'),
                      ),
                  ],
                ),
              ),
            if (entries.isEmpty)
              const ListTile(title: Text('Aucune demande en attente')),
          ],
        ),
      ),
    );
  }

  Future<void> _selfEntry(String action) async {
    if (_busy != null) return;
    setState(() {
      _busy = action;
      _error = null;
    });
    try {
      await widget.repository.conversationSelfEntry(
        conversationId: widget.conversationId,
        action: action,
      );
    } on Object {
      if (mounted) {
        setState(
          () => _error =
              'Demande non confirmée. Actualisez pour connaître votre état.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  Widget _members(BuildContext context, Map<String, dynamic> data) {
    final members = _map(data['members']);
    final people = _maps(members['people']);
    final invitations = _maps(members['invitations']);
    final collectives = _maps(members['collectives']);
    final derived = _map(members['derived']);
    final selfParticipation = _map(members['self_participation']);
    final manage = members['can_manage'] == true;
    final canInvite = manage && members['can_invite'] == true;
    final restricted = members['scope'] == 'restricted';
    final colors = Theme.of(context).colorScheme;
    return ListView(
      key: const Key('conversation-details-members-list'),
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 36),
      children: [
        if (canInvite) ...[
          FilledButton.icon(
            key: const Key('conversation-invite-identifier'),
            onPressed: _busy != null
                ? null
                : () => _inviteByIdentifier(
                    allowCollectives: members['can_invite_collectives'] == true,
                  ),
            icon: const Icon(Icons.person_add_alt_rounded),
            label: const Text('Inviter'),
          ),
          const SizedBox(height: 12),
        ],
        if (data['can_join'] == true ||
            data['can_request_entry'] == true ||
            data['entry_request_status'] == 'pending') ...[
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              if (data['can_join'] == true)
                FilledButton.tonal(
                  onPressed: _busy != null ? null : () => _selfEntry('join'),
                  child: const Text('Rejoindre'),
                ),
              if (data['can_request_entry'] == true)
                OutlinedButton(
                  onPressed: _busy != null ? null : () => _selfEntry('request'),
                  child: const Text('Demander à rejoindre'),
                ),
              if (data['entry_request_status'] == 'pending')
                const Chip(label: Text('Demande en attente')),
            ],
          ),
          const SizedBox(height: 14),
        ],
        if (restricted && people.isEmpty)
          ListTile(
            leading: const Icon(Icons.lock_outline_rounded),
            title: const Text('Liste privée'),
            subtitle: Text(
              members['explanation']?.toString() ??
                  'Les personnes concernées dépendent du contexte.',
            ),
          )
        else ...[
          if (people.isEmpty &&
              members['people'] is List &&
              members['scope'] != null)
            const ListTile(title: Text('Aucun participant ajouté')),
          for (final member in people)
            ListTile(
              leading: CircleAvatar(
                backgroundColor: colors.primaryContainer,
                child: const Icon(Icons.person_outline_rounded),
              ),
              title: Text(member['label']?.toString() ?? 'Profil'),
              subtitle: Text(
                '@${member['identifier'] ?? ''}${member['is_me'] == true ? ' · Vous' : ''}',
              ),
              trailing: manage && member['participation_id'] != null
                  ? IconButton(
                      tooltip: 'Retirer cette personne',
                      onPressed: _busy != null
                          ? null
                          : () => _manageParticipant(
                              'remove',
                              member['participation_id'].toString(),
                            ),
                      icon: const Icon(Icons.person_remove_outlined),
                    )
                  : null,
            ),
        ],
        if (derived.isNotEmpty) ...[
          const Divider(height: 24),
          ListTile(
            leading: const Icon(Icons.groups_outlined),
            title: Text(derived['label']?.toString() ?? 'Groupe'),
            subtitle: Text('Via le groupe · ${derived['identifier'] ?? ''}'),
          ),
        ],
        if (manage && invitations.isNotEmpty) ...[
          const Divider(height: 26),
          Text(
            'Invitations envoyées',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: 6),
          for (final item in invitations)
            ListTile(
              leading: const Icon(Icons.mark_email_unread_outlined),
              title: Text('@${item['identifier'] ?? ''}'),
              subtitle: Text(item['status']?.toString() ?? 'En attente'),
              trailing: item['status'] == 'pending'
                  ? TextButton(
                      onPressed: _busy != null
                          ? null
                          : () => _manageParticipant(
                              'cancel',
                              item['id'].toString(),
                            ),
                      child: const Text('Annuler'),
                    )
                  : null,
            ),
        ],
        if (manage && collectives.isNotEmpty) ...[
          const Divider(height: 26),
          Text(
            'Espaces et Groupes',
            style: Theme.of(context).textTheme.titleMedium,
          ),

          for (final item in collectives)
            ListTile(
              leading: Icon(
                item['kind'] == 'space'
                    ? Icons.apartment_rounded
                    : Icons.groups_rounded,
              ),
              title: Text(item['label']?.toString() ?? 'Collectif'),
              subtitle: Text(
                '${item['identifier'] ?? ''} · '
                '${item['status'] ?? ''}',
              ),
              trailing:
                  item['status'] == 'pending' || item['status'] == 'active'
                  ? TextButton(
                      onPressed: _busy != null
                          ? null
                          : () => _manageParticipant(
                              'revoke',
                              item['id'].toString(),
                            ),
                      child: const Text('Retirer'),
                    )
                  : null,
            ),
        ],
        if (selfParticipation['id'] is String &&
            selfParticipation['joined_at'] is String) ...[
          const SizedBox(height: 18),
          OutlinedButton(
            onPressed: _busy != null || _leaveUncertain
                ? null
                : () => _leaveExplicit(selfParticipation),
            child: const Text('Retirer ma participation explicite'),
          ),
        ],
        if (_leaveUncertain)
          TextButton(
            onPressed: _busy == null ? _refresh : null,
            child: const Text('Actualiser ma participation'),
          ),
        if (_accessAfterLeave == true)
          const Text(
            'Participation explicite retirée. Vos autres accès restent distincts.',
          ),
        if (_error != null)
          Padding(
            padding: const EdgeInsets.only(top: 12),
            child: Text(_error!, style: TextStyle(color: colors.error)),
          ),
      ],
    );
  }

  Widget _media(BuildContext context, Map<String, dynamic> data) {
    final media = _maps(data['media']);
    if (media.isEmpty) {
      return _empty(
        context,
        Icons.perm_media_outlined,
        'Aucun média accessible dans cette conversation.',
      );
    }
    final colors = Theme.of(context).colorScheme;
    return LayoutBuilder(
      builder: (context, constraints) {
        final columns = constraints.maxWidth > 580 ? 4 : 3;
        return GridView.builder(
          key: const Key('conversation-details-media-list'),
          padding: const EdgeInsets.fromLTRB(14, 16, 14, 36),
          itemCount: media.length,
          gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
            crossAxisCount: columns,
            mainAxisSpacing: 10,
            crossAxisSpacing: 10,
            childAspectRatio: .8,
          ),
          itemBuilder: (context, index) {
            final attachment = media[index];
            final name = attachment['name']?.toString() ?? 'Pièce jointe';
            return Semantics(
              button: true,
              label: 'Ouvrir $name',
              child: Material(
                color: colors.surfaceContainerLow,
                borderRadius: BorderRadius.circular(16),
                clipBehavior: Clip.antiAlias,
                child: InkWell(
                  onTap: () => _openAttachment(attachment, gallery: media),
                  child: Column(
                    children: [
                      Expanded(
                        child: Padding(
                          padding: const EdgeInsets.all(6),
                          child: attachment['kind'] == 'image'
                              ? IgnorePointer(
                                  child: ConversationAttachmentViewer(
                                    key: ValueKey(
                                      'conversation-details-media-preview-${attachment['id']?.toString() ?? index.toString()}',
                                    ),
                                    repository: widget.repository,
                                    attachment: attachment,
                                    inline: true,
                                  ),
                                )
                              : Icon(
                                  attachment['kind'] == 'video'
                                      ? Icons.ondemand_video_outlined
                                      : attachment['kind'] == 'audio' ||
                                            attachment['kind'] == 'voice'
                                      ? Icons.graphic_eq_outlined
                                      : attachment['mime_type'] ==
                                            'application/pdf'
                                      ? Icons.picture_as_pdf_outlined
                                      : Icons.description_outlined,
                                  color: colors.primary,
                                  size: 38,
                                ),
                        ),
                      ),
                      Padding(
                        padding: const EdgeInsets.fromLTRB(6, 0, 6, 9),
                        child: Text(
                          name,
                          maxLines: 2,
                          textAlign: TextAlign.center,
                          overflow: TextOverflow.ellipsis,
                          style: Theme.of(context).textTheme.labelSmall,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            );
          },
        );
      },
    );
  }

  Widget _resources(BuildContext context, Map<String, dynamic> data) {
    final resources = _maps(data['resources']);
    if (resources.isEmpty) {
      return _empty(context, Icons.folder_outlined, 'Aucune ressource ici.');
    }
    final route = _map(data['subject'])['route']?.toString();
    final opensJourney =
        route != null &&
        route.startsWith('/journeys/') &&
        widget.onOpenSubject != null;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 36),
      children: [
        Text('Ressources', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        for (final resource in resources)
          ListTile(
            leading: const Icon(Icons.description_outlined),
            title: Text(resource['title']?.toString() ?? 'Ressource'),
            subtitle: resource['description']?.toString().isNotEmpty == true
                ? Text(
                    resource['description'].toString(),
                    maxLines: 3,
                    overflow: TextOverflow.ellipsis,
                  )
                : null,
            trailing: opensJourney
                ? const Icon(Icons.chevron_right_rounded)
                : null,
            onTap: opensJourney ? () => widget.onOpenSubject!(route) : null,
          ),
      ],
    );
  }

  Widget _settings(BuildContext context, Map<String, dynamic> data) {
    final state = _map(data['personal_state']);
    final created = DateTime.tryParse(data['created_at']?.toString() ?? '');
    final when = created == null
        ? ''
        : MaterialLocalizations.of(context).formatMediumDate(created.toLocal());
    final configuration = _map(data['configuration']);
    return ListView(
      key: const Key('conversation-details-settings-list'),
      padding: const EdgeInsets.fromLTRB(8, 12, 8, 48),
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
          child: Text(
            'Pour moi',
            style: Theme.of(context).textTheme.titleMedium,
          ),
        ),
        _setting(
          'mute',
          Icons.notifications_off_outlined,
          'Signaux',
          'Couper les signaux de cette conversation',
          state['muted'] == true,
          state,
        ),
        _setting(
          'pin',
          Icons.push_pin_outlined,
          'Épingler',
          'Retrouver cette conversation rapidement',
          state['pinned'] == true,
          state,
        ),
        _setting(
          'revisit',
          Icons.bookmark_border_rounded,
          'Revoir plus tard',
          'Conserver un repère personnel',
          state['revisit'] == true,
          state,
        ),
        const Divider(),
        _setting(
          'archive',
          Icons.archive_outlined,
          'Archiver',
          'Ranger pour moi, sans fermer pour les autres',
          state['archived'] == true,
          state,
        ),
        _setting(
          'hide',
          Icons.visibility_off_outlined,
          'Masquer',
          'Retirer de ma liste personnelle',
          state['hidden'] == true,
          state,
        ),
        if (_error != null)
          Padding(
            padding: const EdgeInsets.all(12),
            child: Text(
              _error!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
          ),
        if (_map(data['members'])['can_manage'] == true)
          ListTile(
            leading: const Icon(Icons.person_search_outlined),
            title: const Text('Gérer les demandes d’entrée'),
            trailing: const Icon(Icons.chevron_right_rounded),
            onTap: _busy != null ? null : _openJoinRequests,
          ),
        if (configuration.isNotEmpty) ...[
          const Divider(height: 32),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
            child: Text(
              'Fonctionnement de la conversation',
              style: Theme.of(context).textTheme.titleMedium,
            ),
          ),
          for (final entry in [
            ('Mode', configuration['mode']),
            ('Accès', configuration['entry']),
            ('Historique', configuration['history']),
            ('État', configuration['lifecycle']),
            ('Créée par', configuration['created_by']),
          ])
            if (entry.$2 != null && entry.$2.toString().trim().isNotEmpty)
              ListTile(
                dense: true,
                title: Text(entry.$1),
                subtitle: Text(entry.$2.toString()),
              ),
        ],
        if (when.isNotEmpty)
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 24, 16, 4),
            child: Text(
              'Conversation créée le $when',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ),
        if (data['share_requires_access'] == true)
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
            child: Text(
              'Partager son lien ne donne aucun nouveau droit '
              'd’accès à cette conversation.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ),
      ],
    );
  }

  Widget _setting(
    String action,
    IconData icon,
    String title,
    String subtitle,
    bool enabled,
    Map<String, dynamic> state,
  ) => SwitchListTile(
    key: Key('conversation-detail-setting-$action'),
    value: enabled,
    onChanged: _busy == null ? (_) => _toggle(action, state) : null,
    secondary: Icon(icon),
    title: Text(title),
    subtitle: Text(subtitle),
  );

  Widget _empty(BuildContext context, IconData icon, String message) => Center(
    child: Padding(
      padding: const EdgeInsets.all(32),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            icon,
            size: 38,
            color: Theme.of(context).colorScheme.onSurfaceVariant,
          ),
          const SizedBox(height: 14),
          Text(
            message,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.bodyMedium,
          ),
        ],
      ),
    ),
  );

  @override
  Widget build(BuildContext context) {
    return StreamBuilder<StoredProjection?>(
      stream: widget.repository.watchDetail(widget.conversationId),
      builder: (context, snapshot) {
        final projection = snapshot.data;
        final data = projection?.payload;
        final currentParticipation = _map(
          _map(data?['members'])['self_participation'],
        );
        final oldActivationStillShown =
            _removedParticipation != null &&
            currentParticipation['id'] == _removedParticipation!['id'] &&
            currentParticipation['joined_at'] ==
                _removedParticipation!['joined_at'];
        if (_accessAfterLeave == false) {
          return Scaffold(
            appBar: AppBar(title: const Text('Conversation')),
            body: Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Text('Participation explicite retirée.'),
                  TextButton(
                    onPressed:
                        widget.onAccessEnded ??
                        () => Navigator.of(context).maybePop(),
                    child: const Text('Retour aux conversations'),
                  ),
                ],
              ),
            ),
          );
        }
        if (data == null || oldActivationStillShown) {
          return Scaffold(
            appBar: AppBar(title: const Text('Conversation')),
            body: Center(
              child: TextButton.icon(
                onPressed: _refresh,
                icon: const Icon(Icons.refresh_rounded),
                label: Text(
                  _accessAfterLeave == true
                      ? 'Participation retirée · Actualiser les détails'
                      : 'Détails indisponibles · Réessayer',
                ),
              ),
            ),
          );
        }
        final hasResources = _maps(data['resources']).isNotEmpty;
        final sections = <(String, IconData)>[
          ('Participants', Icons.people_outline_rounded),
          ('Médias', Icons.perm_media_outlined),
          if (hasResources) ('Ressources', Icons.folder_outlined),
          ('Paramètres', Icons.tune_rounded),
        ];
        return DefaultTabController(
          length: sections.length,
          child: Scaffold(
            appBar: AppBar(title: const Text('Détails de la conversation')),
            body: NestedScrollView(
              headerSliverBuilder: (context, innerBoxIsScrolled) => [
                SliverToBoxAdapter(child: _hero(context, data)),
                SliverPersistentHeader(
                  pinned: true,
                  delegate: _ConversationDetailsTabHeader(
                    child: Material(
                      color: Theme.of(context).colorScheme.surface,
                      child: TabBar(
                        key: const Key('conversation-details-tabs'),
                        isScrollable: sections.length > 3,
                        tabs: [
                          for (final (label, icon) in sections)
                            Tab(text: label, icon: Icon(icon, size: 20)),
                        ],
                      ),
                    ),
                  ),
                ),
              ],
              body: TabBarView(
                children: [
                  _members(context, data),
                  _media(context, data),
                  if (hasResources) _resources(context, data),
                  _settings(context, data),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}

Map<String, dynamic> _map(Object? value) {
  if (value is Map<String, dynamic>) return value;
  if (value is Map) {
    return value.map((key, item) => MapEntry(key.toString(), item));
  }
  return const {};
}

List<Map<String, dynamic>> _maps(Object? value) {
  if (value is! List) return const [];
  return value
      .map(_map)
      .where((value) => value.isNotEmpty)
      .toList(growable: false);
}

class _ConversationDetailsTabHeader extends SliverPersistentHeaderDelegate {
  const _ConversationDetailsTabHeader({required this.child});

  final Widget child;

  @override
  double get minExtent => 72;

  @override
  double get maxExtent => 72;

  @override
  Widget build(
    BuildContext context,
    double shrinkOffset,
    bool overlapsContent,
  ) => child;

  @override
  bool shouldRebuild(covariant _ConversationDetailsTabHeader oldDelegate) =>
      oldDelegate.child != child;
}

/// The route owns its controls until its exit animation has completed.
/// Closing the route cannot restart an owner command already sent.
class _ConversationInvitationSheet extends StatefulWidget {
  const _ConversationInvitationSheet({
    required this.repository,
    required this.conversationId,
    required this.allowCollectives,
    required this.onInvite,
  });
  final ConversationRepository repository;
  final String conversationId;
  final bool allowCollectives;
  final Future<void> Function(String kind, String identifier) onInvite;

  @override
  State<_ConversationInvitationSheet> createState() =>
      _ConversationInvitationSheetState();
}

class _ConversationInvitationSheetState
    extends State<_ConversationInvitationSheet> {
  final input = TextEditingController();
  String kind = 'profile';
  String? selectedIdentifier;
  String? selectedLabel;
  bool exactIdentifier = false;

  bool get canSend =>
      !sending &&
      input.text.trim().isNotEmpty &&
      (selectedIdentifier != null || exactIdentifier);

  bool _allowedKind(Object? value) =>
      value == 'profile' ||
      (widget.allowCollectives && (value == 'space' || value == 'group'));

  String _kindLabel(String value) => switch (value) {
    'space' => 'Espace',
    'group' => 'Groupe',
    _ => 'Profil',
  };
  List<Map<String, dynamic>> candidates = [];
  bool searching = false;
  bool sending = false;
  int generation = 0;
  String? error;

  bool get _visible => mounted && ModalRoute.of(context)?.isCurrent == true;

  @override
  void dispose() {
    ++generation;
    input.dispose();
    super.dispose();
  }

  Future<void> search() async {
    final q = input.text.trim();
    final request = ++generation;
    setState(() {
      candidates = [];
      selectedIdentifier = null;
      selectedLabel = null;
      exactIdentifier = false;
      kind = 'profile';
      searching = q.length >= 2;
    });
    if (q.length < 2) return;
    try {
      final results = await widget.repository.searchInvitationCandidates(
        conversationId: widget.conversationId,
        query: q,
      );
      if (_visible && request == generation) {
        setState(() {
          candidates = results
              .where(
                (row) =>
                    _allowedKind(row['kind']) &&
                    (row['identifier']?.toString().trim().isNotEmpty ?? false),
              )
              .toList();
          searching = false;
        });
      }
    } on Object {
      if (_visible && request == generation) {
        setState(() {
          searching = false;
          error = 'Suggestions indisponibles. Utilisez un identifiant exact.';
        });
      }
    }
  }

  Future<void> send() async {
    if (!canSend || !_visible || !_allowedKind(kind)) return;
    final identifier = selectedIdentifier ?? input.text.trim();
    ++generation;
    setState(() {
      sending = true;
      searching = false;
      error = null;
    });
    try {
      await widget.onInvite(kind, identifier);
      if (mounted && _visible) Navigator.of(context).pop();
    } on Object {
      if (_visible) {
        setState(() {
          sending = false;
          error = 'Invitation non confirmée. Vérifiez les invitations avant de réessayer.';
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) => ConversationMediaSheetLayout(
    footer: FilledButton.icon(
      onPressed: canSend ? send : null,
      icon: const Icon(Icons.person_add_alt_rounded),
      label: Text(sending ? 'Envoi…' : 'Envoyer une invitation'),
    ),
    body: Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text('Inviter', style: Theme.of(context).textTheme.titleLarge),
        const SizedBox(height: 12),
        TextField(
          controller: input,
          enabled: !sending,
          maxLength: 200,
          autocorrect: false,
          decoration: const InputDecoration(
            labelText: 'Nom ou identifiant Makolo',
            hintText: 'Nom, @identifiant',
            prefixIcon: Icon(Icons.alternate_email_rounded),
            border: OutlineInputBorder(),
          ),
          onChanged: (_) {
            setState(() => error = null);
            unawaited(search());
          },
        ),
        if (searching) const LinearProgressIndicator(minHeight: 2),
        if (error != null)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 8),
            child: Text(
              error!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
          ),
        if (selectedIdentifier != null)
          ListTile(
            key: const Key('conversation-invite-selected'),
            leading: const Icon(Icons.check_circle_outline),
            title: Text(selectedLabel ?? selectedIdentifier!),
            subtitle: Text('${_kindLabel(kind)} · @${selectedIdentifier!}'),
          )
        else ...[
          for (final candidate in candidates)
            ListTile(
              title: Text(
                candidate['label']?.toString() ??
                    candidate['identifier'].toString(),
              ),
              subtitle: Text(
                '${_kindLabel(candidate['kind'].toString())} · @${candidate['identifier']}',
              ),
              onTap: sending
                  ? null
                  : () {
                      ++generation;
                      setState(() {
                        kind = candidate['kind'].toString();
                        selectedIdentifier = candidate['identifier'].toString();
                        final label = candidate['label']?.toString().trim();
                        selectedLabel = label == null || label.isEmpty
                            ? null
                            : label;
                        input.text = selectedLabel ?? selectedIdentifier!;
                        candidates = [];
                        exactIdentifier = false;
                        searching = false;
                        error = null;
                      });
                    },
            ),
          if (!searching && candidates.isEmpty && input.text.trim().isEmpty)
            const Text(
              'Recherchez une personne ou saisissez un identifiant Makolo connu.',
            ),
          if (input.text.trim().isNotEmpty) ...[
            CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              key: const Key('conversation-invite-exact'),
              title: const Text('Utiliser cet identifiant exact'),
              subtitle: const Text(
                'Si vous connaissez son identifiant, choisissez cette option.',
              ),
              value: exactIdentifier,
              onChanged: sending
                  ? null
                  : (value) => setState(() {
                      exactIdentifier = value ?? false;
                      if (!exactIdentifier) kind = 'profile';
                    }),
            ),
            if (exactIdentifier && widget.allowCollectives)
              DropdownButtonFormField<String>(
                initialValue: kind,
                decoration: const InputDecoration(
                  labelText: 'Type de destinataire',
                  border: OutlineInputBorder(),
                ),
                items: [
                  for (final value in ['profile', 'space', 'group'])
                    DropdownMenuItem(
                      value: value,
                      child: Text(_kindLabel(value)),
                    ),
                ],
                onChanged: sending
                    ? null
                    : (value) => setState(() => kind = value ?? 'profile'),
              ),
          ],
        ],
      ],
    ),
  );
}
