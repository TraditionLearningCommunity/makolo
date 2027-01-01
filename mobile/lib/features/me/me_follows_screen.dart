import 'dart:async';

import 'package:flutter/material.dart';

import '../../design/action_controls.dart';
import '../../design/behavior_primitives.dart';
import '../../design/makolo_patterns.dart';

import '../../data/local/profile_store.dart';
import '../../navigation/destination.dart';
import '../../network/makolo_api_client.dart';
import '../../repositories/personal_repository.dart';
import '../../sync/freshness.dart';
import '../../sync/owner_source_state.dart';
import '../../sync/sync_status.dart';
import '../../sync/sync_engine.dart';
import 'me_selector.dart';

/// The two follow families remain owned by their existing Profile/Space owners.
class MeFollowsScreen extends StatefulWidget {
  const MeFollowsScreen({
    super.key,
    required this.personal,
    required this.api,
    this.sync,
    required this.onOpenDestination,
  });

  final PersonalRepository personal;
  final MakoloApiClient api;
  final SyncEngine? sync;
  final bool Function(StructuredDestination destination) onOpenDestination;

  @override
  State<MeFollowsScreen> createState() => _MeFollowsScreenState();
}

class _MeFollowsScreenState extends State<MeFollowsScreen> {
  final ScrollController _scroll = ScrollController();
  late Stream<StoredProjection?> _projections;
  late Stream<OwnerSourceState> _sources;
  bool _loading = false;
  bool _failed = false;
  String? _lastRequest;
  StoredProjection? _current;
  bool _offline = false;
  int _generation = 0;
  String? _removing;
  final Set<String> _removed = {};

  @override
  void initState() {
    super.initState();
    _bind();
    _scroll.addListener(_checkEnd);
  }

  @override
  void didUpdateWidget(covariant MeFollowsScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.personal != oldWidget.personal || widget.api != oldWidget.api) {
      _generation++;
      _removed.clear();
      _removing = null;
      _bind();
      _lastRequest = null;
      _current = null;
      _failed = false;
      _loading = false;
    }
  }

  void _bind() {
    _projections = widget.personal.watchMe();
    _sources = widget.personal.watchMeSource();
  }

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  String? _pendingFamily(StoredProjection? snapshot) {
    final considerations = snapshot?.payload['considerations'];
    if (considerations is! Map) return null;
    for (final family in ['followed_spaces', 'followed_profiles']) {
      final collection = considerations[family];
      if (collection is Map && collection['has_more'] == true) return family;
    }
    return null;
  }

  bool _knownEmpty(StoredProjection projection) {
    final considerations = projection.payload['considerations'];
    if (considerations is! Map) return false;
    return ['followed_spaces', 'followed_profiles'].every((family) {
      final value = considerations[family];
      return value is Map && value['count'] == 0 && value['has_more'] == false;
    });
  }

  void _checkEnd() {
    if (!_scroll.hasClients ||
        _scroll.position.extentAfter >= 480 ||
        _offline ||
        _loading ||
        _removing != null ||
        _failed ||
        _pendingFamily(_current) == null) {
      return;
    }
    unawaited(_next());
  }

  Future<void> _next() async {
    final personal = widget.personal;
    final generation = _generation;
    if (_loading || _removing != null || _offline || _failed) return;
    StoredProjection? current;
    try {
      current = await personal.store.readProjection('personal.me');
    } on Object {
      if (_stillSame(generation, personal)) {
        setState(() => _failed = true);
      }
      return;
    }
    if (!_stillSame(generation, personal) || current == null) return;
    final family = _pendingFamily(current);
    if (family == null) return;
    final collection =
        (current.payload['considerations'] as Map)[family] as Map;
    final key =
        '${current.sourceGeneratedAt}:$family:${collection['next_offset']}';
    if (_lastRequest == key) return;
    _lastRequest = key;
    setState(() => _loading = true);
    try {
      await personal.loadMoreMe(
        api: widget.api,
        current: current,
        territory: 'considerations',
        family: family,
      );
      if (!_stillSame(generation, personal)) return;
      setState(() => _failed = false);
    } on Object {
      if (!_stillSame(generation, personal)) return;
      _lastRequest = null;
      setState(() => _failed = true);
    } finally {
      if (_stillSame(generation, personal)) {
        setState(() => _loading = false);
      }
    }
  }

  void _retry() {
    setState(() {
      _failed = false;
      _lastRequest = null;
    });
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _checkEnd();
    });
  }

  String _relationKey(MeItemPresentation item) =>
      '${item.followKind}:${item.followRelationId}';

  bool _stillSame(int generation, PersonalRepository personal) =>
      mounted &&
      generation == _generation &&
      identical(personal, widget.personal);

  Future<void> _remove(MeItemPresentation item) async {
    final kind = item.followKind;
    final relation = item.followRelationId;
    if (kind == null ||
        relation == null ||
        _offline ||
        _loading ||
        _removing != null) {
      return;
    }
    final generation = _generation;
    final personal = widget.personal;
    final key = _relationKey(item);
    setState(() => _removing = key);
    try {
      final response = await widget.api.delete(
        'api/v1/organizations/follows/owned/$kind/${Uri.encodeComponent(relation)}/',
        expectedProfileId: personal.store.profileId,
      );
      if (response.jsonObject()['followed'] != false) {
        throw const FormatException('État du suivi non confirmé');
      }
      if (!mounted || !_stillSame(generation, personal)) return;
      setState(() {
        _removed.add(key);
        _lastRequest = null;
      });
      showMakoloNotice(
        context,
        'Suivi retiré.',
        kind: MakoloNoticeKind.success,
      );
      try {
        await personal.reflectMeFollowRemoved(kind: kind, relationId: relation);
      } on Object {
        // The owner has confirmed. The next sync remains authoritative.
      }
      if (!_stillSame(generation, personal)) return;
      try {
        await widget.sync?.refreshPersonalMe();
      } on Object {
        // Never turn a confirmed removal into a failure of the action.
      }
    } on Object {
      if (mounted && _stillSame(generation, personal)) {
        showMakoloNotice(
          context,
          'Le retrait du suivi n’a pas pu être confirmé.',
          kind: MakoloNoticeKind.error,
        );
      }
    } finally {
      if (_stillSame(generation, personal)) setState(() => _removing = null);
    }
  }

  Widget _followTile(MeItemPresentation item, IconData icon, String eyebrow) {
    final key = _relationKey(item);
    final date = item.followedAt;
    return ListTile(
      key: ValueKey('follow-$key'),
      leading: CircleAvatar(child: Icon(icon)),
      title: Text(item.title, maxLines: 2, overflow: TextOverflow.ellipsis),
      subtitle: date == null
          ? null
          : Text(
              'Suivi depuis ${MaterialLocalizations.of(context).formatShortDate(date.toLocal())}',
            ),
      trailing: _removing == key
          ? const SizedBox(
              width: 20,
              height: 20,
              child: CircularProgressIndicator.adaptive(strokeWidth: 2),
            )
          : IconButton(
              tooltip: 'Ne plus suivre',
              icon: const Icon(Icons.person_remove_outlined),
              onPressed: _offline || _loading || _removing != null
                  ? null
                  : () => _remove(item),
            ),
      onTap: item.canOpen
          ? () => widget.onOpenDestination(item.destination)
          : null,
      onLongPress: () => showMakoloQuickPreview(
        context,
        title: item.title,
        eyebrow: eyebrow,
        summary: item.subtitle,
        icon: icon,
        facts: item.metadata,
        onOpen: item.canOpen
            ? () => widget.onOpenDestination(item.destination)
            : null,
        actionLabel: 'Ouvrir',
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final deviceOffline =
        SyncStatusScope.maybeOf(context)?.state == SyncVisualState.offline;
    return Scaffold(
      appBar: AppBar(title: const Text('Mes suivis')),
      body: StreamBuilder<OwnerSourceState>(
        key: ValueKey<String>(
          'me-follows-scope-${widget.personal.store.profileId}',
        ),
        stream: _sources,
        initialData: OwnerSourceState.unknown,
        builder: (context, sourceSnapshot) {
          final source = sourceSnapshot.data ?? OwnerSourceState.unknown;
          _offline =
              deviceOffline ||
              source.reachability == ReachabilityState.unreachable;
          if (source.invalidated) {
            return const Center(
              child: Text('Ces suivis ne sont plus accessibles.'),
            );
          }
          return StreamBuilder<StoredProjection?>(
            stream: _projections,
            builder: (context, snapshot) {
              final projection = snapshot.data;
              if (projection == null) {
                if (snapshot.connectionState == ConnectionState.waiting) {
                  return const MakoloSkeleton(lines: 3);
                }
                return const Center(
                  child: Text('Mes suivis sont momentanément indisponibles.'),
                );
              }
              final actor = projection.payload['actor'];
              if (actor is! Map ||
                  actor['type'] != 'profile' ||
                  actor['id']?.toString() != widget.personal.store.profileId) {
                return const Center(
                  child: Text('Ces suivis ne sont plus accessibles.'),
                );
              }
              _current = projection;
              final selection = const MeSelector().select(
                projection: projection,
                now: DateTime.now().toUtc(),
              );
              final items = selection.territories
                  .firstWhere(
                    (territory) =>
                        territory.presentation.key == 'considerations',
                  )
                  .items;
              final spaces = items
                  .where(
                    (item) =>
                        item.followKind == 'space' &&
                        !_removed.contains(_relationKey(item)),
                  )
                  .toList();
              final people = items
                  .where(
                    (item) =>
                        item.followKind == 'profile' &&
                        !_removed.contains(_relationKey(item)),
                  )
                  .toList();
              final pending = _pendingFamily(projection) != null;
              WidgetsBinding.instance.addPostFrameCallback((_) {
                if (mounted) _checkEnd();
              });
              return ListView(
                key: PageStorageKey<String>(
                  'me-followed-${widget.personal.store.profileId}',
                ),
                controller: _scroll,
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 36),
                physics: const AlwaysScrollableScrollPhysics(),
                children: [
                  if (spaces.isNotEmpty) ...[
                    Text(
                      'Espaces suivis',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    for (final item in spaces)
                      _followTile(
                        item,
                        Icons.apartment_rounded,
                        'Espace suivi',
                      ),
                  ],
                  if (people.isNotEmpty) ...[
                    const SizedBox(height: 12),
                    Text(
                      'Personnes suivies',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    for (final item in people)
                      _followTile(
                        item,
                        Icons.person_outline_rounded,
                        'Personne suivie',
                      ),
                  ],
                  if (spaces.isEmpty &&
                      people.isEmpty &&
                      _knownEmpty(projection))
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: 28),
                      child: Center(
                        child: Text(
                          'Aucune personne ou Espace suivi pour le moment.',
                        ),
                      ),
                    ),
                  if (spaces.isEmpty &&
                      people.isEmpty &&
                      !_knownEmpty(projection) &&
                      !pending &&
                      !_loading)
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: 28),
                      child: Center(
                        child: Text(
                          'Vos suivis ne sont pas encore tous disponibles.',
                        ),
                      ),
                    ),
                  if (_offline && pending)
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: 12),
                      child: Text('Suite disponible après reconnexion.'),
                    ),
                  if (_loading)
                    const Padding(
                      padding: EdgeInsets.all(16),
                      child: Center(
                        child: CircularProgressIndicator.adaptive(),
                      ),
                    ),
                  if (_failed)
                    Center(
                      child: MakoloActionButton(
                        label: 'Réessayer',
                        onPressed: _retry,
                        appearance: MakoloActionAppearance.quiet,
                      ),
                    ),
                ],
              );
            },
          );
        },
      ),
    );
  }
}
