import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/runtime/app_runtime.dart';
import '../../design/action_controls.dart';
import '../../design/makolo_theme.dart';
import '../../navigation/shell_header.dart';
import '../../network/api_error.dart';
import 'personal_activity_owner.dart';
import 'personal_received_request_owner.dart';

class PersonalReceivedRequestsScreen extends StatefulWidget {
  const PersonalReceivedRequestsScreen({super.key, required this.runtime});
  final AppRuntime runtime;
  @override
  State<PersonalReceivedRequestsScreen> createState() =>
      _PersonalReceivedRequestsScreenState();
}

class _PersonalReceivedRequestsScreenState
    extends State<PersonalReceivedRequestsScreen>
    with WidgetsBindingObserver {
  late final _owner = PersonalActivityOwner(widget.runtime);
  late final _requests = PersonalReceivedRequestOwner(_owner);
  List<PersonalReceivedRequest>? _items;
  bool _busy = false, _failed = false, _more = false;
  String _state = 'pending';
  int _epoch = 0, _offset = 0;
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    widget.runtime.actorContext?.addListener(_actorChanged);
    _load();
  }

  void _clear() {
    _epoch++;
    setState(() {
      _items = null;
      _busy = false;
      _failed = false;
      _more = false;
      _offset = 0;
    });
  }

  void _actorChanged() {
    _clear();
    if (_owner.available) _load();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _clear();
      _load();
    } else if (state == AppLifecycleState.paused ||
        state == AppLifecycleState.detached) {
      _clear();
    }
  }

  @override
  void dispose() {
    _epoch++;
    WidgetsBinding.instance.removeObserver(this);
    widget.runtime.actorContext?.removeListener(_actorChanged);
    super.dispose();
  }

  Future<void> _load({bool append = false}) async {
    if (_busy || !_owner.available) return;
    final epoch = ++_epoch;
    final offset = append ? _offset : 0;
    setState(() {
      _busy = true;
      _failed = false;
      if (!append) _items = null;
    });
    try {
      final page = await _requests.list(_state, offset);
      if (!mounted || epoch != _epoch || !_owner.available) return;
      setState(() {
        final seen = <String>{};
        _items = [
          if (append) ...?_items,
          ...page.items,
        ].where((item) => seen.add(item.id)).toList();
        _offset = offset + 20;
        _more = page.hasMore;
      });
    } on Object {
      if (!mounted || epoch != _epoch) return;
      setState(() {
        _items = null;
        _failed = true;
        _more = false;
      });
    } finally {
      if (mounted && epoch == _epoch) setState(() => _busy = false);
    }
  }

  Future<void> _open(PersonalReceivedRequest item) async {
    final epoch = _epoch;
    try {
      await _owner.check();
    } on Object {
      if (mounted) _clear();
      return;
    }
    if (!mounted ||
        epoch != _epoch ||
        !_owner.available ||
        !(_items?.contains(item) ?? false)) {
      return;
    }
    _clear();
    await context.push('/me/activities/received-requests/${item.id}');
    if (mounted) _load();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: const MakoloSecondaryHeader(title: 'Demandes reçues'),
    body: SafeArea(
      top: false,
      child: !_owner.available
          ? const Center(child: Text('Revenez à votre profil personnel.'))
          : ListView(
              padding: const EdgeInsets.all(MakoloSpacing.lg),
              children: [
                DropdownButtonFormField<String>(
                  initialValue: _state,
                  decoration: const InputDecoration(labelText: 'État'),
                  items: const [
                    DropdownMenuItem(
                      value: 'pending',
                      child: Text('En attente'),
                    ),
                    DropdownMenuItem(
                      value: 'approved',
                      child: Text('Approuvées'),
                    ),
                    DropdownMenuItem(
                      value: 'rejected',
                      child: Text('Rejetées'),
                    ),
                    DropdownMenuItem(
                      value: 'cancelled',
                      child: Text('Annulées'),
                    ),
                    DropdownMenuItem(value: 'expired', child: Text('Expirées')),
                    DropdownMenuItem(
                      value: 'all',
                      child: Text('Toutes les demandes'),
                    ),
                  ],
                  onChanged: _busy
                      ? null
                      : (value) {
                          setState(() => _state = value!);
                          _load();
                        },
                ),
                if (_busy) const LinearProgressIndicator(),
                if (_failed) ...[
                  const Text(
                    'Les demandes ne peuvent pas être consultées pour le moment.',
                  ),
                  MakoloActionButton(
                    label: 'Réessayer',
                    onPressed: () => _load(),
                  ),
                ],
                if (_items != null && _items!.isEmpty && !_more)
                  const Text('Aucune demande dans cette sélection.'),
                for (final item in _items ?? const <PersonalReceivedRequest>[])
                  ListTile(
                    title: Text(item.activityTitle),
                    subtitle: Text(
                      '${item.purposeLabel} · ${item.requester} · ${item.statusLabel}',
                    ),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: _busy ? null : () => _open(item),
                  ),
                if (_more)
                  MakoloActionButton(
                    label: 'Afficher davantage',
                    onPressed: _busy ? null : () => _load(append: true),
                  ),
                if (_items != null && !_busy)
                  MakoloActionButton(
                    label: 'Actualiser',
                    onPressed: () => _load(),
                  ),
              ],
            ),
    ),
  );
}

class PersonalReceivedRequestScreen extends StatefulWidget {
  const PersonalReceivedRequestScreen({
    super.key,
    required this.runtime,
    required this.id,
  });
  final AppRuntime runtime;
  final String id;
  @override
  State<PersonalReceivedRequestScreen> createState() =>
      _PersonalReceivedRequestScreenState();
}

class _PersonalReceivedRequestScreenState
    extends State<PersonalReceivedRequestScreen>
    with WidgetsBindingObserver {
  late final _owner = PersonalActivityOwner(widget.runtime);
  late final _requests = PersonalReceivedRequestOwner(_owner);
  PersonalReceivedRequest? _item;
  String? _notice;
  bool _busy = false,
      _confirming = false,
      _sending = false,
      _needsReview = false;
  int _epoch = 0;
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    widget.runtime.actorContext?.addListener(_actorChanged);
    _load();
  }

  void _invalidate() {
    _epoch++;
    setState(() {
      if (_sending) {
        _needsReview = true;
        _notice = 'La décision n’a pas été confirmée. Actualisez la demande.';
      } else if (!_needsReview) {
        _notice = null;
      }
      _item = null;
      _busy = false;
      _confirming = false;
      _sending = false;
    });
  }

  void _actorChanged() {
    _invalidate();
    if (_owner.available) _load();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _invalidate();
      _load();
    } else if (state == AppLifecycleState.paused ||
        state == AppLifecycleState.detached) {
      _invalidate();
    }
  }

  @override
  void dispose() {
    _epoch++;
    WidgetsBinding.instance.removeObserver(this);
    widget.runtime.actorContext?.removeListener(_actorChanged);
    super.dispose();
  }

  Future<void> _load({bool explicit = false}) async {
    if (_busy || _sending || !_owner.available) return;
    final epoch = ++_epoch;
    setState(() {
      _busy = true;
      _item = null;
      if (explicit) {
        _notice = null;
        _needsReview = false;
      }
    });
    try {
      final item = await _requests.detail(widget.id);
      if (!mounted || epoch != _epoch || !_owner.available) return;
      setState(() => _item = item);
    } on Object {
      if (!mounted || epoch != _epoch) return;
      setState(() {
        _item = null;
        _notice = 'Cette demande ne peut pas être consultée.';
      });
    } finally {
      if (mounted && epoch == _epoch) setState(() => _busy = false);
    }
  }

  Future<void> _decide(String decision) async {
    final item = _item;
    if (item == null ||
        !item.decide ||
        _busy ||
        _confirming ||
        _sending ||
        _needsReview ||
        !_owner.available) {
      return;
    }
    final epoch = _epoch;
    setState(() => _confirming = true);
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialog) => AlertDialog(
        title: const Text('Confirmer votre décision'),
        content: Text(
          decision == 'approve'
              ? 'Approuver cette demande ? Cela ne confirme pas un accès ni une participation.'
              : 'Refuser cette demande ?',
        ),
        actions: [
          MakoloActionButton(
            label: 'Annuler',
            appearance: MakoloActionAppearance.quiet,
            onPressed: () => Navigator.of(dialog).pop(false),
          ),
          MakoloActionButton(
            label: 'Confirmer',
            appearance: decision == 'approve'
                ? MakoloActionAppearance.primary
                : MakoloActionAppearance.danger,
            onPressed: () => Navigator.of(dialog).pop(true),
          ),
        ],
      ),
    );
    if (!mounted || epoch != _epoch || !_owner.available) return;
    setState(() => _confirming = false);
    if (confirmed != true) return;
    setState(() {
      _sending = true;
      _notice = null;
    });
    try {
      final result = await _requests.decide(
        item,
        decision,
        stillCurrent: () => mounted && epoch == _epoch && _owner.available,
      );
      if (!mounted || epoch != _epoch || !_owner.available) return;
      setState(() {
        _item = result;
        _notice = 'Décision confirmée.';
      });
    } on Object catch (error) {
      if (!mounted || epoch != _epoch) return;
      setState(() {
        _item = null;
        _needsReview = true;
        _notice =
            error is PersonalDecisionUnavailable ||
                (error is MakoloApiError &&
                    const {401, 403, 404}.contains(error.statusCode))
            ? 'Cette décision n’est plus autorisée.'
            : 'La décision n’a pas été confirmée. Actualisez la demande avant toute nouvelle tentative.';
      });
    } finally {
      if (mounted && epoch == _epoch) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final item = _item;
    final canDecide =
        item?.decide == true &&
        !_busy &&
        !_confirming &&
        !_sending &&
        !_needsReview;
    return Scaffold(
      appBar: const MakoloSecondaryHeader(title: 'Demande reçue'),
      body: SafeArea(
        top: false,
        child: !_owner.available
            ? const Center(child: Text('Revenez à votre profil personnel.'))
            : ListView(
                padding: const EdgeInsets.all(MakoloSpacing.lg),
                children: [
                  if (_busy || _sending) const LinearProgressIndicator(),
                  if (_notice != null) Text(_notice!),
                  if (item != null) ...[
                    Text(
                      item.activityTitle,
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                    Text('${item.purposeLabel} · ${item.statusLabel}'),
                    Text('Demandeur : ${item.requester}'),
                    Text('Bénéficiaire : ${item.beneficiary}'),
                    Text(
                      'Reçue le ${MaterialLocalizations.of(context).formatCompactDate(item.submittedAt.toLocal())}',
                    ),
                    if (item.expiresAt != null)
                      Text(
                        'Échéance : ${MaterialLocalizations.of(context).formatCompactDate(item.expiresAt!.toLocal())}',
                      ),
                    if (item.message != null) Text(item.message!),
                    if (item.status == 'approved')
                      const Text(
                        'Demande approuvée. Cela ne confirme pas un accès ni une participation.',
                      ),
                    if (canDecide) ...[
                      MakoloActionButton(
                        label: 'Approuver',
                        appearance: MakoloActionAppearance.primary,
                        onPressed: () => _decide('approve'),
                      ),
                      MakoloActionButton(
                        label: 'Refuser',
                        appearance: MakoloActionAppearance.danger,
                        onPressed: () => _decide('reject'),
                      ),
                    ],
                  ],
                  if (!_busy && !_sending && !_confirming)
                    MakoloActionButton(
                      label: 'Actualiser la demande',
                      onPressed: () => _load(explicit: true),
                    ),
                ],
              ),
      ),
    );
  }
}
