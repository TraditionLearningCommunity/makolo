import 'dart:math';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../auth/token_store.dart';
import '../../network/api_error.dart';
import 'subscription_billing_format.dart';

Map<String, dynamic>? _object(Object? raw) {
  if (raw is! Map) return null;
  return raw.map((key, value) => MapEntry(key.toString(), value));
}

List<Map<String, dynamic>> _objects(Object? raw) {
  if (raw is! List) return const [];
  return raw.map(_object).whereType<Map<String, dynamic>>().toList();
}

String _value(Object? raw, [String fallback = '']) {
  final value = raw?.toString().trim() ?? '';
  return value.isEmpty ? fallback : value;
}

String _actionError(Object error) {
  if (error is MakoloApiError) {
    if (error.statusCode == 401) return 'Votre session doit être renouvelée.';
    if (error.statusCode == 403 || error.statusCode == 404) {
      return 'Cette action n’est plus accessible.';
    }
    if (error.statusCode == 400) return error.message;
  }
  return 'La demande n’a pas pu être confirmée. Vérifiez son état avant de réessayer.';
}

String _uniqueIntent() {
  final random = Random.secure();
  return List.generate(
    24,
    (_) => random.nextInt(256).toRadixString(16).padLeft(2, '0'),
  ).join();
}

/// Self-service controls are projections of the server catalog and transitions.
/// No capability, quote, or payment state is computed here.
class SubscriptionActionsPanel extends StatefulWidget {
  const SubscriptionActionsPanel({
    super.key,
    required this.runtime,
    required this.snapshot,
    required this.onUpdated,
    this.section = 'overview',
    this.spaceSlug,
    this.expectedSpaceId,
  });

  final AppRuntime runtime;
  final Map<String, dynamic> snapshot;
  final Future<void> Function() onUpdated;
  final String section;
  final String? spaceSlug;
  final String? expectedSpaceId;

  @override
  State<SubscriptionActionsPanel> createState() =>
      _SubscriptionActionsPanelState();
}

class _SubscriptionSubject {
  const _SubscriptionSubject({
    required this.runtime,
    required this.session,
    required this.path,
    required this.id,
    required this.spaceSlug,
    required this.spaceId,
    required this.actor,
    required this.epoch,
  });
  final AppRuntime runtime;
  final AuthSession session;
  final String path;
  final String id;
  final String? spaceSlug;
  final String? spaceId;
  final ActorContext? actor;
  final int epoch;
}

class _SubscriptionActionsPanelState extends State<SubscriptionActionsPanel> {
  int _epoch = 0;
  bool _busy = false;
  bool _loadingMore = false;
  String? _error;
  final List<Map<String, dynamic>> _extraBills = [];
  final List<Map<String, dynamic>> _extraHistory = [];
  int? _offset;
  int? _historyOffset;
  bool _loadingHistory = false;

  String get subscriptionPath => widget.spaceSlug == null
      ? 'api/v1/subscriptions/me/'
      : 'api/v1/subscriptions/spaces/${Uri.encodeComponent(widget.spaceSlug!)}/';

  bool get canManage =>
      _object(widget.snapshot['subscription'])?['can_manage'] != false;

  String get _subscriptionId =>
      _value(_object(widget.snapshot['subscription'])?['id']);

  _SubscriptionSubject? _capture() {
    final runtime = widget.runtime;
    final session = runtime.session;
    final id = _subscriptionId;
    if (session == null || session.profileId == null || id.isEmpty) return null;
    final subject = _SubscriptionSubject(
      runtime: runtime,
      session: session,
      path: subscriptionPath,
      id: id,
      spaceSlug: widget.spaceSlug,
      spaceId: widget.expectedSpaceId,
      actor: runtime.actorContext?.value,
      epoch: _epoch,
    );
    return _sameSubject(subject) ? subject : null;
  }

  bool _sameSubject(_SubscriptionSubject subject) {
    if (!mounted ||
        subject.runtime.isClosed ||
        subject.epoch != _epoch ||
        !identical(widget.runtime, subject.runtime) ||
        !subject.session.sameLineage(widget.runtime.session) ||
        subject.id != _subscriptionId ||
        subject.spaceSlug != widget.spaceSlug ||
        subject.spaceId != widget.expectedSpaceId ||
        subject.actor != widget.runtime.actorContext?.value) {
      return false;
    }
    if (subject.spaceSlug == null) return widget.snapshot['space'] == null;
    final actor = subject.actor;
    return actor is SpaceActorContext &&
        actor.space.slug == subject.spaceSlug &&
        actor.space.id == subject.spaceId &&
        _object(widget.snapshot['space'])?['id']?.toString() == subject.spaceId;
  }

  Future<bool> _current(_SubscriptionSubject subject) async {
    if (!_sameSubject(subject)) return false;
    try {
      return subject.session.sameLineage(
            await subject.runtime.tokens.readSession(),
          ) &&
          _sameSubject(subject);
    } on Object {
      return false;
    }
  }

  bool _receiptMatches(
    _SubscriptionSubject subject,
    Map<String, dynamic> payload,
  ) {
    if (_object(payload['subscription'])?['id']?.toString() != subject.id) {
      return false;
    }
    if (subject.spaceSlug == null) return payload['space'] == null;
    final space = _object(payload['space']);
    return space?['id']?.toString() == subject.spaceId &&
        space?['slug']?.toString() == subject.spaceSlug;
  }

  void _resetPages() {
    _extraBills.clear();
    _extraHistory.clear();
    _offset = _object(widget.snapshot['billing'])?['next_offset'] as int?;
    _historyOffset =
        _object(widget.snapshot['history'])?['next_offset'] as int?;
    _loadingMore = false;
    _loadingHistory = false;
    _error = null;
  }

  void _actorChanged() {
    if (!mounted) return;
    setState(() {
      _epoch++;
      _busy = false;
      _resetPages();
    });
  }

  @override
  void initState() {
    super.initState();
    widget.runtime.actorContext?.addListener(_actorChanged);
    _resetPages();
  }

  @override
  void didUpdateWidget(covariant SubscriptionActionsPanel oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.runtime != oldWidget.runtime) {
      oldWidget.runtime.actorContext?.removeListener(_actorChanged);
      widget.runtime.actorContext?.addListener(_actorChanged);
    }
    final changedSubject =
        widget.runtime != oldWidget.runtime ||
        widget.spaceSlug != oldWidget.spaceSlug ||
        widget.expectedSpaceId != oldWidget.expectedSpaceId ||
        _value(_object(oldWidget.snapshot['subscription'])?['id']) !=
            _subscriptionId;
    if (changedSubject) {
      _epoch++;
      _busy = false;
    }
    if (changedSubject || widget.snapshot != oldWidget.snapshot) {
      _resetPages();
    }
  }

  @override
  void dispose() {
    widget.runtime.actorContext?.removeListener(_actorChanged);
    super.dispose();
  }

  Widget _list(String title, Object? source) {
    if (source is! List || source.isEmpty) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
          for (final row in source)
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    '• ${_value(_object(row)?['label'] ?? _object(row)?['title'], _value(row))}',
                  ),
                  if (_object(row) case final detail?)
                    if (_value(
                      detail['detail'],
                      _value(detail['description']),
                    ).isNotEmpty)
                      Padding(
                        padding: const EdgeInsets.only(left: 16),
                        child: Text(
                          _value(
                                detail['detail'],
                                _value(detail['description']),
                              ) +
                              (detail['state'] == null
                                  ? ''
                                  : ' · ${subscriptionConditionStatusLabel(detail['state'])}'),
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                      ),
                ],
              ),
            ),
        ],
      ),
    );
  }

  Future<void> _preview(String endpoint, String title) async {
    final api = widget.runtime.api;
    final subject = _capture();
    if (api == null ||
        subject == null ||
        !endpoint.startsWith(subject.path) ||
        _busy) {
      setState(() => _error = 'Cette action nécessite une connexion active.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    late final Map<String, dynamic> preview;
    try {
      if (!await _current(subject)) return;
      preview = (await api.getForSession(
        endpoint,
        expectedSession: subject.session,
      )).jsonObject();
    } on Object catch (error) {
      if (_sameSubject(subject)) {
        setState(() => _error = _actionError(error));
      }
      return;
    } finally {
      if (_sameSubject(subject)) setState(() => _busy = false);
    }
    if (!await _current(subject) || !mounted) return;
    final billedAmount = num.tryParse(
      _object(preview['billing_terms'])?['amount']?.toString() ?? '',
    );
    final paidChoice = billedAmount != null && billedAmount > 0;
    final requiresPaymentVerification =
        preview['has_payment_requirement'] == true;
    final intent = _uniqueIntent();
    var confirming = false;
    String? failed;
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (sheetContext) => StatefulBuilder(
        builder: (sheetContext, setSheet) => SafeArea(
          child: Padding(
            padding: EdgeInsets.fromLTRB(
              20,
              8,
              20,
              MediaQuery.viewInsetsOf(sheetContext).bottom + 20,
            ),
            child: SingleChildScrollView(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    title,
                    style: Theme.of(sheetContext).textTheme.headlineSmall,
                  ),
                  const SizedBox(height: 10),
                  Text(_value(preview['target_name'], title)),
                  if (_object(preview['billing_terms']) != null) ...[
                    const SizedBox(height: 8),
                    Text(subscriptionPriceLabel(preview['billing_terms'])),
                  ],
                  if (_value(preview['current_name']).isNotEmpty)
                    Text('Depuis : ${_value(preview['current_name'])}'),
                  if (_value(preview['eligibility']).isNotEmpty)
                    Text(subscriptionEligibilityLabel(preview['eligibility'])),
                  _list('Capacités obtenues', preview['features_gained']),
                  _list('Capacités retirées', preview['features_lost']),
                  if (_objects(preview['features_gained']).isEmpty &&
                      _objects(preview['features_lost']).isEmpty &&
                      _objects(preview['quota_changes']).isEmpty)
                    const Padding(
                      padding: EdgeInsets.only(top: 8),
                      child: Text(
                        'Aucune différence de capacité déclarée entre ces offres. Comparez le tarif et les conditions avant de continuer.',
                      ),
                    ),
                  _list('Conditions', preview['requirements']),
                  _list('À savoir', preview['warnings']),
                  for (final quota in _objects(preview['quota_changes'])) ...[
                    const SizedBox(height: 8),
                    Text(
                      '${_value(quota['label'])} : ${_value(quota['current_value'], '—')} → ${_value(quota['target_value'], '—')}',
                    ),
                  ],
                  if (preview['quota_changes'] is List &&
                      (preview['quota_changes'] as List).isNotEmpty)
                    const Padding(
                      padding: EdgeInsets.only(top: 6),
                      child: Text(
                        'Les limites sont calculées selon votre usage actuel.',
                      ),
                    ),
                  if (preview['has_payment_requirement'] == true) ...[
                    const SizedBox(height: 12),
                    const Text(
                      'Une condition de paiement doit être satisfaite avant l’activation.',
                    ),
                  ],
                  const SizedBox(height: 12),
                  Text(
                    paidChoice
                        ? 'Votre choix sera enregistré avant le paiement. L’abonnement actuel reste actif jusqu’à confirmation.'
                        : requiresPaymentVerification
                        ? 'Votre demande restera en cours jusqu’à validation du paiement requis. La formule actuelle reste active.'
                        : 'Makolo appliquera ce changement lorsque les conditions sont satisfaites.',
                  ),
                  if (failed != null) ...[
                    const SizedBox(height: 10),
                    Text(
                      failed!,
                      style: TextStyle(
                        color: Theme.of(sheetContext).colorScheme.error,
                      ),
                    ),
                  ],
                  const SizedBox(height: 18),
                  Row(
                    children: [
                      Expanded(
                        child: OutlinedButton(
                          onPressed: confirming
                              ? null
                              : () => Navigator.pop(sheetContext),
                          child: const Text('Retour'),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: FilledButton(
                          onPressed:
                              confirming ||
                                  !canManage ||
                                  preview['can_confirm'] == false
                              ? null
                              : () async {
                                  // A preview dialog can outlive its actor
                                  // context. Never send a mutation for the
                                  // former Space after the user switches.
                                  if (!await _current(subject) || !canManage) {
                                    if (sheetContext.mounted) {
                                      Navigator.pop(sheetContext);
                                    }
                                    return;
                                  }
                                  if (!sheetContext.mounted) return;
                                  final approved = await showDialog<bool>(
                                    context: sheetContext,
                                    builder: (dialogContext) => AlertDialog(
                                      title: Text(
                                        preview['kind'] == 'addon_remove'
                                            ? 'Retirer cette option ?'
                                            : 'Confirmer le changement ?',
                                      ),
                                      content: Text(
                                        '${_value(preview['target_name'], title)}${paidChoice ? '\n${subscriptionPriceLabel(preview['billing_terms'])}' : ''}\nLa formule actuelle reste applicable tant que les conditions ne sont pas remplies.',
                                      ),
                                      actions: [
                                        TextButton(
                                          onPressed: () => Navigator.pop(
                                            dialogContext,
                                            false,
                                          ),
                                          child: const Text('Retour'),
                                        ),
                                        FilledButton(
                                          onPressed: () => Navigator.pop(
                                            dialogContext,
                                            true,
                                          ),
                                          child: const Text('Confirmer'),
                                        ),
                                      ],
                                    ),
                                  );
                                  if (approved != true ||
                                      !sheetContext.mounted ||
                                      !await _current(subject) ||
                                      !canManage ||
                                      !sheetContext.mounted) {
                                    if (approved == true &&
                                        sheetContext.mounted &&
                                        ModalRoute.of(sheetContext)
                                                ?.isCurrent ==
                                            true) {
                                      Navigator.pop(sheetContext);
                                    }
                                    return;
                                  }
                                  setSheet(() {
                                    confirming = true;
                                    failed = null;
                                  });
                                  try {
                                    final result = (await api.postForSession(
                                      endpoint,
                                      expectedSession: subject.session,
                                      body: {'idempotency_key': intent},
                                    )).jsonObject();
                                    if (!_receiptMatches(subject, result)) {
                                      throw const FormatException(
                                        'Subscription receipt mismatch',
                                      );
                                    }
                                    final transition = _object(
                                      result['transition'],
                                    );
                                    final requestedId = _value(
                                      result['requested_transition_id'],
                                    );
                                    final paymentId =
                                        requestedId.isNotEmpty &&
                                            _value(transition?['id']) ==
                                                requestedId &&
                                            transition?['open'] == true &&
                                            transition?['next_action'] == 'pay'
                                        ? _value(
                                            transition?['payment_obligation_id'],
                                          )
                                        : '';
                                    if (!await _current(subject)) {
                                      if (sheetContext.mounted &&
                                          ModalRoute.of(sheetContext)
                                                  ?.isCurrent ==
                                              true) {
                                        Navigator.pop(sheetContext);
                                      }
                                      return;
                                    }
                                    await widget.onUpdated();
                                    if (!await _current(subject)) {
                                      if (sheetContext.mounted &&
                                          ModalRoute.of(sheetContext)
                                                  ?.isCurrent ==
                                              true) {
                                        Navigator.pop(sheetContext);
                                      }
                                      return;
                                    }
                                    if (sheetContext.mounted) {
                                      Navigator.pop(sheetContext);
                                    }
                                    if (paymentId.isNotEmpty &&
                                        await _current(subject) &&
                                        mounted) {
                                      await context.push(
                                        '/payments/obligations/${Uri.encodeComponent(paymentId)}',
                                      );
                                      if (await _current(subject)) {
                                        await widget.onUpdated();
                                      }
                                    }
                                  } on Object catch (error) {
                                    // The intent key is unchanged, including after a lost response.
                                    if (await _current(subject)) {
                                      await widget.onUpdated();
                                    } else {
                                      if (sheetContext.mounted &&
                                          ModalRoute.of(sheetContext)
                                                  ?.isCurrent ==
                                              true) {
                                        Navigator.pop(sheetContext);
                                      }
                                      return;
                                    }
                                    if (sheetContext.mounted) {
                                      setSheet(() {
                                        failed = _actionError(error);
                                        confirming = false;
                                      });
                                    }
                                  }
                                },
                          child: Text(
                            canManage && preview['can_confirm'] != false
                                ? (confirming
                                      ? 'Confirmation…'
                                      : paidChoice
                                      ? 'Continuer vers le paiement'
                                      : requiresPaymentVerification
                                      ? 'Demander le changement'
                                      : 'Appliquer le changement')
                                : 'Consultation uniquement',
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Future<void> _openPayment(String obligationId) async {
    final subject = _capture();
    if (obligationId.isEmpty ||
        subject == null ||
        !await _current(subject) ||
        !mounted) {
      return;
    }
    await context.push(
      '/payments/obligations/${Uri.encodeComponent(obligationId)}',
    );
    if (await _current(subject)) await widget.onUpdated();
  }

  Future<void> _transition(String id, String action) async {
    final api = widget.runtime.api;
    final subject = _capture();
    if (_busy ||
        api == null ||
        subject == null ||
        id != _value(_object(widget.snapshot['transition'])?['id']) ||
        !await _current(subject) ||
        !mounted) {
      return;
    }
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(
          action == 'complete'
              ? 'Finaliser le changement ?'
              : 'Annuler la demande ?',
        ),
        content: const Text(
          'Makolo vérifiera à nouveau vos droits et les conditions.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Retour'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Confirmer'),
          ),
        ],
      ),
    );
    if (confirmed != true ||
        !await _current(subject) ||
        _busy ||
        !canManage ||
        !mounted ||
        id != _value(_object(widget.snapshot['transition'])?['id'])) {
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = (await api.postForSession(
        '${subject.path}transitions/${Uri.encodeComponent(id)}/$action/',
        expectedSession: subject.session,
      )).jsonObject();
      if (!_receiptMatches(subject, result)) {
        throw const FormatException('Subscription receipt mismatch');
      }
      if (await _current(subject)) await widget.onUpdated();
    } on Object catch (error) {
      if (await _current(subject)) {
        await widget.onUpdated();
        if (await _current(subject) && mounted) {
          setState(() => _error = _actionError(error));
        }
      }
    } finally {
      if (_sameSubject(subject)) setState(() => _busy = false);
    }
  }

  Future<void> _more() async {
    final api = widget.runtime.api;
    final subject = _capture();
    final snapshot = widget.snapshot;
    final offset = _offset;
    if (_loadingMore || api == null || offset == null || subject == null) {
      return;
    }
    bool samePage() =>
        _sameSubject(subject) && identical(widget.snapshot, snapshot);
    setState(() => _loadingMore = true);
    try {
      if (!await _current(subject) || !samePage()) return;
      final result = (await api.getForSession(
        '${subject.path}obligations/?offset=$offset',
        expectedSession: subject.session,
      )).jsonObject();
      if (!await _current(subject) || !samePage()) return;
      final previous = {
        ..._objects(_object(widget.snapshot['billing'])?['items']),
        ..._extraBills,
      }.map((row) => _value(row['id'])).toSet();
      final next = _objects(result['items']);
      setState(() {
        _extraBills.addAll(
          next.where((row) => previous.add(_value(row['id']))),
        );
        _offset = result['next_offset'] as int?;
      });
    } on Object catch (error) {
      if (await _current(subject) && samePage()) {
        setState(() => _error = _actionError(error));
      }
    } finally {
      if (samePage()) setState(() => _loadingMore = false);
    }
  }

  Future<void> _moreHistory() async {
    final api = widget.runtime.api;
    final offset = _historyOffset;
    final subject = _capture();
    final snapshot = widget.snapshot;
    if (api == null || offset == null || _loadingHistory || subject == null) {
      return;
    }
    bool samePage() =>
        _sameSubject(subject) && identical(widget.snapshot, snapshot);
    setState(() => _loadingHistory = true);
    try {
      if (!await _current(subject) || !samePage()) return;
      final result = (await api.getForSession(
        '${subject.path}transitions/?offset=$offset',
        expectedSession: subject.session,
      )).jsonObject();
      if (!await _current(subject) || !samePage()) return;
      final seen = {
        ..._objects(_object(widget.snapshot['history'])?['items']),
        ..._extraHistory,
      }.map((item) => _value(item['id'])).toSet();
      setState(() {
        _extraHistory.addAll(
          _objects(result['items'])
              .where((item) => seen.add(_value(item['id']))),
        );
        _historyOffset = result['next_offset'] as int?;
      });
    } on Object catch (error) {
      if (await _current(subject) && samePage()) {
        setState(() => _error = _actionError(error));
      }
    } finally {
      if (samePage()) setState(() => _loadingHistory = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final subscription = _object(widget.snapshot['subscription']);
    if (subscription == null) return const SizedBox.shrink();
    final catalog = _objects(widget.snapshot['catalog']);
    final addons = _objects(subscription['active_addons']);
    final transition = _object(widget.snapshot['transition']);
    final hasOpenTransition = transition?['open'] == true;
    final billingRestricted =
        _object(widget.snapshot['billing'])?['visibility'] == 'restricted';
    final bills = [
      ..._objects(_object(widget.snapshot['billing'])?['items']),
      ..._extraBills,
    ];
    final history = [
      ..._objects(_object(widget.snapshot['history'])?['items']),
      ..._extraHistory,
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (_error != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Text(
              _error!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
          ),
        if (widget.section == 'options' && addons.isNotEmpty) ...[
          Text(
            'Options actives',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: 8),
          for (final row in addons)
            ListTile(
              dense: true,
              contentPadding: EdgeInsets.zero,
              title: Text(_value(row['name'], 'Option')),
              subtitle: Text(subscriptionPriceLabel(row['billing_terms'])),
              trailing: canManage && !hasOpenTransition
                  ? TextButton(
                      onPressed: _busy
                          ? null
                          : () => _preview(
                              '${subscriptionPath}addons/${Uri.encodeComponent(_value(row['item_id']))}/remove/',
                              'Retirer ${_value(row['name'], 'cette option')}',
                            ),
                      child: const Text('Retirer'),
                    )
                  : null,
            ),
          const SizedBox(height: 12),
        ],
        if ((widget.section == 'overview' || widget.section == 'plans') &&
            canManage &&
            transition != null &&
            transition['open'] == true) ...[
          const SizedBox(height: 8),
          if (widget.section == 'plans' &&
              transition['next_action'] == 'pay' &&
              _value(transition['payment_obligation_id']).isNotEmpty)
            FilledButton.icon(
              onPressed: _busy
                  ? null
                  : () => _openPayment(
                      _value(transition['payment_obligation_id']),
                    ),
              icon: const Icon(Icons.credit_card_outlined),
              label: const Text('Reprendre le paiement'),
            )
          else if (widget.section == 'plans' &&
              transition['next_action'] == 'finance_access_required')
            const Text(
              'Une personne autorisée à gérer les finances de cet Espace doit régler cette obligation.',
            ),
          if (transition['status'] == 'ready')
            FilledButton(
              onPressed: _busy
                  ? null
                  : () => _transition(_value(transition['id']), 'complete'),
              child: const Text('Finaliser le changement prêt'),
            ),
          if (transition['can_cancel'] != false)
            OutlinedButton(
              onPressed: _busy
                  ? null
                  : () => _transition(_value(transition['id']), 'cancel'),
              child: const Text('Annuler ce changement'),
            )
          else
            const Text(
              'Ce changement possède une obligation financière. '
              'Une annulation exige d’abord la régularisation de cette obligation.',
            ),
        ],
        if (widget.section == 'history') ...[
          if (history.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 12),
              child: Text('Aucun changement enregistré.'),
            ),
          for (final event in history) ...[
            ListTile(
              dense: true,
              contentPadding: EdgeInsets.zero,
              title: Text(
                _value(event['source_name']).isEmpty
                    ? _value(event['target_name'], 'Changement')
                    : '${_value(event['source_name'])} → ${_value(event['target_name'], 'Changement')}',
              ),
              subtitle: Text(
                '${event['kind'] == 'base_switch' ? 'Changement de formule' : _value(event['kind_label'])} · ${_value(event['status_label'], 'À vérifier')}${subscriptionDateLabel(event['completed_at'] ?? event['requested_at']).isEmpty ? '' : ' · ${subscriptionDateLabel(event['completed_at'] ?? event['requested_at'])}'}',
              ),
            ),
            const Divider(height: 1),
          ],
          if (_historyOffset != null)
            TextButton(
              onPressed: _loadingHistory ? null : _moreHistory,
              child: Text(
                _loadingHistory
                    ? 'Chargement…'
                    : 'Voir les demandes précédentes',
              ),
            ),
        ],
        if (widget.section == 'plans' || widget.section == 'options') ...[
          if (widget.section == 'plans' &&
              _object(subscription['current_base']) != null)
            Padding(
              padding: const EdgeInsets.only(bottom: 16),
              child: Text(
                'Formule actuelle : ${_value(_object(subscription['current_base'])?['name'])}',
                style: Theme.of(context).textTheme.bodyMedium,
              ),
            ),
          Text(
            widget.section == 'options'
                ? 'Options disponibles'
                : 'Autres formules',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: 8),
          if (hasOpenTransition)
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: Text(
                transition?['next_action'] == 'pay'
                    ? 'Un changement attend son paiement. Terminez-le avant un nouveau choix.'
                    : 'Un changement est en cours. Terminez-le ou annulez-le avant un nouveau choix.',
              ),
            ),
          if (catalog
              .where(
                (option) =>
                    (option['plan_type'] == 'addon') ==
                        (widget.section == 'options') &&
                    option['current'] != true,
              )
              .isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 12),
              child: Text('Aucune autre offre disponible pour le moment.'),
            ),
          for (final option in catalog)
            if ((option['plan_type'] == 'addon') ==
                    (widget.section == 'options') &&
                option['current'] != true)
              Padding(
                padding: const EdgeInsets.only(bottom: 1),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Divider(height: 1),
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 14),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            _value(option['name']),
                            style: Theme.of(context).textTheme.titleMedium,
                          ),
                          const SizedBox(height: 3),
                          Text(
                            subscriptionPriceLabel(option['billing_terms']),
                            style: Theme.of(context).textTheme.bodyMedium,
                          ),
                          if (_objects(option['benefits']).isNotEmpty)
                            Padding(
                              padding: const EdgeInsets.only(top: 5),
                              child: Text(
                                _value(
                                  _objects(option['benefits']).first['title'],
                                ),
                                style: Theme.of(context).textTheme.bodySmall,
                              ),
                            )
                          else if (_value(option['description']).isNotEmpty)
                            Padding(
                              padding: const EdgeInsets.only(top: 5),
                              child: Text(
                                _value(option['description']),
                                style: Theme.of(context).textTheme.bodySmall,
                              ),
                            ),
                          if (option['eligibility'] != 'available' &&
                              _value(option['eligibility_label']).isNotEmpty)
                            Padding(
                              padding: const EdgeInsets.only(top: 5),
                              child: Text(
                                _value(option['eligibility_label']),
                                style: Theme.of(context).textTheme.bodySmall,
                              ),
                            ),
                          if ((option['can_request'] == true ||
                                  option['can_preview'] == true) &&
                              !hasOpenTransition)
                            Align(
                              alignment: Alignment.centerLeft,
                              child: TextButton(
                                onPressed: _busy
                                    ? null
                                    : () => _preview(
                                        '${subscriptionPath}plans/${Uri.encodeComponent(_value(option['plan_version_id']))}/',
                                        widget.section == 'options'
                                            ? 'Examiner cette option'
                                            : 'Examiner cette formule',
                                      ),
                                child: const Text('Voir les détails'),
                              ),
                            ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
        ],
        if (widget.section == 'billing') ...[
          if (billingRestricted)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 12),
              child: Text(
                'Les montants de cet Espace sont réservés aux personnes '
                'autorisées à consulter ses finances.',
              ),
            )
          else if (bills.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 12),
              child: Text(
                'Aucun montant enregistré pour cet abonnement. '
                'Vos paiements et échéances apparaîtront ici.',
              ),
            ),
          for (final obligation in bills) ...[
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(
                '${_value(obligation['amount'])} ${_value(obligation['currency'])}',
                style: Theme.of(context).textTheme.titleSmall,
              ),
              subtitle: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(_value(obligation['label'], 'Abonnement')),
                  Text(
                    subscriptionObligationStatusLabel(obligation['status']) +
                        (subscriptionDateLabel(obligation['due_at']).isEmpty
                            ? ''
                            : ' · Échéance ${subscriptionDateLabel(obligation['due_at'])}'),
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
              ),
              trailing:
                  _value(obligation['id']).isNotEmpty &&
                      (widget.spaceSlug == null ||
                          obligation['can_open_detail'] == true)
                  ? const Icon(Icons.chevron_right_rounded)
                  : null,
              onTap:
                  _value(obligation['id']).isEmpty ||
                      (widget.spaceSlug != null &&
                          obligation['can_open_detail'] != true)
                  ? null
                  : () => _openPayment(_value(obligation['id'])),
            ),
            const Divider(height: 1),
          ],
          if (_offset != null)
            TextButton(
              onPressed: _loadingMore ? null : _more,
              child: Text(
                _loadingMore ? 'Chargement…' : 'Voir les autres paiements',
              ),
            ),
        ],
      ],
    );
  }
}
