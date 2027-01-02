import 'dart:async';
import 'dart:math';

import 'package:flutter/material.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../presentation/contracts/space_presentation.dart';

/// Same owner-backed draft dates for all eligible Space grammars.
/// No publication/lifecycle inference, offline command or automatic retry.
class SpaceOccurrenceDraftsScreen extends StatefulWidget {
  const SpaceOccurrenceDraftsScreen({
    super.key,
    required this.runtime,
    required this.actor,
    required this.activityId,
  });

  final AppRuntime runtime;
  final SpaceActorContext actor;
  final String activityId;

  @override
  State<SpaceOccurrenceDraftsScreen> createState() =>
      _SpaceOccurrenceDraftsState();
}

class _SpaceOccurrenceDraftsState extends State<SpaceOccurrenceDraftsScreen> {
  final _start = TextEditingController();
  final _startTime = TextEditingController();
  final _end = TextEditingController();
  final _endTime = TextEditingController();
  final _zone = TextEditingController(text: 'Africa/Lubumbashi');
  String _kind = 'date_only';
  String? _editing; // null = new only while _form is true.
  String? _creationRef;
  bool _form = false;
  bool _busy = true;
  bool _loaded = false;
  bool _invalidated = false;
  bool _hasMore = false;
  int _offset = 0;
  int _epoch = 0;
  String? _profileId;
  String? _error;
  String _title = 'Dates en préparation';
  bool _isProgramme = false;
  List<dynamic> _rows = const [];

  bool get _valid =>
      !_invalidated &&
      widget.runtime.actorContext?.value == widget.actor &&
      widget.runtime.session?.profileId == _profileId &&
      _profileId != null;

  String _path({String tail = '', int? offset}) => Uri(
    path:
        'api/v1/organizations/workspaces/${Uri.encodeComponent(widget.actor.space.slug)}'
        '/work/activities/${Uri.encodeComponent(widget.activityId)}/occurrences/$tail',
    queryParameters: {
      'responsibility': widget.actor.perspective.id ?? 'all',
      if (offset != null) 'offset': '$offset',
    },
  ).toString();

  @override
  void initState() {
    super.initState();
    _profileId = widget.runtime.session?.profileId;
    widget.runtime.actorContext?.addListener(_actorChanged);
    unawaited(_load());
  }

  void _actorChanged() {
    if (_valid || !mounted) return;
    ++_epoch;
    setState(() {
      _invalidated = true;
      _rows = const [];
      _form = false;
      _busy = false;
      _title = 'Dates en préparation';
      _isProgramme = false;
      for (final field in [_start, _startTime, _end, _endTime, _zone]) {
        field.clear();
      }
    });
  }

  Future<void> _load({int? offset}) async {
    if (!_valid) return;
    final epoch = ++_epoch;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final api = widget.runtime.api;
      if (api == null) throw StateError('Connexion indisponible');
      final target = offset ?? _offset;
      final response = await api.get(
        _path(offset: target),
        expectedProfileId: _profileId,
      );
      if (!mounted || !_valid || epoch != _epoch) return;
      if (response.statusCode != 200) throw StateError('Dates indisponibles');
      final data = response.jsonObject();
      final activity = spaceMap(data['activity']);
      if (activity?['id'] != widget.activityId || data['items'] is! List) {
        throw StateError('Réponse indisponible');
      }
      setState(() {
        _title = spaceText(activity?['title']) ?? _title;
        _isProgramme = data['archetype'] == 'education';
        _rows = data['items'] as List;
        _hasMore = data['has_more'] == true;
        _offset = target;
        _loaded = true;
      });
    } catch (_) {
      if (mounted && _valid && epoch == _epoch) {
        setState(() {
          _loaded = false;
          _rows = const [];
          _error = 'Impossible de vérifier les dates. Réessayez.';
        });
      }
    } finally {
      if (mounted && _valid && epoch == _epoch) setState(() => _busy = false);
    }
  }

  String _newRef() {
    final random = Random.secure();
    final bytes = List.generate(16, (_) => random.nextInt(256));
    bytes[6] = (bytes[6] & 15) | 64;
    bytes[8] = (bytes[8] & 63) | 128;
    final hex = bytes.map((b) => b.toRadixString(16).padLeft(2, '0')).join();
    return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
  }

  void _open([Map<String, dynamic>? item]) {
    setState(() {
      _form = true;
      _editing = spaceText(item?['id']);
      _creationRef = _editing == null ? _newRef() : null;
      _kind = spaceText(item?['timing_kind']) ?? 'date_only';
      _start.text = spaceText(item?['start_date']) ?? '';
      _startTime.text = spaceText(item?['start_time']) ?? '';
      _end.text = spaceText(item?['end_date']) ?? '';
      _endTime.text = spaceText(item?['end_time']) ?? '';
      _zone.text = spaceText(item?['timezone']) ?? 'Africa/Lubumbashi';
      _error = null;
    });
  }

  Future<void> _submit({bool cancel = false}) async {
    if (!_valid || _busy || !_loaded) return;
    final session = widget.runtime.session;
    final api = widget.runtime.api;
    if (session == null || api == null) return;
    final id = _editing;
    if (cancel && id == null) return;
    final epoch = ++_epoch;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final body = <String, dynamic>{
        if (id == null) 'creation_ref': _creationRef,
        'timing_kind': _kind,
        'timezone': _zone.text.trim(),
        'start_date': _start.text.trim(),
        if (_kind == 'exact' && _startTime.text.isNotEmpty)
          'start_time': _startTime.text.trim(),
        if (_end.text.isNotEmpty) 'end_date': _end.text.trim(),
        if (_kind == 'exact' && _endTime.text.isNotEmpty)
          'end_time': _endTime.text.trim(),
      };
      final response = cancel
          ? await api.postForSession(
              _path(tail: '${Uri.encodeComponent(id!)}/cancel/'),
              expectedSession: session,
              body: {},
            )
          : id == null
          ? await api.postForSession(
              _path(),
              expectedSession: session,
              body: body,
            )
          : await api.patch(
              _path(tail: '${Uri.encodeComponent(id)}/'),
              expectedProfileId: _profileId,
              body: body,
            );
      if (!mounted || !_valid || epoch != _epoch) return;
      if (response.statusCode != 200 && response.statusCode != 201) {
        throw StateError('Non confirmé');
      }
      final row = response.jsonObject();
      if (row['activity_id'] != widget.activityId || row['id'] is! String) {
        throw StateError('Non confirmé');
      }
      setState(() {
        _form = false;
        _editing = null;
        _creationRef = null;
      });
      await _load();
    } catch (_) {
      if (mounted && _valid && epoch == _epoch) {
        setState(() {
          _error = 'Enregistrement non confirmé. Vérifiez les champs ou retrouvez les dates. Réessayer conserve la même référence de création.';
        });
      }
    } finally {
      if (mounted && _valid && epoch == _epoch) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    ++_epoch;
    widget.runtime.actorContext?.removeListener(_actorChanged);
    for (final field in [_start, _startTime, _end, _endTime, _zone]) {
      field.dispose();
    }
    super.dispose();
  }

  Widget _field(TextEditingController c, String label) => TextField(
    controller: c,
    enabled: !_busy,
    decoration: InputDecoration(labelText: label),
  );

  @override
  Widget build(BuildContext context) {
    if (!_valid) {
      return const Scaffold(
        body: Center(child: Text('Espace ou responsabilité indisponible.')),
      );
    }
    return Scaffold(
      appBar: AppBar(
        title: Text(
          _isProgramme ? 'Sessions en préparation' : 'Dates en préparation',
        ),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(_title, style: Theme.of(context).textTheme.titleLarge),
          if (_busy) const LinearProgressIndicator(),
          if (_error != null) Text(_error!),
          if (!_loaded && !_busy)
            TextButton(
              onPressed: () => _load(),
              child: const Text('Actualiser'),
            ),
          if (_loaded && !_form) ...[
            FilledButton(
              onPressed: _busy ? null : () => _open(),
              child: Text(
                _isProgramme ? 'Préparer une session' : 'Préparer une date',
              ),
            ),
            if (_rows.isEmpty && _offset == 0)
              Text(
                _isProgramme
                    ? 'Aucune session préparée.'
                    : 'Aucune date préparée.',
              ),
            for (final raw in _rows)
              if (spaceMap(raw) case final Map<String, dynamic> row)
                ListTile(
                  title: Text(
                    [
                      row['start_date'],
                      if (row['start_time'] != null) row['start_time'],
                    ].join(' · '),
                  ),
                  subtitle: Text(spaceText(row['state_label']) ?? ''),
                  onTap: !_busy && row['editable'] == true
                      ? () => _open(row)
                      : null,
                ),
            if (_offset > 0 || _hasMore)
              Wrap(
                children: [
                  if (_offset > 0)
                    TextButton(
                      onPressed: _busy
                          ? null
                          : () => _load(offset: _offset - 20),
                      child: const Text('Précédentes'),
                    ),
                  if (_hasMore)
                    TextButton(
                      onPressed: _busy
                          ? null
                          : () => _load(offset: _offset + 20),
                      child: const Text('Suivantes'),
                    ),
                ],
              ),
          ],
          if (_loaded && _form) ...[
            DropdownButtonFormField<String>(
              initialValue: _kind,
              items: const [
                DropdownMenuItem(
                  value: 'date_only',
                  child: Text('Date connue, heure à confirmer'),
                ),
                DropdownMenuItem(
                  value: 'all_day',
                  child: Text('Journée entière'),
                ),
                DropdownMenuItem(value: 'exact', child: Text('Heure exacte')),
              ],
              onChanged: _busy
                  ? null
                  : (value) {
                      if (value != null) setState(() => _kind = value);
                    },
            ),
            _field(_start, 'Date de début (AAAA-MM-JJ)'),
            if (_kind == 'exact') _field(_startTime, 'Heure de début (HH:MM)'),
            _field(_end, 'Date de fin (facultative)'),
            if (_kind == 'exact')
              _field(_endTime, 'Heure de fin (facultative)'),
            _field(_zone, 'Fuseau horaire'),
            FilledButton(
              onPressed: _busy ? null : () => _submit(),
              child: const Text('Enregistrer le brouillon'),
            ),
            if (_editing != null)
              TextButton(
                onPressed: _busy
                    ? null
                    : () async {
                        final confirmed = await showDialog<bool>(
                          context: context,
                          builder: (ctx) => AlertDialog(
                            title: Text(
                              _isProgramme
                                  ? 'Annuler cette session ?'
                                  : 'Annuler cette date ?',
                            ),
                            actions: [
                              TextButton(
                                onPressed: () => Navigator.pop(ctx, false),
                                child: const Text('Conserver'),
                              ),
                              TextButton(
                                onPressed: () => Navigator.pop(ctx, true),
                                child: Text(
                                  _isProgramme
                                      ? 'Annuler la session'
                                      : 'Annuler la date',
                                ),
                              ),
                            ],
                          ),
                        );
                        if (confirmed == true && mounted) {
                          await _submit(cancel: true);
                        }
                      },
                child: Text(
                  _isProgramme ? 'Annuler cette session' : 'Annuler cette date',
                ),
              ),
            TextButton(
              onPressed: _busy
                  ? null
                  : () {
                      setState(() => _form = false);
                      unawaited(_load());
                    },
              child: Text(
                _isProgramme ? 'Retour aux sessions' : 'Retour aux dates',
              ),
            ),
          ],
        ],
      ),
    );
  }
}
