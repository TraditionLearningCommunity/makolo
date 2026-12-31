import 'package:flutter/material.dart';

import '../../app/runtime/app_runtime.dart';
import '../../design/action_controls.dart';
import '../../design/makolo_theme.dart';
import '../../navigation/shell_header.dart';
import '../../network/api_error.dart';
import 'personal_access_owner.dart';
import 'personal_activity_owner.dart';

class PersonalManagedAccessesScreen extends StatefulWidget {
  const PersonalManagedAccessesScreen({super.key, required this.runtime});
  final AppRuntime runtime;

  @override
  State<PersonalManagedAccessesScreen> createState() =>
      _PersonalManagedAccessesScreenState();
}

class _PersonalManagedAccessesScreenState
    extends State<PersonalManagedAccessesScreen>
    with WidgetsBindingObserver {
  late final _sessionOwner = PersonalActivityOwner(widget.runtime);
  late final _accesses = PersonalManagedAccessOwner(_sessionOwner);

  List<PersonalManagedAccess>? _items;
  PersonalManagedAccess? _confirming;
  String _state = '';
  String? _notice;
  bool _foreground = true, _busy = false, _sending = false, _more = false;
  bool _needsReview = false;
  int _epoch = 0, _offset = 0;

  bool get _available => _foreground && _sessionOwner.available;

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
        _notice =
            'La révocation n’a pas été confirmée. Vérifiez l’état de l’accès.';
      } else if (!_needsReview) {
        _notice = null;
      }
      _items = null;
      _confirming = null;
      _busy = false;
      _sending = false;
      _more = false;
      _offset = 0;
    });
  }

  void _actorChanged() {
    // No retained holder data or confirmation survives a context change.
    _invalidate();
    if (_available) _load(preserveNotice: true);
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _foreground = true;
      _invalidate();
      _load(preserveNotice: true);
    } else if (state == AppLifecycleState.inactive ||
        state == AppLifecycleState.paused ||
        state == AppLifecycleState.hidden ||
        state == AppLifecycleState.detached) {
      _foreground = false;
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

  Future<void> _load({bool append = false, bool preserveNotice = false}) async {
    if (!_available || _busy || _sending || _confirming != null) return;
    final epoch = ++_epoch;
    final offset = append ? _offset : 0;
    final state = _state;
    setState(() {
      _busy = true;
      if (!preserveNotice) {
        _notice = null;
        _needsReview = false;
      }
      if (!append) {
        _items = null;
        _more = false;
      }
    });
    try {
      final page = await _accesses.list(state, offset);
      if (!mounted || epoch != _epoch || !_available) return;
      setState(() {
        final seen = <String>{};
        _items = [
          if (append) ...?_items,
          ...page.items,
        ].where((item) => seen.add(item.id)).toList();
        _offset = offset + page.items.length;
        _more = page.hasMore;
      });
    } on Object {
      if (!mounted || epoch != _epoch) return;
      setState(() {
        // Owner no-store data must not survive an uncertain read or refusal.
        _items = null;
        _more = false;
        _notice ??= 'Les accès ne peuvent pas être consultés pour le moment.';
      });
    } finally {
      if (mounted && epoch == _epoch) setState(() => _busy = false);
    }
  }

  void _beginConfirmation(PersonalManagedAccess item) {
    if (_busy ||
        _sending ||
        _needsReview ||
        !_available ||
        !item.canRevoke ||
        !(_items?.contains(item) ?? false)) {
      return;
    }
    setState(() {
      _confirming = item;
      _notice = null;
    });
  }

  Future<void> _revoke() async {
    final observed = _confirming;
    if (observed == null ||
        !observed.canRevoke ||
        _sending ||
        _busy ||
        !_available) {
      return;
    }
    final epoch = _epoch;
    setState(() {
      _sending = true;
      _notice = null;
    });
    bool current() =>
        mounted &&
        epoch == _epoch &&
        _available &&
        identical(_confirming, observed);
    try {
      await _accesses.revoke(observed, stillCurrent: current);
      if (!current()) return;
      setState(() {
        _confirming = null;
        _sending = false;
        _items = null;
        _more = false;
        _notice = 'Accès révoqué.';
        _needsReview = false;
      });
      // A confirmed command is followed by a read, never by mutation replay.
      await _load(preserveNotice: true);
    } on Object catch (error) {
      if (!mounted || epoch != _epoch) return;
      setState(() {
        _items = null;
        _confirming = null;
        _more = false;
        _needsReview = true;
        _notice =
            error is PersonalAccessUnavailable ||
                (error is MakoloApiError &&
                    const {401, 403, 404, 409}.contains(error.statusCode))
            ? 'Ce droit a changé ou ne peut plus être révoqué. Actualisez les accès.'
            : 'La révocation n’a pas été confirmée. Vérifiez l’état de l’accès.';
      });
    } finally {
      if (mounted && epoch == _epoch) setState(() => _sending = false);
    }
  }

  String _dateTime(BuildContext context, DateTime value) {
    final local = value.toLocal();
    final locale = MaterialLocalizations.of(context);
    final clock = [
      local.hour,
      local.minute,
      local.second,
    ].map((part) => part.toString().padLeft(2, '0')).join(':');
    return '${locale.formatCompactDate(local)} · $clock';
  }

  Widget _right(BuildContext context, PersonalManagedAccess item) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(item.activityTitle, style: Theme.of(context).textTheme.titleMedium),
      Text('${item.holderName} · ${item.statusLabel}'),
      Text(item.scope),
      if (item.validFrom != null)
        Text('À partir du ${_dateTime(context, item.validFrom!)}'),
      if (item.validUntil != null)
        Text('Jusqu’au ${_dateTime(context, item.validUntil!)}'),
      if (item.singleUse) const Text('Usage unique'),
    ],
  );

  Widget _confirmation(BuildContext context, PersonalManagedAccess item) =>
      ListView(
        padding: const EdgeInsets.all(MakoloSpacing.lg),
        children: [
          _right(context, item),
          const SizedBox(height: MakoloSpacing.lg),
          const Text(
            'Le droit et ses représentations actives ne seront plus utilisables. Aucun remboursement ni annulation financière ne sera réalisé.',
          ),
          const SizedBox(height: MakoloSpacing.lg),
          MakoloActionButton(
            label: 'Confirmer la révocation',
            appearance: MakoloActionAppearance.danger,
            busy: _sending,
            onPressed: _sending ? null : _revoke,
          ),
          MakoloActionButton(
            label: 'Annuler',
            onPressed: _sending
                ? null
                : () => setState(() => _confirming = null),
          ),
        ],
      );

  @override
  Widget build(BuildContext context) {
    final confirming = _confirming;
    return Scaffold(
      appBar: MakoloSecondaryHeader(
        title: confirming == null ? 'Accès des activités' : 'Révoquer un accès',
      ),
      body: SafeArea(
        top: false,
        child: !_available
            ? const Center(child: Text('Revenez à votre profil personnel.'))
            : confirming != null
            ? _confirmation(context, confirming)
            : ListView(
                padding: const EdgeInsets.all(MakoloSpacing.lg),
                children: [
                  DropdownButtonFormField<String>(
                    initialValue: _state,
                    decoration: const InputDecoration(labelText: 'État'),
                    items: const [
                      DropdownMenuItem(
                        value: '',
                        child: Text('Tous les états'),
                      ),
                      DropdownMenuItem(
                        value: 'pending',
                        child: Text('En attente'),
                      ),
                      DropdownMenuItem(value: 'valid', child: Text('Valides')),
                      DropdownMenuItem(value: 'used', child: Text('Utilisés')),
                      DropdownMenuItem(
                        value: 'cancelled',
                        child: Text('Annulés'),
                      ),
                      DropdownMenuItem(
                        value: 'revoked',
                        child: Text('Révoqués'),
                      ),
                      DropdownMenuItem(
                        value: 'expired',
                        child: Text('Expirés'),
                      ),
                      DropdownMenuItem(
                        value: 'transferred',
                        child: Text('Transférés'),
                      ),
                    ],
                    onChanged: _busy || _sending
                        ? null
                        : (value) {
                            setState(() => _state = value!);
                            _load();
                          },
                  ),
                  if (_busy) const LinearProgressIndicator(),
                  if (_notice != null) Text(_notice!),
                  if (_items != null && _items!.isEmpty && !_more)
                    const Text('Aucun accès dans cette sélection.'),
                  for (final item in _items ?? const <PersonalManagedAccess>[])
                    Padding(
                      padding: const EdgeInsets.symmetric(
                        vertical: MakoloSpacing.md,
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          _right(context, item),
                          if (item.canRevoke)
                            MakoloActionButton(
                              label: 'Révoquer cet accès',
                              appearance: MakoloActionAppearance.danger,
                              onPressed: _busy || _needsReview
                                  ? null
                                  : () => _beginConfirmation(item),
                            ),
                          const Divider(),
                        ],
                      ),
                    ),
                  if (_more)
                    MakoloActionButton(
                      label: 'Afficher davantage',
                      onPressed: _busy ? null : () => _load(append: true),
                    ),
                  if (!_busy && !_sending)
                    MakoloActionButton(
                      label: 'Actualiser',
                      onPressed: () => _load(),
                    ),
                ],
              ),
      ),
    );
  }
}
