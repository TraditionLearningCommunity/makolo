import 'dart:async';

import 'package:flutter/material.dart';

import '../../design/action_controls.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../auth/token_store.dart';
import '../../design/behavior_states.dart';
import '../../design/makolo_theme.dart';
import '../journey/journey_request_owner_content.dart';

/// Online-only JourneyRequest owner depth for an authenticated Space actor.
/// Now cannot decide on a cached capability or claim a local optimistic result.
class SpaceRequestScreen extends StatefulWidget {
  const SpaceRequestScreen({
    super.key,
    required this.runtime,
    required this.actor,
    required this.requestId,
  });

  final AppRuntime runtime;
  final SpaceActorContext actor;
  final String requestId;

  @override
  State<SpaceRequestScreen> createState() => _SpaceRequestScreenState();
}

class _RequestScope {
  const _RequestScope({
    required this.runtime,
    required this.session,
    required this.actor,
    required this.id,
    required this.path,
    required this.epoch,
  });
  final AppRuntime runtime;
  final AuthSession session;
  final SpaceActorContext actor;
  final String id;
  final String path;
  final int epoch;
}

class _SpaceRequestScreenState extends State<SpaceRequestScreen> {
  Map<String, dynamic>? _owner;
  String? _error;
  bool _loading = true;
  bool _sending = false;
  bool _confirming = false;
  String? _notice;
  int _epoch = 0;
  int _readGeneration = 0;

  bool get _actorValid => widget.runtime.actorContext?.value == widget.actor;

  String get _path {
    final slug = Uri.encodeComponent(widget.actor.space.slug);
    final requestId = Uri.encodeComponent(widget.requestId);
    final perspective = widget.actor.perspective;
    final uri = Uri(
      path: 'api/v1/organizations/workspaces/$slug/requests/$requestId/',
      queryParameters: perspective.isAll
          ? null
          : {'responsibility': perspective.id!},
    );
    return uri.toString();
  }

  Map<String, dynamic>? _map(Object? value) {
    if (value is Map<String, dynamic>) return value;
    if (value is Map) {
      return value.map((key, value) => MapEntry(key.toString(), value));
    }
    return null;
  }

  @override
  void initState() {
    super.initState();
    widget.runtime.actorContext?.addListener(_contextChanged);
    unawaited(_load());
  }

  @override
  void didUpdateWidget(covariant SpaceRequestScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.runtime.actorContext != widget.runtime.actorContext) {
      oldWidget.runtime.actorContext?.removeListener(_contextChanged);
      widget.runtime.actorContext?.addListener(_contextChanged);
    }
    if (oldWidget.actor != widget.actor ||
        oldWidget.requestId != widget.requestId ||
        oldWidget.runtime != widget.runtime) {
      _contextChanged();
    }
  }

  @override
  void dispose() {
    _epoch++;
    widget.runtime.actorContext?.removeListener(_contextChanged);
    super.dispose();
  }

  void _contextChanged() {
    _epoch++;
    _readGeneration++;
    if (!mounted) return;
    setState(() {
      _owner = null;
      _error = null;
      _notice = null;
      _sending = false;
      _confirming = false;
      _loading = _actorValid;
    });
    if (_actorValid) unawaited(_load());
  }

  _RequestScope? _capture() {
    final runtime = widget.runtime;
    final session = runtime.session;
    if (session == null ||
        session.profileId == null ||
        session.profileId != runtime.actorContext?.profileId ||
        !_actorValid) {
      return null;
    }
    return _RequestScope(
      runtime: runtime,
      session: session,
      actor: widget.actor,
      id: widget.requestId,
      path: _path,
      epoch: _epoch,
    );
  }

  bool _sameScope(_RequestScope scope) =>
      mounted &&
      !scope.runtime.isClosed &&
      scope.epoch == _epoch &&
      identical(widget.runtime, scope.runtime) &&
      widget.actor == scope.actor &&
      widget.requestId == scope.id &&
      scope.runtime.actorContext?.value == scope.actor &&
      scope.session.sameLineage(widget.runtime.session);

  Future<bool> _current(_RequestScope scope) async {
    if (!_sameScope(scope)) return false;
    try {
      return scope.session.sameLineage(
            await scope.runtime.tokens.readSession(),
          ) &&
          _sameScope(scope);
    } on Object {
      return false;
    }
  }

  bool _matches(_RequestScope scope, Map<String, dynamic> data) {
    final space = _map(data['space']);
    final request = _map(data['request']);
    return space?['id'] == scope.actor.space.id &&
        space?['slug'] == scope.actor.space.slug &&
        request?['id'] == scope.id &&
        data['responsibility'] == (scope.actor.perspective.id ?? 'all');
  }

  Future<Map<String, dynamic>> _read(_RequestScope scope) async {
    final api = scope.runtime.api;
    if (api == null || !await _current(scope)) {
      throw StateError('Contexte propriétaire non confirmé');
    }
    final response = await api.getForSession(
      scope.path,
      expectedSession: scope.session,
    );
    if (!await _current(scope) || response.statusCode != 200) {
      throw StateError('Lecture non confirmée');
    }
    final data = response.jsonObject();
    if (!_matches(scope, data)) {
      throw const FormatException('Contexte propriétaire incohérent');
    }
    return data;
  }

  bool _canDecide(Map<String, dynamic> data) =>
      _map(data['capabilities'])?['decide'] == true &&
      _map(data['request'])?['status'] == 'pending';

  bool _sameReview(Map<String, dynamic> reviewed, Map<String, dynamic> fresh) {
    final old = _map(reviewed['request']);
    final next = _map(fresh['request']);
    if (old == null || next == null) return false;
    const fields = [
      'id',
      'status',
      'purpose',
      'purpose_label',
      'message',
      'submitted_at',
      'expires_at',
    ];
    if (fields.any((key) => old[key] != next[key])) return false;
    final oldActivity = _map(old['activity']);
    final nextActivity = _map(next['activity']);
    return oldActivity?['id'] == nextActivity?['id'] &&
        oldActivity?['title'] == nextActivity?['title'] &&
        _map(reviewed['space'])?['name'] == _map(fresh['space'])?['name'];
  }

  Future<void> _load() async {
    if (!_actorValid || _confirming || _sending) return;
    final generation = ++_readGeneration;
    final scope = _capture();
    setState(() {
      _loading = true;
      _owner = null;
      _error = null;
      _notice = null;
    });
    if (scope == null) {
      setState(() {
        _owner = null;
        _loading = false;
        _error = 'Votre session ne permet plus de consulter cette demande.';
      });
      return;
    }
    bool relevant() => _sameScope(scope) && generation == _readGeneration;
    try {
      final data = await _read(scope);
      if (!relevant()) return;
      if (!await _current(scope)) throw StateError('Session modifiée');
      if (!relevant()) return;
      setState(() => _owner = data);
    } on Object {
      if (!relevant()) return;
      setState(() {
        _owner = null;
        _error = 'Impossible de charger cette demande. Vérifiez votre connexion ou vos droits d’accès.';
      });
    } finally {
      if (relevant()) setState(() => _loading = false);
    }
  }

  Future<void> _decide(String decision) async {
    final reviewed = _owner;
    final scope = _capture();
    if (decision != 'approve' && decision != 'reject') return;
    if (reviewed == null ||
        scope == null ||
        _loading ||
        _confirming ||
        _sending ||
        !_canDecide(reviewed)) {
      return;
    }
    final generation = _readGeneration;
    bool relevant() => _sameScope(scope) && generation == _readGeneration;
    final label = decision == 'approve' ? 'approuver' : 'refuser';
    final activity = _map(_map(reviewed['request'])?['activity']);
    final title = activity?['title']?.toString() ?? 'cette activité';
    setState(() => _confirming = true);
    var acknowledged = false;
    var dispatched = false;
    try {
      if (!await _current(scope) || !relevant() || !mounted) {
        throw StateError('Contexte modifié');
      }
      final confirmed = await confirmJourneyRequestDecision(
        context,
        decision: decision,
        message: decision == 'approve'
            ? 'Voulez-vous $label cette demande pour « $title » ? Cela ne confirme pas un accès ni une participation.'
            : 'Voulez-vous $label cette demande pour « $title » ?',
      );
      if (!relevant()) return;
      if (!await _current(scope) || !relevant()) {
        throw StateError('Contexte modifié');
      }
      if (confirmed != true || !identical(reviewed, _owner)) return;
      setState(() {
        _confirming = false;
        _sending = true;
        _error = null;
        _notice = null;
      });
      // Confirm the exact reviewed owner facts and decision capability, not
      // a new request or an authority inferred from the local snapshot.
      final fresh = await _read(scope);
      if (!relevant()) return;
      if (!await _current(scope)) throw StateError('Session modifiée');
      if (!relevant()) return;
      if (!_canDecide(fresh) || !_sameReview(reviewed, fresh)) {
        setState(() {
          _owner = fresh;
          _notice = 'La demande ou vos possibilités d’action ont changé. Examinez-la avant de décider.';
        });
        return;
      }
      final api = scope.runtime.api!;
      dispatched = true;
      final response = await api.postForSession(
        scope.path,
        expectedSession: scope.session,
        body: {'decision': decision},
      );
      if (!relevant()) return;
      if (!await _current(scope)) throw StateError('Session modifiée');
      if (!relevant()) return;
      if (response.statusCode != 200) {
        throw StateError('Le propriétaire n’a pas confirmé cette décision.');
      }
      final result = response.jsonObject();
      final request = _map(result['request']);
      final expectedStatus = decision == 'approve' ? 'approved' : 'rejected';
      if (result['confirmed_by_owner'] != true ||
          !_matches(scope, result) ||
          request?['status'] != expectedStatus ||
          _map(request?['activity'])?['id'] != activity?['id']) {
        throw const FormatException('Confirmation propriétaire incomplète');
      }
      acknowledged = true;
      // The authoritative ACK is exact, but only a fresh read in the same
      // context can remain visible after any revocation or concurrent change.
      final observed = await _read(scope);
      if (!relevant()) return;
      if (!await _current(scope)) throw StateError('Session modifiée');
      if (!relevant()) return;
      setState(() {
        if (_map(observed['request'])?['status'] == expectedStatus) {
          _owner = observed;
          _notice = 'Décision confirmée.';
        } else {
          _owner = null;
          _error = 'Le propriétaire a répondu, mais l’état actualisé ne concorde pas. Actualisez avant toute nouvelle action.';
        }
      });
    } on Object {
      if (!relevant()) return;
      final current = await _current(scope);
      if (!relevant()) return;
      setState(() {
        _owner = null;
        _notice = null;
        _error = !current
            ? 'Votre session a changé. Rouvrez cette demande.'
            : acknowledged
            ? 'Décision confirmée par le propriétaire ; actualisation indisponible. Actualisez avant toute nouvelle action.'
            : dispatched
            ? 'Impossible de vérifier la décision. Actualisez la demande avant de réessayer.'
            : 'La décision n’a pas été envoyée. Actualisez la demande avant de reprendre.';
      });
    } finally {
      if (relevant()) {
        setState(() {
          _sending = false;
          _confirming = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final request = _map(_owner?['request']);
    final activity = _map(request?['activity']);
    final space = _map(_owner?['space']);
    final capabilities = _map(_owner?['capabilities']);
    final canDecide =
        _actorValid &&
        !_loading &&
        !_confirming &&
        !_sending &&
        capabilities?['decide'] == true &&
        request?['status'] == 'pending';
    final submittedRaw = request?['submitted_at'];
    final submittedAt = submittedRaw is String
        ? DateTime.tryParse(submittedRaw)?.toLocal()
        : null;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Demande de cet Espace'),
        actions: [
          MakoloIconActionButton(
            tooltip: 'Actualiser',
            onPressed: _sending || _confirming || !_actorValid ? null : _load,
            icon: Icons.refresh_rounded,
          ),
        ],
      ),
      body: !_actorValid
          ? const MakoloEmptyState(
              title: 'Le contexte de cet Espace a changé.',
              body: 'Revenez dans l’Espace autorisé pour consulter la demande.',
              icon: Icons.lock_outline,
            )
          : _loading
          ? const Center(child: CircularProgressIndicator.adaptive())
          : _error != null
          ? MakoloErrorState(message: _error!, onRetry: _load)
          : request == null
          ? MakoloErrorState(
              message: 'Cette demande n’est pas disponible.',
              onRetry: _load,
            )
          : ListView(
              padding: const EdgeInsets.all(MakoloSpacing.lg),
              children: [
                if (_notice != null) ...[
                  Text(_notice!),
                  const SizedBox(height: MakoloSpacing.sm),
                ],
                JourneyRequestOwnerContent(
                  title: (activity?['title'] as String?) ?? 'Demande',
                  scopeLabel: space?['name'] is String
                      ? space!['name'] as String
                      : null,
                  statusLabel: switch (request['status']) {
                    'pending' => 'En attente de décision',
                    'approved' => 'Approuvée',
                    'rejected' => 'Refusée',
                    _ => 'État de la demande à vérifier',
                  },
                  purposeLabel: request['purpose_label'] is String
                      ? request['purpose_label'] as String
                      : null,
                  submittedAt: submittedAt,
                  message: request['message'] is String
                      ? request['message'] as String
                      : null,
                  canDecide: canDecide,
                  onDecision: (decision) => unawaited(_decide(decision)),
                  stateExplanation: canDecide
                      ? 'Cette demande attend votre décision.'
                      : request['status'] == 'approved'
                      ? 'Demande approuvée. Cela ne confirme pas à elle seule un accès ni une participation.'
                      : request['status'] == 'pending'
                      ? 'Aucune décision n’est autorisée dans votre contexte actuel.'
                      : null,
                ),
              ],
            ),
    );
  }
}
