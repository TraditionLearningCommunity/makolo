import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../network/api_error.dart';
import '../../network/makolo_api_client.dart';
import 'occurrence_continuity.dart';
import 'occurrence_fact_presentation.dart';

/// Owner-backed L5 depth. The day-of catalog is revalidated on every open,
/// refresh and before mutations. It is never a separate offline permission.
class OccurrenceOwnerDepthScreen extends StatefulWidget {
  const OccurrenceOwnerDepthScreen({
    super.key,
    required this.runtime,
    required this.occurrenceId,
    required this.kind,
    this.actorSpaceId,
  });

  final AppRuntime runtime;
  final String occurrenceId;
  final String kind;
  final String? actorSpaceId;

  @override
  State<OccurrenceOwnerDepthScreen> createState() =>
      _OccurrenceOwnerDepthScreenState();
}

class _OccurrenceOwnerDepthScreenState extends State<OccurrenceOwnerDepthScreen>
    with WidgetsBindingObserver {
  Object? _payload;
  Map<String, dynamic>? _depth;
  bool _busy = false;
  bool _denied = false;
  bool _readinessScopeUnavailable = false;
  int _epoch = 0;
  MakoloCancelHandle? _request;
  String? _openQueueId;
  List<Map<String, dynamic>>? _queueEntries;

  String? get _profileId => widget.runtime.session?.profileId;

  void _invalidate() {
    _epoch++;
    _request?.cancel();
    _request = null;
  }

  bool _current(int stamp) => mounted && stamp == _epoch && _actorValid;

  Map<String, dynamic> _validateDepth(
    Map<String, dynamic> envelope,
    String profile,
    String expected,
  ) {
    final data = _map(envelope['data']);
    if (!OccurrenceContinuity.matches(
      payload: data,
      occurrenceId: widget.occurrenceId,
      profileId: profile,
      actorSpaceId: widget.actorSpaceId,
      surface: 'day_of',
    )) {
      throw const FormatException('Contexte Jour J incohérent');
    }
    final matches = _rows(data['depths'])
        .where(
          (item) =>
              item['kind'] == widget.kind && item['read_path'] == '/$expected',
        )
        .toList();
    if (matches.length != 1) {
      throw const FormatException('Profondeur non autorisée');
    }
    return matches.single;
  }

  // The scoped endpoint is optional on older servers. A fresh, explicitly
  // personal projection can still supply its own owner facts; an old Space
  // projection cannot prove separation from the viewer's personal rights.
  Map<String, dynamic>? _legacyReadiness(
    Map<String, dynamic> envelope,
    String territory,
  ) {
    if (widget.actorSpaceId != null) return null;
    final sections = _map(_map(envelope['data'])['sections']);
    final section = _map(sections[territory]);
    if (territory == 'participant') {
      final facts = _map(section['readiness']);
      const groups = ['ready', 'actor_interventions', 'waiting', 'blockers'];
      if (facts['state'] is! String ||
          groups.any((group) => facts[group] is! List)) {
        return null;
      }
      return {
        'state': facts['state'],
        'contributors': [for (final group in groups) ..._rows(facts[group])],
      };
    }
    final facts = _map(section['operational_readiness']);
    if (!const {'space', 'operator'}.contains(section['perspective']) ||
        facts['state'] is! String ||
        facts['contributors'] is! List) {
      return null;
    }
    return facts;
  }

  String _readinessTerritory(Map<String, dynamic> depth) {
    final territory = depth['territory'];
    if (territory is! String ||
        !const {'participant', 'organizer', 'platform'}.contains(territory) ||
        (widget.actorSpaceId != null && territory != 'organizer')) {
      throw const FormatException('Territoire de préparation incohérent');
    }
    return territory;
  }

  String _scopedReadinessPath(
    Map<String, dynamic> depth,
    String territory,
    String expected,
  ) {
    final space = widget.actorSpaceId;
    final path =
        '$expected?territory=$territory'
        '${space == null ? '' : '&actor_space=${Uri.encodeQueryComponent(space)}'}';
    // Exact relative contract: no foreign occurrence, host, extra query,
    // duplicate scope, fragment, or implicit downgrade.
    if (depth['scoped_read_path'] != '/$path') {
      throw const FormatException('Chemin de préparation incohérent');
    }
    return path;
  }

  void _validateScopedReadiness(Object? payload, String territory) {
    if (payload is! Map ||
        payload['territory'] != territory ||
        !payload.containsKey('actor_space_id') ||
        payload['actor_space_id'] != widget.actorSpaceId ||
        !(territory == 'participant'
            ? payload['perspective'] == 'participant'
            : const {'space', 'operator'}.contains(payload['perspective'])) ||
        payload['state'] is! String ||
        payload['contributors'] is! List ||
        _rows(payload['contributors']).length !=
            (payload['contributors'] as List).length) {
      throw const FormatException('Préparation hors du contexte demandé');
    }
  }

  static const _readKinds = {
    'my_queue',
    'my_placement',
    'my_checkpoints',
    'readiness',
    'operator_queue',
    'operator_placement',
    'operator_checkpoints',
    'capacity',
    'commerce',
    'finance',
    'places',
  };

  bool get _actorValid {
    final actor = widget.runtime.actorContext?.value;
    final expected = widget.actorSpaceId;
    return expected == null
        ? actor is! SpaceActorContext
        : actor is SpaceActorContext && actor.space.id == expected;
  }

  String get _root => 'api/v1/operations/occurrences/${widget.occurrenceId}';

  String? get _ownerReadPath => switch (widget.kind) {
    'my_queue' => '$_root/queues/me/',
    'my_placement' => '$_root/placements/me/',
    'my_checkpoints' => '$_root/checkpoints/me/',
    'operator_queue' => '$_root/queues/',
    'operator_placement' => '$_root/placement-plans/',
    'operator_checkpoints' => '$_root/checkpoints/',
    'readiness' => '$_root/readiness/',
    'capacity' ||
    'finance' ||
    'commerce' ||
    'places' => '$_root/experience/insights/${widget.kind}/',
    _ => null,
  };

  String get _experiencePath =>
      '$_root/experience/day-of/'
      '${widget.actorSpaceId == null ? '' : '?actor_space=${widget.actorSpaceId}'}';

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    widget.runtime.actorContext?.addListener(_onActorChanged);
    unawaited(_load());
  }

  @override
  void didUpdateWidget(covariant OccurrenceOwnerDepthScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.runtime.actorContext != widget.runtime.actorContext) {
      oldWidget.runtime.actorContext?.removeListener(_onActorChanged);
      widget.runtime.actorContext?.addListener(_onActorChanged);
    }
    if (oldWidget.runtime != widget.runtime ||
        oldWidget.occurrenceId != widget.occurrenceId ||
        oldWidget.kind != widget.kind ||
        oldWidget.actorSpaceId != widget.actorSpaceId) {
      _onActorChanged();
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _invalidate();
      _busy = false;
      unawaited(_load());
    } else if (state == AppLifecycleState.paused ||
        state == AppLifecycleState.detached) {
      _invalidate();
      if (mounted) {
        setState(() {
          _payload = null;
          _depth = null;
          _queueEntries = null;
          _busy = false;
        });
      }
    }
  }

  void _onActorChanged() {
    _invalidate();
    if (!mounted) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final messenger = ScaffoldMessenger.maybeOf(context);
      messenger?.clearSnackBars();
      messenger?.removeCurrentSnackBar();
    });
    setState(() {
      _payload = null;
      _depth = null;
      _busy = false;
      _denied = false;
      _readinessScopeUnavailable = false;
      _openQueueId = null;
      _queueEntries = null;
    });
    if (_actorValid) unawaited(_load());
  }

  @override
  void dispose() {
    _invalidate();
    WidgetsBinding.instance.removeObserver(this);
    widget.runtime.actorContext?.removeListener(_onActorChanged);
    super.dispose();
  }

  Future<void> _load() async {
    if (_busy || !_actorValid) return;
    final stamp = ++_epoch;
    final request = _request = MakoloCancelHandle();
    final profile = _profileId;
    setState(() {
      _queueEntries = null;
      _busy = true;
      _denied = false;
      _readinessScopeUnavailable = false;
      _depth = null;
      _payload = null;
    });
    try {
      final api = widget.runtime.api;
      final expected = _ownerReadPath;
      if (api == null ||
          profile == null ||
          !_readKinds.contains(widget.kind) ||
          expected == null) {
        throw StateError('Cette profondeur n’est pas disponible');
      }
      final canonical = (await api.get(
        _experiencePath,
        expectedProfileId: profile,
        cancel: request,
      )).jsonObject();
      if (!_current(stamp) || _profileId != profile) return;
      final depth = _validateDepth(canonical, profile, expected);
      Object? decoded;
      if (widget.kind == 'readiness') {
        // Old collective catalogs could advertise a personal CTA. Never use
        // their unscoped legacy endpoint or re-label its returned territory.
        if (!depth.containsKey('scoped_read_path') &&
            widget.actorSpaceId != null) {
          setState(() => _readinessScopeUnavailable = true);
          return;
        }
        final territory = _readinessTerritory(depth);
        if (!depth.containsKey('scoped_read_path')) {
          decoded = _legacyReadiness(canonical, territory);
          if (decoded == null) {
            setState(() => _readinessScopeUnavailable = true);
            return;
          }
        } else {
          final response = await api.get(
            _scopedReadinessPath(depth, territory, expected),
            expectedProfileId: profile,
            cancel: request,
          );
          decoded = jsonDecode(response.body);
          _validateScopedReadiness(decoded, territory);
        }
      } else {
        final response = await api.get(
          expected,
          expectedProfileId: profile,
          cancel: request,
        );
        decoded = jsonDecode(response.body);
      }
      if (decoded is! List && decoded is! Map) {
        throw const FormatException('Réponse propriétaire invalide');
      }
      if (decoded is Map &&
          decoded['identity'] is Map &&
          (decoded['identity'] as Map)['id']?.toString() !=
              widget.occurrenceId) {
        throw const FormatException('Mauvaise Occurrence');
      }
      if (widget.kind == 'operator_queue' &&
          (decoded is! List ||
              _rows(decoded).length != decoded.length ||
              _rows(decoded).any(
                (row) =>
                    row['occurrence_id']?.toString() != widget.occurrenceId,
              ))) {
        throw const FormatException('File hors de cette Occurrence');
      }
      if (widget.kind == 'my_queue' &&
          (decoded is! List ||
              _rows(decoded).length != decoded.length ||
              _rows(decoded).any(
                (row) =>
                    _map(row['beneficiary'])['type'] != 'profile' ||
                    _map(row['beneficiary'])['id']?.toString() != profile,
              ))) {
        throw const FormatException('File hors de ce Profil');
      }
      if (!_current(stamp) || _profileId != profile) return;
      if (widget.kind == 'my_queue') {
        // The canonical scoped catalog already contains authorized labels.
        // Match the exact entry and queue; neither title nor position grants authority.
        final participant = _map(
          _map(_map(canonical['data'])['sections'])['participant'],
        );
        final facts = _rows(participant['queue']);
        decoded = [
          for (final row in _rows(decoded))
            {
              ...row,
              'display_label': facts
                  .where(
                    (fact) =>
                        fact['id'] != null &&
                        fact['id'] == row['id'] &&
                        fact['queue_id'] != null &&
                        fact['queue_id'] == row['queue_id'],
                  )
                  .map((fact) => OccurrenceFactPresentation.text(fact['label']))
                  .whereType<String>()
                  .firstOrNull,
            },
        ];
      }
      setState(() {
        _depth = depth;
        _payload = decoded;
      });
      final selected = _openQueueId;
      if (widget.kind == 'operator_queue' &&
          selected != null &&
          _rows(decoded).any(
            (row) =>
                row['id']?.toString() == selected &&
                row['occurrence_id']?.toString() == widget.occurrenceId,
          )) {
        final result = await api.get(
          'api/v1/operations/queues/$selected/entries/',
          expectedProfileId: profile,
          cancel: request,
        );
        final entries = jsonDecode(result.body);
        if (entries is! List ||
            _rows(entries).length != entries.length ||
            _rows(entries).any(
              (row) =>
                  row['queue_id']?.toString() != selected ||
                  row['id'] == null ||
                  !const {'waiting', 'called'}.contains(row['status']),
            )) {
          throw const FormatException('Entrées de file incohérentes');
        }
        if (_current(stamp)) setState(() => _queueEntries = _rows(entries));
      }
    } on Object catch (error) {
      if (!mounted || stamp != _epoch) return;
      setState(() {
        _payload = null;
        _depth = null;
        _denied =
            error is MakoloApiError &&
            const {401, 403, 404}.contains(error.statusCode);
      });
    } finally {
      if (mounted && stamp == _epoch) setState(() => _busy = false);
    }
  }

  Future<void> _openQueue(String queueId) async {
    if (_busy || !_actorValid || widget.kind != 'operator_queue') return;
    setState(() {
      _openQueueId = queueId;
      _queueEntries = null;
    });
    await _load();
  }

  Future<void> _operate({
    required String path,
    required String method,
    required String label,
    Map<String, dynamic>? body,
  }) async {
    if (_busy || !_actorValid || _depth == null) return;
    if (widget.kind != 'my_queue' && _depth!['can_manage'] != true) return;
    final approvalEpoch = _epoch;
    final profile = _profileId;
    if (profile == null) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(label),
        content: const Text(
          'Cette opération modifie l’état réel. '
          'Confirmer son exécution auprès du propriétaire ?',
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
    if (confirmed != true ||
        !_current(approvalEpoch) ||
        _busy ||
        _profileId != profile) {
      return;
    }
    final stamp = ++_epoch;
    final request = _request = MakoloCancelHandle();
    setState(() => _busy = true);
    try {
      final api = widget.runtime.api;
      if (api == null) throw StateError('Service indisponible');
      // Every mutation rechecks the canonical capability and owner permission.
      final expected = _ownerReadPath;
      if (expected == null) throw StateError('Profondeur retirée');
      final envelope = (await api.get(
        _experiencePath,
        expectedProfileId: profile,
        cancel: request,
      )).jsonObject();
      if (!_current(stamp) || _profileId != profile) return;
      final currentDepth = _validateDepth(envelope, profile, expected);
      if (widget.kind != 'my_queue' && currentDepth['can_manage'] != true) {
        throw StateError('Droit de modification retiré');
      }
      final ApiResponse receipt;
      if (method == 'POST') {
        receipt = await api.postForProfile(
          path,
          expectedProfileId: profile,
          body: body,
          cancel: request,
        );
      } else if (method == 'PATCH') {
        receipt = await api.patch(
          path,
          body: body,
          expectedProfileId: profile,
          cancel: request,
        );
      } else if (method == 'DELETE') {
        receipt = await api.delete(
          path,
          expectedProfileId: profile,
          cancel: request,
        );
      } else {
        throw StateError('Méthode refusée');
      }
      if (!_current(stamp) || _profileId != profile) return;
      final message = _receiptMessage(path, method, body, receipt, profile);
      _showResult(message);
    } on Object {
      if (!mounted || stamp != _epoch) return;
      _showResult('Action non confirmée. Actualisez avant de réessayer.');
    } finally {
      if (mounted && stamp == _epoch) setState(() => _busy = false);
    }
    if (_current(stamp)) await _load();
  }

  void _showResult(String message) {
    final messenger = ScaffoldMessenger.of(context);
    messenger.clearSnackBars();
    messenger.removeCurrentSnackBar();
    messenger.showSnackBar(SnackBar(content: Text(message)));
  }

  String _receiptMessage(
    String path,
    String method,
    Map<String, dynamic>? body,
    ApiResponse receipt,
    String profile,
  ) {
    final parts = Uri.parse(path).pathSegments
        .where((p) => p.isNotEmpty)
        .toList();
    final action = parts.last;
    if (method == 'DELETE' && receipt.statusCode == 204) {
      return 'Attribution retirée.';
    }
    if (action == 'call' && receipt.statusCode == 204) {
      return 'Aucune personne à appeler.';
    }
    final data = receipt.jsonObject();
    if (action == 'call' &&
        data['queue_id']?.toString() == parts[parts.length - 2] &&
        data['status'] == 'called' &&
        data['id'] != null) {
      return 'Personne appelée.';
    }
    if (const {'serve', 'expire', 'cancel'}.contains(action)) {
      final personal = parts[parts.length - 2] == 'me';
      final id = parts[parts.length - (personal ? 3 : 2)];
      final wanted = {
        'serve': 'served',
        'expire': 'expired',
        'cancel': 'cancelled',
      }[action];
      if (data['id']?.toString() == id &&
          data['status'] == wanted &&
          (!personal ||
              (_map(data['beneficiary'])['id']?.toString() == profile &&
                  _map(data['beneficiary'])['type'] == 'profile'))) {
        return {
          'serve': 'Service terminé.',
          'expire': 'Entrée expirée.',
          'cancel': personal ? 'Vous avez quitté la file.' : 'Entrée annulée.',
        }[action]!;
      }
    }
    if (action == 'status') {
      final wanted = {
        'pause': 'paused',
        'resume': 'open',
        'open': 'open',
        'close': 'closed',
      }[body?['action']];
      if (data['id']?.toString() == parts[parts.length - 2] &&
          data['status'] == wanted) {
        return 'État actualisé.';
      }
    }
    if (action == 'assignments' &&
        data['plan_id']?.toString() == parts[parts.length - 2] &&
        data['unit_id']?.toString() == body?['unit_id'] &&
        data['id'] != null) {
      final beneficiary = _map(data['beneficiary']);
      final key = beneficiary['type'] == 'profile'
          ? 'profile_id'
          : 'external_beneficiary_id';
      if (body?[key] != null && beneficiary['id']?.toString() == body?[key]) {
        return 'Place attribuée.';
      }
    }
    throw const FormatException('Décision propriétaire incohérente');
  }

  static Map<String, dynamic> _map(Object? value) =>
      value is Map ? Map<String, dynamic>.from(value) : {};
  static List<Map<String, dynamic>> _rows(Object? value) =>
      value is List ? value.whereType<Map>().map(_map).toList() : [];
  static String _text(Object? value) => value?.toString() ?? 'À vérifier';
  static String _summary(Object? value) {
    if (value is Map) {
      return value.entries
          .where(
            (entry) =>
                entry.value != null &&
                !const {
                  'id',
                  'token',
                  'credential',
                  'credential_token',
                  'secret',
                  'email',
                  'payer_email',
                  'metadata',
                }.contains(entry.key.toString()),
          )
          .map(
            (entry) =>
                '${_fieldLabel(entry.key.toString())} : ${_summary(entry.value)}',
          )
          .join(' · ');
    }
    if (value is List) return value.map(_summary).join(' · ');
    return _text(value);
  }

  static String _fieldLabel(String key) => switch (key) {
    'status' || 'state' => 'État',
    'quantity' || 'count' => 'Nombre',
    'counts' => 'Situation de la file',
    'available' => 'Disponible',
    'total' => 'Total',
    'held' => 'Réservé provisoirement',
    'committed' => 'Confirmé',
    'currency' => 'Devise',
    'amount' => 'Montant',
    'unit_price' => 'Prix unitaire',
    'required' => 'Obligatoire',
    'active' => 'Actif',
    'position' => 'Position',
    'source' => 'Source',
    'eligibility_policy' => 'Condition d’admission',
    'checkpoint_id' => 'Checkpoint',
    _ => key.replaceAll('_', ' '),
  };

  Widget _factCard(
    BuildContext context,
    String title,
    List<String> lines, {
    Widget? action,
  }) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(title, style: Theme.of(context).textTheme.titleMedium),
            for (final line in lines)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(line),
              ),
            ?action,
          ],
        ),
      ),
    );
  }

  Widget _participantQueue(BuildContext context, Map<String, dynamic> data) {
    final state = data['status'];
    final calledAt = OccurrenceFactPresentation.time(
      context,
      data['called_at'],
    );
    return _factCard(
      context,
      OccurrenceFactPresentation.text(data['display_label']) ?? 'File',
      [
        OccurrenceFactPresentation.queueEntry(state),
        if (state == 'waiting' && data['position'] is num)
          'Position : ${data['position']}',
        if (calledAt != null) 'Appel : $calledAt',
      ],
      action: data['id'] != null && const {'waiting', 'called'}.contains(state)
          ? OutlinedButton(
              onPressed: _busy
                  ? null
                  : () => _operate(
                      path:
                          'api/v1/operations/queue-entries/${data['id']}/me/cancel/',
                      method: 'POST',
                      label: 'Quitter cette file',
                    ),
              child: const Text('Quitter la file'),
            )
          : null,
    );
  }

  Widget _participantCheckpoint(
    BuildContext context,
    Map<String, dynamic> data,
  ) {
    final checkpoint = _map(data['checkpoint']);
    final description = OccurrenceFactPresentation.text(
      checkpoint['description'],
    );
    final observed = OccurrenceFactPresentation.time(
      context,
      data['observed_at'],
    );
    final blocked = OccurrenceFactPresentation.text(data['blocked_reason']);
    return _factCard(
      context,
      OccurrenceFactPresentation.text(checkpoint['label']) ?? 'Étape',
      [
        if (data['completed'] == true)
          'Accomplie'
        else if (data['next'] == true)
          blocked == null
              ? 'Prochaine étape'
              : 'Prochaine étape · ${OccurrenceFactPresentation.checkpoint(blocked)}'
        else if (data['completed'] == false)
          'À accomplir',
        if (checkpoint['required'] == true) 'Obligatoire',
        ?description,
        if (observed != null && data['completed'] == true)
          'Accomplie le $observed',
      ],
    );
  }

  Widget _readinessFact(BuildContext context, Map<String, dynamic> data) {
    final label = OccurrenceFactPresentation.text(data['label']);
    final message = OccurrenceFactPresentation.text(data['message']);
    final nextAction = OccurrenceFactPresentation.text(
      _map(data['next_action'])['label'],
    );
    return _factCard(context, label ?? message ?? 'Condition', [
      OccurrenceFactPresentation.readiness(data['state']),
      if (message != null && message != label && label != null) message,
      if (nextAction != null && nextAction != label && nextAction != message)
        nextAction,
    ]);
  }

  Widget _row(BuildContext context, Map<String, dynamic> data) {
    // These three depth contracts are not arbitrary inspector payloads.
    if (widget.kind == 'my_queue') return _participantQueue(context, data);
    if (widget.kind == 'my_checkpoints') {
      return _participantCheckpoint(context, data);
    }
    if (widget.kind == 'readiness') return _readinessFact(context, data);
    final label = _text(
      data['label'] ?? data['name'] ?? data['key'] ?? data['id'],
    );
    final entries = data.entries.where(
      (entry) =>
          !const {
            'id',
            'key',
            'label',
            'name',
            'units',
            'assignments',
          }.contains(entry.key) &&
          entry.value != null,
    );
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(label, style: Theme.of(context).textTheme.titleMedium),
            for (final entry in entries)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(
                  '${_fieldLabel(entry.key)} : ${_summary(entry.value)}',
                ),
              ),
            if (widget.kind == 'operator_queue' &&
                _depth?['can_manage'] == true &&
                data['id'] != null) ...[
              const SizedBox(height: 8),
              FilledButton.tonal(
                onPressed: _busy
                    ? null
                    : () => _operate(
                        path: 'api/v1/operations/queues/${data['id']}/call/',
                        method: 'POST',
                        label: 'Appeler la prochaine personne',
                      ),
                child: const Text('Appeler la suite'),
              ),
              Wrap(
                spacing: 6,
                children: [
                  for (final action in ['pause', 'resume', 'close'])
                    OutlinedButton(
                      onPressed: _busy
                          ? null
                          : () => _operate(
                              path:
                                  'api/v1/operations/queues/${data['id']}/status/',
                              method: 'PATCH',
                              body: {'action': action},
                              label: 'Changer la file : $action',
                            ),
                      child: Text(action),
                    ),
                ],
              ),
            ],
            if (widget.kind == 'operator_queue' &&
                data['id'] != null &&
                data['occurrence_id']?.toString() == widget.occurrenceId) ...[
              TextButton(
                onPressed: _busy
                    ? null
                    : () => _openQueue(data['id'].toString()),
                child: const Text('Voir les personnes dans cette file'),
              ),
              if (_openQueueId == data['id'].toString() &&
                  _queueEntries != null) ...[
                if (_queueEntries!.isEmpty) const Text('Aucune entrée active.'),
                for (final entry in _queueEntries!) ...[
                  const Divider(),
                  Text(
                    'N° ${_text(entry['sequence'])} · ${entry['status'] == 'called' ? 'Appelé' : 'En attente'}',
                  ),
                  if (_depth?['can_manage'] == true && entry['id'] != null)
                    Wrap(
                      spacing: 6,
                      children: [
                        for (final action in [
                          if (entry['status'] == 'called') 'serve',
                          if (const {
                            'waiting',
                            'called',
                          }.contains(entry['status'])) ...[
                            'expire',
                            'cancel',
                          ],
                        ])
                          OutlinedButton(
                            onPressed: _busy
                                ? null
                                : () => _operate(
                                    path:
                                        'api/v1/operations/queue-entries/${entry['id']}/$action/',
                                    method: 'POST',
                                    label: {
                                      'serve': 'Terminer le service',
                                      'expire': 'Faire expirer cette entrée',
                                      'cancel': 'Annuler cette entrée',
                                    }[action]!,
                                  ),
                            child: Text(
                              {
                                'serve': 'Servi',
                                'expire': 'Expirer',
                                'cancel': 'Annuler',
                              }[action]!,
                            ),
                          ),
                      ],
                    ),
                ],
              ],
            ],
            if (widget.kind == 'operator_checkpoints' &&
                _depth?['can_manage'] == true &&
                data['id'] != null)
              Wrap(
                spacing: 6,
                children: [
                  for (final action in ['open', 'pause', 'resume', 'close'])
                    OutlinedButton(
                      onPressed: _busy
                          ? null
                          : () => _operate(
                              path:
                                  'api/v1/operations/checkpoints/${data['id']}/status/',
                              method: 'PATCH',
                              body: {'action': action},
                              label: 'Checkpoint : $action',
                            ),
                      child: Text(action),
                    ),
                ],
              ),
            if (widget.kind == 'operator_placement' &&
                _depth?['can_manage'] == true)
              for (final unit in _rows(data['units'])) ...[
                const Divider(),
                Text(
                  '${_text(unit['label'])} · ${_text(unit['kind'])}',
                  style: Theme.of(context).textTheme.titleSmall,
                ),
                for (final assignment in _rows(unit['assignments']))
                  Row(
                    children: [
                      Expanded(
                        child: Text('Attribution ${_text(assignment['id'])}'),
                      ),
                      TextButton(
                        onPressed: _busy
                            ? null
                            : () => _operate(
                                path:
                                    'api/v1/operations/placement-assignments/${assignment['id']}/',
                                method: 'DELETE',
                                label: 'Retirer cette attribution',
                              ),
                        child: const Text('Retirer'),
                      ),
                    ],
                  ),
                const SizedBox(height: 4),
                OutlinedButton(
                  onPressed: _busy || unit['id'] == null
                      ? null
                      : () => _assignPlacement(
                          planId: _text(data['id']),
                          unitId: _text(unit['id']),
                        ),
                  child: const Text('Attribuer cette place'),
                ),
              ],
          ],
        ),
      ),
    );
  }

  Future<void> _assignPlacement({
    required String planId,
    required String unitId,
  }) async {
    final approvalEpoch = _epoch;
    final controller = TextEditingController();
    var kind = 'profile_id';
    try {
      final selected = await showDialog<Map<String, String>>(
        context: context,
        builder: (dialogContext) => StatefulBuilder(
          builder: (context, update) => AlertDialog(
            title: const Text('Attribuer une place'),
            content: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButton<String>(
                  value: kind,
                  items: const [
                    DropdownMenuItem(
                      value: 'profile_id',
                      child: Text('Profil Makolo'),
                    ),
                    DropdownMenuItem(
                      value: 'external_beneficiary_id',
                      child: Text('Bénéficiaire externe'),
                    ),
                  ],
                  onChanged: (value) {
                    if (value != null) update(() => kind = value);
                  },
                ),
                TextField(
                  controller: controller,
                  decoration: const InputDecoration(
                    labelText: 'Identifiant du bénéficiaire',
                  ),
                ),
              ],
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(dialogContext),
                child: const Text('Annuler'),
              ),
              FilledButton(
                onPressed: () {
                  final id = controller.text.trim();
                  if (id.isNotEmpty) Navigator.pop(dialogContext, {kind: id});
                },
                child: const Text('Continuer'),
              ),
            ],
          ),
        ),
      );
      if (selected == null || !_current(approvalEpoch)) return;
      await _operate(
        path: 'api/v1/operations/placement-plans/$planId/assignments/',
        method: 'POST',
        label: 'Confirmer cette attribution',
        body: {'unit_id': unitId, ...selected},
      );
    } finally {
      controller.dispose();
    }
  }

  @override
  Widget build(BuildContext context) {
    final current = _payload;
    final depth = _depth;
    final data = _map(current);
    final ownerData = _map(data['data']);
    final payload = ownerData.isNotEmpty ? ownerData : data;
    final lists = <Map<String, dynamic>>[
      if (current is List) ..._rows(current),
      if (current is Map) ..._rows(payload['entries']),
      if (widget.kind == 'readiness') ..._rows(payload['contributors']),
      if (current is Map) ..._rows(payload['offers']),
      if (current is Map) ..._rows(payload['order_counts']),
      if (current is Map) ..._rows(payload['obligations']),
      if (current is Map) ..._rows(payload['payments']),
    ];
    return Scaffold(
      appBar: AppBar(
        title: Text(depth?['label']?.toString() ?? 'Opération'),
        actions: [
          IconButton(
            tooltip: 'Actualiser et vérifier les mandats',
            onPressed: _busy ? null : _load,
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: !_actorValid || _denied
          ? const Center(
              child: Text('Ce contenu est privé ou votre mandat a été retiré.'),
            )
          : _busy && current == null
          ? const Center(child: CircularProgressIndicator())
          : _readinessScopeUnavailable
          ? const Center(
              child: Padding(
                padding: EdgeInsets.all(20),
                child: Text(
                  'La préparation de ce contexte ne peut pas être vérifiée. '
                  'Retrouvez les informations disponibles dans Jour J.',
                ),
              ),
            )
          : depth == null
          ? Center(
              child: TextButton(
                onPressed: _load,
                child: const Text('Vérifier à nouveau'),
              ),
            )
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (_busy) const LinearProgressIndicator(),
                if (widget.kind == 'readiness' && payload['state'] != null)
                  Text(OccurrenceFactPresentation.readiness(payload['state'])),
                if (lists.isEmpty && payload.isEmpty)
                  const Card(
                    child: Padding(
                      padding: EdgeInsets.all(20),
                      child: Text(
                        'Aucun fait disponible auprès du propriétaire.',
                      ),
                    ),
                  ),
                if (lists.isEmpty &&
                    payload.isNotEmpty &&
                    widget.kind != 'readiness')
                  _row(context, payload),
                for (final item in lists) ...[
                  _row(context, item),
                  const SizedBox(height: 8),
                ],
              ],
            ),
    );
  }
}
