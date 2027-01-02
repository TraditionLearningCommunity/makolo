import 'dart:async';

import 'package:flutter/material.dart';

import '../../design/action_controls.dart';
import '../../design/behavior_states.dart';

import '../../data/local/profile_store.dart';
import '../../design/makolo_components.dart';
import '../../design/makolo_theme.dart';
import '../../sync/freshness.dart';
import 'access_repository.dart';
import 'access_selector.dart';

class AccessCollectionScreen extends StatefulWidget {
  const AccessCollectionScreen({
    super.key,
    required this.repository,
    required this.onOpenAccess,
    this.onOpenHistory,
  });

  final AccessRepository repository;
  final ValueChanged<String> onOpenAccess;
  final VoidCallback? onOpenHistory;

  @override
  State<AccessCollectionScreen> createState() => _AccessCollectionScreenState();
}

class _AccessCollectionScreenState extends State<AccessCollectionScreen>
    with WidgetsBindingObserver {
  static const _mine = 'beneficiary';
  static const _forOther = 'purchased_for_other';

  String _relationship = _mine;
  int _epoch = 0;
  bool _refreshing = false;
  bool _loadingMore = false;
  bool _loadFailed = false;
  bool _canLoadNext = false;
  String? _completedRequest;
  _AccessCollectionView? _visibleView;
  final ScrollController _scroll = ScrollController();
  late Stream<List<StoredProjection>> _pages;
  late Stream<AccessSourceState> _source;
  late Stream<Set<String>> _revoked;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _scroll.addListener(_checkEnd);
    _revoked = widget.repository.watchRevokedCollectionRelationships();
    _pages = widget.repository.watchCollectionPages();
    _source = widget.repository.watchCollectionSource(
      relationship: _relationship,
    );
    unawaited(_ensureFirstPage());
  }

  @override
  void didUpdateWidget(covariant AccessCollectionScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.repository != widget.repository) {
      _resetRequests();
      _pages = widget.repository.watchCollectionPages();
      _revoked = widget.repository.watchRevokedCollectionRelationships();
      _source = widget.repository.watchCollectionSource(
        relationship: _relationship,
      );
      unawaited(_ensureFirstPage());
    }
  }

  @override
  void dispose() {
    _epoch++;
    WidgetsBinding.instance.removeObserver(this);
    _scroll.dispose();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) unawaited(_refreshFirst());
  }

  void _resetRequests() {
    _epoch++;
    _refreshing = false;
    _loadingMore = false;
    _loadFailed = false;
    _canLoadNext = false;
    _completedRequest = null;
    _visibleView = null;
  }

  bool _isCurrent(int epoch) => mounted && epoch == _epoch;

  void _checkEnd() {
    final view = _visibleView;
    if (!_scroll.hasClients ||
        _scroll.position.extentAfter >= 480 ||
        !_canLoadNext ||
        _loadFailed ||
        _refreshing ||
        _loadingMore ||
        view == null ||
        !view.hasMore) {
      return;
    }
    unawaited(_loadMore(view));
  }

  Future<void> _ensureFirstPage() => _refreshFirst();

  Future<void> _refreshFirst() async {
    if (_refreshing) return;
    final epoch = _epoch;
    final repository = widget.repository;
    final relationship = _relationship;
    setState(() {
      _refreshing = true;
      _loadFailed = false;
      _completedRequest = null;
    });
    try {
      // Cached information remains readable while the owner is rechecked.
      await repository.refreshCollectionPage(
        relationship: relationship,
        offset: 0,
      );
      if (_isCurrent(epoch)) {
        unawaited(
          _warmPage(
            repository: repository,
            relationship: relationship,
            offset: 0,
            epoch: epoch,
          ),
        );
      }
    } on Object {
      // Keep any cached owner projection readable.
    } finally {
      if (_isCurrent(epoch)) setState(() => _refreshing = false);
    }
  }

  Future<void> _loadMore(_AccessCollectionView view) async {
    final epoch = _epoch;
    final repository = widget.repository;
    final relationship = _relationship;
    final requestKey = '$relationship:${view.nextOffset}';
    if (!identical(view, _visibleView) ||
        _loadingMore ||
        _loadFailed ||
        !view.hasMore ||
        !_canLoadNext ||
        _completedRequest == requestKey) {
      return;
    }
    setState(() => _loadingMore = true);
    try {
      await repository.refreshCollectionPage(
        relationship: relationship,
        offset: view.nextOffset,
      );
      final source = await repository.readCollectionSource(
        relationship: relationship,
        offset: view.nextOffset,
      );
      final received = await repository.readCollectionPage(
        relationship: relationship,
        offset: view.nextOffset,
      );
      if (source.invalidated ||
          source.lastErrorCode != null ||
          source.lastSuccessAt == null ||
          received == null ||
          !_AccessCollectionView.acceptsPage(
            received,
            relationship: relationship,
            offset: view.nextOffset,
          )) {
        throw StateError('Access continuation unavailable');
      }
      if (!_isCurrent(epoch)) return;
      _completedRequest = requestKey;
      unawaited(
        _warmPage(
          repository: repository,
          relationship: relationship,
          offset: view.nextOffset,
          epoch: epoch,
        ),
      );
    } on Object {
      if (_isCurrent(epoch)) {
        setState(() => _loadFailed = true);
      }
    } finally {
      if (_isCurrent(epoch)) {
        setState(() => _loadingMore = false);
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted) _checkEnd();
        });
      }
    }
  }

  Future<void> _warmPage({
    required AccessRepository repository,
    required String relationship,
    required int offset,
    required int epoch,
  }) async {
    final source = await repository.readCollectionSource(
      relationship: relationship,
      offset: offset,
    );
    if (source.invalidated ||
        source.lastErrorCode != null ||
        source.lastSuccessAt == null) {
      return;
    }
    final page = await repository.readCollectionPage(
      relationship: relationship,
      offset: offset,
    );
    final rows = page?.payload['items'];
    if (rows is! List || !_isCurrent(epoch)) return;
    final ids = <String>[];
    for (final raw in rows) {
      final entry = _map(raw);
      final identity = _map(entry['identity']);
      final id = _string(identity['id']);
      if (id != null) ids.add(id);
    }
    await repository.warmKnownDetails(ids);
  }

  void _selectRelationship(String relationship) {
    if (_relationship == relationship) return;
    setState(() {
      _resetRequests();
      _relationship = relationship;
      _source = widget.repository.watchCollectionSource(
        relationship: _relationship,
      );
    });
    unawaited(_ensureFirstPage());
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Mes accès')),
      body: StreamBuilder<List<StoredProjection>>(
        key: ObjectKey(widget.repository),
        stream: _pages,
        initialData: const [],
        builder: (context, pagesSnapshot) {
          final pages = pagesSnapshot.data ?? const <StoredProjection>[];
          final view = _AccessCollectionView.fromPages(
            pages,
            relationship: _relationship,
          );
          final hasKnownFirstPage = pages.any(
            (page) => _AccessCollectionView.acceptsPage(
              page,
              relationship: _relationship,
              offset: 0,
            ),
          );
          return StreamBuilder<Set<String>>(
            stream: _revoked,
            builder: (context, revokedSnapshot) {
              // Do not show another page while waiting for the authority state.
              if (!revokedSnapshot.hasData) return const MakoloLoadingState();
              final revoked = revokedSnapshot.data!.contains(_relationship);
              return StreamBuilder<AccessSourceState>(
                key: ValueKey(_relationship),
                stream: _source,
                initialData: AccessSourceState.unknown,
                builder: (context, sourceSnapshot) {
                  final source =
                      sourceSnapshot.data ?? AccessSourceState.unknown;
                  final emptyConfirmed =
                      view.coverageComplete &&
                      hasKnownFirstPage &&
                      source.lastErrorCode == null &&
                      source.reachability != ReachabilityState.unreachable;
                  _visibleView = view;
                  _canLoadNext =
                      hasKnownFirstPage &&
                      !source.invalidated &&
                      !revoked &&
                      source.reachability != ReachabilityState.unreachable;
                  WidgetsBinding.instance.addPostFrameCallback((_) {
                    if (mounted) _checkEnd();
                  });
                  return RefreshIndicator(
                    onRefresh: _refreshFirst,
                    child: ListView(
                      controller: _scroll,
                      key: PageStorageKey<String>(
                        'personal-accesses-$_relationship',
                      ),
                      physics: const AlwaysScrollableScrollPhysics(),
                      padding: const EdgeInsets.all(MakoloSpacing.inner),
                      children: [
                        Text(
                          'Mes billets, invitations et droits disponibles.',
                          style: Theme.of(context).textTheme.bodyMedium
                              ?.copyWith(
                                color: Theme.of(context)
                                    .colorScheme
                                    .onSurfaceVariant,
                              ),
                        ),
                        const SizedBox(height: MakoloSpacing.md),
                        Wrap(
                          spacing: MakoloSpacing.sm,
                          runSpacing: MakoloSpacing.sm,
                          children: [
                            ChoiceChip(
                              label: const Text('Pour moi'),
                              selected: _relationship == _mine,
                              onSelected: (_) => _selectRelationship(_mine),
                            ),
                            ChoiceChip(
                              label: const Text('Pour une autre personne'),
                              selected: _relationship == _forOther,
                              onSelected: (_) => _selectRelationship(_forOther),
                            ),
                          ],
                        ),
                        if (revoked || source.invalidated) ...[
                          const SizedBox(height: MakoloSpacing.lg),
                          const Text(
                            'Ces accès ne sont plus disponibles avec l’autorité actuelle. Actualisez après reconnexion.',
                            textAlign: TextAlign.center,
                          ),
                          MakoloActionButton(
                            label: 'Réessayer',
                            onPressed: _refreshing ? null : _refreshFirst,
                            appearance: MakoloActionAppearance.quiet,
                          ),
                        ] else ...[
                          if (source.reachability ==
                                  ReachabilityState.unreachable &&
                              hasKnownFirstPage) ...[
                            const SizedBox(height: MakoloSpacing.md),
                            Text(
                              'Dernières informations disponibles. '
                              'Votre droit sera vérifié à l’entrée.',
                              style: Theme.of(context).textTheme.bodySmall
                                  ?.copyWith(
                                    color: Theme.of(context)
                                        .colorScheme
                                        .onSurfaceVariant,
                                  ),
                            ),
                          ],
                          const SizedBox(height: MakoloSpacing.lg),
                          if (view.items.isEmpty)
                            Padding(
                              padding: const EdgeInsets.symmetric(
                                vertical: MakoloSpacing.xl,
                              ),
                              child: _refreshing || _loadingMore
                                  ? const Center(
                                      child:
                                          CircularProgressIndicator.adaptive(),
                                    )
                                  : Column(
                                      children: [
                                        Text(
                                          !emptyConfirmed
                                              ? 'Vos accès ne sont pas encore '
                                                    'disponibles sur cet appareil.'
                                              : _relationship == _mine
                                              ? 'Aucun accès disponible pour le moment.'
                                              : 'Aucun accès obtenu pour une autre personne.',
                                          textAlign: TextAlign.center,
                                        ),
                                        if (!emptyConfirmed &&
                                            (!view.hasMore ||
                                                !_canLoadNext)) ...[
                                          const SizedBox(
                                            height: MakoloSpacing.sm,
                                          ),
                                          MakoloActionButton(
                                            label: 'Réessayer',
                                            onPressed: _refreshFirst,
                                            icon: Icons.refresh_rounded,
                                            appearance:
                                                MakoloActionAppearance.quiet,
                                          ),
                                        ],
                                      ],
                                    ),
                            )
                          else
                            for (
                              var index = 0;
                              index < view.items.length;
                              index++
                            ) ...[
                              _AccessCollectionCard(
                                item: view.items[index],
                                onOpen: () =>
                                    widget.onOpenAccess(view.items[index].id),
                              ),
                              if (index < view.items.length - 1)
                                const SizedBox(height: MakoloSpacing.sm),
                            ],
                          if (_loadingMore &&
                              view.hasMore &&
                              view.items.isNotEmpty)
                            const Center(
                              child: Padding(
                                padding: EdgeInsets.all(MakoloSpacing.md),
                                child: CircularProgressIndicator.adaptive(),
                              ),
                            ),
                          if (_loadFailed && view.hasMore && _canLoadNext)
                            Center(
                              child: MakoloActionButton(
                                label: 'Réessayer',
                                onPressed: () {
                                  setState(() => _loadFailed = false);
                                  unawaited(_loadMore(view));
                                },
                                appearance: MakoloActionAppearance.quiet,
                              ),
                            ),
                          if (view.items.isNotEmpty &&
                              (!hasKnownFirstPage ||
                                  (!view.hasMore && !view.coverageComplete) ||
                                  source.reachability ==
                                      ReachabilityState.unreachable))
                            Center(
                              child: MakoloActionButton(
                                label: 'Réessayer',
                                onPressed: _refreshing ? null : _refreshFirst,
                                appearance: MakoloActionAppearance.quiet,
                              ),
                            ),
                        ],
                        if (_relationship == _mine &&
                            widget.onOpenHistory != null) ...[
                          const SizedBox(height: MakoloSpacing.lg),
                          MakoloActionButton(
                            label: 'Voir les accès terminés',
                            onPressed: widget.onOpenHistory,
                            icon: Icons.history_rounded,
                            appearance: MakoloActionAppearance.quiet,
                          ),
                        ],
                      ],
                    ),
                  );
                },
              );
            },
          );
        },
      ),
    );
  }
}

class _AccessCollectionCard extends StatelessWidget {
  const _AccessCollectionCard({required this.item, required this.onOpen});

  final _AccessCollectionItem item;
  final VoidCallback onOpen;

  MakoloStatusTone _stateTone(String state) {
    return switch (state.toLowerCase()) {
      'valide' || 'valid' => MakoloStatusTone.success,
      'en attente' || 'pending' => MakoloStatusTone.warning,
      'annulé' || 'annule' || 'cancelled' => MakoloStatusTone.error,
      _ => MakoloStatusTone.neutral,
    };
  }

  @override
  Widget build(BuildContext context) {
    final contextLine = [
      if (item.context != null) item.context!,
      if (item.windowLabel != null) item.windowLabel!,
      if (item.validity != null) item.validity!,
    ].join(' · ');

    return MakoloCard(
      onTap: onOpen,
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            Icons.badge_outlined,
            color: Theme.of(context).colorScheme.primary,
          ),
          const SizedBox(width: MakoloSpacing.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Text(
                        item.title,
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                    ),
                    const SizedBox(width: MakoloSpacing.sm),
                    Flexible(
                      child: MakoloStatus(
                        label: item.stateLabel,
                        tone: _stateTone(item.stateLabel),
                      ),
                    ),
                  ],
                ),
                if (contextLine.isNotEmpty) ...[
                  const SizedBox(height: MakoloSpacing.xs),
                  Text(
                    contextLine,
                    style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                    ),
                  ),
                ],
                if (item.holder != null) ...[
                  const SizedBox(height: MakoloSpacing.xs),
                  Row(
                    children: [
                      Icon(
                        Icons.person_outline_rounded,
                        size: 14,
                        color: Theme.of(context).colorScheme.onSurfaceVariant,
                      ),
                      const SizedBox(width: MakoloSpacing.xs),
                      Text(
                        'Pour ${item.holder!}',
                        style: Theme.of(context).textTheme.bodySmall?.copyWith(
                          color: Theme.of(context).colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ],
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(width: MakoloSpacing.sm),
          const Icon(Icons.chevron_right_rounded),
        ],
      ),
    );
  }
}

class _AccessCollectionView {
  const _AccessCollectionView({
    required this.items,
    required this.hasMore,
    required this.nextOffset,
    required this.coverageComplete,
  });

  final List<_AccessCollectionItem> items;
  final bool hasMore;
  final int nextOffset;
  final bool coverageComplete;

  static bool acceptsPage(
    StoredProjection page, {
    required String relationship,
    required int offset,
  }) {
    final metadata = _map(page.payload['page']);
    final declaredRelationship = page.payload['relationship'];
    final expectedKey =
        '$relationship:$offset:${AccessRepository.defaultCollectionLimit}';
    return page.kind == AccessRepository.collectionProjectionKind &&
        page.resourceKey == expectedKey &&
        (declaredRelationship == null ||
            declaredRelationship == relationship) &&
        page.payload['items'] is List &&
        metadata['offset'] == offset &&
        metadata['limit'] == AccessRepository.defaultCollectionLimit &&
        metadata['has_more'] is bool;
  }

  factory _AccessCollectionView.fromPages(
    List<StoredProjection> pages, {
    required String relationship,
  }) {
    final prefix = '$relationship:';
    final selected =
        pages
            .where(
              (page) =>
                  page.resourceKey.startsWith(prefix) &&
                  _offset(page) >= 0 &&
                  acceptsPage(
                    page,
                    relationship: relationship,
                    offset: _offset(page),
                  ),
            )
            .toList()
          ..sort((a, b) => _offset(a).compareTo(_offset(b)));

    if (selected.isEmpty) {
      return const _AccessCollectionView(
        items: [],
        hasMore: false,
        nextOffset: 0,
        coverageComplete: false,
      );
    }

    final seen = <String>{};
    final items = <_AccessCollectionItem>[];
    var nextOffset = 0;
    var hasMore = false;
    int? terminalOffset;
    for (final page in selected) {
      if (_offset(page) != nextOffset) {
        // A cached later page cannot attest the missing interval.
        break;
      }
      final metadata = _map(page.payload['page']);
      hasMore = metadata['has_more'] == true;
      nextOffset += AccessRepository.defaultCollectionLimit;
      if (!hasMore) {
        terminalOffset = _offset(page);
        break;
      }
    }

    var recognizable = true;
    for (final page in selected) {
      if (terminalOffset != null && _offset(page) > terminalOffset) break;
      // Keep authorized cached rows readable across a gap, without letting
      // them claim collection coverage or skip the next missing owner page.
      final rows = page.payload['items'] as List;
      for (final raw in rows) {
        final row = _map(raw);
        final identity = _map(row['identity']);
        final id = _string(identity['id']);
        final activity = _map(row['activity']);
        final title = _string(activity['title']);
        if (id == null || title == null) {
          recognizable = false;
          continue;
        }
        if (!seen.add(id)) continue;
        final state = _map(row['state']);
        final occurrence = _map(row['occurrence']);
        final timing = _map(occurrence['timing']);
        final place = _map(occurrence['place']);
        final validity = _map(row['validity']);
        final holder = _map(row['holder']);
        final rightDisplay = AccessRightDisplay.fromOwner(
          row['right_presentation'],
          stateCode: _string(state['code']),
          legacyLabel: _string(state['label']),
        );
        items.add(
          _AccessCollectionItem(
            id: id,
            title: title,
            stateLabel: rightDisplay.label,
            windowLabel: rightDisplay.windowLabel,
            context: _contextLabel(timing, place),
            validity: _validityLabel(validity),
            holder: _string(holder['display_name']),
          ),
        );
      }
    }

    return _AccessCollectionView(
      items: List.unmodifiable(items),
      hasMore: hasMore,
      nextOffset: nextOffset,
      coverageComplete: terminalOffset != null && recognizable,
    );
  }

  static int _offset(StoredProjection page) {
    final parts = page.resourceKey.split(':');
    if (parts.length >= 3) return int.tryParse(parts[1]) ?? 0;
    return 0;
  }
}

class _AccessCollectionItem {
  const _AccessCollectionItem({
    required this.id,
    required this.title,
    required this.stateLabel,
    this.context,
    this.windowLabel,
    this.validity,
    this.holder,
  });

  final String id;
  final String title;
  final String stateLabel;
  final String? context;
  final String? windowLabel;
  final String? validity;
  final String? holder;
}

Map<String, dynamic> _map(Object? value) {
  if (value is Map<String, dynamic>) return value;
  if (value is Map) {
    return value.map((key, item) => MapEntry(key.toString(), item));
  }
  return const {};
}

String? _string(Object? value) {
  final text = value?.toString().trim();
  return text == null || text.isEmpty ? null : text;
}

String? _contextLabel(Map<String, dynamic> timing, Map<String, dynamic> place) {
  final placeName = _string(place['name']) ?? _string(place['locality']);
  final startAt = _dateTime(timing['start_at']);
  final startDate = _string(timing['start_date']);
  final parts = <String>[
    if (startAt != null) _shortDateTime(startAt) else ?startDate,
    ?placeName,
  ];
  return parts.isEmpty ? null : parts.join(' · ');
}

String? _validityLabel(Map<String, dynamic> validity) {
  final from = _dateTime(validity['from']);
  final until = _dateTime(validity['until']);
  if (from == null && until == null) return null;
  if (from != null && until != null) {
    if (_shortDate(from) == _shortDate(until)) {
      return 'Période prévue le ${_shortDate(from)} de ${_shortClock(from)} à ${_shortClock(until)} (heure locale)';
    }
    return 'Période prévue du ${_shortDateTime(from)} au ${_shortDateTime(until)} (heure locale)';
  }
  if (from != null) return 'À partir du ${_shortDateTime(from)} (heure locale)';
  return 'Jusqu’au ${_shortDateTime(until!)} (heure locale)';
}

String _shortDate(DateTime value) {
  final local = value.toLocal();
  return '${local.day.toString().padLeft(2, '0')}/${local.month.toString().padLeft(2, '0')}/${local.year}';
}

String _shortClock(DateTime value) {
  final local = value.toLocal();
  return '${local.hour.toString().padLeft(2, '0')}:${local.minute.toString().padLeft(2, '0')}';
}

String _shortDateTime(DateTime value) {
  final local = value.toLocal();
  return '${local.day.toString().padLeft(2, '0')}/${local.month.toString().padLeft(2, '0')} ${local.hour.toString().padLeft(2, '0')}:${local.minute.toString().padLeft(2, '0')}';
}

DateTime? _dateTime(Object? value) {
  final raw = _string(value);
  return raw == null ? null : DateTime.tryParse(raw);
}
