import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../data/local/profile_store.dart';
import '../features/discovery/discovery_repository.dart';
import '../design/makolo_theme.dart';
import '../navigation/avatar_sheet.dart';
import '../navigation/active_context_avatar.dart';
import '../navigation/destination.dart';
import '../navigation/primary_navigation.dart';
import '../navigation/shell_header.dart';
import '../sync/sync_status.dart';
import 'launch_preferences.dart';
import 'providers.dart';
import 'runtime/actor_context.dart';
import 'runtime/actor_context_controller.dart';
import 'session_recovery.dart';

export '../navigation/primary_navigation.dart' show MakoloMarkPrimaryNavigation;

class AppShell extends StatefulWidget {
  const AppShell({
    super.key,
    required this.navigationShell,
    required this.recovery,
    required this.runtime,
    this.onSwitchAccount,
    this.onLogout,
  });

  final StatefulNavigationShell navigationShell;
  final SessionRecoveryController recovery;
  final AppRuntime runtime;
  final VoidCallback? onSwitchAccount;
  final VoidCallback? onLogout;

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> with WidgetsBindingObserver {
  bool? _hasUnreadNotifications;
  bool? _hasConversationAttention;
  Stream<StoredProjection?>? _meStream;
  ActorContextController? _actorController;
  String? _rememberedPath;
  bool _refreshingShellSignals = false;
  bool _headerHidden = false;
  double _headerDrag = 0;
  Object? _headerScope;

  bool _canCollapseHeader(BuildContext context) {
    final media = MediaQuery.of(context);
    final focus = FocusManager.instance.primaryFocus?.context;
    final editingOrHeaderFocused =
        focus != null &&
        focus.mounted &&
        (focus.widget is EditableText ||
            focus.findAncestorWidgetOfExactType<EditableText>() != null ||
            focus.findAncestorWidgetOfExactType<MakoloPrimaryHeader>() != null);
    return (_headerKind == MakoloHeaderKind.now ||
            _headerKind == MakoloHeaderKind.discover) &&
        MakoloLayout.widthClassFor(media.size.width) ==
            MakoloWidthClass.compact &&
        !media.accessibleNavigation &&
        !media.disableAnimations &&
        media.textScaler.scale(16) <= 20 &&
        media.viewInsets.bottom == 0 &&
        FocusManager.instance.highlightMode != FocusHighlightMode.traditional &&
        !editingOrHeaderFocused &&
        _hasConversationAttention != true &&
        _hasUnreadNotifications != true;
  }

  void _revealHeader() {
    _headerDrag = 0;
    if (_headerHidden && mounted) {
      setState(() => _headerHidden = false);
    }
  }

  bool _onHeaderScroll(ScrollNotification notification) {
    if (notification.depth != 0 ||
        notification.context == null ||
        !TickerMode.valuesOf(notification.context!).enabled ||
        notification.metrics.axis != Axis.vertical ||
        notification.metrics.axisDirection != AxisDirection.down) {
      return false;
    }
    if (!_canCollapseHeader(context)) {
      _revealHeader();
      return false;
    }
    if (notification is ScrollStartNotification ||
        notification is ScrollEndNotification) {
      _headerDrag = 0;
    }
    if (notification is ScrollUpdateNotification &&
        notification.dragDetails != null) {
      final delta = notification.scrollDelta ?? 0;
      final metrics = notification.metrics;
      final longContent =
          metrics.maxScrollExtent - metrics.minScrollExtent >=
          metrics.viewportDimension / 2;
      if (!longContent ||
          metrics.extentBefore < 16 ||
          (_headerHidden && delta < 0)) {
        _revealHeader();
      } else if (!_headerHidden) {
        _headerDrag = delta <= 0 ? 0 : _headerDrag + delta;
        if (_headerDrag >= 64 && metrics.extentAfter >= 64) {
          setState(() => _headerHidden = true);
          _headerDrag = 0;
        }
      }
    }
    return false;
  }

  bool _onHeaderMetrics(ScrollMetricsNotification notification) {
    final metrics = notification.metrics;
    if (_headerHidden &&
        TickerMode.valuesOf(notification.context).enabled &&
        notification.depth == 0 &&
        metrics.axis == Axis.vertical &&
        (metrics.maxScrollExtent - metrics.minScrollExtent <
                metrics.viewportDimension / 2 ||
            metrics.extentBefore < 16)) {
      _revealHeader();
    }
    return false;
  }

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _meStream = widget.runtime.personal?.watchMe();
    _bindActorContext();
    unawaited(_refreshShellSignals());
  }

  void _bindActorContext() {
    _actorController?.removeListener(_onActorContextChanged);
    _actorController = widget.runtime.actorContext;
    _actorController?.addListener(_onActorContextChanged);
  }

  @override
  void didUpdateWidget(covariant AppShell oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.runtime.personal != widget.runtime.personal) {
      _meStream = widget.runtime.personal?.watchMe();
    }
    if (oldWidget.runtime.actorContext != widget.runtime.actorContext) {
      _bindActorContext();
    }
  }

  ActorContext get _actor =>
      widget.runtime.actorContext?.value ?? const PersonalActorContext();

  MakoloDestination get _currentDestination {
    final branch = MakoloDestination.forBranchIndex(
      widget.navigationShell.currentIndex,
    );
    return MakoloDestination.forActor(_actor, branch.door);
  }

  MakoloHeaderKind get _headerKind => switch (_currentDestination) {
    MakoloDestination.personalNow ||
    MakoloDestination.spaceNow => MakoloHeaderKind.now,
    MakoloDestination.personalDiscover ||
    MakoloDestination.spaceDiscover => MakoloHeaderKind.discover,
    MakoloDestination.personalContinuity => MakoloHeaderKind.ongoing,
    MakoloDestination.personalIdentity => MakoloHeaderKind.me,
    MakoloDestination.spaceContinuity => MakoloHeaderKind.work,
    MakoloDestination.spaceIdentity => MakoloHeaderKind.us,
  };

  void _onActorContextChanged() {
    if (!mounted) return;
    _revealHeader();
    setState(() {});
    final current = MakoloDestination.forBranchIndex(
      widget.navigationShell.currentIndex,
    );
    final target = MakoloDestination.forActor(_actor, current.door);
    if (target.branchIndex == widget.navigationShell.currentIndex) {
      _rememberDestination(target);
      return;
    }
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      widget.navigationShell.goBranch(
        target.branchIndex,
        initialLocation: true,
      );
      _rememberDestination(target);
    });
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _revealHeader();
      unawaited(_refreshShellSignals());
    }
  }

  Future<void> _refreshShellSignals() async {
    // Resume and secondary-screen callbacks can overlap on slow transports.
    // Presence is advisory: keep at most one pair of requests in flight.
    if (_refreshingShellSignals) return;
    _refreshingShellSignals = true;
    try {
      await _loadShellSignals();
    } finally {
      _refreshingShellSignals = false;
    }
  }

  Future<void> _loadShellSignals() async {
    final api = widget.runtime.api;
    if (api == null) {
      if (!mounted) return;
      setState(() {
        _hasConversationAttention = null;
        _hasUnreadNotifications = null;
      });
      return;
    }

    try {
      final response = await api.get(
        'api/v1/conversations/attention-presence/',
      );
      final value = response.jsonObject()['has_attention'];
      if (mounted && identical(api, widget.runtime.api)) {
        setState(
          () => _hasConversationAttention = value is bool ? value : null,
        );
      }
    } on Object {
      if (mounted && identical(api, widget.runtime.api)) {
        setState(() => _hasConversationAttention = null);
      }
    }

    try {
      final response = await api.get('api/v1/notifications/unread-presence/');
      final value = response.jsonObject()['has_unread'];
      if (mounted && identical(api, widget.runtime.api)) {
        setState(() => _hasUnreadNotifications = value is bool ? value : null);
      }
    } on Object {
      if (mounted && identical(api, widget.runtime.api)) {
        setState(() => _hasUnreadNotifications = null);
      }
    }
  }

  Future<void> _openSecondary(String path) async {
    await context.push<Object?>(path);
    if (mounted) unawaited(_refreshShellSignals());
  }

  void _rememberDestination(MakoloDestination destination) {
    if (_rememberedPath == destination.path) return;
    _rememberedPath = destination.path;
    widget.recovery.rememberLocation(destination.path);
    final profileId =
        widget.runtime.actorContext?.profileId ??
        widget.runtime.session?.profileId;
    final preferences = widget.runtime.launchPreferences;
    if (profileId != null && preferences is FileLaunchPreferencesStore) {
      unawaited(preferences.writeShellLocation(profileId, destination.path));
    }
  }

  void _goDestination(MakoloDestination destination) {
    _revealHeader();
    if (destination.branchIndex == widget.navigationShell.currentIndex) return;
    widget.navigationShell.goBranch(destination.branchIndex);
    _rememberDestination(destination);
  }

  void _goDoor(MakoloPrimaryDoor door) {
    _goDestination(MakoloDestination.forActor(_actor, door));
  }

  void _openConversations() {
    final actor = _actor;
    final uri = actor is SpaceActorContext
        ? Uri(
            path: '/conversations',
            queryParameters: {'context': 'space', 'space': actor.space.id},
          ).toString()
        : '/conversations';
    unawaited(_openSecondary(uri));
  }

  void _openAvatar() {
    showMakoloAvatarSheet(
      context,
      runtime: widget.runtime,
      onConnections: () => context.push(connectionsRouteForActor(_actor)),
      onEditProfile: () => context.push('/me/profile'),
      onBilling: () => context.push(subscriptionRouteForActor(_actor)),
      onSettings: () => context.push('/settings'),
      onSwitchAccount: widget.onSwitchAccount,
      onLogout: widget.onLogout,
    );
  }

  Widget _content(
    SyncStatus? syncStatus,
    ActorContext actor,
    bool headerHidden,
  ) {
    return SafeArea(
      top: headerHidden,
      child: Column(
        children: [
          // Technical retry/conflict state stays in the local outbox.
          // A user-facing failure belongs beside the affected action, not
          // above every destination (Now, Discover, Conversations, etc.).
          // Offline/failed refreshes never hide an already known projection.
          Expanded(
            child: NotificationListener<ScrollMetricsNotification>(
              onNotification: _onHeaderMetrics,
              child: NotificationListener<ScrollNotification>(
                onNotification: _onHeaderScroll,
                child: widget.navigationShell,
              ),
            ),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final actor = _actor;
    final destination = _currentDestination;
    _rememberDestination(destination);
    final headerScope = (widget.runtime, actor, destination);
    if (_headerScope != headerScope || !_canCollapseHeader(context)) {
      _headerScope = headerScope;
      _headerDrag = 0;
      _headerHidden = false;
    }
    final syncStatus = SyncStatusScope.maybeOf(context);
    final useRail = MakoloLayout.useNavigationRail(MediaQuery.sizeOf(context));
    final destinations = MakoloDestination.primaryForActor(actor);
    // Search and Map navigate the same Discovery field for the active actor.
    // An earlier Profile or Space exploration must never survive an actor switch.
    final rememberedExploration = widget.runtime.discovery?.activeExploration;
    final discoveryQuery = switch (actor) {
      SpaceActorContext(:final space) =>
        rememberedExploration?.isSpace == true &&
                rememberedExploration?.spaceId == space.id &&
                rememberedExploration?.spaceSlug == space.slug
            ? rememberedExploration!
            : DiscoveryQuery(spaceSlug: space.slug, spaceId: space.id),
      PersonalActorContext() =>
        rememberedExploration?.isSpace == true
            ? const DiscoveryQuery()
            : rememberedExploration ?? const DiscoveryQuery(),
    };
    final enableSpaceDiscoveryActions =
        actor is SpaceActorContext &&
        destination.door == MakoloPrimaryDoor.discover;

    return StreamBuilder<StoredProjection?>(
      stream: _meStream,
      builder: (context, snapshot) {
        final identity = snapshot.data?.payload['identity'];
        final displayName = identity is Map ? identity['display_name'] : null;
        final profileUsername = identity is Map ? identity['username'] : null;
        final avatarUrl = identity is Map ? identity['avatar_url'] : null;
        final baseUri = widget.runtime.api?.baseUri;
        final resolvedAvatar =
            avatarUrl is String && avatarUrl.isNotEmpty && baseUri != null
            ? baseUri.resolve(avatarUrl)
            : null;
        final validAvatar =
            resolvedAvatar != null &&
            (resolvedAvatar.scheme == 'https' ||
                resolvedAvatar.scheme == 'http') &&
            resolvedAvatar.host == baseUri!.host;
        final avatarLetter =
            displayName is String && displayName.trim().isNotEmpty
            ? displayName.trim().substring(0, 1).toUpperCase()
            : null;
        final content = _content(syncStatus, actor, _headerHidden);

        return Scaffold(
          appBar: _headerHidden
              ? null
              : MakoloPrimaryHeader(
                  kind: _headerKind,
                  avatarLetter: avatarLetter,
                  avatarVisual: actor is SpaceActorContext
                      ? ActiveContextAvatar(
                          runtime: widget.runtime,
                          actor: actor,
                          size: 36,
                        )
                      : null,
                  avatarUrl: actor is PersonalActorContext && validAvatar
                      ? resolvedAvatar.toString()
                      : null,
                  avatarProfileId: actor is PersonalActorContext
                      ? widget.runtime.personal?.store.profileId
                      : null,
                  avatarApi: widget.runtime.api,
                  avatarRevision: snapshot.data?.receivedAt,
                  profileUsername: profileUsername is String
                      ? profileUsername
                      : null,
                  hasConversationAttention: _hasConversationAttention == true,
                  hasUnreadNotifications: _hasUnreadNotifications == true,
                  onBrand: () => _goDoor(MakoloPrimaryDoor.now),
                  onConversations: _openConversations,
                  onNotifications: () =>
                      unawaited(_openSecondary('/notifications')),
                  onSearch:
                      actor is PersonalActorContext ||
                          enableSpaceDiscoveryActions
                      ? () => context.push(
                          discoveryQuery.routeLocation('/discover/search'),
                        )
                      : null,
                  onMap:
                      actor is PersonalActorContext ||
                          enableSpaceDiscoveryActions
                      ? () => context.push(
                          discoveryQuery.routeLocation('/discover/map'),
                        )
                      : null,
                  onCalendar: actor is PersonalActorContext
                      ? () => context.push('/ongoing/calendar')
                      : null,
                  onAvatar: _openAvatar,
                ),
          body: useRail
              ? Row(
                  children: [
                    MakoloNavigationRail(
                      destinations: destinations,
                      selectedDoor: destination.door,
                      onDestination: _goDestination,
                      onMark: () {
                        _revealHeader();
                        context.push('/mark');
                      },
                    ),
                    VerticalDivider(
                      width: 1,
                      color: context.makoloSurfaces.border,
                    ),
                    Expanded(child: content),
                  ],
                )
              : content,
          bottomNavigationBar: useRail
              ? null
              : MakoloBottomNavigation(
                  destinations: destinations,
                  selectedDoor: destination.door,
                  onDestination: _goDestination,
                  onMark: () {
                    _revealHeader();
                    context.push('/mark');
                  },
                ),
        );
      },
    );
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _actorController?.removeListener(_onActorContextChanged);
    super.dispose();
  }
}
