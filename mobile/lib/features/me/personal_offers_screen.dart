import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/runtime/app_runtime.dart';
import '../../design/action_controls.dart';
import '../../design/makolo_theme.dart';
import '../../navigation/shell_header.dart';
import 'personal_activity_owner.dart';
import 'personal_offer_owner.dart';

/// Only the bounded, server-authorized generic draft collection. The
/// editor is the shared MT5 offer form, not a parallel Commerce domain.
class PersonalOffersScreen extends StatefulWidget {
  const PersonalOffersScreen({
    super.key,
    required this.runtime,
    required this.activityId,
  });

  final AppRuntime runtime;
  final String activityId;

  @override
  State<PersonalOffersScreen> createState() => _PersonalOffersScreenState();
}

class _PersonalOffersScreenState extends State<PersonalOffersScreen>
    with WidgetsBindingObserver {
  late final _owner = PersonalOfferOwner(
    PersonalActivityOwner(widget.runtime),
    widget.activityId,
  );
  List<Map<String, dynamic>>? _items;
  String? _activityTitle;
  bool _busy = false, _failed = false, _more = false, _foreground = true;
  int _epoch = 0, _offset = 0;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    widget.runtime.actorContext?.addListener(_actorChanged);
    _load();
  }

  void _clear() {
    ++_epoch;
    setState(() {
      _items = null;
      _activityTitle = null;
      _busy = false;
      _failed = false;
      _more = false;
      _offset = 0;
    });
  }

  void _actorChanged() {
    if (!mounted) return;
    _clear();
    if (_foreground && _owner.owner.available) _load();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _foreground = true;
      _clear();
      _load();
    } else if (state == AppLifecycleState.paused ||
        state == AppLifecycleState.detached) {
      _foreground = false;
      _clear();
    }
  }

  @override
  void dispose() {
    ++_epoch;
    WidgetsBinding.instance.removeObserver(this);
    widget.runtime.actorContext?.removeListener(_actorChanged);
    super.dispose();
  }

  Future<void> _load({bool append = false}) async {
    if (_busy || !_foreground || !_owner.owner.available) return;
    final epoch = ++_epoch;
    final offset = append ? _offset : 0;
    setState(() {
      _busy = true;
      _failed = false;
      if (!append) {
        _items = null;
        _activityTitle = null;
      }
    });
    try {
      final data = await _owner.read(offset: offset);
      if (!mounted ||
          epoch != _epoch ||
          !_foreground ||
          !_owner.owner.available) {
        return;
      }
      final rows = (data['items'] as List)
          .map((item) => Map<String, dynamic>.from(item as Map))
          .toList();
      setState(() {
        final seen = <String>{};
        _items = [
          if (append) ...?_items,
          ...rows,
        ].where((item) => seen.add(item['id'] as String)).toList();
        _activityTitle = (data['activity'] as Map)['title'] as String;
        _offset = offset + rows.length;
        _more = (data['page'] as Map)['has_more'] as bool;
      });
    } on Object {
      if (!mounted || epoch != _epoch) return;
      setState(() {
        _items = null;
        _activityTitle = null;
        _more = false;
        _failed = true;
      });
    } finally {
      if (mounted && epoch == _epoch) setState(() => _busy = false);
    }
  }

  Future<void> _open([String? id]) async {
    if (_busy || !_foreground || _items == null || !_owner.owner.available) {
      return;
    }
    final epoch = _epoch;
    try {
      await _owner.owner.check();
    } on Object {
      if (mounted) _clear();
      return;
    }
    if (!mounted ||
        epoch != _epoch ||
        !_foreground ||
        !_owner.owner.available) {
      return;
    }
    if (id != null && !(_items?.any((row) => row['id'] == id) ?? false)) return;
    _clear();
    await context.push(
      '/me/activities/${widget.activityId}/offers/${id ?? 'new'}',
    );
    if (mounted) await _load();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: const MakoloSecondaryHeader(title: 'Offres'),
    body: !_owner.owner.available
        ? const Center(child: Text('Revenez à votre profil personnel.'))
        : ListView(
            padding: const EdgeInsets.all(MakoloSpacing.lg),
            children: [
              if (_busy) const LinearProgressIndicator(),
              if (_failed) ...[
                const Text('Les offres ne sont pas accessibles actuellement.'),
                MakoloActionButton(label: 'Actualiser', onPressed: _load),
              ],
              if (_items != null) ...[
                Text(
                  _activityTitle ?? '',
                  style: Theme.of(context).textTheme.titleLarge,
                ),
                const Text(
                  'Préparer des offres en brouillon, sans publication ni paiement.',
                ),
                MakoloActionButton(
                  label: 'Nouvelle offre',
                  icon: Icons.add,
                  onPressed: _busy ? null : () => _open(),
                ),
                if (_items!.isEmpty && !_more)
                  const Text('Aucune offre dans cette sélection.'),
                for (final item in _items!)
                  ListTile(
                    key: ValueKey('personal-offer-${item['id']}'),
                    title: Text(item['name'] as String),
                    subtitle: Text(
                      "${item['unit_price']} ${item['currency']} · Brouillon",
                    ),
                    trailing: const Icon(Icons.chevron_right_rounded),
                    onTap: _busy ? null : () => _open(item['id'] as String),
                  ),
                if (_more)
                  MakoloActionButton(
                    label: 'Afficher davantage',
                    onPressed: _busy ? null : () => _load(append: true),
                  ),
              ],
            ],
          ),
  );
}
