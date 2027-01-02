import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../data/local/profile_store.dart';
import '../../design/makolo_theme.dart';
import '../../sync/owner_source_state.dart';
import '../resources/resource_presentation.dart';
import 'space_media_preview.dart';

class SpaceResourceFamilyScreen extends StatefulWidget {
  const SpaceResourceFamilyScreen({
    super.key,
    required this.runtime,
    required this.slug,
    required this.kind,
  });

  final AppRuntime runtime;
  final String slug;
  final String kind;

  @override
  State<SpaceResourceFamilyScreen> createState() =>
      _SpaceResourceFamilyScreenState();
}

class _SpaceResourceFamilyScreenState extends State<SpaceResourceFamilyScreen> {
  final _search = TextEditingController();
  bool _refreshing = false;
  bool _loadingMore = false;
  int _scopeEpoch = 0;

  static const _labels = <String, (String, IconData)>{
    'asset': ('Nos médias', Icons.photo_library_outlined),
    'template': ('Nos modèles', Icons.content_copy_outlined),
    'theme': ('Nos thèmes', Icons.palette_outlined),
    'credential': ('Titres émis', Icons.workspace_premium_outlined),
    'received_title': ('Titres reçus', Icons.verified_outlined),
  };

  SpaceActorContext? get _actor {
    final actor = widget.runtime.actorContext?.value;
    return actor is SpaceActorContext && actor.space.slug == widget.slug
        ? actor
        : null;
  }

  bool get _supported => _labels.containsKey(widget.kind);

  @override
  void initState() {
    super.initState();
    widget.runtime.actorContext?.addListener(_actorChanged);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) unawaited(_ensure());
    });
  }

  @override
  void didUpdateWidget(covariant SpaceResourceFamilyScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.runtime != widget.runtime) {
      oldWidget.runtime.actorContext?.removeListener(_actorChanged);
      widget.runtime.actorContext?.addListener(_actorChanged);
    }
    if (oldWidget.runtime != widget.runtime ||
        oldWidget.slug != widget.slug ||
        oldWidget.kind != widget.kind) {
      _scopeEpoch++;
      _refreshing = false;
      _loadingMore = false;
      unawaited(_ensure());
    }
  }

  @override
  void dispose() {
    widget.runtime.actorContext?.removeListener(_actorChanged);
    _search.dispose();
    super.dispose();
  }

  void _actorChanged() {
    if (!mounted) return;
    _scopeEpoch++;
    setState(() {
      _refreshing = false;
      _loadingMore = false;
    });
    unawaited(_ensure());
  }

  Future<void> _ensure() async {
    final actor = _actor;
    final repository = widget.runtime.space;
    if (!_supported ||
        actor == null ||
        repository == null ||
        repository.sync == null) {
      return;
    }
    try {
      await repository.ensureResourceFamily(actor.space, widget.kind);
    } on Object {
      // Local-first: a previously acquired family remains readable.
    }
  }

  Future<void> _refresh() async {
    if (_refreshing || _loadingMore) return;
    final actor = _actor;
    final repository = widget.runtime.space;
    if (!_supported ||
        actor == null ||
        repository == null ||
        repository.sync == null) {
      return;
    }
    final expected = actor.space.id;
    final epoch = _scopeEpoch;
    setState(() => _refreshing = true);
    try {
      await repository.refreshResourceFamily(actor.space, widget.kind);
    } on Object {
      // Keep the last acquired projection.
    } finally {
      if (mounted && epoch == _scopeEpoch && _actor?.space.id == expected) {
        setState(() => _refreshing = false);
      }
    }
  }

  Future<void> _loadMore() async {
    final actor = _actor;
    final repository = widget.runtime.space;
    if (_loadingMore ||
        _refreshing ||
        actor == null ||
        repository == null ||
        repository.sync == null) {
      return;
    }
    final epoch = _scopeEpoch;
    setState(() => _loadingMore = true);
    try {
      await repository.loadMoreResourceFamily(actor.space, widget.kind);
    } on Object {
      // Owner source records the failure; retain only its usable projection.
    } finally {
      if (mounted &&
          epoch == _scopeEpoch &&
          _actor?.space.id == actor.space.id) {
        setState(() => _loadingMore = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final descriptor = _labels[widget.kind];
    final actor = _actor;
    final repository = widget.runtime.space;
    if (descriptor == null || actor == null || repository == null) {
      return _scaffold(
        title: descriptor?.$1 ?? 'Ressources',
        count: null,
        children: const [
          Padding(
            padding: EdgeInsets.symmetric(vertical: MakoloSpacing.xl),
            child: Center(child: Text('Cette ressource n’est pas disponible.')),
          ),
        ],
      );
    }

    final source = repository.resourceFamilySource(actor.space, widget.kind);
    return StreamBuilder<OwnerSourceState>(
      key: ValueKey((repository, actor.space.id, widget.kind)),
      stream: repository.watchSource(source),
      initialData: OwnerSourceState.unknown,
      builder: (context, sourceSnapshot) {
        final state = sourceSnapshot.data ?? OwnerSourceState.unknown;
        return StreamBuilder<StoredProjection?>(
          stream: repository.watchResourceFamily(actor.space, widget.kind),
          builder: (context, projectionSnapshot) {
            final observed = projectionSnapshot.data?.payload;
            final payload =
                observed?['space_id'] == actor.space.id &&
                    observed?['kind'] == widget.kind
                ? observed
                : null;
            final rows = _rows(payload?['items']);
            final count = payload?['count'] is num
                ? (payload!['count'] as num).toInt()
                : null;

            if (state.invalidated) {
              return _scaffold(
                title: descriptor.$1,
                count: null,
                children: const [
                  Padding(
                    padding: EdgeInsets.symmetric(vertical: MakoloSpacing.xl),
                    child: Center(
                      child: Text(
                        'Cette ressource n’est plus accessible dans ce contexte.',
                      ),
                    ),
                  ),
                ],
              );
            }

            final children = <Widget>[
              if (payload == null)
                Padding(
                  padding: const EdgeInsets.symmetric(
                    vertical: MakoloSpacing.xl,
                  ),
                  child: Center(
                    child:
                        state.lastErrorCode == null &&
                            repository.sync != null &&
                            (_refreshing || state.lastSuccessAt == null)
                        ? const CircularProgressIndicator.adaptive()
                        : const Text(
                            'Cette collection n’a pas encore pu être consultée.',
                          ),
                  ),
                )
              else if (rows.isEmpty &&
                  count == 0 &&
                  payload['has_more'] != true)
                Padding(
                  padding: const EdgeInsets.symmetric(
                    vertical: MakoloSpacing.xl,
                  ),
                  child: Center(child: Text(_emptyLabel(widget.kind))),
                )
              else
                for (final row in rows)
                  Padding(
                    padding: const EdgeInsets.only(bottom: MakoloSpacing.sm),
                    child: Card(
                      child: ListTile(
                        leading:
                            widget.kind == 'asset' &&
                                _text(_map(row['metadata'])['preview_path']) !=
                                    null
                            ? SpaceMediaPreview(
                                api: widget.runtime.api,
                                path: _text(
                                  _map(row['metadata'])['preview_path'],
                                )!,
                                width: 56,
                                height: 56,
                                borderRadius: 12,
                                showLoading: false,
                              )
                            : Icon(
                                descriptor.$2,
                                color: Theme.of(context).colorScheme.primary,
                              ),
                        title: Text(_text(row['title']) ?? 'Ressource'),
                        subtitle: _text(row['detail']) == null
                            ? null
                            : Text(_text(row['detail'])!),
                        trailing: const Icon(Icons.chevron_right_rounded),
                        onTap: () {
                          final documentId = _documentId(row);
                          if (documentId != null) {
                            context.push(
                              '/space/${widget.slug}/us/documents/$documentId',
                            );
                            return;
                          }
                          final id = _text(row['id']);
                          if (id == null) return;
                          context.push(
                            '/space/${widget.slug}/us/resources/'
                            '${widget.kind}/$id',
                          );
                        },
                      ),
                    ),
                  ),
              if (rows.isEmpty && payload != null && count != 0)
                const ListTile(title: Text('La sélection reste à compléter.')),
              if (payload?['has_more'] == true)
                TextButton(
                  onPressed:
                      _loadingMore || _refreshing || repository.sync == null
                      ? null
                      : _loadMore,
                  child: Text(_loadingMore ? 'Chargement…' : 'Voir la suite'),
                ),
              if (state.lastErrorCode != null && payload != null)
                const Text(
                  'Les dernières informations disponibles sont conservées.',
                ),
            ];

            return _scaffold(
              title: descriptor.$1,
              count:
                  state.lastErrorCode == null &&
                      payload?['_offset_traversal'] != true
                  ? count
                  : null,
              children: children,
            );
          },
        );
      },
    );
  }

  Widget _scaffold({
    required String title,
    required int? count,
    required List<Widget> children,
  }) => ResourceCollectionScaffold(
    title: title,
    count: count,
    searching: false,
    searchEnabled: false,
    searchController: _search,
    searchHint: '',
    onSearchChanged: (_) {},
    onOpenSearch: () {},
    onCloseSearch: () {},
    onRefresh: _refresh,
    refreshing: _refreshing || _loadingMore,
    storageKey: PageStorageKey<String>(
      'space-resource-family:${widget.runtime.space?.profileId}:${_actor?.space.id ?? widget.slug}:${widget.kind}',
    ),
    children: children,
  );

  static Map<String, dynamic> _map(Object? value) {
    if (value is Map<String, dynamic>) return value;
    if (value is Map) {
      return value.map((key, value) => MapEntry(key.toString(), value));
    }
    return const {};
  }

  static List<Map<String, dynamic>> _rows(Object? value) {
    if (value is! List) return const [];
    return [
      for (final item in value)
        if (item is Map)
          item.map((key, value) => MapEntry(key.toString(), value)),
    ];
  }

  static String? _text(Object? value) {
    final text = value?.toString().trim();
    return text == null || text.isEmpty ? null : text;
  }

  static String? _documentId(Map<String, dynamic> row) {
    if (row['owner'] != 'space_assets') return null;
    final id = _text(row['id']);
    return id != null && RegExp(r'^[0-9a-fA-F-]{36}$').hasMatch(id) ? id : null;
  }

  static String _emptyLabel(String kind) => switch (kind) {
    'asset' => 'Aucun média pour le moment.',
    'template' => 'Aucun modèle pour le moment.',
    'theme' => 'Aucun thème pour le moment.',
    'credential' => 'Aucun titre émis pour le moment.',
    'received_title' => 'Aucun titre reçu pour le moment.',
    _ => 'Aucune ressource pour le moment.',
  };
}
