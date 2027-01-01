import 'dart:async';

import 'package:flutter/material.dart';

import '../../network/api_error.dart';

/// Sensitive Space owner projection. It lives only for this navigation depth;
/// no personal Appuis snapshot receives these member identities.
class SpaceLoyaltyMembershipsScreen extends StatefulWidget {
  const SpaceLoyaltyMembershipsScreen({
    super.key,
    required this.onRead,
    this.actorChanges,
    this.actorIsCurrent,
  });

  final Future<Map<String, dynamic>> Function(String?) onRead;
  final Listenable? actorChanges;
  final bool Function()? actorIsCurrent;

  @override
  State<SpaceLoyaltyMembershipsScreen> createState() =>
      _SpaceLoyaltyMembershipsScreenState();
}

class _SpaceLoyaltyMembershipsScreenState
    extends State<SpaceLoyaltyMembershipsScreen> {
  final Map<String, Map<String, dynamic>> _rows = {};
  String? _next;
  bool _loading = false;
  bool _known = false;
  bool _denied = false;
  bool _failed = false;
  int _epoch = 0;

  bool get _current => widget.actorIsCurrent?.call() ?? true;

  @override
  void initState() {
    super.initState();
    widget.actorChanges?.addListener(_invalidate);
    unawaited(_load(reset: true));
  }

  @override
  void dispose() {
    widget.actorChanges?.removeListener(_invalidate);
    _epoch++;
    super.dispose();
  }

  void _invalidate() {
    if (_current || !mounted) return;
    _epoch++;
    setState(() {
      _rows.clear();
      _next = null;
      _known = false;
      _denied = true;
      _loading = false;
    });
  }

  Future<void> _load({bool reset = false}) async {
    if (_loading || _denied || !_current || (!reset && _next == null)) return;
    final epoch = ++_epoch;
    final cursor = reset ? null : _next;
    setState(() {
      _loading = true;
      _failed = false;
    });
    try {
      final payload = await widget.onRead(cursor);
      if (!mounted || epoch != _epoch) return;
      if (!_current) {
        _invalidate();
        return;
      }
      final raw = payload['results'];
      final next = payload['next_cursor'];
      if (raw is! List ||
          (next != null &&
              (next is! String || next.isEmpty || next == cursor))) {
        throw const FormatException('Liste non confirmée');
      }
      final page = <String, Map<String, dynamic>>{};
      for (final row in raw) {
        if (row is! Map ||
            row['id'] is! String ||
            (row['id'] as String).isEmpty ||
            row['member_name'] is! String ||
            row['plan_name'] is! String ||
            !const {
              'pending',
              'active',
              'cancelled',
              'expired',
            }.contains(row['status'])) {
          throw const FormatException('Adhésion non confirmée');
        }
        page[row['id'] as String] = Map<String, dynamic>.from(row);
      }
      setState(() {
        if (reset) _rows.clear();
        _rows.addAll(page);
        _next = next as String?;
        _known = true;
      });
    } on MakoloApiError catch (error) {
      if (!mounted || epoch != _epoch) return;
      if (!_current) {
        _invalidate();
        return;
      }
      setState(() {
        if (const {401, 403, 404}.contains(error.statusCode)) {
          _rows.clear();
          _next = null;
          _known = false;
          _denied = true;
        } else {
          _failed = true;
        }
      });
    } on StateError {
      if (!mounted || epoch != _epoch) return;
      setState(() {
        _rows.clear();
        _next = null;
        _known = false;
        _denied = true;
      });
    } on Object {
      if (!mounted || epoch != _epoch) return;
      if (!_current) {
        _invalidate();
        return;
      }
      setState(() => _failed = true);
    } finally {
      if (mounted && epoch == _epoch) setState(() => _loading = false);
    }
  }

  String _status(Object? status) => switch (status) {
    'pending' => 'En attente',
    'active' => 'Active',
    'cancelled' => 'Annulée',
    'expired' => 'Expirée',
    _ => '',
  };

  String _date(Object? value) {
    final date = DateTime.tryParse(value?.toString() ?? '');
    return date == null
        ? ''
        : MaterialLocalizations.of(context).formatMediumDate(date.toLocal());
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Adhésions du programme')),
    body: !_current || _denied
        ? const Center(child: Text('Ces adhésions ne sont plus accessibles.'))
        : RefreshIndicator(
            onRefresh: () => _load(reset: true),
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.all(16),
              children: [
                if (_loading) const LinearProgressIndicator(),
                for (final row in _rows.values)
                  ListTile(
                    title: Text(row['member_name'] as String),
                    subtitle: Text(
                      [
                        row['plan_name'] as String,
                        _status(row['status']),
                        if (_date(row['requested_at']).isNotEmpty)
                          'Demandée le ${_date(row['requested_at'])}',
                        if (_date(row['starts_at']).isNotEmpty)
                          'Depuis le ${_date(row['starts_at'])}',
                        if (_date(row['ends_at']).isNotEmpty)
                          'Jusqu’au ${_date(row['ends_at'])}',
                      ].join(' · '),
                    ),
                  ),
                if (_known && _rows.isEmpty && _next == null && !_loading)
                  const ListTile(
                    title: Text('Aucune adhésion dans ce programme.'),
                  ),
                if (_failed)
                  ListTile(
                    title: const Text('Impossible d’actualiser les adhésions.'),
                    trailing: TextButton(
                      onPressed: _loading ? null : () => _load(reset: true),
                      child: const Text('Reprendre'),
                    ),
                  ),
                if (_next != null && !_failed)
                  TextButton(
                    onPressed: _loading ? null : () => _load(),
                    child: const Text('Voir la suite'),
                  ),
              ],
            ),
          ),
  );
}
