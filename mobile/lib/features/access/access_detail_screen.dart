import 'dart:async';

import 'package:flutter/material.dart';

import '../../data/local/profile_store.dart';
import '../../design/behavior_primitives.dart';
import '../../design/behavior_states.dart';
import '../../design/makolo_components.dart';
import '../../design/makolo_patterns.dart';
import '../../design/makolo_theme.dart';
import '../../design/surface_states.dart';
import '../../presentation/projection_surface_adapter.dart';
import '../../selectors/projection_selector.dart';
import '../../sync/freshness.dart';
import 'access_repository.dart';
import 'access_selector.dart';

class AccessDetailScreen extends StatefulWidget {
  const AccessDetailScreen({
    super.key,
    required this.accessId,
    required this.repository,
    required this.onOpenDayOf,
    this.onOpenJourney,
    this.onOpenPresentation,
    this.onOpenCredential,
    this.onOpenTicketTransfer,
  });

  final String accessId;
  final AccessRepository repository;
  final void Function(DayOfHandoff handoff) onOpenDayOf;
  final void Function(String journeyId)? onOpenJourney;
  final VoidCallback? onOpenPresentation;
  final ValueChanged<String>? onOpenCredential;
  final Future<bool> Function(String, bool Function())? onOpenTicketTransfer;

  @override
  State<AccessDetailScreen> createState() => _AccessDetailScreenState();
}

class _AccessDetailScreenState extends State<AccessDetailScreen>
    with WidgetsBindingObserver {
  static const _selector = AccessDetailSelector();
  static const _surfaceAdapter = ProjectionSurfaceAdapter();

  bool _refreshing = false;
  bool _transferOpening = false,
      _transferUnavailable = false,
      _foreground = true;
  int _transferEpoch = 0;
  int _epoch = 0;
  late Stream<List<StoredProjection>> _pages;
  late Stream<Set<String>> _revoked;
  late Stream<StoredProjection?> _detail;
  late Stream<AccessSourceState> _source;

  void _bind() {
    _pages = widget.repository.watchCollectionPages();
    _revoked = widget.repository.watchRevokedCollectionRelationships();
    _detail = widget.repository.watchDetail(widget.accessId);
    _source = widget.repository.watchSource(widget.accessId);
  }

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _bind();
    unawaited(_refresh());
  }

  @override
  void didUpdateWidget(covariant AccessDetailScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.accessId != widget.accessId ||
        oldWidget.repository != widget.repository) {
      _epoch++;
      _refreshing = false;
      ++_transferEpoch;
      _transferUnavailable = false;
      _transferOpening = false;
      _bind();
      unawaited(_refresh());
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _foreground = true;
      unawaited(_refresh());
    } else if (state == AppLifecycleState.paused ||
        state == AppLifecycleState.detached) {
      _foreground = false;
      ++_transferEpoch;
      _transferOpening = false;
    }
  }

  @override
  void dispose() {
    _epoch++;
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  Future<void> _refresh() async {
    if (_refreshing) return;
    final epoch = _epoch;
    final repository = widget.repository;
    final accessId = widget.accessId;
    setState(() {
      _refreshing = true;
      _transferUnavailable = false;
    });
    try {
      await repository.refreshDetail(accessId);
    } on Object {
      // SyncSource records the owner failure and preserves usable local data.
    } finally {
      if (mounted && epoch == _epoch) setState(() => _refreshing = false);
    }
  }

  Future<void> _openTransfer(String path) async {
    if (_transferOpening || !_foreground || _transferUnavailable) return;
    final epoch = _transferEpoch;
    setState(() => _transferOpening = true);
    final opened = await widget.onOpenTicketTransfer!(
      path,
      () => mounted && _foreground && epoch == _transferEpoch,
    );
    if (!mounted || epoch != _transferEpoch) return;
    setState(() {
      _transferOpening = false;
      _transferUnavailable = !opened;
    });
    if (!opened) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Le transfert n’est pas disponible actuellement.'),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return StreamBuilder(
      key: ValueKey((widget.repository, widget.accessId)),
      stream: _pages,
      builder: (context, knownPagesSnapshot) => StreamBuilder<Set<String>>(
        stream: _revoked,
        builder: (context, revokedSnapshot) => StreamBuilder(
          stream: _detail,
          builder: (context, projectionSnapshot) {
            return StreamBuilder<AccessSourceState>(
              stream: _source,
              builder: (context, sourceSnapshot) {
                final canReadAuthority =
                    revokedSnapshot.hasData && sourceSnapshot.hasData;
                final projection = canReadAuthority
                    ? projectionSnapshot.data
                    : null;
                final source = sourceSnapshot.data ?? AccessSourceState.unknown;
                final detail = _selector.select(
                  projection: source.invalidated ? null : projection,
                  source: source,
                  now: DateTime.now(),
                );
                final known = !canReadAuthority || source.invalidated
                    ? null
                    : _selector.knownFromCollection(
                        pages:
                            (knownPagesSnapshot.data ??
                                    const <StoredProjection>[])
                                .where((page) {
                                  final relation = page.resourceKey
                                      .split(':')
                                      .first;
                                  return !(revokedSnapshot.data ??
                                          const <String>{})
                                      .contains(relation);
                                }),
                        accessId: widget.accessId,
                        now: DateTime.now(),
                      );
                final presentation = detail.available
                    ? detail
                    : (known ?? detail);
                final revoked = revokedSnapshot.data ?? const <String>{};
                final credentialPath =
                    !canReadAuthority ||
                        source.invalidated ||
                        revoked.contains('beneficiary')
                    ? null
                    : AccessRepository.credentialPathFromKnownPages(
                        knownPagesSnapshot.data ?? const <StoredProjection>[],
                        widget.accessId,
                      );
                final available = presentation.available;
                final unavailableWithoutContent =
                    !available &&
                    (source.invalidated || source.lastErrorCode != null) &&
                    !_refreshing;
                final surface = _surfaceAdapter.adapt(
                  projection: ProjectionPresentationModel(
                    available: available,
                    payload: source.invalidated ? null : projection?.payload,
                    freshness: presentation.freshness,
                    resources: const [],
                    drafts: const [],
                    pendingOperations: const [],
                  ),
                  availability: available
                      ? MakoloAvailabilityCue.content
                      : _refreshing || !canReadAuthority
                      ? MakoloAvailabilityCue.loading
                      : MakoloAvailabilityCue.initial,
                  reachability: source.reachability,
                  failure: unavailableWithoutContent
                      ? MakoloFailureCue.blocking
                      : MakoloFailureCue.none,
                  refreshing: _refreshing && available,
                );

                return Scaffold(
                  appBar: AppBar(
                    title: const Text('Accès'),
                    actions: [
                      IconButton(
                        tooltip: 'Actualiser',
                        onPressed: _refreshing ? null : _refresh,
                        icon: const Icon(Icons.refresh_rounded),
                      ),
                    ],
                  ),
                  body: MakoloNetworkContextFrame(
                    child: MakoloSurfaceStateView(
                      state: surface,
                      initialLoading: const MakoloLoadingState(
                        label: 'Chargement de l’accès…',
                      ),
                      blockingErrorMessage: 'Cet accès n’est pas disponible dans votre contexte actuel.',
                      onRetry: _refresh,
                      content: _AccessContent(
                        presentation: presentation,
                        onOpenDayOf: widget.onOpenDayOf,
                        onOpenJourney: widget.onOpenJourney,
                        onOpenPresentation: widget.onOpenPresentation,
                        onOpenTicketTransfer:
                            source.reachability !=
                                    ReachabilityState.reachable ||
                                source.invalidated ||
                                revoked.contains('beneficiary') ||
                                presentation.ticketTransferWeb == null ||
                                _transferOpening ||
                                _transferUnavailable ||
                                !_foreground ||
                                widget.onOpenTicketTransfer == null
                            ? null
                            : () => _openTransfer(
                                presentation.ticketTransferWeb!,
                              ),
                        onOpenCredential:
                            credentialPath == null ||
                                widget.onOpenCredential == null
                            ? null
                            : () => widget.onOpenCredential!(credentialPath),
                      ),
                    ),
                  ),
                );
              },
            );
          },
        ),
      ),
    );
  }
}

class _AccessContent extends StatelessWidget {
  const _AccessContent({
    required this.presentation,
    required this.onOpenDayOf,
    this.onOpenJourney,
    this.onOpenPresentation,
    this.onOpenCredential,
    this.onOpenTicketTransfer,
  });

  final AccessDetailPresentation presentation;
  final void Function(DayOfHandoff handoff) onOpenDayOf;
  final void Function(String journeyId)? onOpenJourney;
  final VoidCallback? onOpenPresentation;
  final VoidCallback? onOpenCredential;
  final VoidCallback? onOpenTicketTransfer;

  @override
  Widget build(BuildContext context) {
    final metadata = <MakoloMetadataItem>[
      if (!presentation.knownOnly && presentation.rightDisplay != null)
        MakoloMetadataItem(
          'État à la dernière lecture : ${presentation.rightDisplay!.label}',
          icon: Icons.info_outline_rounded,
        ),
      if (presentation.rightDisplay?.windowLabel != null)
        MakoloMetadataItem(
          presentation.rightDisplay!.windowLabel!,
          icon: Icons.schedule_rounded,
        ),
      if (presentation.occurrenceStartsAt != null)
        MakoloMetadataItem(
          'Prévu le ${_formatDateTime(context, presentation.occurrenceStartsAt!)}',
          icon: Icons.event_outlined,
        )
      else if (presentation.occurrenceStartDate != null)
        MakoloMetadataItem(
          'Date prévue : ${presentation.occurrenceStartDate}',
          icon: Icons.event_outlined,
        ),
      if (presentation.placeName != null)
        MakoloMetadataItem(presentation.placeName!, icon: Icons.place_outlined),
      if (presentation.placeAddress != null)
        MakoloMetadataItem(
          presentation.placeAddress!,
          icon: Icons.map_outlined,
        ),
      if (presentation.validFrom != null)
        MakoloMetadataItem(
          'Période prévue à partir du ${_formatDateTime(context, presentation.validFrom!)} (heure locale)',
          icon: Icons.schedule_rounded,
        ),
      if (presentation.validUntil != null)
        MakoloMetadataItem(
          'Période prévue jusqu’au ${_formatDateTime(context, presentation.validUntil!)} (heure locale)',
          icon: Icons.event_available_rounded,
        ),
      if (presentation.singleUse)
        const MakoloMetadataItem(
          'Usage unique',
          icon: Icons.looks_one_outlined,
        ),
    ];

    final relationshipCopy = presentation.relationship == 'purchased_for_other'
        ? 'Vous avez obtenu cet accès pour une autre personne.'
        : 'Cet accès vous concerne directement.';

    return ListView(
      key: const Key('access-detail-content'),
      padding: const EdgeInsets.only(bottom: MakoloSpacing.xl),
      children: [
        MakoloDetailHeader(
          eyebrow: 'Accès',
          title: presentation.activityTitle,
          subtitle: relationshipCopy,
          metadata: metadata,
        ),
        if (presentation.accessInstructions != null)
          Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: MakoloSpacing.inner,
              vertical: MakoloSpacing.sm,
            ),
            child: Text(
              'Consignes connues : ${presentation.accessInstructions}',
            ),
          ),
        if (presentation.knownOnly) ...[
          Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: MakoloSpacing.inner,
            ),
            child: Text(
              'Ces informations ont été enregistrées sur cet appareil. '
              'La validité de cet accès sera vérifiée lors du contrôle.',
            ),
          ),
          if (presentation.state != null)
            Padding(
              padding: const EdgeInsets.symmetric(
                horizontal: MakoloSpacing.inner,
                vertical: MakoloSpacing.sm,
              ),
              child: Text(
                'État lors de la dernière réception : '
                '${presentation.rightDisplay?.label ?? presentation.state}',
              ),
            ),
          if (presentation.holderName != null)
            Padding(
              padding: const EdgeInsets.symmetric(
                horizontal: MakoloSpacing.inner,
              ),
              child: Text('Bénéficiaire : ${presentation.holderName}'),
            ),
        ],
        if (onOpenCredential != null) ...[
          Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: MakoloSpacing.inner,
              vertical: MakoloSpacing.sm,
            ),
            child: FilledButton.tonalIcon(
              onPressed: onOpenCredential,
              icon: const Icon(Icons.qr_code_rounded),
              label: const Text('Préparer ou afficher mon QR'),
            ),
          ),
        ],
        if (onOpenTicketTransfer != null)
          Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: MakoloSpacing.inner,
            ),
            child: OutlinedButton.icon(
              onPressed: onOpenTicketTransfer,
              icon: const Icon(Icons.open_in_new),
              label: const Text('Gérer le transfert du billet (Web)'),
            ),
          ),
        if (onOpenPresentation != null && !presentation.knownOnly) ...[
          Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: MakoloSpacing.inner,
            ),
            child: FilledButton.tonalIcon(
              onPressed: onOpenPresentation,
              icon: const Icon(Icons.auto_awesome_mosaic_outlined),
              label: const Text('Voir la présentation'),
            ),
          ),
          const SizedBox(height: MakoloSpacing.lg),
        ],
        if (presentation.canOpenDayOf) ...[
          Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: MakoloSpacing.inner,
            ),
            child: MakoloAttentionBlock(
              title: 'Action réelle',
              body: 'Consultez les informations nécessaires au contrôle.',
              action: FilledButton.icon(
                onPressed: () => onOpenDayOf(presentation.dayOf!),
                icon: const Icon(Icons.directions_walk_rounded),
                label: const Text('Ouvrir l’action en cours'),
              ),
            ),
          ),
          const SizedBox(height: MakoloSpacing.xl),
        ],
        if (presentation.journeyId != null && onOpenJourney != null)
          MakoloSection(
            title: 'Démarche liée',
            child: MakoloCard(
              semanticLabel: 'Voir la démarche liée',
              onTap: () => onOpenJourney!(presentation.journeyId!),
              child: const Row(
                children: [
                  Icon(Icons.route_rounded),
                  SizedBox(width: MakoloSpacing.compact),
                  Expanded(child: Text('Voir la démarche')),
                  Icon(Icons.chevron_right_rounded),
                ],
              ),
            ),
          ),
      ],
    );
  }

  static String _formatDateTime(BuildContext context, DateTime value) {
    final local = value.toLocal();
    final localizations = MaterialLocalizations.of(context);
    return '${localizations.formatShortDate(local)} · '
        '${localizations.formatTimeOfDay(TimeOfDay.fromDateTime(local))}';
  }
}
