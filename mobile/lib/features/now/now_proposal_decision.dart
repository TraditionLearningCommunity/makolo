import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';

import '../../design/action_controls.dart';

import '../../network/makolo_api_client.dart';
import '../../auth/token_store.dart';
import '../../presentation/contracts/now_presentation.dart';

/// Focused decision owned by Action Network, including explicit Space context.
/// No local authority can be inferred from Membership or the action label.
class NowProposalDecision extends StatefulWidget {
  const NowProposalDecision({
    super.key,
    required this.situation,
    required this.action,
    required this.api,
    this.tokens,
    this.profileId,
    this.scopeActive,
    this.onRefresh,
  });

  final NowSituationPresentation situation;
  final NowBusinessActionPresentation action;
  final MakoloApiClient api;
  final TokenStore? tokens;
  final String? profileId;
  final bool Function()? scopeActive;
  final Future<void> Function()? onRefresh;

  static final RegExp _uuid = RegExp(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$',
  );

  static String? authorizedPath(
    NowSituationPresentation situation,
    NowBusinessActionPresentation action,
  ) {
    final owner = situation.ownerDestination;
    if (owner == null ||
        owner.kind.toLowerCase() != 'action_proposal' ||
        !_uuid.hasMatch(owner.id) ||
        action.capability != 'respond' ||
        action.interactionDepth != NowInteractionDepth.focused) {
      return null;
    }
    final expected = '/api/v1/social/action-proposals/${owner.id}/respond/';
    return action.href == expected ? expected.substring(1) : null;
  }

  @override
  State<NowProposalDecision> createState() => _NowProposalDecisionState();
}

class _NowProposalOwnerReview {
  _NowProposalOwnerReview(
    Map<String, dynamic> data,
    String ownerId,
    String profileId,
    String postPath,
  ) {
    final identity = data['identity'];
    final capabilities = data['capabilities'];
    final links = data['links'];
    final actor = data['acting_context'];
    final need = data['need'];
    final review = data['decision_review'];
    if (identity is! Map ||
        identity['kind'] != 'action_proposal' ||
        identity['id']?.toString().toLowerCase() != ownerId.toLowerCase() ||
        data['state'] != 'pending' ||
        capabilities is! List ||
        !capabilities.contains('respond') ||
        links is! Map ||
        links['respond'] != '/$postPath' ||
        actor is! Map ||
        need is! Map ||
        review is! Map) {
      throw const FormatException('Proposition indisponible');
    }
    actorKind = actor['kind']?.toString() ?? '';
    actorId = actor['id']?.toString() ?? '';
    actorName = actor['name']?.toString() ?? '';
    isSpace = actorKind == 'space' && actor['explicit'] == true;
    if ((!isSpace && (actorKind != 'profile' || actorId != profileId)) ||
        (isSpace &&
            (!NowProposalDecision._uuid.hasMatch(actorId) ||
                actorName.trim().isEmpty))) {
      throw const FormatException('Contexte de décision indisponible');
    }
    needId = need['id']?.toString() ?? '';
    title = _required(review['title']);
    sender = _required(review['sender_label']);
    description = _optional(review['description']);
    message = _optional(review['message']);
    matchLabel = _optional(review['match_label']);
    neededFrom = _optional(review['needed_from']);
    neededUntil = _optional(review['needed_until']);
    expiresAt = _optional(review['expires_at']);
    final effect = review['effect'];
    if (effect is! Map ||
        needId.isEmpty ||
        !const {
          'proposal_response',
          'activity_involvement',
        }.contains(effect['kind'])) {
      throw const FormatException('Conséquences non établies');
    }
    acceptLabel = _required(effect['accept_label']);
    declineLabel = _required(effect['decline_label']);
    signature = jsonEncode([
      ownerId.toLowerCase(),
      needId,
      data['direction'],
      actorKind,
      actorId,
      actorName,
      actor['explicit'],
      title,
      sender,
      description,
      message,
      matchLabel,
      neededFrom,
      neededUntil,
      expiresAt,
      effect['kind'],
      effect['function_kind'],
      effect['function_label'],
      effect['visibility'],
      acceptLabel,
      declineLabel,
    ]);
  }

  static String _required(Object? value) {
    if (value is! String || value.trim().isEmpty) {
      throw const FormatException('Information de décision manquante');
    }
    return value;
  }

  static String _optional(Object? value) => value is String ? value : '';

  late final String actorKind, actorId, actorName, needId, title, sender;
  late final String description,
      message,
      matchLabel,
      neededFrom,
      neededUntil,
      expiresAt;
  late final String acceptLabel, declineLabel, signature;
  late final bool isSpace;
}

class _NowProposalDecisionState extends State<NowProposalDecision> {
  bool _sending = false;
  bool _confirming = false;
  bool _confirmed = false;
  String? _error;

  String? _date(BuildContext context, String value) {
    final instant = DateTime.tryParse(value)?.toLocal();
    if (instant == null) return null;
    final local = MaterialLocalizations.of(context);
    return '${local.formatMediumDate(instant)} · ${local.formatTimeOfDay(TimeOfDay.fromDateTime(instant))}';
  }

  Future<void> _respond() async {
    final situation = widget.situation;
    final action = widget.action;
    final api = widget.api;
    final tokens = widget.tokens;
    final profileId = widget.profileId;
    final scopeActive = widget.scopeActive;
    final postPath = NowProposalDecision.authorizedPath(situation, action);
    if (postPath == null ||
        _sending ||
        _confirming ||
        _confirmed ||
        tokens == null ||
        profileId == null ||
        scopeActive?.call() != true) {
      return;
    }
    final ownerId = situation.ownerDestination!.id;
    bool currentScope() =>
        mounted &&
        widget.api == api &&
        widget.tokens == tokens &&
        widget.profileId == profileId &&
        widget.situation.identity == situation.identity &&
        NowProposalDecision.authorizedPath(widget.situation, widget.action) ==
            postPath &&
        scopeActive?.call() == true;
    setState(() {
      _sending = true;
      _error = null;
    });
    var dispatchStarted = false;
    try {
      final session = await tokens.readSession();
      if (session == null ||
          session.profileId != profileId ||
          !currentScope()) {
        throw StateError('Contexte modifié');
      }
      Future<_NowProposalOwnerReview> readReview() async {
        if (!currentScope() ||
            !session.sameLineage(await tokens.readSession())) {
          throw StateError('Contexte modifié');
        }
        final result = await api.get(
          'api/v1/social/action-proposals/$ownerId/',
          expectedProfileId: profileId,
        );
        if (!currentScope() ||
            !session.sameLineage(await tokens.readSession())) {
          throw StateError('Contexte modifié');
        }
        return _NowProposalOwnerReview(
          result.jsonObject(),
          ownerId,
          profileId,
          postPath,
        );
      }

      final review = await readReview();
      if (!mounted || !currentScope()) return;
      setState(() {
        _sending = false;
        _confirming = true;
      });
      final decision = await showDialog<String>(
        context: context,
        builder: (dialogContext) {
          final from = _date(dialogContext, review.neededFrom);
          final until = _date(dialogContext, review.neededUntil);
          final expires = _date(dialogContext, review.expiresAt);
          return AlertDialog(
            title: Text(
              review.isSpace
                  ? 'Réponse au nom de ${review.actorName}'
                  : 'Réponse personnelle',
            ),
            content: SingleChildScrollView(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    review.title,
                    style: Theme.of(dialogContext).textTheme.titleMedium,
                  ),
                  const SizedBox(height: 8),
                  const Text('Proposé par'),
                  Text(review.sender),
                  if (review.matchLabel.isNotEmpty) Text(review.matchLabel),
                  if (review.description.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Text(review.description),
                  ],
                  if (review.message.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Text(review.message),
                  ],
                  if (from != null) Text('À partir du $from'),
                  if (until != null) Text('Jusqu’au $until'),
                  if (expires != null) Text('Répondre avant le $expires'),
                  const SizedBox(height: 12),
                  Text(review.acceptLabel),
                  const SizedBox(height: 8),
                  Text(review.declineLabel),
                ],
              ),
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.of(dialogContext).pop(),
                child: const Text('Annuler'),
              ),
              OutlinedButton(
                onPressed: () => Navigator.of(dialogContext).pop('declined'),
                child: const Text('Refuser'),
              ),
              FilledButton(
                onPressed: () => Navigator.of(dialogContext).pop('accepted'),
                child: const Text('Accepter'),
              ),
            ],
          );
        },
      );
      if (!mounted || decision == null || !currentScope()) return;
      setState(() {
        _confirming = false;
        _sending = true;
      });
      // Compare the exact facts reviewed, not only the existing permission.
      final fresh = await readReview();
      if (fresh.signature != review.signature) {
        if (currentScope()) {
          setState(
            () => _error = 'La proposition a changé. Consultez-la à nouveau avant de décider.',
          );
        }
        return;
      }
      if (!currentScope() || !session.sameLineage(await tokens.readSession())) {
        return;
      }
      if (!currentScope()) return;
      dispatchStarted = true;
      final response = await api.postForSession(
        postPath,
        expectedSession: session,
        headers: {'X-Makolo-Profile': profileId},
        body: {
          'status': decision,
          if (review.isSpace) 'acting_space_id': review.actorId,
        },
      );
      final answer = response.jsonObject();
      final returnedIdentity = answer['identity'];
      final returnedActor = answer['acting_context'];
      final returnedNeed = answer['need'];
      if (response.statusCode != 200 ||
          returnedIdentity is! Map ||
          returnedIdentity['kind'] != 'action_proposal' ||
          returnedIdentity['id']?.toString().toLowerCase() !=
              ownerId.toLowerCase() ||
          returnedActor is! Map ||
          returnedActor['kind'] != review.actorKind ||
          returnedActor['id']?.toString() != review.actorId ||
          returnedNeed is! Map ||
          returnedNeed['id']?.toString() != review.needId ||
          answer['state'] != decision) {
        throw StateError('Décision non confirmée');
      }
      if (!currentScope() || !session.sameLineage(await tokens.readSession())) {
        return;
      }
      if (!currentScope()) return;
      setState(() => _confirmed = true);
      try {
        await widget.onRefresh?.call();
      } on Object {
        // The exact owner receipt remains valid while Now refreshes later.
      }
    } on Object {
      if (currentScope()) {
        setState(
          () => _error = dispatchStarted
              ? 'La décision n’a pas été confirmée. Consultez la proposition avant de réessayer.'
              : 'Impossible de vérifier la proposition et ses conditions. Actualisez avant de décider.',
        );
      }
    } finally {
      if (mounted) {
        setState(() {
          _sending = false;
          _confirming = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      MakoloActionButton(
        onPressed:
            _sending ||
                _confirming ||
                _confirmed ||
                widget.tokens == null ||
                widget.profileId == null ||
                widget.scopeActive?.call() != true
            ? null
            : () => unawaited(_respond()),
        icon: Icons.arrow_forward_rounded,
        label: widget.action.label,
        appearance: MakoloActionAppearance.primary,
        phase: _sending
            ? MakoloActionPhase.processing
            : _confirmed
            ? MakoloActionPhase.confirmed
            : _error != null
            ? MakoloActionPhase.failed
            : MakoloActionPhase.available,
      ),
      if (_sending) const LinearProgressIndicator(),
      if (_confirmed) const Text('Réponse confirmée.'),
      if (_error != null)
        Text(
          _error!,
          style: TextStyle(color: Theme.of(context).colorScheme.error),
        ),
    ],
  );
}
