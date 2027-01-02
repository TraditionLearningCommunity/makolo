import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../design/action_controls.dart';

import '../../network/makolo_api_client.dart';
import '../../auth/token_store.dart';
import '../../presentation/contracts/now_presentation.dart';
import 'now_proposal_decision.dart';
import 'now_display_labels.dart';

/// Only the existing owner service may authorize and confirm a mutation.
/// Presentation never turns a capability or a URL into a generic HTTP action.
abstract final class NowOwnerAction {
  static final RegExp _uuid = RegExp(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$',
  );

  static String? authorizedPath(
    NowSituationPresentation situation,
    NowBusinessActionPresentation action,
  ) {
    if (action.interactionDepth != NowInteractionDepth.directNow ||
        !action.confirmationRequired) {
      return null;
    }
    final owner = situation.ownerDestination;
    final raw = action.href;
    if (owner == null || raw == null || !_uuid.hasMatch(owner.id)) return null;

    final capability = action.capability;
    final prefix = switch (owner.kind.toLowerCase()) {
      'recognition_redemption'
          when capability == 'accept' || capability == 'decline' =>
        '/api/v1/recognition/redemptions/',
      'waitlist' when capability == 'accept' || capability == 'leave' =>
        '/api/v1/tickets/waitlist/',
      'ticket_transfer'
          when capability == 'accept' || capability == 'decline' =>
        '/api/v1/tickets/transfers/',
      _ => null,
    };
    if (prefix == null) return null;
    final expected = '$prefix${owner.id}/$capability/';
    final url = Uri.tryParse(raw);
    if (url == null ||
        url.hasScheme ||
        url.hasAuthority ||
        url.hasQuery ||
        url.hasFragment ||
        raw != expected) {
      return null;
    }
    return expected.substring(1);
  }

  static Future<String?> commit({
    required NowSituationPresentation situation,
    required NowBusinessActionPresentation action,
    required MakoloApiClient api,
  }) async {
    final path = authorizedPath(situation, action);
    if (path == null) {
      throw StateError('Owner mutation contract is unavailable.');
    }
    // A one-shot command, never silently queued or blindly replayed. Every
    // destination is a concrete existing owner endpoint with a server-side
    // permission and lifecycle check.
    final response = await api.post(path);
    if (response.statusCode != 200) {
      throw StateError('Owner did not confirm the requested decision.');
    }
    final data = response.jsonObject();
    final id = data['id']?.toString();
    final owner = situation.ownerDestination!;
    if (owner.kind.toLowerCase() == 'waitlist' &&
        action.capability == 'accept') {
      // The ticket owner returns the newly reserved Order, not the Waitlist
      // entry. Payment may still be due: do not claim that it was completed.
      if (id == null ||
          !_uuid.hasMatch(id) ||
          data['waitlist_entry_id'] != owner.id ||
          !const {'pending', 'confirmed'}.contains(data['status'])) {
        throw StateError('Owner did not return a reserved Order.');
      }
      return '/tickets/orders/$id';
    } else if (id?.toLowerCase() != owner.id.toLowerCase()) {
      throw StateError('Owner did not confirm this resource.');
    }
    return null;
  }
}

/// The sync runtime is injected by the real Now route, not constructed by UI.
/// Widget tests and the Gallery remain independent of any live backend.
class NowActionRefreshScope extends InheritedWidget {
  const NowActionRefreshScope({
    super.key,
    this.onRefresh,
    this.tokens,
    this.profileId,
    this.scopeActive,
    required super.child,
  });

  final Future<void> Function()? onRefresh;
  final TokenStore? tokens;
  final String? profileId;
  final bool Function()? scopeActive;

  static NowActionRefreshScope? contextOf(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<NowActionRefreshScope>();

  static Future<void> Function()? maybeOf(BuildContext context) =>
      contextOf(context)?.onRefresh;

  @override
  bool updateShouldNotify(NowActionRefreshScope oldWidget) =>
      oldWidget.onRefresh != onRefresh ||
      oldWidget.tokens != tokens ||
      oldWidget.profileId != profileId ||
      oldWidget.scopeActive != scopeActive;
}

class NowActionGroup extends StatefulWidget {
  const NowActionGroup({
    super.key,
    required this.situation,
    required this.api,
    this.onOpenOwner,
    this.compact = false,
  });

  final NowSituationPresentation situation;
  final MakoloApiClient? api;
  final VoidCallback? onOpenOwner;
  final bool compact;

  @override
  State<NowActionGroup> createState() => _NowActionGroupState();
}

class _NowActionGroupState extends State<NowActionGroup> {
  bool _sending = false;
  bool _confirming = false;
  bool _verifying = false;
  bool _needsVerification = false;
  bool _confirmedByOwner = false;
  String? _error;

  @override
  void didUpdateWidget(covariant NowActionGroup oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.situation.identity != widget.situation.identity) {
      _error = null;
      _confirmedByOwner = false;
      _needsVerification = false;
      _verifying = false;
      _confirming = false;
    }
  }

  Future<void> _execute(NowBusinessActionPresentation action) async {
    final api = widget.api;
    if (api == null ||
        _sending ||
        _confirming ||
        _needsVerification ||
        _confirmedByOwner) {
      return;
    }
    final situation = widget.situation;
    final path = NowOwnerAction.authorizedPath(situation, action);
    if (path == null) return;

    setState(() => _confirming = true);
    final approved = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Confirmer votre décision'),
        content: Text(
          'Voulez-vous vraiment « ${action.label} » ? '
          'Cette décision sera envoyée au propriétaire de la demande.',
        ),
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
    if (!mounted) return;
    setState(() => _confirming = false);
    if (approved != true ||
        widget.api != api ||
        widget.situation.identity != situation.identity ||
        NowOwnerAction.authorizedPath(widget.situation, action) != path ||
        !widget.situation.businessActions.any(
          (current) =>
              current.capability == action.capability &&
              NowOwnerAction.authorizedPath(widget.situation, current) == path,
        )) {
      return;
    }

    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      final nextRoute = await NowOwnerAction.commit(
        situation: situation,
        action: action,
        api: api,
      );
      if (!mounted) return;
      setState(() => _confirmedByOwner = true);
      final router = GoRouter.maybeOf(context);
      if (nextRoute != null && router != null) {
        // The owner may have returned a pending paid order. Open that order,
        // never initiate a payment here.
        unawaited(router.push(nextRoute));
      }
      final reproject = NowActionRefreshScope.maybeOf(context);
      if (reproject != null) {
        try {
          await reproject();
        } on Object {
          // The successful owner response is real; keep that truth while
          // waiting for a subsequent local-first reprojection.
        }
      }
    } on Object {
      if (!mounted) return;
      setState(() {
        _needsVerification = true;
        _error = 'Décision non confirmée. Vérifiez son état avant toute nouvelle action.';
      });
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _verifyBeforeRetry() async {
    if (_verifying || _sending || !_needsVerification) return;
    final refresh = NowActionRefreshScope.maybeOf(context);
    if (refresh == null) {
      widget.onOpenOwner?.call();
      return;
    }
    setState(() => _verifying = true);
    try {
      // Read the new owner-backed situation before allowing another decision.
      await refresh();
      if (mounted) {
        setState(() {
          _needsVerification = false;
          _error = null;
        });
      }
    } on Object {
      if (mounted) {
        setState(
          () => _error = 'Vérification indisponible. Consultez la situation avant de réessayer.',
        );
      }
    } finally {
      if (mounted) setState(() => _verifying = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final actions = widget.situation.businessActions
        .where(
          (action) =>
              action.isPresentationAction &&
              action.interactionDepth != NowInteractionDepth.none &&
              action.interactionDepth != NowInteractionDepth.unknown,
        )
        .toList(growable: false);
    if (actions.isEmpty) return const SizedBox.shrink();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (var index = 0; index < actions.length; index++) ...[
          if (index != 0) const SizedBox(height: 8),
          Builder(
            builder: (context) {
              final action = actions[index];
              final direct =
                  widget.api != null &&
                  NowOwnerAction.authorizedPath(widget.situation, action) !=
                      null;
              final canHandoff = widget.onOpenOwner != null;
              final proposal =
                  widget.api != null &&
                  NowProposalDecision.authorizedPath(
                        widget.situation,
                        action,
                      ) !=
                      null;
              if (proposal) {
                final scope = NowActionRefreshScope.contextOf(context);
                return NowProposalDecision(
                  key: ValueKey('now-proposal-${widget.situation.identity}'),
                  situation: widget.situation,
                  action: action,
                  api: widget.api!,
                  tokens: scope?.tokens,
                  profileId: scope?.profileId,
                  scopeActive: scope?.scopeActive,
                  onRefresh: scope?.onRefresh,
                );
              }
              final active =
                  !_sending &&
                  !_confirming &&
                  !_verifying &&
                  !_needsVerification &&
                  !_confirmedByOwner &&
                  (direct || canHandoff);
              if (!direct && !canHandoff) {
                return Text(
                  nowDisplayActionLabel(
                    action.label,
                    widget.situation.humanContext,
                  ),
                  style: Theme.of(context).textTheme.titleMedium,
                );
              }
              final VoidCallback? callback = !active
                  ? null
                  : direct
                  ? () => unawaited(_execute(action))
                  : widget.onOpenOwner;
              final label = !direct
                  ? nowDisplayHandoffLabel(
                      action.label,
                      widget.situation.meaning,
                      widget.situation.humanContext,
                    )
                  : nowDisplayActionLabel(
                      action.label,
                      widget.situation.humanContext,
                    );
              final phase = _confirmedByOwner
                  ? MakoloActionPhase.confirmed
                  : _sending
                  ? MakoloActionPhase.processing
                  : _needsVerification
                  ? MakoloActionPhase.failed
                  : !active
                  ? MakoloActionPhase.unavailable
                  : MakoloActionPhase.available;
              return MakoloActionButton(
                key: ValueKey(
                  'now-business-action-${widget.situation.identity}-$index',
                ),
                label: !direct && label == 'Voir les détails'
                    ? 'Ouvrir'
                    : label,
                onPressed: callback,
                icon: index == 0 ? Icons.arrow_forward_rounded : null,
                appearance: widget.compact
                    ? MakoloActionAppearance.quiet
                    : index == 0
                    ? MakoloActionAppearance.primary
                    : MakoloActionAppearance.secondary,
                phase: phase,
              );
            },
          ),
        ],
        if (_sending) ...[
          const SizedBox(height: 8),
          const LinearProgressIndicator(),
          const Text('Envoi de votre décision au propriétaire…'),
        ],
        if (_confirmedByOwner) ...[
          const SizedBox(height: 8),
          const Text('Décision confirmée par le propriétaire.'),
        ],
        if (_error != null) ...[
          const SizedBox(height: 8),
          Text(
            _error!,
            style: TextStyle(color: Theme.of(context).colorScheme.error),
          ),
          if (_needsVerification &&
              (NowActionRefreshScope.maybeOf(context) != null ||
                  widget.onOpenOwner != null))
            Align(
              alignment: AlignmentDirectional.centerStart,
              child: MakoloActionButton(
                label: _verifying ? 'Vérification…' : 'Vérifier la situation',
                icon: Icons.refresh_rounded,
                onPressed: _verifying ? null : _verifyBeforeRetry,
                appearance: MakoloActionAppearance.secondary,
                phase: _verifying
                    ? MakoloActionPhase.processing
                    : MakoloActionPhase.available,
              ),
            ),
        ],
      ],
    );
  }
}
