import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../data/local/profile_store.dart';
import '../../design/action_controls.dart';
import '../../network/api_error.dart';
import '../../sync/owner_source_state.dart';
import 'journey_artifact_repository.dart';
import '../../presentation/fields/contextual_loaded_search.dart';

/// Readable continuation of applicant Space Journeys, never provider cases.
class SpaceBeneficiaryJourneysScreen extends StatefulWidget {
  const SpaceBeneficiaryJourneysScreen({
    super.key,
    required this.runtime,
    required this.space,
  });

  final AppRuntime runtime;
  final SpaceActorIdentity space;

  @override
  State<SpaceBeneficiaryJourneysScreen> createState() =>
      _SpaceBeneficiaryJourneysScreenState();
}

class _SpaceBeneficiaryJourneysScreenState
    extends State<SpaceBeneficiaryJourneysScreen> {
  late SpaceBeneficiaryJourneyListRepository _repository;
  bool _refreshing = false;
  bool _loadingMore = false;
  bool _denied = false;
  bool _unverified = true;
  String? _message;
  int _epoch = 0;
  final LoadedContextSearch _search = LoadedContextSearch();
  final ScrollController _scroll = ScrollController();
  bool _wasSearchActive = false;
  double? _beforeSearchOffset;

  bool get _actorValid {
    final active = widget.runtime.actorContext?.value;
    return active is SpaceActorContext && active.space == widget.space;
  }

  @override
  void initState() {
    super.initState();
    _repository = SpaceBeneficiaryJourneyListRepository(
      database: widget.runtime.database!,
      store: widget.runtime.store!,
      profileId: widget.runtime.session!.profileId!,
      sync: widget.runtime.sync,
    );
    widget.runtime.actorContext?.addListener(_changed);
    _search.addListener(_searchChanged);
    unawaited(_refresh());
  }

  void _searchChanged() {
    if (!mounted) return;
    if (!_wasSearchActive && _search.active && _scroll.hasClients) {
      _beforeSearchOffset = _scroll.offset;
    } else if (_wasSearchActive && !_search.active) {
      final previous = _beforeSearchOffset;
      _beforeSearchOffset = null;
      if (previous != null) {
        final epoch = _epoch;
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted &&
              epoch == _epoch &&
              _actorValid &&
              !_search.active &&
              _scroll.hasClients) {
            _scroll.jumpTo(
              previous.clamp(0.0, _scroll.position.maxScrollExtent).toDouble(),
            );
          }
        });
      }
    }
    _wasSearchActive = _search.active;
    setState(() {});
  }

  void _changed() {
    if (!mounted) return;
    _epoch++;
    _wasSearchActive = false;
    _beforeSearchOffset = null;
    _search.clear();
    setState(() {
      _denied = !_actorValid;
      _unverified = true;
      _refreshing = false;
      _loadingMore = false;
      _message = null;
    });
    if (_actorValid) unawaited(_refresh());
  }

  @override
  void dispose() {
    _epoch++;
    _search.removeListener(_searchChanged);
    _search.dispose();
    _scroll.dispose();
    widget.runtime.actorContext?.removeListener(_changed);
    super.dispose();
  }

  Future<void> _refresh() async {
    if (_refreshing || _loadingMore || !_actorValid) return;
    final epoch = ++_epoch;
    final space = widget.space;
    setState(() {
      _refreshing = true;
      _message = null;
    });
    try {
      await _repository.refresh(space);
      // SyncEngine records owner errors even when a refresh does not throw.
      final source = await readOwnerSourceState(
        database: _repository.database,
        profileId: _repository.profileId,
        sourceKey: _repository.sourceFor(space).sourceKey,
      );
      if (mounted && epoch == _epoch && _actorValid) {
        setState(() {
          _denied =
              source.invalidated &&
              const {
                'permission_denied',
                'not_found',
              }.contains(source.lastErrorCode);
          _unverified =
              source.lastErrorCode != null || source.lastSuccessAt == null;
        });
      }
    } on MakoloApiError catch (error) {
      if (!mounted || epoch != _epoch) return;
      if (const {401, 403, 404}.contains(error.statusCode)) {
        await _repository.store.deleteProjection(
          SpaceBeneficiaryJourneyListRepository.projectionKind,
          resourceKey: widget.space.id,
        );
        if (mounted && epoch == _epoch) setState(() => _denied = true);
      } else {
        setState(() => _unverified = true);
      }
      // A transport failure must not erase the previously acquired list.
      // The empty/no-list state below communicates when nothing can be read.
    } on Object {
      // A background refresh has no user-initiated mutation to report.
      if (mounted && epoch == _epoch) setState(() => _unverified = true);
    } finally {
      if (mounted && epoch == _epoch) setState(() => _refreshing = false);
    }
  }

  Future<void> _more() async {
    if (_loadingMore || !_actorValid || _denied || _refreshing) return;
    final epoch = _epoch;
    final space = widget.space;
    final repository = _repository;
    setState(() => _loadingMore = true);
    try {
      final previous = await repository.store.readProjection(
        SpaceBeneficiaryJourneyListRepository.projectionKind,
        resourceKey: space.id,
      );
      if (!mounted || epoch != _epoch || !_actorValid) return;
      final offset = previous?.payload['next_offset'];
      if (offset is! int || offset < 1) return;
      final response = await widget.runtime.api!.get(
        'api/v1/organizations/workspaces/${Uri.encodeComponent(space.slug)}/beneficiary/journeys/?offset=$offset',
      );
      if (!mounted || epoch != _epoch || !_actorValid) return;
      final page = response.jsonObject();
      final scope = page['space'];
      if (scope is! Map ||
          scope['id'] != space.id ||
          scope['slug'] != space.slug ||
          page['journeys'] is! List ||
          !_actorValid) {
        throw const FormatException('Mismatched Space continuation page');
      }
      final seen = <String>{};
      final combined = <Map<String, dynamic>>[];
      for (final source in [previous?.payload['journeys'], page['journeys']]) {
        if (source is! List) continue;
        for (final value in source) {
          if (value is! Map) continue;
          final row = Map<String, dynamic>.from(value);
          final id = row['id'];
          if (id is String && seen.add(id)) combined.add(row);
        }
      }
      final next = <String, dynamic>{
        ...?previous?.payload,
        'journeys': combined,
        'has_more': page['has_more'] == true,
        'next_offset': page['next_offset'],
      };
      await repository.store.putProjection(
        kind: SpaceBeneficiaryJourneyListRepository.projectionKind,
        resourceKey: space.id,
        schemaVersion: 1,
        payload: next,
      );
    } on MakoloApiError catch (error) {
      if (!mounted || epoch != _epoch) return;
      if (error.statusCode == 401 ||
          error.statusCode == 403 ||
          error.statusCode == 404) {
        await repository.store.deleteProjection(
          SpaceBeneficiaryJourneyListRepository.projectionKind,
          resourceKey: space.id,
        );
        if (mounted && epoch == _epoch) setState(() => _denied = true);
      } else if (mounted) {
        setState(
          () => _message =
              'Les demandes suivantes sont momentanément indisponibles.',
        );
      }
    } on Object {
      if (mounted && epoch == _epoch) {
        setState(
          () => _message = 'Les demandes suivantes n’ont pas été récupérées.',
        );
      }
    } finally {
      if (mounted && epoch == _epoch) setState(() => _loadingMore = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: const Text('Demandes de cet Espace'),
      actions: [
        IconButton(
          tooltip: 'Actualiser',
          onPressed: !_actorValid || _refreshing || _loadingMore
              ? null
              : _refresh,
          icon: const Icon(Icons.refresh_rounded),
        ),
      ],
    ),
    body: !_actorValid || _denied
        ? const Center(
            child: Text(
              'Les demandes ne sont pas accessibles pour cet Espace.',
            ),
          )
        : StreamBuilder<StoredProjection?>(
            stream: _repository.watch(widget.space),
            builder: (context, snapshot) {
              final raw = snapshot.data?.payload['journeys'];
              final journeys = raw is List
                  ? raw.whereType<Map>().toList(growable: false)
                  : <Map>[];
              final filtered = journeys
                  .where(
                    (item) => _search.matches(
                      item['title'] is String ? item['title'] as String : '',
                      [
                        item['objective'] is String
                            ? item['objective'] as String
                            : null,
                      ],
                    ),
                  )
                  .toList(growable: false);
              return ListView(
                key: PageStorageKey<Object>((
                  "space-beneficiary",
                  widget.runtime.session?.profileId,
                  widget.space.id,
                )),
                controller: _scroll,
                padding: const EdgeInsets.all(20),
                children: [
                  if (_refreshing) const LinearProgressIndicator(),
                  if (_message != null) Text(_message!),
                  if (snapshot.data == null && !_refreshing)
                    const Text('Connectez-vous pour retrouver les demandes.'),
                  if (snapshot.data != null && journeys.isEmpty)
                    Text(
                      _unverified
                          ? 'Les demandes restent à vérifier.'
                          : 'Cet Espace n’a pas encore de demande Services.',
                    ),
                  if (journeys.isNotEmpty)
                    LoadedContextSearchBar(
                      criteria: _search,
                      surfaceKey: 'space-beneficiary',
                    ),
                  if (journeys.isNotEmpty && _search.active)
                    Text(
                      loadedContextSearchSummary(
                        filtered.length,
                        complete:
                            snapshot.data?.payload['has_more'] == false &&
                            !_unverified,
                      ),
                    ),
                  for (final journey in filtered)
                    Card(
                      child: ListTile(
                        title: Text(journey['title']?.toString() ?? 'Demande'),
                        subtitle: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            if (journey['objective'] is String)
                              Text(journey['objective'] as String),
                            Text(journey['status']?.toString() ?? ''),
                          ],
                        ),
                        trailing: const Icon(Icons.chevron_right_rounded),
                        onTap: () {
                          final id = journey['id'];
                          if (id is String && id.isNotEmpty) {
                            context.push(
                              '/space/${Uri.encodeComponent(widget.space.slug)}/beneficiary/journeys/$id',
                            );
                          }
                        },
                      ),
                    ),
                  if (snapshot.data?.payload['has_more'] == true)
                    Padding(
                      padding: const EdgeInsets.only(top: 16),
                      child: MakoloActionButton(
                        label: 'Afficher plus de demandes',
                        icon: Icons.expand_more_rounded,
                        busy: _loadingMore,
                        onPressed: _loadingMore || _refreshing ? null : _more,
                      ),
                    ),
                ],
              );
            },
          ),
  );
}
