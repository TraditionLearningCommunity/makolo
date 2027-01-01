import 'dart:async';

import 'package:flutter/material.dart';

import '../../design/behavior_primitives.dart';
import '../../presentation/search/progressive_search_coordinator.dart';

import '../../design/action_controls.dart';

import 'package:go_router/go_router.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../features/space/space_repository.dart';
import '../../network/api_error.dart';

/// One secondary retrieval surface: Search for an active actor or Space History.
/// Search responses stay ephemeral; offline evidence comes only from owner snapshots.
class TransverseRetrievalScreen extends StatefulWidget {
  const TransverseRetrievalScreen({
    super.key,
    required this.runtime,
    this.spaceActor,
    this.history = false,
    this.initialQuery = '',
  });

  final AppRuntime runtime;
  final SpaceActorContext? spaceActor;
  final bool history;
  final String initialQuery;

  @override
  State<TransverseRetrievalScreen> createState() =>
      _TransverseRetrievalScreenState();
}

class _TransverseRetrievalScreenState extends State<TransverseRetrievalScreen> {
  late final TextEditingController _query;
  List<Map<String, dynamic>> _local = [];
  List<Map<String, dynamic>> _remote = [];
  String? _spaceName;
  List<String> _unavailableSources = [];
  List<String> _limitedSources = [];
  bool _loading = false;
  bool _failed = false;
  bool _revoked = false;
  bool _invalidPeriod = false;
  bool _editingSearch = false;
  bool _ownerResultsKnown = false;
  late final ProgressiveSearchCoordinator _searchCoordinator;
  int _offset = 0;
  bool _more = false;
  int _version = 0;
  int? _selected;
  String _historyKind = 'all';
  Set<String> _historyOwners = {};
  String? _historyCoverageMessage;
  DateTime? _startDate;
  DateTime? _endDate;

  bool get _isSpace => widget.spaceActor != null;
  bool get _actorValid {
    final current = widget.runtime.actorContext?.value;
    if (_isSpace) return current == widget.spaceActor;
    return current == null || current is PersonalActorContext;
  }

  String get _title => widget.history ? 'Historique' : 'Recherche';

  @override
  void initState() {
    super.initState();
    _query = TextEditingController(text: widget.initialQuery);
    _searchCoordinator = ProgressiveSearchCoordinator(
      onSearch: (_) => _submit(),
    );
    widget.runtime.actorContext?.addListener(_onActorChanged);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      unawaited(_submit());
    });
  }

  @override
  void didUpdateWidget(covariant TransverseRetrievalScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.runtime.actorContext != widget.runtime.actorContext) {
      oldWidget.runtime.actorContext?.removeListener(_onActorChanged);
      widget.runtime.actorContext?.addListener(_onActorChanged);
    }
    if ((!_isSpace && !identical(oldWidget.runtime, widget.runtime)) ||
        oldWidget.runtime.store != widget.runtime.store ||
        oldWidget.spaceActor != widget.spaceActor ||
        oldWidget.history != widget.history ||
        oldWidget.initialQuery != widget.initialQuery ||
        oldWidget.runtime.session?.profileId !=
            widget.runtime.session?.profileId) {
      _searchCoordinator.invalidate();
      _version++;
      _editingSearch = false;
      _ownerResultsKnown = false;
      _loading = false;
      _local = [];
      _remote = [];
      _spaceName = null;
      _unavailableSources = [];
      _limitedSources = [];
      _historyOwners = {};
      _historyCoverageMessage = null;
      _historyKind = 'all';
      _startDate = null;
      _endDate = null;
      _more = false;
      _offset = 0;
      _selected = null;
      _failed = false;
      _revoked = false;
      _invalidPeriod = false;
      _query.text = widget.initialQuery;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) unawaited(_submit());
      });
    }
  }

  void _onActorChanged() {
    _searchCoordinator.invalidate();
    _version++;
    if (!mounted) return;
    final valid = _actorValid;
    setState(() {
      _spaceName = null;
      _local = [];
      _remote = [];
      _editingSearch = false;
      _ownerResultsKnown = false;
      _unavailableSources = [];
      _limitedSources = [];
      _historyOwners = {};
      _historyCoverageMessage = null;
      _historyKind = 'all';
      _startDate = null;
      _endDate = null;
      _revoked = !valid;
      _invalidPeriod = false;
      _selected = null;
      _more = false;
      _offset = 0;
      _loading = false;
    });
    if (valid) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted && _actorValid) unawaited(_submit());
      });
    }
  }

  @override
  void dispose() {
    _searchCoordinator.dispose();
    widget.runtime.actorContext?.removeListener(_onActorChanged);
    _query.dispose();
    super.dispose();
  }

  String _path(String query, int offset) {
    final actor = widget.spaceActor;
    final base = actor == null
        ? 'api/v1/me/search/'
        : 'api/v1/organizations/workspaces/'
              '${Uri.encodeComponent(actor.space.slug)}/'
              '${widget.history ? 'history' : 'search'}/';
    return Uri(
      path: base,
      queryParameters: {
        if (query.isNotEmpty) 'q': query,
        if (widget.history && _isSpace) 'kind': _historyKind,
        if (widget.history && _startDate != null)
          'from': _dateString(_startDate!),
        if (widget.history && _endDate != null) 'to': _dateString(_endDate!),
        'limit': '24',
        'offset': '$offset',
        if (actor != null && !actor.perspective.isAll)
          'responsibility': actor.perspective.id!,
      },
    ).toString();
  }

  String _dateString(DateTime value) =>
      '${value.year.toString().padLeft(4, '0')}-'
      '${value.month.toString().padLeft(2, '0')}-'
      '${value.day.toString().padLeft(2, '0')}';

  String _spaceCachePrefix(SpaceActorContext actor) =>
      '${actor.space.id}:${SpaceSyncKeys.perspectiveKey(actor.perspective)}:';

  String _spaceCacheQueryPrefix(SpaceActorContext actor, String query) =>
      '${_spaceCachePrefix(actor)}${Uri.encodeComponent(query)}:'
      '$_historyKind:'
      '${_startDate == null ? '-' : _dateString(_startDate!)}:'
      '${_endDate == null ? '-' : _dateString(_endDate!)}:';

  String _spaceCacheKey(SpaceActorContext actor, String query, int offset) =>
      '${_spaceCacheQueryPrefix(actor, query)}$offset';

  Future<List<Map<String, dynamic>>> _cachedRows(String query) async {
    final store = widget.runtime.store;
    if (store == null || !_actorValid) return [];
    final rows = <Map<String, dynamic>>[];

    void addTrustRows(Object? raw, {required bool credentials}) {
      if (raw is! Map || raw['items'] is! List) return;
      for (final value in raw['items'] as List) {
        if (value is! Map) continue;
        final id = value['id']?.toString();
        if (id == null || id.isEmpty) continue;
        final activity = value['activity'];
        final issuer = value['issuer'];
        final title = credentials
            ? value['title']?.toString()
            : value['proof_type_label']?.toString();
        if (title == null || title.isEmpty) continue;
        rows.add({
          'source': {'kind': credentials ? 'credential' : 'proof', 'id': id},
          'title': title,
          'human_type': credentials ? 'Titre' : 'Preuve',
          'relation': credentials ? 'Mon titre' : 'Ma preuve',
          'historical': false,
          'search_text': [
            title,
            if (activity is Map) activity['title']?.toString(),
            if (issuer is Map)
              issuer['name']?.toString() ?? issuer['display_name']?.toString(),
            value['credential_type_label']?.toString(),
            value['proof_type_label']?.toString(),
            value['status_label']?.toString(),
          ].whereType<String>().join(' '),
        });
      }
    }

    if (!_isSpace) {
      if (widget.history) return [];
      final pages = await store.readProjections('personal.history');
      for (final page in pages) {
        final items = page.payload['items'];
        if (items is! List) continue;
        for (final value in items) {
          if (value is! Map) continue;
          final item = Map<String, dynamic>.from(value);
          final source = item['source'];
          if (source is! Map) continue;
          rows.add({
            'source': source,
            'title': item['title'],
            'human_type': 'Historique',
            'relation': item['outcome'] is Map
                ? (item['outcome'] as Map)['label']
                : null,
            'historical': true,
          });
        }
      }
      // Local-first Search reads existing owner snapshots only. The mature
      // Moi sync root is personal.me; a separately synced resource collection
      // may enrich it but is not required to exist.
      final mePages = await store.readProjections('personal.me');
      for (final snapshot in mePages) {
        final data = snapshot.payload;
        final resources = data['resources'];
        if (resources is Map) {
          addTrustRows(resources['proofs'], credentials: false);
          addTrustRows(resources['credentials'], credentials: true);
          final documents = resources['documents'];
          if (documents is Map && documents['items'] is List) {
            for (final value in documents['items'] as List) {
              if (value is! Map) continue;
              final id = value['id']?.toString();
              if (id == null) continue;
              rows.add({
                'source': {'kind': 'personal_asset', 'id': id},
                'title': value['title'],
                'human_type': 'Document',
                'relation': 'Ma ressource',
                'historical': false,
              });
            }
          }
        }
        final collectives = data['collectives'];
        if (collectives is Map) {
          final groups = collectives['groups'];
          if (groups is Map && groups['items'] is List) {
            for (final value in groups['items'] as List) {
              if (value is! Map) continue;
              final owner = value['owner'];
              // Space-owned groups cannot silently cross the Profile scope.
              if (owner is! Map || owner['kind'] != 'profile') continue;
              final id = value['id']?.toString();
              if (id == null) continue;
              rows.add({
                'source': {'kind': 'group', 'id': id},
                'title': value['name'],
                'human_type': 'Groupe',
                'relation': 'Mon collectif',
                'historical': false,
              });
            }
          }
        }
      }
      final resources = await store.readProjections('personal.me.resources');
      for (final snapshot in resources) {
        addTrustRows(snapshot.payload['proofs'], credentials: false);
        addTrustRows(snapshot.payload['credentials'], credentials: true);
        final documents = snapshot.payload['documents'];
        if (documents is! Map || documents['items'] is! List) continue;
        for (final value in documents['items'] as List) {
          if (value is! Map) continue;
          final item = Map<String, dynamic>.from(value);
          final id = item['id']?.toString();
          if (id == null) continue;
          rows.add({
            'source': {'kind': 'personal_asset', 'id': id},
            'title': item['title'],
            'human_type': 'Document',
            'relation': 'Ma ressource',
            'historical': false,
          });
        }
      }
      for (final snapshot in await store.readProjections('personal.proofs')) {
        addTrustRows(snapshot.payload, credentials: false);
      }
      for (final snapshot in await store.readProjections('personal.titles')) {
        addTrustRows(snapshot.payload, credentials: true);
      }
    } else {
      final actor = widget.spaceActor!;
      if (widget.history) {
        final snapshots = await store.readProjections('space.history');
        final prefix = _spaceCachePrefix(actor);
        final queryPrefix = _spaceCacheQueryPrefix(actor, query);
        final allPrefix = _spaceCacheQueryPrefix(actor, '');

        for (final page in snapshots) {
          if (!page.resourceKey.startsWith(prefix) ||
              (!page.resourceKey.startsWith(queryPrefix) &&
                  !page.resourceKey.startsWith(allPrefix))) {
            continue;
          }
          final values = page.payload['items'];
          if (values is! List) continue;
          for (final value in values.whereType<Map>()) {
            final item = Map<String, dynamic>.from(value);
            final source = item['source'];
            if (source is! Map) continue;
            rows.add({
              'source': source,
              'title': item['title'],
              'human_type': source['kind'] == 'commerce_order'
                  ? 'Commande annulée'
                  : 'Séance passée',
              'relation': (item['outcome'] is Map)
                  ? (item['outcome'] as Map)['label']
                  : 'Historique',
              'historical': true,
            });
          }
        }
      }
      final repository = widget.runtime.space;
      if (repository == null) return [];
      if (widget.history) {
        // Only the explicit Space History owner projection has defensible
        // historical dates. Work's completed items are not another History.
        final normalized = query.toLowerCase();
        return _deduplicate(
          rows
              .where(
                (row) =>
                    normalized.isEmpty ||
                    (row['title']?.toString().toLowerCase() ?? '').contains(
                      normalized,
                    ),
              )
              .toList(),
        );
      }
      final source = repository.workSource(actor.space, actor.perspective);
      final state = await repository.readSource(source);
      if (state.invalidated) return [];
      final cached = await store.readProjection(
        SpaceProjectionKind.work.wireValue,
        resourceKey: SpaceSyncKeys.resourceKey(
          actor.space.id,
          perspective: actor.perspective,
        ),
      );
      final sections = cached?.payload['sections'];
      if (sections is Map) {
        for (final entry in sections.entries) {
          if (widget.history && entry.key != 'completed') continue;
          final section = entry.value;
          if (section is! Map || section['items'] is! List) continue;
          for (final value in section['items'] as List) {
            if (value is! Map) continue;
            final item = Map<String, dynamic>.from(value);
            final owner = item['source'];
            if (owner is! Map) continue;
            if (widget.history) {
              if (owner['kind'] != 'occurrence' ||
                  item['state'] != 'completed') {
                continue;
              }
            }
            rows.add({
              'source': owner,
              'title': item['title'],
              'human_type': item['kind'] ?? 'Activité',
              'relation': 'Données synchronisées',
              'historical': widget.history,
            });
          }
        }
      }
      if (!widget.history && actor.perspective.isAll) {
        final source = repository.relationshipsSource(actor.space);
        final status = await repository.readSource(source);
        if (!status.invalidated) {
          final cached = await store.readProjection(
            SpaceProjectionKind.relationships.wireValue,
            resourceKey: SpaceSyncKeys.resourceKey(actor.space.id),
          );
          final sections = cached?.payload['sections'];
          if (sections is Map) {
            for (final section in sections.values) {
              if (section is! Map || section['items'] is! List) continue;
              for (final value in section['items'] as List) {
                if (value is! Map) continue;
                final item = Map<String, dynamic>.from(value);
                final profile = item['profile'];
                final label = profile is Map ? profile['name'] : null;
                final id = item['id']?.toString();
                if (id == null) continue;
                rows.add({
                  'source': {'kind': item['kind'], 'id': id},
                  'title':
                      label ??
                      item['name'] ??
                      item['label'] ??
                      item['owner_identity'],
                  'human_type': item['relation_type'] ?? 'Relation',
                  'relation': item['relation_type'] ?? 'Relation',
                  'historical': false,
                });
              }
            }
          }
        }
      }
    }
    if (!widget.history && query.isEmpty) return [];
    final normalized = query.toLowerCase();
    final filtered = rows.where((row) {
      final text = (row['search_text'] ?? row['title'] ?? '')
          .toString()
          .toLowerCase();
      return normalized.isEmpty || text.contains(normalized);
    });
    return _deduplicate(filtered.toList());
  }

  List<Map<String, dynamic>> _deduplicate(List<Map<String, dynamic>> rows) {
    final seen = <String>{};
    return rows.where((row) {
      final source = row['source'];
      if (source is! Map) return false;
      final key =
          '${source['kind']}:${source['id']}:'
          '${row['relation'] ?? ''}';
      return seen.add(key);
    }).toList();
  }

  Future<String?> _cachedSpaceName() async {
    final actor = widget.spaceActor;
    final repository = widget.runtime.space;
    if (actor == null || repository == null || !_actorValid) return null;
    try {
      for (final item in await repository.readInventory()) {
        if (item.identity == actor.space && item.name.trim().isNotEmpty) {
          return item.name.trim();
        }
      }
    } on Object {
      // The optional presentation label must not delay or prevent retrieval.
    }
    return null;
  }

  Future<void> _submit({bool more = false}) async {
    _searchCoordinator.invalidate();
    if (!_actorValid) return;
    if (_editingSearch && mounted) {
      setState(() => _editingSearch = false);
    }
    if (widget.history &&
        _isSpace &&
        _startDate != null &&
        _endDate != null &&
        _startDate!.isAfter(_endDate!)) {
      _version++;
      if (mounted) {
        setState(() {
          _invalidPeriod = true;
          _remote = [];
          _local = [];
          _selected = null;
          _more = false;
          _loading = false;
        });
      }
      return;
    }
    _invalidPeriod = false;
    final query = _query.text.trim();
    final runtime = widget.runtime;
    final session = runtime.session;
    final version = ++_version;
    if (!more) {
      final local = await _cachedRows(query);
      final name = _spaceName ?? await _cachedSpaceName();
      if (!mounted || version != _version || !_actorValid) return;
      setState(() {
        _spaceName = name;
        _local = local;
        _remote = [];
        _ownerResultsKnown = false;
        _offset = 0;
        _more = false;
        _failed = false;
        _unavailableSources = [];
        _limitedSources = [];
        _revoked = false;
        _selected = null;
      });
    }
    if (query.isEmpty && !widget.history) {
      if (mounted && version == _version) {
        setState(() => _loading = false);
      }
      return;
    }
    final api = widget.runtime.api;
    if (api == null) {
      if (mounted && version == _version) {
        setState(() {
          _failed = true;
          _loading = false;
        });
      }
      return;
    }
    final nextOffset = more ? _offset : 0;
    setState(() => _loading = true);
    try {
      final response = !_isSpace && session != null
          ? await api.getForSession(
              _path(query, nextOffset),
              expectedSession: session,
            )
          : await api.get(
              _path(query, nextOffset),
              expectedProfileId:
                  runtime.session?.profileId ?? runtime.store?.profileId,
            );
      if (!mounted || version != _version || !_actorValid) return;
      if (!_isSpace &&
          session != null &&
          (!identical(runtime, widget.runtime) ||
              !session.sameLineage(await runtime.tokens.readSession()))) {
        if (mounted &&
            version == _version &&
            identical(runtime, widget.runtime)) {
          _invalidatePersonalResult();
        }
        return;
      }
      if (!mounted || version != _version || !_actorValid) return;
      final json = response.jsonObject();
      final payload = _isSpace ? json : json['data'];
      if (payload is! Map) throw const FormatException('Invalid retrieval');
      String? ownerSpaceName;
      if (_isSpace) {
        final actor = payload['actor_context'];
        if (actor is! Map ||
            actor['kind'] != 'space' ||
            actor['id'] != widget.spaceActor!.space.id) {
          throw const FormatException('Unexpected Space actor context');
        }
        final name = actor['name'];
        if (name is String && name.trim().isNotEmpty) {
          ownerSpaceName = name.trim();
        }
      }
      final list = payload['items'];
      final page = payload['page'];
      if (list is! List || page is! Map) {
        throw const FormatException('Invalid owner projection');
      }
      final items = list
          .whereType<Map>()
          .map((value) => Map<String, dynamic>.from(value))
          .toList();
      if (!_isSpace && items.any(_isObjective)) {
        final actor = payload['actor_context'];
        if (session == null ||
            actor is! Map ||
            actor['kind'] != 'profile' ||
            items
                .where(_isObjective)
                .any((row) => _personalObjectivePath(row) == null)) {
          throw const FormatException(
            'Invalid personal objective search result',
          );
        }
      }
      final coverage = payload['coverage'];
      final unavailable =
          coverage is Map && coverage['unavailable_sources'] is List
          ? (coverage['unavailable_sources'] as List)
                .map((item) => item.toString())
                .toList()
          : <String>[];
      final limited = coverage is Map && coverage['limited_sources'] is List
          ? (coverage['limited_sources'] as List)
                .map((item) => item.toString())
                .toList()
          : <String>[];
      final historyOwners = coverage is Map && coverage['owners'] is List
          ? (coverage['owners'] as List)
                .whereType<String>()
                .where(const {'occurrence', 'commerce_order'}.contains)
                .toSet()
          : <String>{};
      final historyCoverageMessage =
          coverage is Map && coverage['message'] is String
          ? coverage['message'] as String
          : null;
      final filterRemoved =
          widget.history &&
          _isSpace &&
          _historyKind != 'all' &&
          !historyOwners.contains(_historyKind);
      if (!mounted || !_actorValid || version != _version) return;
      final store = widget.runtime.store;
      if (widget.history && _isSpace && store != null) {
        final actor = widget.spaceActor!;
        if (!more ||
            filterRemoved ||
            _historyOwners.difference(historyOwners).isNotEmpty) {
          final previous = await store.readProjections('space.history');
          for (final page in previous) {
            if (page.resourceKey.startsWith(_spaceCachePrefix(actor))) {
              await store.deleteProjection(
                'space.history',
                resourceKey: page.resourceKey,
              );
            }
          }
        }
        await store.putProjection(
          kind: 'space.history',
          resourceKey: _spaceCacheKey(actor, query, nextOffset),
          schemaVersion: 1,
          payload: Map<String, dynamic>.from(payload),
        );
      }
      if (!mounted || !_actorValid || version != _version) return;
      if (filterRemoved) {
        setState(() {
          _historyKind = 'all';
          _historyOwners = historyOwners;
          _historyCoverageMessage = historyCoverageMessage;
          _local = [];
          _remote = [];
          _ownerResultsKnown = false;
          _selected = null;
        });
        unawaited(_submit());
        return;
      }
      setState(() {
        if (widget.history && _isSpace) {
          _historyOwners = historyOwners;
          _historyCoverageMessage = historyCoverageMessage;
        }
        if (ownerSpaceName != null) _spaceName = ownerSpaceName;
        _remote = _deduplicate(more ? [..._remote, ...items] : items);
        // Partial owner coverage with no rows cannot erase a useful known
        // local result. A complete empty response can show a true empty state.
        _ownerResultsKnown = unavailable.isEmpty || _remote.isNotEmpty;
        // Full owner refresh supersedes local snippets. Partial owner
        // failures leave device data intact but do not reassert its authority.
        // It can be retrieved again only under the active actor's local scope.
        if (unavailable.isEmpty) _local = [];
        _offset = nextOffset + items.length;
        _more = page['has_more'] == true && items.isNotEmpty;
        _failed = false;
        _unavailableSources = unavailable;
        _limitedSources = limited;
      });
    } on MakoloApiError catch (error) {
      if (!mounted || version != _version) return;
      final denied = {401, 403, 404}.contains(error.statusCode);
      if (denied && _isSpace) {
        final store = widget.runtime.store;
        if (store != null) {
          final cached = await store.readProjections('space.history');
          for (final page in cached) {
            if (page.resourceKey.startsWith(
              _spaceCachePrefix(widget.spaceActor!),
            )) {
              await store.deleteProjection(
                'space.history',
                resourceKey: page.resourceKey,
              );
            }
          }
          final actor = widget.spaceActor!;
          await store.deleteProjection(
            SpaceProjectionKind.work.wireValue,
            resourceKey: SpaceSyncKeys.resourceKey(
              actor.space.id,
              perspective: actor.perspective,
            ),
          );
          await store.deleteProjection(
            SpaceProjectionKind.relationships.wireValue,
            resourceKey: SpaceSyncKeys.resourceKey(actor.space.id),
          );
        }
      }
      if (!mounted || !_actorValid || version != _version) return;
      setState(() {
        _failed = true;
        if (denied) {
          _unavailableSources = [];
          _limitedSources = [];
          _historyOwners = {};
          _historyCoverageMessage = null;
          _historyKind = 'all';
          _revoked = true;
          _ownerResultsKnown = false;
          _local = [];
          _remote = [];
        }
      });
    } on MakoloRequestCancelled {
      if (mounted &&
          version == _version &&
          !_isSpace &&
          identical(runtime, widget.runtime)) {
        _invalidatePersonalResult();
      }
    } on Object {
      if (mounted && version == _version) setState(() => _failed = true);
    } finally {
      if (mounted && version == _version) setState(() => _loading = false);
    }
  }

  static const _spaceKinds = <String>{
    'activity',
    'occurrence',
    'commerce_order',
    'team_member',
    'group',
    'crm_contact',
    'audience',
    'partner',
  };

  void _invalidatePersonalResult() {
    _searchCoordinator.invalidate();
    setState(() {
      _version++;
      _revoked = true;
      _local = [];
      _remote = [];
      _ownerResultsKnown = false;
      _selected = null;
      _loading = false;
      _more = false;
    });
  }

  static bool _isObjective(Map<String, dynamic> item) {
    final source = item['source'];
    return source is Map &&
        const {'dossier', 'project'}.contains(source['kind']);
  }

  // These are canonical personal owner depths, not arbitrary destination URLs.
  static String? _personalObjectivePath(Map<String, dynamic> item) {
    if (!_isObjective(item)) return null;
    final source = item['source'] as Map;
    final id = source['id'];
    final kind = source['kind'];
    if (id is! String ||
        !RegExp(
          r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
        ).hasMatch(id)) {
      return null;
    }
    final segment = kind == 'dossier' ? 'dossiers' : 'projects';
    final destination = kind == 'dossier'
        ? '/objectives/$id/'
        : '/objectives/projects/$id/';
    if (item['destination'] != destination ||
        item['owner_api'] != '/api/v1/objectives/$segment/$id/') {
      return null;
    }
    return '/$segment/$id';
  }

  bool _canOpen(Map<String, dynamic> item) {
    final source = item['source'];
    if (source is! Map || source['id'] == null) return false;
    final kind = source['kind']?.toString();
    if (_isSpace) return _spaceKinds.contains(kind);
    if (_isObjective(item)) {
      return !widget.history &&
          _ownerResultsKnown &&
          _remote.contains(item) &&
          widget.runtime.session != null &&
          _personalObjectivePath(item) != null;
    }
    return {
      'journey',
      'access',
      'personal_asset',
      'proof',
      'credential',
      'group',
      'commerce_order',
    }.contains(kind);
  }

  Future<void> _open(Map<String, dynamic> item) async {
    if (!_actorValid || _revoked || !_canOpen(item)) return;
    if (!_isSpace && _isObjective(item)) {
      final runtime = widget.runtime;
      final session = runtime.session;
      final version = _version;
      final path = _personalObjectivePath(item);
      if (session == null || path == null) return;
      final active = await runtime.tokens.readSession().catchError(
        (Object _) => null,
      );
      if (!mounted ||
          !identical(runtime, widget.runtime) ||
          version != _version ||
          !_actorValid ||
          !_canOpen(item)) {
        return;
      }
      if (!session.sameLineage(active)) {
        _invalidatePersonalResult();
        return;
      }
      if (!mounted) return;
      await context.push(path);
      return;
    }
    final source = item['source'] as Map;
    final id = Uri.encodeComponent(source['id'].toString());
    final kind = source['kind'].toString();
    if (_isSpace) {
      context.push(
        '/space/${Uri.encodeComponent(widget.spaceActor!.space.slug)}'
        '/retrieval/${Uri.encodeComponent(kind)}/$id',
      );
    } else {
      final path = switch (kind) {
        'journey' => '/journeys/$id',
        'access' => '/accesses/$id',
        'personal_asset' => '/me/resources/documents/$id',
        'proof' => '/me/resources/proofs/$id',
        'credential' => '/me/resources/titles/$id',
        'group' => '/groups/$id',
        'commerce_order' => '/me/orders/$id',
        _ => null,
      };
      if (path != null) context.push(path);
    }
  }

  String _groupLabel(Map<String, dynamic> row) {
    final outcome = row['outcome'];
    if (widget.history && outcome is Map && outcome['label'] is String) {
      return outcome['label'] as String;
    }
    final label = row['human_type']?.toString();
    return label == null || label.isEmpty ? 'Autres résultats' : label;
  }

  @override
  Widget build(BuildContext context) {
    final rows = _ownerResultsKnown ? _remote : _local;
    final grouped = <String, List<int>>{};
    for (var i = 0; i < rows.length; i++) {
      grouped.putIfAbsent(_groupLabel(rows[i]), () => []).add(i);
    }
    final viewport = MediaQuery.sizeOf(context);
    final large =
        viewport.width >= 900 &&
        MediaQuery.textScalerOf(context).scale(16) < 25.6;
    final selected = _selected != null && _selected! < rows.length
        ? rows[_selected!]
        : null;
    return Scaffold(
      appBar: AppBar(
        title: Text(
          _isSpace && _actorValid && !_revoked && _spaceName != null
              ? '$_title · $_spaceName'
              : _title,
        ),
      ),
      body: !_actorValid || _revoked
          ? Center(
              child: Text(
                _isSpace
                    ? 'Ce contexte n’est plus autorisé. Retournez à votre Espace.'
                    : 'Ce contexte n’est plus autorisé. Retournez à votre profil.',
              ),
            )
          : Row(
              children: [
                Expanded(
                  flex: 3,
                  child: ListView(
                    key: PageStorageKey(
                      'retrieval-${widget.runtime.session?.profileId ?? "personal"}'
                      '-${widget.spaceActor?.space.id ?? "profile"}'
                      '-${widget.spaceActor?.perspective.id ?? "all"}'
                      '-${widget.history}',
                    ),
                    padding: const EdgeInsets.all(20),
                    children: [
                      TextField(
                        controller: _query,
                        maxLength: 120,
                        textInputAction: TextInputAction.search,
                        onChanged: (_) {
                          // Keep the last results identifiable until the new
                          // query can present a local or owner-backed answer.
                          _version++;
                          setState(() {
                            _editingSearch = true;
                            _loading = false;
                            _failed = false;
                            _selected = null;
                          });
                          _searchCoordinator.changed();
                        },
                        decoration: InputDecoration(
                          counterText: '',
                          labelText: widget.history
                              ? 'Rechercher dans le passé'
                              : 'Retrouver une réalité connue',
                          suffixIcon: MakoloIconActionButton(
                            tooltip: 'Lancer la recherche',
                            icon: Icons.search,
                            onPressed: _loading && !_editingSearch
                                ? null
                                : () => _submit(),
                            phase: _loading && !_editingSearch
                                ? MakoloActionPhase.processing
                                : _failed
                                ? MakoloActionPhase.failed
                                : MakoloActionPhase.available,
                          ),
                        ),
                        onSubmitted: (_) => _submit(),
                      ),
                      if (_invalidPeriod)
                        const Text(
                          'La date de début doit précéder la date de fin.',
                        ),
                      if (_failed && rows.isEmpty)
                        const Text('Recherche momentanément indisponible.'),
                      if (_loading && rows.isNotEmpty)
                        const LinearProgressIndicator(),
                      if (_editingSearch && rows.isNotEmpty)
                        Padding(
                          padding: const EdgeInsets.symmetric(vertical: 6),
                          child: Row(
                            children: [
                              const Icon(Icons.history_rounded, size: 16),
                              const SizedBox(width: 6),
                              Text(
                                'Résultats précédents',
                                style: Theme.of(context).textTheme.labelSmall,
                              ),
                            ],
                          ),
                        ),
                      if (_loading && rows.isEmpty)
                        const MakoloSkeleton(lines: 3),
                      if (_unavailableSources.isNotEmpty)
                        const Text(
                          'Certaines sources sont momentanément indisponibles. Les résultats déjà connus restent consultables.',
                        ),
                      if (_limitedSources.isNotEmpty)
                        const Text(
                          'D’autres résultats peuvent être disponibles dans les recherches détaillées.',
                        ),
                      if (widget.history && _isSpace) ...[
                        const SizedBox(height: 12),
                        if (_historyCoverageMessage != null)
                          Text(_historyCoverageMessage!),
                        DropdownButtonFormField<String>(
                          key: ValueKey(
                            'history-kind:$_historyKind:${_historyOwners.join(",")}',
                          ),
                          initialValue: _historyKind,
                          isExpanded: true,
                          decoration: const InputDecoration(
                            labelText: 'Type de résultat',
                          ),
                          items: [
                            const DropdownMenuItem(
                              value: 'all',
                              child: Text('Tout'),
                            ),
                            if (_historyOwners.contains('occurrence'))
                              const DropdownMenuItem(
                                value: 'occurrence',
                                child: Text('Séances passées'),
                              ),
                            if (_historyOwners.contains('commerce_order'))
                              const DropdownMenuItem(
                                value: 'commerce_order',
                                child: Text('Commandes annulées'),
                              ),
                          ],
                          onChanged: (value) {
                            if (value == null) return;
                            setState(() => _historyKind = value);
                            unawaited(_submit());
                          },
                        ),
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 8,
                          runSpacing: 8,
                          children: [
                            MakoloActionButton(
                              onPressed: () async {
                                final date = await showDatePicker(
                                  context: context,
                                  initialDate: _startDate ?? DateTime.now(),
                                  firstDate: DateTime(2000),
                                  lastDate: DateTime.now(),
                                );
                                if (!mounted || date == null) return;
                                setState(() => _startDate = date);
                                unawaited(_submit());
                              },
                              label: _startDate == null
                                  ? 'Depuis'
                                  : 'Depuis ${_dateString(_startDate!)}',
                              appearance: MakoloActionAppearance.secondary,
                            ),
                            MakoloActionButton(
                              onPressed: () async {
                                final date = await showDatePicker(
                                  context: context,
                                  initialDate: _endDate ?? DateTime.now(),
                                  firstDate: DateTime(2000),
                                  lastDate: DateTime.now(),
                                );
                                if (!mounted || date == null) return;
                                setState(() => _endDate = date);
                                unawaited(_submit());
                              },
                              label: _endDate == null
                                  ? 'Jusqu’au'
                                  : 'Jusqu’au ${_dateString(_endDate!)}',
                              appearance: MakoloActionAppearance.secondary,
                            ),
                            if (_startDate != null || _endDate != null)
                              MakoloActionButton(
                                onPressed: () {
                                  setState(() {
                                    _startDate = null;
                                    _endDate = null;
                                  });
                                  unawaited(_submit());
                                },
                                label: 'Effacer la période',
                                appearance: MakoloActionAppearance.quiet,
                              ),
                          ],
                        ),
                      ],
                      const SizedBox(height: 12),
                      if (rows.isEmpty &&
                          !_loading &&
                          !_failed &&
                          !_editingSearch)
                        Text(
                          _query.text.trim().isEmpty && !widget.history
                              ? 'Saisissez ce que vous souhaitez retrouver.'
                              : 'Aucun résultat visible dans ce contexte.',
                        ),
                      for (final group in grouped.entries) ...[
                        const SizedBox(height: 12),
                        Semantics(
                          header: true,
                          child: Text(
                            group.key,
                            style: Theme.of(context).textTheme.titleMedium,
                          ),
                        ),
                        for (final index in group.value)
                          ListTile(
                            key: ValueKey('retrieval-$index'),
                            leading: Icon(
                              _retrievalIcon(_rowKind(rows[index])),
                              color: Theme.of(context).colorScheme.primary,
                            ),
                            title: Text(
                              rows[index]['title']?.toString() ?? 'Élément',
                            ),
                            subtitle: Text(
                              [
                                rows[index]['human_type']?.toString() ?? 'Réel',
                                rows[index]['relation']?.toString() ?? '',
                                if (rows[index]['historical'] == true)
                                  'Historique',
                              ].where((label) => label.isNotEmpty).join(' · '),
                            ),
                            trailing: _canOpen(rows[index])
                                ? const Icon(Icons.chevron_right)
                                : null,
                            onTap: large
                                ? () => setState(() => _selected = index)
                                : _canOpen(rows[index])
                                ? () => _open(rows[index])
                                : null,
                          ),
                      ],
                      if (_more && !_editingSearch)
                        MakoloActionButton(
                          label: 'Afficher la suite',
                          onPressed: _loading
                              ? null
                              : () => _submit(more: true),
                          icon: Icons.expand_more_rounded,
                          phase: _loading
                              ? MakoloActionPhase.processing
                              : MakoloActionPhase.available,
                        ),
                    ],
                  ),
                ),
                if (large && selected != null) ...[
                  const VerticalDivider(width: 1),
                  Expanded(
                    flex: 2,
                    child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            selected['title']?.toString() ?? 'Élément',
                            style: Theme.of(context).textTheme.titleLarge,
                          ),
                          const SizedBox(height: 12),
                          Text(selected['relation']?.toString() ?? ''),
                          if (_canOpen(selected))
                            MakoloActionButton(
                              label: 'Voir les détails',
                              appearance: MakoloActionAppearance.quiet,
                              onPressed: () => _open(selected),
                            ),
                        ],
                      ),
                    ),
                  ),
                ],
              ],
            ),
    );
  }

  String? _rowKind(Map<String, dynamic> row) {
    final explicit = row['kind']?.toString();
    if (explicit != null && explicit.isNotEmpty) return explicit;
    final source = row['source'];
    if (source is Map) return source['kind']?.toString();
    return null;
  }

  IconData _retrievalIcon(String? kind) {
    return switch (kind) {
      'journey' => Icons.timeline_outlined,
      'dossier' => Icons.folder_open_outlined,
      'project' => Icons.account_tree_outlined,
      'access' => Icons.badge_outlined,
      'personal_asset' || 'document' => Icons.folder_outlined,
      'proof' => Icons.verified_outlined,
      'credential' => Icons.workspace_premium_outlined,
      'group' || 'team' => Icons.group_outlined,
      'commerce_order' || 'order' => Icons.shopping_bag_outlined,
      'activity' || 'occurrence' => Icons.event_outlined,
      'space' => Icons.business_outlined,
      _ => Icons.search_rounded,
    };
  }
}
