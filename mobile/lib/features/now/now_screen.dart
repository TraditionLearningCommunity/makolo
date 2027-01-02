import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../data/local/profile_store.dart';
import '../../auth/token_store.dart';
import '../../app/runtime/actor_context.dart';
import '../../app/runtime/actor_context_controller.dart';
import '../../app/sync_lifecycle.dart';
import '../../network/makolo_api_client.dart';
import '../../network/api_error.dart';
import '../../design/action_controls.dart';
import '../../design/behavior_states.dart';
import '../../design/makolo_components.dart';
import '../../design/makolo_theme.dart';
import '../../design/presentation_layout.dart';
import '../../design/presentation_media.dart';
import '../../design/surface_states.dart';
import '../../navigation/deep_link_resolver.dart';
import '../../navigation/destination.dart';
import '../../navigation/refresh_boundary.dart';
import '../../presentation/contracts/now_presentation.dart';
export '../../presentation/contracts/now_presentation.dart'
    show NowTopology, topologyFor;
import '../../repositories/personal_repository.dart';
import '../../sync/freshness.dart';
import '../../sync/projection_contract.dart';
import '../../sync/sync_engine.dart';
import '../../sync/sync_source.dart';
import '../../sync/owner_source_state.dart';
import '../../sync/sync_status.dart';
import 'now_selector.dart';
import '../../presentation/fields/contextual_loaded_search.dart';
import '../../presentation/search/progressive_search_coordinator.dart';
import 'now_media_viewer.dart';
import 'now_inline_media_preview.dart';
import 'now_action_controller.dart';
import 'now_display_labels.dart';

class NowScreen extends StatefulWidget {
  const NowScreen({
    super.key,
    required this.repository,
    this.now,
    this.api,
    this.profileId,
    this.sync,
    this.actorContext,
    this.tokens,
  });

  final PersonalRepository repository;
  final SyncEngine? sync;
  final ActorContextController? actorContext;
  final TokenStore? tokens;
  final MakoloApiClient? api;
  final String? profileId;
  final DateTime Function()? now;

  @override
  State<NowScreen> createState() => _NowScreenState();

  static String? ownerPathFor(
    StructuredDestination destination, {
    String? actorSpaceId,
  }) {
    if (destination.kind.toLowerCase() == 'space_recognition') {
      return actorSpaceId != null && destination.id == actorSpaceId
          ? '/appuis'
          : null;
    }
    final encoded = StructuredDestination(
      kind: destination.kind,
      id: Uri.encodeComponent(destination.id),
      link: destination.link,
    );
    final resolved = const DeepLinkResolver().resolve(encoded);
    if (resolved != null) return resolved;

    return switch (destination.kind.toLowerCase()) {
      'conversation' => '/conversations/${encoded.id}',
      'payment_obligation' => '/payments/obligations/${encoded.id}',
      _ => null,
    };
  }
}

/// A single, precisely addressed Conversation Point already has its useful
/// textual facts and owner handoff in the field. Do not manufacture a second
/// depth for that case. Legacy links and richer situations keep their focus.
StructuredDestination? nowDirectPointHandoff(
  NowSituationPresentation situation, {
  String? actorSpaceId,
}) {
  final owner = situation.ownerDestination;
  if (owner == null ||
      owner.kind.toLowerCase() != 'conversation' ||
      situation.mediaBindings.isNotEmpty ||
      (situation.mediaRef?.trim().isNotEmpty ?? false) ||
      situation.relations.isNotEmpty ||
      situation.relationMembers.isNotEmpty ||
      situation.makoloPreparation.isNotEmpty) {
    return null;
  }
  final actions = situation.businessActions;
  if (actions.isEmpty) {
    if (situation.responseLabel?.trim().isNotEmpty != true) {
      return null;
    }
  } else {
    if (actions.length != 1 ||
        !actions.single.isPresentationAction ||
        actions.single.interactionDepth != NowInteractionDepth.focused ||
        actions.single.confirmationRequired) {
      return null;
    }
  }
  // Only the canonical point focus accepted by the existing owner resolver
  // is sufficient. A generic legacy Conversation link is not a Point focus.
  final route = NowScreen.ownerPathFor(owner, actorSpaceId: actorSpaceId);
  final uri = route == null ? null : Uri.tryParse(route);
  if (uri == null ||
      uri.pathSegments.length != 2 ||
      uri.pathSegments.first != 'conversations' ||
      uri.pathSegments.last != owner.id ||
      uri.queryParametersAll.length != 1 ||
      uri.queryParametersAll['focus']?.length != 1) {
    return null;
  }
  final point = uri.queryParameters['focus'];
  final uuid = RegExp(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$',
  );
  if (point == null || !uuid.hasMatch(point) || !uuid.hasMatch(owner.id)) {
    return null;
  }
  return owner;
}

/// Continuation facts belong to one observed Now response, never to a
/// globally inferred role or a different Profile.
bool nowContinuationMatchesRoot(
  StoredProjection root,
  Map<String, dynamic> continuation,
) {
  final actor = root.payload['actor'];
  final actorId = actor is Map ? actor['id']?.toString() : null;
  return actorId != null &&
      continuation['actor_id'] == actorId &&
      continuation['base_received_at'] ==
          root.receivedAt.toUtc().toIso8601String() &&
      continuation['items'] is List &&
      continuation['continuation'] is Map;
}

/// A newer transport receipt can reuse already acquired continuation rows
/// only when the owner returns exactly the same root cursor and first-page
/// identities. This is not a license to reuse rows on a changed Now field.
bool nowContinuationCanRebase(
  StoredProjection root,
  Map<String, dynamic> saved,
) {
  final actor = root.payload['actor'];
  final actorId = actor is Map ? actor['id']?.toString() : null;
  final raw = root.payload['items'];
  final cursor = root.payload['continuation'];
  if (actorId == null ||
      saved['actor_id'] != actorId ||
      raw is! List ||
      cursor is! Map ||
      saved['continuation'] is! Map ||
      saved['items'] is! List ||
      saved['root_token'] is! String ||
      saved['first_keys'] is! List ||
      cursor['token'] != saved['root_token']) {
    return false;
  }
  final keys = raw
      .whereType<Map>()
      .map((item) => (item['continuity_identity'] ?? item['id'])?.toString())
      .toList();
  final previous = saved['first_keys'] as List;
  return keys.length == previous.length &&
      List.generate(
        keys.length,
        (index) => keys[index] == previous[index],
      ).every((same) => same);
}

/// One acquisition overlay, shared by personal and Space Now. The root
/// remains the sole authority for the scope; retained pages are bound to
/// its exact receipt. A fresh acquisition starts a fresh traversal.
class NowPagedProjection extends StatefulWidget {
  const NowPagedProjection({
    super.key,
    required this.root,
    required this.store,
    required this.profileId,
    required this.builder,
    this.api,
    this.actorContext,
    this.spaceId,
    this.spacePath,
    this.onRootRefresh,
    this.onOwnerDenied,
    this.onCursorInvalidated,
  });

  final StoredProjection root;
  final ProfileStore store;
  final String? profileId;
  final MakoloApiClient? api;
  final ActorContextController? actorContext;
  final String? spaceId;

  /// Canonical repository endpoint (including perspective).
  final String? spacePath;
  final VoidCallback? onRootRefresh;
  final Future<void> Function(String code)? onOwnerDenied;
  final Future<void> Function()? onCursorInvalidated;
  final Widget Function(
    BuildContext,
    StoredProjection,
    bool,
    bool,
    VoidCallback?,
    VoidCallback?,
  )
  builder;

  @override
  State<NowPagedProjection> createState() => _NowPagedProjectionState();
}

class _NowPagedProjectionState extends State<NowPagedProjection> {
  final _items = <Map<String, dynamic>>[];
  Map<String, dynamic>? _next;
  Map<String, dynamic>? _pageFacts;
  bool _loading = false;
  bool _failed = false;
  bool _restoring = true;
  bool _accessRejected = false;
  bool _cursorRejected = false;
  int _generation = 0;

  String get _kind => widget.spaceId == null
      ? 'personal.now.continuation'
      : 'space.now.continuation';

  String get _resourceKey => widget.root.resourceKey;

  bool get _scopeMatches {
    final profile = widget.profileId;
    if (profile == null) return false;
    final controller = widget.actorContext;
    final actor = controller?.value;
    if (controller != null && controller.profileId != profile) return false;
    return actor == null ||
        (widget.spaceId == null
            ? actor is PersonalActorContext
            : actor is SpaceActorContext && actor.space.id == widget.spaceId);
  }

  bool _matchesPayload(Map<String, dynamic> data) {
    final actor = data['actor'];
    if (actor is! Map) return false;
    final viewer = data['viewer'];
    if (widget.spaceId == null) {
      return actor['id'] == widget.profileId &&
          actor['type'] == 'profile' &&
          viewer is Map &&
          viewer['id'] == widget.profileId &&
          viewer['type'] == 'profile';
    }
    return actor['id'] == widget.spaceId &&
        actor['type'] == 'space' &&
        viewer is Map &&
        viewer['id'] == widget.profileId &&
        viewer['type'] == 'profile' &&
        data['responsibility'] == widget.root.payload['responsibility'];
  }

  bool get _rootScopeMatches {
    final data = widget.root.payload;
    final actor = data['actor'];
    final viewer = data['viewer'];
    if (widget.profileId == null) return true;
    // Older retained snapshots may predate explicit actor/viewer fields.
    // If owner identity is present, a mismatch is never rendered.
    return (actor is! Map ||
            actor['id'] == (widget.spaceId ?? widget.profileId)) &&
        (viewer is! Map || viewer['id'] == widget.profileId);
  }

  bool _sameTraversal(Map<String, dynamic> data) {
    final rootScope = widget.root.payload['coverage_scope'];
    if (rootScope is! Map || rootScope['kind'] != 'owner_traversal') {
      // Legacy pages are still readable, but cannot establish exhaustion.
      return true;
    }
    final pageScope = data['coverage_scope'];
    return pageScope is Map &&
        pageScope['kind'] == 'owner_traversal' &&
        rootScope['started_at'] is String &&
        pageScope['started_at'] == rootScope['started_at'];
  }

  String? _token(Object? raw) {
    if (raw is! Map || raw['state'] != 'more') return null;
    final token = raw['token'];
    return token is String && token.isNotEmpty ? token : null;
  }

  bool get _canLoad =>
      !_restoring &&
      _scopeMatches &&
      widget.api != null &&
      _matchesPayload(widget.root.payload) &&
      _token(_next ?? widget.root.payload['continuation']) != null &&
      (widget.spaceId == null || widget.spacePath != null);

  @override
  void initState() {
    super.initState();
    widget.actorContext?.addListener(_actorChanged);
    unawaited(_restore());
  }

  @override
  void didUpdateWidget(covariant NowPagedProjection oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.actorContext != widget.actorContext) {
      oldWidget.actorContext?.removeListener(_actorChanged);
      widget.actorContext?.addListener(_actorChanged);
    }
    if (oldWidget.root.receivedAt != widget.root.receivedAt ||
        oldWidget.root.resourceKey != widget.root.resourceKey ||
        oldWidget.store != widget.store ||
        oldWidget.profileId != widget.profileId ||
        oldWidget.spaceId != widget.spaceId ||
        oldWidget.spacePath != widget.spacePath ||
        oldWidget.actorContext != widget.actorContext) {
      _reset();
      unawaited(_restore());
    }
  }

  void _reset() {
    _generation++;
    _items.clear();
    _next = null;
    _pageFacts = null;
    _loading = false;
    _failed = false;
    _restoring = true;
    _accessRejected = false;
    _cursorRejected = false;
  }

  void _actorChanged() {
    if (!mounted) return;
    setState(_reset);
    if (_scopeMatches) unawaited(_restore());
  }

  @override
  void dispose() {
    widget.actorContext?.removeListener(_actorChanged);
    _generation++;
    super.dispose();
  }

  Future<void> _restore() async {
    final generation = _generation;
    final root = widget.root;
    try {
      if (!_scopeMatches ||
          !_matchesPayload(root.payload) ||
          _token(root.payload['continuation']) == null) {
        return;
      }
      final local = await widget.store.readProjection(
        _kind,
        resourceKey: _resourceKey,
      );
      if (!mounted ||
          generation != _generation ||
          !_scopeMatches ||
          local == null) {
        return;
      }
      final facts = local.payload;
      if (facts['viewer_id'] != widget.profileId ||
          facts['responsibility'] != root.payload['responsibility'] ||
          !nowContinuationMatchesRoot(root, facts)) {
        return;
      }
      final pageFacts = facts['page_facts'];
      if (pageFacts is! Map ||
          !_sameTraversal(Map<String, dynamic>.from(pageFacts))) {
        return;
      }
      setState(() {
        _items.addAll(
          (facts['items'] as List).whereType<Map>().map(
            (item) => Map<String, dynamic>.from(item),
          ),
        );
        _next = Map<String, dynamic>.from(facts['continuation'] as Map);
        _pageFacts = Map<String, dynamic>.from(pageFacts);
      });
    } on Object {
      // Corrupt overlays do not hide the current authoritative root.
    } finally {
      if (mounted && generation == _generation) {
        setState(() => _restoring = false);
      }
    }
  }

  Future<void> _remember() async {
    final root = widget.root;
    final actor = root.payload['actor'] as Map;
    final cursor = root.payload['continuation'] as Map;
    final raw = root.payload['items'];
    try {
      await widget.store.putProjection(
        kind: _kind,
        resourceKey: _resourceKey,
        schemaVersion: 1,
        payload: {
          'actor_id': actor['id'],
          'viewer_id': widget.profileId,
          'responsibility': root.payload['responsibility'],
          'base_received_at': root.receivedAt.toUtc().toIso8601String(),
          'root_token': cursor['token'],
          'first_keys': raw is List
              ? raw
                    .whereType<Map>()
                    .map(
                      (item) => (item['continuity_identity'] ?? item['id'])
                          ?.toString(),
                    )
                    .toList()
              : const <String>[],
          'items': List<Map<String, dynamic>>.of(_items),
          'continuation': _next,
          'page_facts': _pageFacts,
        },
      );
    } on Object {
      // Visible owner facts remain usable despite storage failure.
    }
  }

  StoredProjection _acquired() {
    final root = widget.root;
    if (_next == null || _pageFacts == null) return root;
    final raw = root.payload['items'];
    final first = raw is List ? raw : const [];
    final facts = _pageFacts!;
    final rows = <String, Map>{};
    for (final item in [...first, ..._items]) {
      if (item is! Map) continue;
      final key = item['continuity_identity'] ?? item['id'];
      if (key is String && key.isNotEmpty) rows[key] = item;
    }
    return StoredProjection(
      kind: root.kind,
      resourceKey: root.resourceKey,
      schemaVersion: root.schemaVersion,
      payload: {
        ...root.payload,
        'items': rows.values.toList(),
        'continuation': _next,
        'coverage_state': facts['coverage_state'],
        if (facts['selection'] != null) 'selection': facts['selection'],
        if (facts['freshness'] != null) 'freshness': facts['freshness'],
        if (facts['terminal'] != null) 'terminal': facts['terminal'],
        if (facts['actor_attention_state'] != null)
          'actor_attention_state': facts['actor_attention_state'],
      },
      receivedAt: root.receivedAt,
      sourceGeneratedAt: root.sourceGeneratedAt,
      sourceUpdatedAt: root.sourceUpdatedAt,
      lastVerifiedOnlineAt: root.lastVerifiedOnlineAt,
      freshUntil: root.freshUntil,
      expiresAt: root.expiresAt,
      freshnessPolicyId: root.freshnessPolicyId,
    );
  }

  Future<void> _load() async {
    if (!_canLoad || _loading || _failed) return;
    final generation = _generation;
    final token = _token(_next ?? widget.root.payload['continuation'])!;
    final path = Uri.parse(widget.spacePath ?? 'api/v1/me/now/');
    final uri = path.replace(
      queryParameters: {...path.queryParameters, 'continuation': token},
    );
    setState(() => _loading = true);
    try {
      final response = await widget.api!.get(
        uri.toString(),
        expectedProfileId: widget.profileId,
      );
      final raw = response.jsonObject();
      final data = widget.spaceId == null
          ? ProjectionEnvelope.parse(
              raw,
              expectedProjection: 'personal.now',
              expectedScope: 'personal',
            ).data
          : raw;
      final items = data['items'];
      final next = data['continuation'];
      if (!_matchesPayload(data) ||
          !_sameTraversal(data) ||
          items is! List ||
          items.any(
            (item) =>
                item is! Map ||
                (item['continuity_identity'] ?? item['id']) is! String,
          ) ||
          next is! Map ||
          !const ['more', 'end'].contains(next['state']) ||
          (next['state'] == 'more' &&
              (_token(next) == null || _token(next) == token))) {
        throw const FormatException('Invalid Now continuation page');
      }
      if (!mounted || generation != _generation || !_scopeMatches) return;
      setState(() {
        final distinct = <String, Map<String, dynamic>>{
          for (final item in _items)
            ((item['continuity_identity'] ?? item['id']) as String): item,
          for (final item in items.whereType<Map>())
            ((item['continuity_identity'] ?? item['id']) as String):
                Map<String, dynamic>.from(item),
        };
        _items
          ..clear()
          ..addAll(distinct.values);
        _next = Map<String, dynamic>.from(next);
        _pageFacts = {
          for (final key in [
            'coverage_state',
            'coverage_scope',
            'selection',
            'freshness',
            'terminal',
            'actor_attention_state',
          ])
            if (data.containsKey(key)) key: data[key],
        };
      });
      await _remember();
    } on Object catch (error) {
      if (mounted && generation == _generation && _scopeMatches) {
        final status = error is MakoloApiError ? error.statusCode : null;
        final rejectedCursor = const [400, 409, 410].contains(status);
        final rejectedAccess = const [401, 403, 404].contains(status);
        final store = widget.store;
        final root = widget.root;
        final overlayKind = _kind;
        final resourceKey = _resourceKey;
        final invalidate = widget.onCursorInvalidated;
        final revoke = widget.onOwnerDenied;
        setState(() {
          _failed = true;
          _accessRejected = rejectedAccess;
          _cursorRejected = rejectedCursor;
          if (rejectedCursor || rejectedAccess) {
            _items.clear();
            _next = null;
            _pageFacts = null;
          }
        });
        if (rejectedCursor) {
          // A changed Space authorization can reject a cursor with HTTP 400
          // even while the workspace still exists. Neither the previous
          // pages nor the old root can be shown under that changed scope.
          try {
            if (invalidate != null) {
              await invalidate();
            } else {
              await store.deleteProjection(
                overlayKind,
                resourceKey: resourceKey,
              );
              await store.deleteProjection(root.kind, resourceKey: resourceKey);
            }
          } on Object {
            // Best effort withdrawal if the source-state update failed.
            try {
              await store.deleteProjection(
                overlayKind,
                resourceKey: resourceKey,
              );
              await store.deleteProjection(root.kind, resourceKey: resourceKey);
            } on Object {
              // The visible field still requires explicit revalidation.
            }
          }
          // Wait for a fresh explicit root acquisition, never loop on an
          // invalid continuation or classify this as an owner denial.
        } else if (rejectedAccess) {
          try {
            await store.deleteProjection(overlayKind, resourceKey: resourceKey);
            // Explicit owner denial must survive a process restart.
            if (const [403, 404].contains(status)) {
              if (revoke != null) {
                await revoke(status == 404 ? 'not_found' : 'permission_denied');
              } else {
                await store.deleteProjection(
                  root.kind,
                  resourceKey: resourceKey,
                );
              }
            }
          } on Object {
            // A rejected owner scope cannot restore the visible field.
          }
          if (mounted && generation == _generation) {
            widget.onRootRefresh?.call();
          }
        }
      }
    } finally {
      if (mounted && generation == _generation) {
        setState(() => _loading = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_accessRejected ||
        !_rootScopeMatches ||
        (!_scopeMatches && widget.profileId != null)) {
      return const MakoloEmptyState(
        title: 'Impossible de consulter cette situation actuellement.',
        icon: Icons.lock_outline,
      );
    }
    if (_cursorRejected) {
      return MakoloErrorState(
        message: 'Actualisez pour retrouver les situations disponibles.',
        preservedMessage: '',
        onRetry: widget.onRootRefresh,
      );
    }
    return widget.builder(
      context,
      _acquired(),
      _loading,
      _failed,
      _canLoad && !_cursorRejected ? _load : null,
      _cursorRejected
          ? widget.onRootRefresh
          : _canLoad
          ? () {
              setState(() => _failed = false);
              unawaited(_load());
            }
          : null,
    );
  }
}

class _NowScreenState extends State<NowScreen> {
  late Stream<StoredProjection?> _projectionStream;
  late Stream<OwnerSourceState> _sourceStream;
  @override
  void initState() {
    super.initState();
    _bindStreams();
  }

  @override
  void didUpdateWidget(covariant NowScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.repository != widget.repository ||
        oldWidget.profileId != widget.profileId) {
      _bindStreams();
    }
  }

  void _bindStreams() {
    _projectionStream = widget.repository.watchNow();
    _sourceStream = widget.repository.watchNowSource();
  }

  @override
  Widget build(BuildContext context) {
    return MakoloRefreshBoundary(
      child: StreamBuilder<OwnerSourceState>(
        key: ObjectKey(_sourceStream),
        stream: _sourceStream,
        initialData: OwnerSourceState.unknown,
        builder: (context, sourceSnapshot) {
          final source = sourceSnapshot.data ?? OwnerSourceState.unknown;
          return StreamBuilder<StoredProjection?>(
            key: ObjectKey(_projectionStream),
            stream: _projectionStream,
            builder: (context, projectionSnapshot) {
              return _buildProjection(context, projectionSnapshot, source);
            },
          );
        },
      ),
    );
  }

  Widget _buildProjection(
    BuildContext context,
    AsyncSnapshot<StoredProjection?> snapshot,
    OwnerSourceState source,
  ) {
    final syncStatus = SyncStatusScope.maybeOf(context);
    final projection = snapshot.data;

    if (projection == null) {
      // A previous sync failure cannot decide the first local read. Wait for
      // Drift to deliver its snapshot (or an actual read error) before
      // declaring Now unavailable; otherwise a valid local lot is hidden.
      if (!snapshot.hasError &&
          snapshot.connectionState == ConnectionState.waiting) {
        return const MakoloSurfaceStateView(
          state: MakoloSurfacePresentation(
            availability: MakoloAvailabilityCue.loading,
          ),
          content: SizedBox.shrink(),
        );
      }
      if (snapshot.hasError ||
          source.lastErrorCode != null ||
          syncStatus?.state == SyncVisualState.failed) {
        return MakoloErrorState(
          message: 'Impossible d’afficher votre situation actuelle.',
          preservedMessage: '',
          onRetry: () => SyncRefreshScope.maybeOf(context)?.refresh(),
        );
      }
      if (syncStatus?.state == SyncVisualState.syncing) {
        return const MakoloSurfaceStateView(
          state: MakoloSurfacePresentation(
            availability: MakoloAvailabilityCue.loading,
          ),
          content: SizedBox.shrink(),
        );
      }

      if (source.invalidated) {
        return MakoloErrorState(
          message: 'Actualisez pour retrouver les situations disponibles.',
          preservedMessage: '',
          onRetry: () => SyncRefreshScope.maybeOf(context)?.refresh(),
        );
      }
      return const MakoloEmptyState(
        title: 'Rien à afficher pour le moment.',
        icon: Icons.adjust,
      );
    }

    final sync = widget.sync;
    final store = widget.repository.store;
    final nowRoot = SyncEngine.roots.first;
    final nowSource = SyncSourceDefinition.projectionEnvelope(
      sourceKey: nowRoot.key,
      owner: 'Profile',
      path: nowRoot.path,
      projectionKind: nowRoot.key,
      freshnessPolicy: const FreshnessPolicy(id: 'swr'),
    );
    Future<void> revoke(String code) async {
      await store.deleteProjection('personal.now.continuation');
      if (sync != null) {
        await sync.revoke(nowSource, code: code);
      } else {
        await store.deleteProjection(
          nowSource.projectionKind,
          resourceKey: nowSource.resourceKey,
        );
      }
    }

    Future<void> invalidate() => store.database.transaction(() async {
      if (sync != null) await sync.invalidate(nowSource);
      await store.deleteProjection('personal.now.continuation');
      await store.deleteProjection(
        nowSource.projectionKind,
        resourceKey: nowSource.resourceKey,
      );
    });
    return NowPagedProjection(
      key: ValueKey(('personal-now', widget.profileId)),
      root: projection,
      store: widget.repository.store,
      profileId: widget.profileId,
      api: widget.api,
      actorContext: widget.actorContext,
      onRootRefresh: () => SyncRefreshScope.maybeOf(context)?.refresh(),
      onOwnerDenied: revoke,
      onCursorInvalidated: invalidate,
      builder: (context, acquired, loading, failed, loadMore, retryMore) {
        return _buildAcquired(
          context,
          acquired,
          source,
          syncStatus,
          loading,
          failed,
          loadMore,
          retryMore,
          revoke,
          invalidate,
        );
      },
    );
  }

  Widget _buildAcquired(
    BuildContext context,
    StoredProjection projection,
    OwnerSourceState source,
    SyncStatus? syncStatus,
    bool loading,
    bool failed,
    VoidCallback? loadMore,
    VoidCallback? retryMore,
    Future<void> Function(String) revoke,
    Future<void> Function() invalidate,
  ) {
    final selection = const NowSelector().select(
      projection: projection,
      now: (widget.now?.call() ?? DateTime.now()).toUtc(),
      reachability: _reachability(source, syncStatus),
      failure:
          source.lastErrorCode != null ||
              syncStatus?.state == SyncVisualState.failed
          ? MakoloFailureCue.recoverable
          : MakoloFailureCue.none,
      refreshing: syncStatus?.state == SyncVisualState.syncing,
      sourceInvalidated:
          source.invalidated || syncStatus?.state == SyncVisualState.stale,
    );

    final view = NowView(
      selection: selection,
      searchRoot: projection,
      searchPath: 'api/v1/me/now/',
      onSearchDenied: revoke,
      onSearchInvalidated: invalidate,
      api: widget.api,
      profileId: widget.profileId,
      actorContext: widget.actorContext,
      // The shell already signals connectivity; do not repeat it above
      // previously available Now content.
      refreshErrorMessage: null,
      onRetry: () => SyncRefreshScope.maybeOf(context)?.refresh(),
      onOpenOwner: (destination) => _openOwner(context, destination),
      onLoadMore: loadMore,
      loadingMore: loading,
      loadMoreFailed: failed,
      onRetryMore: retryMore,
    );
    final sync = widget.sync;
    final profileId = widget.profileId;
    final controller = widget.actorContext;
    final tokens = widget.tokens;
    return sync == null && tokens == null
        ? view
        : NowActionRefreshScope(
            onRefresh: sync == null
                ? null
                : () => sync.pull(SyncEngine.roots.first),
            profileId: profileId,
            tokens: tokens,
            scopeActive: () =>
                mounted &&
                widget.profileId == profileId &&
                widget.tokens == tokens &&
                widget.actorContext == controller &&
                (controller == null ||
                    (controller.profileId == profileId &&
                        controller.value is PersonalActorContext)),
            child: view,
          );
  }

  MakoloReachabilityCue _reachability(
    OwnerSourceState source,
    SyncStatus? syncStatus,
  ) {
    if (syncStatus?.state == SyncVisualState.offline) {
      return MakoloReachabilityCue.temporarilyUnavailable;
    }

    return switch (source.reachability) {
      ReachabilityState.unknown => MakoloReachabilityCue.unknown,
      ReachabilityState.reachable => MakoloReachabilityCue.reachable,
      ReachabilityState.unreachable =>
        MakoloReachabilityCue.temporarilyUnavailable,
    };
  }

  void _openOwner(BuildContext context, StructuredDestination destination) {
    final path = NowScreen.ownerPathFor(destination);
    if (path != null) context.push(path);
  }
}

class NowView extends StatefulWidget {
  const NowView({
    super.key,
    required this.selection,
    this.searchRoot,
    this.searchPath,
    this.onSearchDenied,
    this.onSearchInvalidated,
    this.onOpenOwner,
    this.api,
    this.initialSelectedKey,
    this.profileId,
    this.actorSpaceId,
    this.actorContext,
    this.refreshErrorMessage,
    this.onRetry,
    this.onLoadMore,
    this.onRetryMore,
    this.loadingMore = false,
    this.loadMoreFailed = false,
  });

  final NowSelection selection;
  final StoredProjection? searchRoot;
  final String? searchPath;
  final Future<void> Function(String code)? onSearchDenied;
  final Future<void> Function()? onSearchInvalidated;
  final VoidCallback? onLoadMore;
  final VoidCallback? onRetryMore;
  final bool loadingMore;
  final bool loadMoreFailed;
  final String? refreshErrorMessage;
  final VoidCallback? onRetry;
  final String? initialSelectedKey;
  final String? profileId;
  final String? actorSpaceId;
  final ActorContextController? actorContext;
  final MakoloApiClient? api;
  final ValueChanged<StructuredDestination>? onOpenOwner;

  @override
  State<NowView> createState() => _NowViewState();
}

class _NowViewState extends State<NowView> {
  final ScrollController _fieldController = ScrollController();
  final LoadedContextSearch _search = LoadedContextSearch();
  bool _wasSearchActive = false;
  String? _responseFilter;
  String? _category;
  bool get _filtering =>
      _search.active || _responseFilter != null || _category != null;
  bool get _targeting => _search.active || _category != null;
  bool get _coverageComplete {
    if (!widget.selection.coverageComplete) return false;
    if (_category == null) return true;
    final scope = widget.searchRoot?.payload['coverage_scope'];
    final categories = scope is Map ? scope['categories'] : null;
    return categories is List && categories.contains(_category);
  }

  final _mediaScope = NowMediaAccessScope();
  double? _beforeSearchOffset;
  int _searchRestoreGeneration = 0;
  String? _selectedKey;
  bool _newSituationsAvailable = false;
  final _targeted = <String, NowSituationPresentation>{};
  late final ProgressiveSearchCoordinator _targetCoordinator =
      ProgressiveSearchCoordinator(onSearch: (_) => _loadTargetSearch());
  MakoloCancelHandle? _targetCancel;
  String _targetQuery = '';
  String? _targetCategory;
  String? _targetNext;
  String? _targetStartedAt;
  bool _targetInvalidated = false;
  bool _targetLoading = false;
  bool _targetFailed = false;
  bool _targetDenied = false;

  List<NowSituationPresentation> get _availableSituations => {
    for (final item in widget.selection.situations) item.identity: item,
    ..._targeted,
  }.values.toList(growable: false);

  String get _normalizedQuery =>
      _search.input.text.trim().replaceAll(RegExp(r'\s+'), ' ');

  bool get _canTargetSearch {
    final data = widget.searchRoot?.payload;
    final actor = data?['actor'];
    final viewer = data?['viewer'];
    return widget.api != null &&
        widget.searchPath != null &&
        widget.profileId != null &&
        !_targetDenied &&
        !_targetInvalidated &&
        _contextMatches &&
        !_coverageComplete &&
        actor is Map &&
        actor['type'] == (widget.actorSpaceId == null ? 'profile' : 'space') &&
        actor['id'] == (widget.actorSpaceId ?? widget.profileId) &&
        viewer is Map &&
        viewer['type'] == 'profile' &&
        viewer['id'] == widget.profileId;
  }

  void _clearTargetSearch() {
    _targetCoordinator.invalidate();
    _targetCancel?.cancel();
    _targetCancel = null;
    _targetQuery = '';
    _targetCategory = null;
    _targetNext = null;
    _targetStartedAt = null;
    _targetLoading = false;
    _targetFailed = false;
    _targeted.clear();
  }

  void _scheduleTargetSearch() {
    final query = _normalizedQuery;
    if (_targetQuery == query && _targetCategory == _category) return;
    _clearTargetSearch();
    _targetQuery = query;
    _targetCategory = _category;
    _mediaScope.replace(
      _availableSituations,
      widget.profileId,
      widget.actorSpaceId,
    );
    if (!_canTargetSearch || !_targeting || query.length > 120) return;
    _targetCoordinator.changed();
  }

  Future<void> _loadTargetSearch({bool more = false}) async {
    if (!_canTargetSearch ||
        _targetLoading ||
        (_targetQuery.isEmpty && _targetCategory == null) ||
        (more && _targetNext == null)) {
      return;
    }
    final generation = _targetCoordinator.revision;
    final query = _targetQuery;
    final category = _targetCategory;
    final root = widget.searchRoot!;
    final token = more ? _targetNext : null;
    final path = Uri.parse(widget.searchPath!);
    final uri = path.replace(
      queryParameters: {
        ...path.queryParameters,
        'q': query,
        'category': ?category,
        'continuation': ?token,
      },
    );
    bool current() =>
        mounted &&
        _targetCoordinator.isCurrent(generation) &&
        _contextMatches &&
        query == _normalizedQuery &&
        category == _category &&
        root.receivedAt == widget.searchRoot?.receivedAt;
    final cancel = MakoloCancelHandle();
    _targetCancel = cancel;
    setState(() {
      _targetLoading = true;
      _targetFailed = false;
    });
    try {
      final response = await widget.api!.get(
        uri.toString(),
        expectedProfileId: widget.profileId,
        cancel: cancel,
      );
      if (!current()) return;
      final raw = response.jsonObject();
      final data = widget.actorSpaceId == null
          ? ProjectionEnvelope.parse(
              raw,
              expectedProjection: 'personal.now',
              expectedScope: 'personal',
            ).data
          : raw;
      final actor = data['actor'];
      final viewer = data['viewer'];
      final coverage = data['coverage_scope'];
      final continuation = data['continuation'];
      if (actor is! Map ||
          actor['id'] != (widget.actorSpaceId ?? widget.profileId) ||
          actor['type'] !=
              (widget.actorSpaceId == null ? 'profile' : 'space') ||
          viewer is! Map ||
          viewer['type'] != 'profile' ||
          viewer['id'] != widget.profileId ||
          data['responsibility'] != root.payload['responsibility'] ||
          coverage is! Map ||
          coverage['kind'] !=
              (category == null
                  ? 'owner_title_search'
                  : 'owner_category_search') ||
          coverage['category'] != category ||
          coverage['query'] != query ||
          coverage['started_at'] is! String ||
          (coverage['started_at'] as String).isEmpty ||
          (more && coverage['started_at'] != _targetStartedAt) ||
          continuation is! Map ||
          data['items'] is! List) {
        throw const FormatException('Invalid Now search response');
      }
      final next = continuation['token'];
      if (continuation['state'] != 'end' &&
          (continuation['state'] != 'more' ||
              next is! String ||
              next.isEmpty ||
              next == token)) {
        throw const FormatException('Invalid Now search continuation');
      }
      final result = const NowSelector().select(
        projection: StoredProjection(
          kind: root.kind,
          schemaVersion: root.schemaVersion,
          payload: data,
          receivedAt: DateTime.now(),
          lastVerifiedOnlineAt: DateTime.now(),
        ),
        now: DateTime.now(),
      );
      setState(() {
        if (!more) _targeted.clear();
        for (final item in result.situations) {
          _targeted[item.identity] = item;
        }
        _targetNext = continuation['state'] == 'more' ? next as String : null;
        _targetStartedAt = coverage['started_at'] as String;
        _mediaScope.replace(
          _availableSituations,
          widget.profileId,
          widget.actorSpaceId,
        );
      });
    } on Object catch (error) {
      if (!current()) return;
      final status = error is MakoloApiError ? error.statusCode : null;
      if (const {401, 403, 404}.contains(status) ||
          (more && const {400, 409, 410}.contains(status))) {
        // A rejected owner search continuation can reflect changed authority.
        // Withdraw the retained field as the ordinary continuation does.
        setState(() {
          _targetDenied = const {403, 404}.contains(status);
          _targetInvalidated = !_targetDenied;
          _clearTargetSearch();
          _mediaScope.invalidate();
        });
        try {
          if (_targetDenied) {
            await widget.onSearchDenied?.call(
              status == 404 ? 'not_found' : 'permission_denied',
            );
          } else {
            await widget.onSearchInvalidated?.call();
          }
        } on Object {
          // The visible field remains withdrawn even if persistence fails.
        }
      } else {
        setState(() {
          _targetFailed = true;
        });
      }
    } finally {
      if (current()) {
        _targetCancel = null;
        setState(() => _targetLoading = false);
      }
    }
  }

  @override
  void initState() {
    super.initState();
    _selectedKey = widget.initialSelectedKey;
    _mediaScope.replace(
      widget.selection.situations,
      widget.profileId,
      widget.actorSpaceId,
    );
    widget.actorContext?.addListener(_actorChanged);
    _fieldController.addListener(_maybeLoadMore);
    _search.addListener(_searchChanged);
    WidgetsBinding.instance.addPostFrameCallback((_) => _maybeLoadMore());
  }

  void _maybeLoadMore() {
    if (!mounted ||
        !_contextMatches ||
        !_fieldController.hasClients ||
        _filtering ||
        widget.loadingMore ||
        widget.loadMoreFailed ||
        widget.selection.continuation.state != NowContinuationState.more) {
      return;
    }
    if (_fieldController.position.maxScrollExtent > 0 &&
        _fieldController.position.extentAfter < 480) {
      widget.onLoadMore?.call();
    }
  }

  @override
  void didUpdateWidget(covariant NowView oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.actorContext != widget.actorContext) {
      oldWidget.actorContext?.removeListener(_actorChanged);
      widget.actorContext?.addListener(_actorChanged);
    }
    if (oldWidget.searchRoot?.receivedAt != widget.searchRoot?.receivedAt ||
        oldWidget.searchRoot?.resourceKey != widget.searchRoot?.resourceKey ||
        oldWidget.searchPath != widget.searchPath ||
        oldWidget.api != widget.api ||
        oldWidget.searchRoot?.payload['responsibility'] !=
            widget.searchRoot?.payload['responsibility'] ||
        oldWidget.profileId != widget.profileId ||
        oldWidget.actorSpaceId != widget.actorSpaceId ||
        oldWidget.actorContext != widget.actorContext) {
      if (oldWidget.profileId != widget.profileId ||
          oldWidget.actorSpaceId != widget.actorSpaceId ||
          oldWidget.actorContext != widget.actorContext ||
          oldWidget.searchRoot?.payload['responsibility'] !=
              widget.searchRoot?.payload['responsibility']) {
        ++_searchRestoreGeneration;
      }
      _clearTargetSearch();
      _targetDenied = false;
      _targetInvalidated = false;
      if (_targeting) _scheduleTargetSearch();
    } else if (_coverageComplete && !_targetDenied && !_targetInvalidated) {
      _clearTargetSearch();
    }
    if (_contextMatches) {
      _mediaScope.replace(
        _availableSituations,
        widget.profileId,
        widget.actorSpaceId,
      );
    } else {
      _mediaScope.invalidate();
    }
    if (oldWidget.profileId != widget.profileId ||
        oldWidget.actorSpaceId != widget.actorSpaceId ||
        oldWidget.actorContext != widget.actorContext) {
      _newSituationsAvailable = false;
      _selectedKey = null;
      _wasSearchActive = false;
      _beforeSearchOffset = null;
      _responseFilter = null;
      _category = null;
      _search.clear();
    } else {
      final previous = oldWidget.selection.situations
          .map((item) => item.identity)
          .toSet();
      // A new leading item is a fresh update; pagination appended at the
      // bottom must not be presented as a new arrival.
      final newlyAdded =
          previous.isNotEmpty &&
          widget.selection.situations.isNotEmpty &&
          !previous.contains(widget.selection.situations.first.identity) &&
          !oldWidget.loadingMore &&
          !widget.loadingMore;
      if (newlyAdded &&
          _fieldController.hasClients &&
          _fieldController.offset >= 120 &&
          !_newSituationsAvailable) {
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted && !_newSituationsAvailable) {
            setState(() => _newSituationsAvailable = true);
          }
        });
      }
    }
    if (oldWidget.selection.situations.length !=
            widget.selection.situations.length ||
        oldWidget.loadingMore != widget.loadingMore ||
        oldWidget.loadMoreFailed != widget.loadMoreFailed ||
        (oldWidget.onLoadMore == null && widget.onLoadMore != null) ||
        oldWidget.selection.continuation.token !=
            widget.selection.continuation.token) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _maybeLoadMore());
    }
    if (_selectedKey != null &&
        !_situations.any((item) => _keyOf(item) == _selectedKey)) {
      _selectedKey = null;
    }
  }

  bool get _contextMatches {
    final actor = widget.actorContext?.value;
    if (actor == null) return true;
    if (widget.actorContext?.profileId != widget.profileId) return false;
    return widget.actorSpaceId == null
        ? actor is PersonalActorContext
        : actor is SpaceActorContext && actor.space.id == widget.actorSpaceId;
  }

  void _actorChanged() {
    if (_contextMatches) {
      _mediaScope.replace(
        _availableSituations,
        widget.profileId,
        widget.actorSpaceId,
      );
    } else {
      _clearTargetSearch();
      _targetDenied = false;
      _targetInvalidated = false;
      _mediaScope.invalidate();
      _selectedKey = null;
      _responseFilter = null;
      _category = null;
      _beforeSearchOffset = null;
      ++_searchRestoreGeneration;
      _wasSearchActive = false;
      _newSituationsAvailable = false;
      _search.clear();
    }
    if (mounted) setState(() {});
  }

  @override
  void dispose() {
    widget.actorContext?.removeListener(_actorChanged);
    _clearTargetSearch();
    _targetCoordinator.dispose();
    _mediaScope.invalidate();
    _search.removeListener(_searchChanged);
    _search.dispose();
    _fieldController.dispose();
    super.dispose();
  }

  void _searchChanged() {
    if (!mounted) return;
    if (_wasSearchActive != _filtering) ++_searchRestoreGeneration;
    if (!_wasSearchActive && _filtering && _fieldController.hasClients) {
      _beforeSearchOffset = _fieldController.offset;
    } else if (_wasSearchActive && !_filtering) {
      final previous = _beforeSearchOffset;
      _beforeSearchOffset = null;
      if (previous != null) {
        final scope = (widget.profileId, widget.actorSpaceId);
        final generation = _searchRestoreGeneration;
        // Clearing a focused editor asks EditableText to reveal its caret
        // after layout. Let that request arrive before restoring the ordinary
        // collection's reading position; otherwise it overrides the jump.
        WidgetsBinding.instance.addPostFrameCallback((_) {
          WidgetsBinding.instance.addPostFrameCallback((_) {
            if (mounted &&
                generation == _searchRestoreGeneration &&
                _contextMatches &&
                (widget.profileId, widget.actorSpaceId) == scope &&
                !_filtering &&
                _fieldController.hasClients) {
              _fieldController.jumpTo(
                previous
                    .clamp(0.0, _fieldController.position.maxScrollExtent)
                    .toDouble(),
              );
            }
          });
          WidgetsBinding.instance.ensureVisualUpdate();
        });
      }
    }
    _wasSearchActive = _filtering;
    _scheduleTargetSearch();
    if (!_filtering) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _maybeLoadMore());
    }
    setState(() {
      _selectedKey = null;
      _newSituationsAvailable = false;
    });
  }

  List<NowSituationPresentation> get _situations => _availableSituations
      .where((item) {
        final title =
            _distinctPresentationText(item.humanContext, [item.meaning]) ??
            nowDisplayHeadline(item.meaning, item.humanContext);
        return (_category == null || item.quickFilters.contains(_category)) &&
            (_responseFilter == null || item.responseType == _responseFilter) &&
            _search.matches(title, [
              item.meaning,
              item.humanContext,
              item.subject,
              item.delta,
              item.consequence,
              item.whyNow,
              item.turnLabel,
              item.horizon,
              ...item.makoloPreparation,
              ...item.metadata,
              ...item.relationMembers.map((member) => member.label),
            ]);
      })
      .toList(growable: false);

  NowSituationPresentation? get _selected {
    final key = _selectedKey;
    if (key == null) return null;
    for (final item in _situations) {
      if (_keyOf(item) == key) return item;
    }
    return null;
  }

  @override
  Widget build(BuildContext context) {
    if (!_contextMatches) return const SizedBox.shrink();
    if (_targetDenied || _targetInvalidated) {
      return MakoloErrorState(
        message: _targetDenied
            ? 'Ces situations ne sont plus accessibles.'
            : 'Actualisez pour retrouver vos situations.',
        preservedMessage: '',
        onRetry: widget.onRetry,
      );
    }
    final selected = _selected;
    final targeting = _targeting && _canTargetSearch;
    const responseLabels = {
      'act': 'Agir',
      'decide': 'Décider',
      'understand': 'Comprendre',
      'prepare': 'Préparer',
      'wait': 'Attendre',
      'monitor': 'Suivre',
      'waiting': 'En attente',
    };
    final choices = {
      for (final item in _availableSituations)
        if (responseLabels.containsKey(item.responseType))
          item.responseType!: responseLabels[item.responseType]!,
    };
    final activeFilter = _responseFilter;
    if (activeFilter != null) {
      choices[activeFilter] = responseLabels[activeFilter]!;
    }
    final field = _NowField(
      situations: _situations,
      search: _search,
      filtering: _filtering,
      targetedSearch: _targeting && widget.searchPath != null,
      category: _category,
      onCategory: (value) {
        if (_category == value) return;
        _category = value;
        _searchChanged();
      },
      responseChoices: choices,
      responseFilter: _responseFilter,
      onResponseFilter: (value) {
        _responseFilter = value;
        _searchChanged();
      },
      mediaScope: _mediaScope,
      actorSpaceId: widget.actorSpaceId,
      scrollScope: (widget.profileId, widget.actorSpaceId, widget.key),
      complete: _coverageComplete,
      incomplete: widget.selection.coverageState == 'partial',
      onLoadMore: targeting
          ? (_targetNext == null
                ? null
                : () => unawaited(_loadTargetSearch(more: true)))
          : widget.selection.continuation.state == NowContinuationState.more
          ? widget.onLoadMore
          : null,
      controller: _fieldController,
      selectedKey: _selectedKey,
      onSelect: _select,
      onOpenOwner: widget.onOpenOwner,
      api: widget.api,
      profileId: widget.profileId,
      loadingMore: targeting ? _targetLoading : widget.loadingMore,
      loadMoreFailed: targeting ? _targetFailed : widget.loadMoreFailed,
      onRetryMore: targeting
          ? () => unawaited(
              _loadTargetSearch(
                more: _targetNext != null && _targetStartedAt != null,
              ),
            )
          : widget.onRetryMore,
    );

    final content = selected == null
        ? LayoutBuilder(
            builder: (context, constraints) {
              // Discover-style full width on phones; calm reading width on
              // tablets and desktop, without a double mobile outer gutter.
              if (constraints.maxWidth < MakoloLayout.mediumMinWidth) {
                return field;
              }
              return MakoloContentFrame(
                maxContentWidth: MakoloLayout.calmMaxWidth,
                child: field,
              );
            },
          )
        : MakoloAdaptiveSplit(
            splitAt: MakoloLayout.nowFocusSplitMinWidth,
            field: MakoloContentFrame(child: field),
            focus: MakoloContentFrame(
              child: _NowDepth(
                situation: selected,
                onClose: _closeDepth,
                onOpenOwner: widget.onOpenOwner,
                api: widget.api,
                mediaScope: _mediaScope,
                actorSpaceId: widget.actorSpaceId,
                profileId: widget.profileId,
              ),
            ),
            narrow: MakoloContentFrame(
              maxContentWidth: MakoloLayout.calmMaxWidth,
              child: _NowDepth(
                situation: selected,
                onClose: _closeDepth,
                onOpenOwner: widget.onOpenOwner,
                api: widget.api,
                mediaScope: _mediaScope,
                actorSpaceId: widget.actorSpaceId,
                profileId: widget.profileId,
              ),
            ),
          );

    final state = widget.selection.state;
    final surface = MakoloSurfaceStateView(
      state: state,
      recoverableErrorMessage: widget.refreshErrorMessage,
      preservedMessage: '',
      onRetry: widget.onRetry,
      empty: widget.selection.isCalm
          ? const _NowCalm()
          : widget.selection.coverageState == 'partial'
          ? const MakoloEmptyState(
              title: 'Aucune situation disponible pour le moment.',
              body: 'D’autres situations peuvent rester à retrouver.',
              icon: Icons.info_outline_rounded,
            )
          : const _NowUnavailable(),
      content: content,
    );
    final cues = <Widget>[
      if (_newSituationsAvailable && _selected == null && !_filtering)
        Align(
          alignment: Alignment.center,
          child: TextButton.icon(
            key: const Key('now-new-situations'),
            onPressed: _showRecentSituations,
            icon: const Icon(Icons.arrow_upward_rounded),
            label: const Text('De nouvelles informations'),
          ),
        ),
      if (state.refreshing &&
          state.availability != MakoloAvailabilityCue.content)
        Semantics(
          label: 'Actualisation en cours',
          child: const LinearProgressIndicator(minHeight: 2),
        ),
      if (state.freshness == MakoloFreshnessCue.revalidationRequired ||
          state.freshness == MakoloFreshnessCue.expired)
        MakoloFreshnessNotice(freshness: state.freshness),
    ];

    return PopScope<Object?>(
      canPop: _selected == null,
      onPopInvokedWithResult: (didPop, result) {
        if (!didPop && _selected != null) _closeDepth();
      },
      child: cues.isEmpty
          ? surface
          : Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (final cue in cues)
                  Padding(
                    padding: const EdgeInsets.fromLTRB(
                      MakoloSpacing.md,
                      MakoloSpacing.sm,
                      MakoloSpacing.md,
                      0,
                    ),
                    child: cue,
                  ),
                Expanded(child: surface),
              ],
            ),
    );
  }

  void _showRecentSituations() {
    if (_fieldController.hasClients) {
      _fieldController.animateTo(
        0,
        duration: const Duration(milliseconds: 240),
        curve: Curves.easeOut,
      );
    }
    setState(() => _newSituationsAvailable = false);
  }

  void _select(NowSituationPresentation situation) {
    if (!_contextMatches ||
        !_availableSituations.any((current) => identical(current, situation))) {
      return;
    }
    final direct = nowDirectPointHandoff(
      situation,
      actorSpaceId: widget.actorSpaceId,
    );
    final open = widget.onOpenOwner;
    if (direct != null && open != null) {
      open(direct);
      return;
    }
    setState(() => _selectedKey = _keyOf(situation));
  }

  void _closeDepth() {
    if (_selectedKey == null) return;
    setState(() => _selectedKey = null);
  }

  String _keyOf(NowSituationPresentation situation) => situation.identity;
}

class _NowField extends StatelessWidget {
  const _NowField({
    required this.situations,
    required this.search,
    required this.filtering,
    required this.targetedSearch,
    required this.responseChoices,
    required this.category,
    required this.onCategory,
    required this.responseFilter,
    required this.onResponseFilter,
    required this.mediaScope,
    required this.actorSpaceId,
    required this.scrollScope,
    required this.complete,
    required this.incomplete,
    required this.onLoadMore,
    required this.controller,
    required this.selectedKey,
    required this.onSelect,
    required this.onOpenOwner,
    required this.api,
    required this.profileId,
    required this.loadingMore,
    required this.loadMoreFailed,
    required this.onRetryMore,
  });

  final bool loadingMore;
  final bool loadMoreFailed;
  final VoidCallback? onRetryMore;
  final List<NowSituationPresentation> situations;
  final LoadedContextSearch search;
  final bool filtering;
  final bool targetedSearch;
  final Map<String, String> responseChoices;
  final String? category;
  final ValueChanged<String?> onCategory;
  final String? responseFilter;
  final ValueChanged<String?> onResponseFilter;
  final NowMediaAccessScope mediaScope;
  final String? actorSpaceId;
  final Object scrollScope;
  final bool complete;
  final bool incomplete;
  final VoidCallback? onLoadMore;
  final ScrollController controller;
  final String? selectedKey;
  final ValueChanged<NowSituationPresentation> onSelect;
  final ValueChanged<StructuredDestination>? onOpenOwner;
  final MakoloApiClient? api;
  final String? profileId;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return CustomScrollView(
      key: PageStorageKey<Object>(('now-field-scroll', scrollScope)),
      controller: controller,
      physics: const AlwaysScrollableScrollPhysics(),
      slivers: [
        SliverFloatingHeader(
          animationStyle: AnimationStyle(
            duration: MakoloMotion.effective(context, MakoloMotion.short),
            reverseDuration: MakoloMotion.effective(
              context,
              MakoloMotion.short,
            ),
          ),
          child: Material(
            color: theme.colorScheme.surface,
            child: Padding(
              padding: const EdgeInsets.only(top: MakoloSpacing.sm),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Padding(
                    padding: const EdgeInsets.all(MakoloSpacing.md),
                    child: LoadedContextSearchBar(
                      criteria: search,
                      surfaceKey: 'now',
                      compactFilters: true,
                      additionalChoices: responseChoices,
                      selectedChoice: responseFilter,
                      onChoice: onResponseFilter,
                    ),
                  ),
                  SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    padding: const EdgeInsets.symmetric(
                      horizontal: MakoloSpacing.md,
                    ),
                    child: Row(
                      children: [
                        for (final entry in <String?, String>{
                          null: 'Tout',
                          'day_of': 'Jour J',
                          'live': 'Makolo Live',
                        }.entries)
                          Padding(
                            padding: const EdgeInsets.only(
                              right: MakoloSpacing.sm,
                            ),
                            child: ChoiceChip(
                              key: ValueKey(
                                'now-category-${entry.key ?? "all"}',
                              ),
                              label: Text(entry.value),
                              selected: category == entry.key,
                              onSelected: (_) => onCategory(entry.key),
                            ),
                          ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        SliverPadding(
          padding: const EdgeInsets.only(bottom: MakoloSpacing.xl),
          sliver: SliverList.list(
            children: [
              if (filtering)
                Padding(
                  padding: const EdgeInsets.all(MakoloSpacing.md),
                  child: Text(
                    situations.isEmpty
                        ? loadingMore
                              ? 'Recherche en cours…'
                              : complete
                              ? 'Aucun résultat.'
                              : 'Aucun résultat pour le moment. La sélection peut être incomplète.'
                        : complete
                        ? '${situations.length} résultat${situations.length == 1 ? '' : 's'}'
                        : targetedSearch
                        ? '${situations.length} résultat${situations.length == 1 ? '' : 's'} dans les situations consultées.'
                        : '${situations.length} résultat${situations.length == 1 ? '' : 's'}. La sélection peut être incomplète.',
                  ),
                ),
              for (var index = 0; index < situations.length; index++) ...[
                if (index > 0 &&
                    !filtering &&
                    situations[index - 1].emphasis ==
                        NowPresentationEmphasis.primary &&
                    situations[index].emphasis ==
                        NowPresentationEmphasis.secondary)
                  Padding(
                    padding: const EdgeInsets.fromLTRB(
                      MakoloSpacing.md,
                      MakoloSpacing.lg,
                      MakoloSpacing.md,
                      MakoloSpacing.sm,
                    ),
                    child: Text(
                      'Aussi maintenant',
                      style: theme.textTheme.titleMedium,
                    ),
                  ),
                Padding(
                  key: ValueKey('now-unit-${situations[index].identity}'),
                  padding: EdgeInsets.only(
                    top: index == 0 ? 0 : MakoloSpacing.md,
                    bottom: index == 0 ? MakoloSpacing.md : 0,
                  ),
                  child: _NowSituationUnit(
                    situation: situations[index],
                    selected: selectedKey == _keyOf(situations[index]),
                    onSelect: () => onSelect(situations[index]),
                    onOpenOwner: onOpenOwner,
                    api: api,
                    profileId: profileId,
                    mediaScope: mediaScope,
                    actorSpaceId: actorSpaceId,
                  ),
                ),
              ],
              if (onLoadMore != null && !loadingMore && !loadMoreFailed)
                Center(
                  child: MakoloActionButton(
                    label: 'Afficher davantage',
                    onPressed: onLoadMore,
                    appearance: MakoloActionAppearance.quiet,
                  ),
                ),
              if (incomplete &&
                  !filtering &&
                  onLoadMore == null &&
                  !loadingMore &&
                  !loadMoreFailed)
                Padding(
                  padding: const EdgeInsets.all(MakoloSpacing.lg),
                  child: Text(
                    'D’autres situations peuvent rester à retrouver.',
                    textAlign: TextAlign.center,
                    style: theme.textTheme.bodySmall,
                  ),
                ),
              if (complete && !filtering && !loadingMore && !loadMoreFailed)
                Padding(
                  padding: const EdgeInsets.all(MakoloSpacing.lg),
                  child: Text(
                    'Vous avez tout vu.',
                    textAlign: TextAlign.center,
                    style: theme.textTheme.bodySmall,
                  ),
                ),
              if (loadingMore)
                const Padding(
                  padding: EdgeInsets.all(MakoloSpacing.lg),
                  child: Center(child: CircularProgressIndicator.adaptive()),
                )
              else if (loadMoreFailed)
                Center(
                  child: MakoloActionButton(
                    label: 'Réessayer',
                    onPressed: onRetryMore,
                    icon: Icons.refresh_rounded,
                    appearance: MakoloActionAppearance.quiet,
                  ),
                ),
            ],
          ),
        ),
      ],
    );
  }

  String _keyOf(NowSituationPresentation situation) => situation.identity;
}

String _presentationKey(String value) => value
    .trim()
    .toLowerCase()
    .replaceAll(RegExp(r'\s+'), ' ')
    .replaceAll(RegExp(r'[.:;–—-]+$'), '')
    .trim();

bool _samePresentationText(String? left, String? right) {
  if (left == null || right == null) return false;
  return _presentationKey(left) == _presentationKey(right);
}

String? _distinctPresentationText(String? value, Iterable<String?> others) {
  final text = value?.trim();
  if (text == null || text.isEmpty) return null;
  for (final other in others) {
    if (_samePresentationText(text, other)) return null;
  }
  return text;
}

/// Composable media and owner actions. No S1–S5 widget owns a whole
/// Situation: every block independently follows its projected semantic role.
class _NowSemanticContent extends StatelessWidget {
  const _NowSemanticContent({
    required this.situation,
    required this.api,
    required this.profileId,
    required this.actorSpaceId,
    required this.mediaScope,
    required this.onOpenOwner,
    this.compact = false,
    this.skipRecognition = false,
  });

  final NowSituationPresentation situation;
  final MakoloApiClient? api;
  final String? profileId;
  final String? actorSpaceId;
  final NowMediaAccessScope mediaScope;
  final ValueChanged<StructuredDestination>? onOpenOwner;
  final bool compact;
  final bool skipRecognition;

  @override
  Widget build(BuildContext context) {
    final topology = topologyFor(situation);
    final theme = Theme.of(context);
    final media = _NowMediaComposition(
      situation: situation,
      api: api,
      profileId: profileId,
      actorSpaceId: actorSpaceId,
      scope: mediaScope,
    );
    final readable = media.readable;
    final lead = readable
        .where(
          (item) =>
              item.canDominate &&
              (item.kind == NowMediaKind.image ||
                  item.kind == NowMediaKind.video) &&
              item.purpose != NowMediaPurpose.recognize &&
              const {
                NowMediaTarget.situation,
                NowMediaTarget.subject,
                NowMediaTarget.state,
                NowMediaTarget.delta,
              }.contains(item.target),
        )
        .firstOrNull;
    final waiting = const {
      'wait',
      'monitor',
      'waiting',
    }.contains(situation.responseType?.toLowerCase());
    final remaining = readable
        .where(
          (item) =>
              item != lead && !(skipRecognition && item == media.recognition),
        )
        .toList();
    List<Widget> supportingFor(NowMediaTarget target) => [
      for (final item in remaining)
        if (item.target == target) media.support(context, item),
    ];
    final mediaBlocks = [
      if (lead != null) media.lead(context, lead),
      for (final item in remaining)
        if (!const {
          NowMediaTarget.makoloPreparation,
          NowMediaTarget.turn,
          NowMediaTarget.action,
        }.contains(item.target))
          media.support(context, item),
    ];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (mediaBlocks.isNotEmpty) ...[
          const SizedBox(height: MakoloSpacing.compact),
          ...mediaBlocks,
        ],
        if (topology == NowTopology.composition) ...[
          const SizedBox(height: MakoloSpacing.compact),
          for (final relation in situation.relations)
            if (_distinctPresentationText(relation.summary, [
                  situation.meaning,
                  situation.whyNow,
                  situation.consequence,
                ])
                case final summary?)
              Padding(
                padding: const EdgeInsets.only(bottom: MakoloSpacing.sm),
                child: Text(summary, style: theme.textTheme.bodyMedium),
              ),
          // A composed relation has independently meaningful members. Keep
          // their content and relative order; do not disguise them as tags.
          for (final member in situation.relationMembers)
            Card(
              margin: const EdgeInsets.only(bottom: MakoloSpacing.sm),
              elevation: 0,
              child: Padding(
                padding: const EdgeInsets.all(MakoloSpacing.compact),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(member.label, style: theme.textTheme.titleSmall),
                    if (_distinctPresentationText(member.subtext, [
                          member.label,
                        ])
                        case final subtext?)
                      Text(subtext, style: theme.textTheme.bodyMedium),
                  ],
                ),
              ),
            ),
        ],
        if (situation.knowledgeState case final knowledge?)
          if (knowledge != 'known' && knowledge != 'fresh')
            Padding(
              padding: const EdgeInsets.only(top: MakoloSpacing.sm),
              child: Text(
                'Information à vérifier',
                style: theme.textTheme.labelSmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ),
        if (compact && situation.makoloPreparation.isNotEmpty)
          for (final prepared in situation.makoloPreparation)
            Padding(
              padding: const EdgeInsets.only(top: MakoloSpacing.xs),
              child: Text(prepared, style: theme.textTheme.bodyMedium),
            ),
        ...supportingFor(NowMediaTarget.makoloPreparation),
        if (waiting &&
            (situation.turnLabel != null ||
                situation.horizon != null ||
                situation.exitCondition != null)) ...[
          const SizedBox(height: MakoloSpacing.compact),
          DecoratedBox(
            decoration: BoxDecoration(
              border: Border(
                left: BorderSide(
                  width: 2,
                  color: theme.colorScheme.outlineVariant,
                ),
              ),
            ),
            child: Padding(
              padding: const EdgeInsets.only(left: MakoloSpacing.compact),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (situation.turnLabel != null)
                    Row(
                      children: [
                        Icon(
                          Icons.schedule_outlined,
                          size: 18,
                          color: theme.colorScheme.onSurfaceVariant,
                        ),
                        const SizedBox(width: MakoloSpacing.sm),
                        Expanded(
                          child: Text(
                            situation.turnLabel!,
                            style: theme.textTheme.labelLarge,
                          ),
                        ),
                      ],
                    ),
                  if (_distinctPresentationText(situation.horizon, [
                        situation.turnLabel,
                        ...situation.metadata,
                      ])
                      case final horizon?)
                    Text(horizon, style: theme.textTheme.bodyMedium),
                  if (_distinctPresentationText(situation.exitCondition, [
                        situation.turnLabel,
                        situation.horizon,
                        situation.meaning,
                      ])
                      case final exit?)
                    Text(exit, style: theme.textTheme.bodyMedium),
                ],
              ),
            ),
          ),
        ],
        ...supportingFor(NowMediaTarget.turn),
        ...supportingFor(NowMediaTarget.action),
        if (situation.businessActions.isNotEmpty) ...[
          const SizedBox(height: MakoloSpacing.md),
          _actionBlock(
            context,
            NowActionGroup(
              key: ValueKey('now-actions-${situation.identity}'),
              situation: situation,
              compact: compact,
              // There are no scoped Space direct mutation routes in this owner
              // contract. Existing domain handoffs remain available.
              api: actorSpaceId == null ? api : null,
              onOpenOwner:
                  situation.ownerDestination != null &&
                      onOpenOwner != null &&
                      NowScreen.ownerPathFor(
                            situation.ownerDestination!,
                            actorSpaceId: actorSpaceId,
                          ) !=
                          null
                  ? () => onOpenOwner!(situation.ownerDestination!)
                  : null,
            ),
          ),
        ],
      ],
    );
  }

  Widget _actionBlock(BuildContext context, Widget action) {
    final directDecision =
        actorSpaceId == null &&
        api != null &&
        situation.businessActions.any(
          (item) => NowOwnerAction.authorizedPath(situation, item) != null,
        );
    if (!directDecision) return action;
    // One encapsulated decision group: its feedback, confirmation and actions
    // concern the same owner transition, not the entire Situation.
    return Card(
      elevation: 0,
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.all(MakoloSpacing.compact),
        child: action,
      ),
    );
  }
}

/// Media belongs to its binding target and purpose. Recognition is compact
/// beside the subject; evidence can dominate; document/audio controls are
/// useful rows, never full-screen decorative posters.
class _NowMediaComposition {
  const _NowMediaComposition({
    required this.situation,
    required this.api,
    required this.profileId,
    required this.actorSpaceId,
    required this.scope,
  });
  final NowSituationPresentation situation;
  final MakoloApiClient? api;
  final String? profileId;
  final String? actorSpaceId;
  final NowMediaAccessScope scope;

  List<NowMediaBindingPresentation> get readable => situation.mediaBindings
      .where(
        (item) =>
            api != null &&
            profileId != null &&
            nowAuthorizedMediaPath(item, actorSpaceId: actorSpaceId) != null,
      )
      .toList(growable: false);

  NowMediaBindingPresentation? get recognition => readable
      .where(
        (item) =>
            item.kind == NowMediaKind.image &&
            item.purpose == NowMediaPurpose.recognize &&
            const {
              NowMediaTarget.subject,
              NowMediaTarget.humanContext,
              NowMediaTarget.situation,
            }.contains(item.target),
      )
      .firstOrNull;

  IconData _icon(NowMediaKind kind) => switch (kind) {
    NowMediaKind.image => Icons.image_outlined,
    NowMediaKind.pdf => Icons.picture_as_pdf_outlined,
    NowMediaKind.document => Icons.description_outlined,
    NowMediaKind.video => Icons.play_circle_outline,
    NowMediaKind.audio => Icons.audiotrack_outlined,
    NowMediaKind.coordinates => Icons.place_outlined,
    _ => Icons.insert_drive_file_outlined,
  };
  String _label(NowMediaBindingPresentation media) =>
      media.label ??
      switch (media.kind) {
        NowMediaKind.image => 'Image',
        NowMediaKind.video => 'Vidéo',
        NowMediaKind.audio => 'Audio',
        NowMediaKind.pdf => 'PDF',
        NowMediaKind.document => 'Document',
        _ => 'Ressource',
      };

  Widget thumbnail(BuildContext context, NowMediaBindingPresentation item) =>
      SizedBox(
        width: 84,
        height: 84,
        child: _touchable(
          context,
          item,
          ClipRRect(
            borderRadius: BorderRadius.circular(MakoloRadii.control),
            child: _image(item, compact: true),
          ),
        ),
      );

  Widget _image(
    NowMediaBindingPresentation item, {
    bool compact = false,
  }) => NowInlineMediaPreview(
    key: ValueKey((
      'now-image',
      profileId,
      actorSpaceId,
      item.resourceRef,
      item.url,
    )),
    media: item,
    api: api!,
    profileId: profileId!,
    actorSpaceId: actorSpaceId,
    placeholder: compact
        ? ColoredBox(color: Colors.transparent, child: Icon(_icon(item.kind)))
        : MakoloMediaPlaceholder(icon: _icon(item.kind), label: _label(item)),
  );

  Widget _touchable(
    BuildContext context,
    NowMediaBindingPresentation item,
    Widget child,
  ) => Semantics(
    button: true,
    label: 'Consulter ${_label(item)}',
    child: Material(
      type: MaterialType.transparency,
      child: InkWell(
        borderRadius: BorderRadius.circular(MakoloRadii.control),
        onTap: () => _open(context, item),
        child: child,
      ),
    ),
  );

  Widget lead(BuildContext context, NowMediaBindingPresentation item) =>
      Padding(
        padding: const EdgeInsets.only(bottom: MakoloSpacing.sm),
        child: _touchable(
          context,
          item,
          MakoloMediaFrame(
            aspect: item.aspect == 'portrait'
                ? MakoloMediaAspect.document
                : item.aspect == 'square'
                ? MakoloMediaAspect.square
                : MakoloMediaAspect.landscape,
            semanticLabel: _label(item),
            placeholder: MakoloMediaPlaceholder(
              icon: _icon(item.kind),
              label: _label(item),
            ),
            child: item.kind == NowMediaKind.image ? _image(item) : null,
          ),
        ),
      );

  Widget support(BuildContext context, NowMediaBindingPresentation item) =>
      Padding(
        padding: const EdgeInsets.only(bottom: MakoloSpacing.xs),
        child: _touchable(
          context,
          item,
          Row(
            children: [
              if (item.kind == NowMediaKind.image)
                SizedBox(
                  width: 56,
                  height: 56,
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(MakoloRadii.control),
                    child: _image(item, compact: true),
                  ),
                )
              else
                SizedBox(width: 48, height: 48, child: Icon(_icon(item.kind))),
              const SizedBox(width: MakoloSpacing.sm),
              Expanded(
                child: Text(
                  _label(item),
                  style: Theme.of(context).textTheme.bodyMedium,
                ),
              ),
              const Icon(Icons.open_in_full_rounded, size: 18),
            ],
          ),
        ),
      );

  void _open(BuildContext context, NowMediaBindingPresentation item) {
    final client = api;
    if (client == null ||
        !scope.allows(situation.identity, item, profileId, actorSpaceId)) {
      return;
    }
    final navigator = Navigator.of(context);
    final generation = scope.generation;
    final gallery = item.kind == NowMediaKind.image
        ? readable
              .where((binding) => binding.kind == NowMediaKind.image)
              .toList()
        : const <NowMediaBindingPresentation>[];
    MaterialPageRoute<void> route(NowMediaBindingPresentation media) {
      final lease = scope.leaseFor(
        situation.identity,
        media,
        profileId,
        actorSpaceId,
      );
      return MaterialPageRoute<void>(
        builder: (context) => NowMediaViewer(
          media: media,
          api: client,
          profileId: profileId,
          actorSpaceId: actorSpaceId,
          scope: scope,
          situationIdentity: situation.identity,
          scopeGeneration: generation,
          scopeLease: lease,
          gallery: gallery,
          onGalleryOpen: (next) {
            if (scope.generation == generation &&
                scope.allows(
                  situation.identity,
                  next,
                  profileId,
                  actorSpaceId,
                )) {
              navigator.pushReplacement<void, void>(route(next));
            }
          },
        ),
      );
    }

    navigator.push(route(item));
  }
}

/// The same edge-to-edge, subtly separated N1 geometry as Discover.
/// Situations remain owner-backed next steps, never arbitrary feed posts.
class _NowSituationUnit extends StatelessWidget {
  const _NowSituationUnit({
    required this.situation,
    required this.selected,
    required this.onSelect,
    required this.onOpenOwner,
    required this.api,
    required this.profileId,
    required this.actorSpaceId,
    required this.mediaScope,
  });

  final NowSituationPresentation situation;
  final bool selected;
  final VoidCallback onSelect;
  final ValueChanged<StructuredDestination>? onOpenOwner;
  final MakoloApiClient? api;
  final String? profileId;
  final String? actorSpaceId;
  final NowMediaAccessScope mediaScope;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final contextLabel = _distinctPresentationText(situation.humanContext, [
      situation.meaning,
    ]);
    final headline = nowDisplayHeadline(
      situation.meaning,
      situation.humanContext,
    );
    final title = contextLabel ?? headline;
    final description = contextLabel == null
        ? null
        : _distinctPresentationText(headline, [title]);
    final subject = _distinctPresentationText(situation.subject, [
      title,
      headline,
      situation.humanContext,
    ]);
    final whyNow = _distinctPresentationText(situation.whyNow, [
      situation.meaning,
      situation.humanContext,
      headline,
    ]);
    final consequence = _distinctPresentationText(situation.consequence, [
      situation.meaning,
      situation.humanContext,
      headline,
      situation.whyNow,
    ]);
    final delta = _distinctPresentationText(situation.delta, [
      title,
      headline,
      situation.whyNow,
    ]);
    final owner = situation.ownerDestination;
    final directPoint =
        onOpenOwner != null &&
        nowDirectPointHandoff(situation, actorSpaceId: actorSpaceId) != null;
    final canOpenOwner =
        owner != null &&
        onOpenOwner != null &&
        NowScreen.ownerPathFor(owner, actorSpaceId: actorSpaceId) != null &&
        situation.responseLabel != null &&
        situation.businessActions.isEmpty;

    final media = _NowMediaComposition(
      situation: situation,
      api: api,
      profileId: profileId,
      actorSpaceId: actorSpaceId,
      scope: mediaScope,
    );
    final recognition = selected ? null : media.recognition;
    final handoffLabel = situation.responseLabel == null
        ? null
        : nowDisplayHandoffLabel(
            situation.responseLabel!,
            situation.meaning,
            situation.humanContext,
          );
    return Semantics(
      container: true,
      explicitChildNodes: true,
      label: [title, ?description, ?consequence, ?whyNow].join('. '),
      child: DecoratedBox(
        decoration: BoxDecoration(
          color: selected
              ? theme.colorScheme.primary.withValues(alpha: 0.04)
              : theme.colorScheme.surface,
          border: Border(
            bottom: BorderSide(color: theme.colorScheme.outlineVariant),
          ),
        ),
        child: Padding(
          padding: const EdgeInsets.symmetric(
            horizontal: MakoloSpacing.md,
            vertical: MakoloSpacing.compact,
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (recognition != null) ...[
                    media.thumbnail(context, recognition),
                    const SizedBox(width: MakoloSpacing.compact),
                  ],
                  Expanded(
                    child: InkWell(
                      key: directPoint
                          ? ValueKey('now-point-direct-${situation.identity}')
                          : null,
                      onTap: onSelect,
                      child: Padding(
                        padding: const EdgeInsets.symmetric(
                          vertical: MakoloSpacing.xs,
                        ),
                        child: Text(
                          title,
                          style:
                              situation.emphasis ==
                                  NowPresentationEmphasis.primary
                              ? theme.textTheme.titleLarge
                              : theme.textTheme.titleMedium,
                        ),
                      ),
                    ),
                  ),
                  if (!directPoint)
                    IconButton(
                      key: ValueKey('now-focus-${situation.identity}'),
                      tooltip: 'Approfondir la situation',
                      onPressed: onSelect,
                      icon: const Icon(Icons.article_outlined, size: 20),
                    ),
                ],
              ),
              if (subject != null) ...[
                const SizedBox(height: MakoloSpacing.xs),
                Text(
                  subject,
                  style: theme.textTheme.labelMedium?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
              ],
              if (description != null) ...[
                const SizedBox(height: MakoloSpacing.xs),
                Text(description, style: theme.textTheme.bodyMedium),
              ],
              if (delta != null) ...[
                const SizedBox(height: MakoloSpacing.xs),
                Text(
                  delta,
                  style: theme.textTheme.bodyMedium?.copyWith(
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ],
              if (consequence != null) ...[
                const SizedBox(height: MakoloSpacing.sm),
                Text(
                  consequence,
                  style: theme.textTheme.bodyMedium?.copyWith(
                    color: theme.colorScheme.primary,
                  ),
                ),
              ],
              if (whyNow != null) ...[
                const SizedBox(height: MakoloSpacing.sm),
                Text(
                  whyNow,
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
              ],
              if (!selected)
                _NowSemanticContent(
                  situation: situation,
                  compact: true,
                  api: api,
                  profileId: profileId,
                  actorSpaceId: actorSpaceId,
                  mediaScope: mediaScope,
                  skipRecognition: true,
                  onOpenOwner: onOpenOwner,
                ),
              if (situation.metadata.isNotEmpty) ...[
                const SizedBox(height: MakoloSpacing.sm),
                MakoloMetadata(
                  items: [
                    for (final item in situation.metadata)
                      MakoloMetadataItem(item),
                  ],
                ),
              ],
              if (canOpenOwner && !selected) ...[
                const SizedBox(height: MakoloSpacing.xs),
                if (handoffLabel == 'Voir les détails')
                  TextButton.icon(
                    onPressed: () => onOpenOwner!(owner),
                    icon: const Icon(Icons.arrow_forward_rounded),
                    label: const Text('Ouvrir'),
                  )
                else
                  TextButton.icon(
                    onPressed: () => onOpenOwner!(owner),
                    icon: const Icon(Icons.arrow_forward_rounded),
                    label: Text(handoffLabel!),
                  ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _NowDepth extends StatelessWidget {
  const _NowDepth({
    required this.situation,
    required this.onClose,
    required this.onOpenOwner,
    required this.api,
    required this.profileId,
    required this.actorSpaceId,
    required this.mediaScope,
  });

  final NowSituationPresentation situation;
  final VoidCallback onClose;
  final ValueChanged<StructuredDestination>? onOpenOwner;
  final MakoloApiClient? api;
  final String? profileId;
  final String? actorSpaceId;
  final NowMediaAccessScope mediaScope;

  Widget _section(String title, String content) => Padding(
    padding: const EdgeInsets.only(top: MakoloSpacing.lg),
    child: MakoloSection(
      title: title,
      padding: EdgeInsets.zero,
      child: Text(content),
    ),
  );

  @override
  Widget build(BuildContext context) {
    final topology = topologyFor(situation);
    final ownerDestination = situation.ownerDestination;
    final canOpenOwner =
        ownerDestination != null &&
        NowScreen.ownerPathFor(ownerDestination, actorSpaceId: actorSpaceId) !=
            null &&
        situation.responseLabel != null &&
        onOpenOwner != null &&
        situation.businessActions.isEmpty;
    final contextLabel = _distinctPresentationText(situation.humanContext, [
      situation.meaning,
    ]);
    final whyNow = _distinctPresentationText(situation.whyNow, [
      situation.meaning,
      situation.humanContext,
    ]);
    final consequence = _distinctPresentationText(situation.consequence, [
      situation.meaning,
      situation.whyNow,
    ]);
    final delta = _distinctPresentationText(situation.delta, [
      situation.meaning,
      situation.humanContext,
      situation.whyNow,
    ]);
    final subject = _distinctPresentationText(situation.subject, [
      situation.humanContext,
      situation.meaning,
    ]);
    final firstVisual =
        topology == NowTopology.media ||
        topology == NowTopology.waiting ||
        topology == NowTopology.composition;
    final detail = _NowSemanticContent(
      situation: situation,
      api: api,
      profileId: profileId,
      actorSpaceId: actorSpaceId,
      mediaScope: mediaScope,
      onOpenOwner: onOpenOwner,
    );

    return SingleChildScrollView(
      key: ValueKey('now-n2-scroll-${situation.identity}'),
      padding: const EdgeInsets.symmetric(vertical: MakoloSpacing.xl),
      child: MakoloFocusPane(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Align(
              alignment: AlignmentDirectional.centerStart,
              child: MakoloActionButton(
                label: 'Maintenant',
                onPressed: onClose,
                icon: Icons.arrow_back_rounded,
                appearance: MakoloActionAppearance.quiet,
              ),
            ),
            const SizedBox(height: MakoloSpacing.md),
            if (contextLabel != null) ...[
              Text(
                contextLabel,
                style: Theme.of(context).textTheme.titleMedium?.copyWith(
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: MakoloSpacing.sm),
            ],
            Text(
              nowDisplayHeadline(situation.meaning, situation.humanContext),
              style: Theme.of(context).textTheme.headlineMedium,
            ),
            if (subject != null) _section('Sujet', subject),
            if (delta != null) _section('Ce qui a changé', delta),
            // S2, S4 and S5 lead with their evidence, waiting state or
            // relation. S1 and S3 lead with meaning and consequences.
            if (firstVisual) ...[
              const SizedBox(height: MakoloSpacing.md),
              detail,
            ],
            if (consequence != null) _section('Ce que ça change', consequence),
            if (whyNow != null) _section('Pourquoi maintenant', whyNow),
            if (!firstVisual) ...[
              const SizedBox(height: MakoloSpacing.md),
              detail,
            ],
            if (situation.makoloPreparation.isNotEmpty) ...[
              const SizedBox(height: MakoloSpacing.lg),
              MakoloSection(
                title: 'Déjà préparé',
                padding: EdgeInsets.zero,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    for (final item in situation.makoloPreparation) Text(item),
                  ],
                ),
              ),
            ],
            if (situation.metadata.isNotEmpty) ...[
              const SizedBox(height: MakoloSpacing.lg),
              MakoloMetadata(
                items: [
                  for (final item in situation.metadata)
                    MakoloMetadataItem(item),
                ],
              ),
            ],
            if (canOpenOwner) ...[
              const SizedBox(height: MakoloSpacing.xl),
              if (nowDisplayHandoffLabel(
                    situation.responseLabel!,
                    situation.meaning,
                    situation.humanContext,
                  ) ==
                  'Voir les détails')
                MakoloActionButton(
                  label: 'Ouvrir',
                  onPressed: () => onOpenOwner!(ownerDestination),
                  appearance: MakoloActionAppearance.quiet,
                )
              else
                MakoloActionButton(
                  onPressed: () => onOpenOwner!(ownerDestination),
                  appearance: MakoloActionAppearance.primary,
                  label: nowDisplayHandoffLabel(
                    situation.responseLabel!,
                    situation.meaning,
                    situation.humanContext,
                  ),
                ),
            ],
          ],
        ),
      ),
    );
  }
}

class _NowUnavailable extends StatelessWidget {
  const _NowUnavailable();

  @override
  Widget build(BuildContext context) {
    return const MakoloContentFrame(
      child: Center(
        child: Padding(
          padding: EdgeInsets.all(MakoloSpacing.inner),
          child: Text('Impossible d’afficher votre situation pour le moment.'),
        ),
      ),
    );
  }
}

class _NowCalm extends StatelessWidget {
  const _NowCalm();

  @override
  Widget build(BuildContext context) {
    return MakoloContentFrame(
      maxContentWidth: MakoloLayout.calmMaxWidth,
      child: ListView(
        padding: const EdgeInsets.symmetric(
          vertical: MakoloSpacing.exceptional,
        ),
        children: [
          Text(
            'Tout est en ordre. ✓',
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.headlineMedium,
          ),
        ],
      ),
    );
  }
}
