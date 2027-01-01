import 'dart:async';
import 'dart:convert';
import 'dart:math';

import 'package:flutter/material.dart';

import 'appuis_dashboard.dart';

import '../../app/runtime/app_runtime.dart';
import '../../app/runtime/actor_context.dart';
import '../../network/api_error.dart';
import '../../network/makolo_api_client.dart';
import '../../sync/sync_status.dart';
import '../../sync/owner_source_state.dart';

/// Shared Profile/Space composition of owner-backed Recognition, Loyalty and
/// Partners. There is no Appuis domain, no inferred right and no local spending.
class MeSupportScreen extends StatefulWidget {
  const MeSupportScreen({super.key, required this.runtime});

  final AppRuntime runtime;

  @override
  State<MeSupportScreen> createState() => _MeSupportScreenState();
}

class _MeSupportScreenState extends State<MeSupportScreen> {
  static const families = ['recognition', 'loyalty', 'partners'];
  final Map<String, Map<String, dynamic>> _snapshots = {};
  final Map<String, String> _errors = {};
  final Set<String> _knownFamilies = {};
  final Map<String, String> _pendingKeys = {};
  late ActorContext _actor;
  int _generation = 0;
  bool _loading = true;
  bool _busy = false;
  bool _denied = false;
  String? _partnerCreationPath;
  String? _loyaltyCreationPath;
  StreamSubscription<OwnerSourceState>? _personalSource;

  String get _scope => _actor is SpaceActorContext
      ? 'space:${(_actor as SpaceActorContext).space.id}'
      : 'personal';
  bool get _space => _actor is SpaceActorContext;
  String _familyScope(String family, ActorContext actor) =>
      actor is SpaceActorContext
      ? 'space:${actor.space.id}${{'partners', 'loyalty'}.contains(family) ? ':owner' : ''}'
      : 'personal';

  @override
  void initState() {
    super.initState();
    _actor = widget.runtime.actorContext?.value ?? const PersonalActorContext();
    widget.runtime.actorContext?.addListener(_actorChanged);
    _bindPersonalSource();
    unawaited(_load());
  }

  @override
  void dispose() {
    _generation++;
    widget.runtime.actorContext?.removeListener(_actorChanged);
    unawaited(_personalSource?.cancel());
    super.dispose();
  }

  void _actorChanged() {
    final next =
        widget.runtime.actorContext?.value ?? const PersonalActorContext();
    if (next == _actor) return;
    _actor = next;
    _generation++;
    _snapshots.clear();
    _errors.clear();
    _knownFamilies.clear();
    _pendingKeys.clear();
    _partnerCreationPath = null;
    _loyaltyCreationPath = null;
    _denied = false;
    _busy = false;
    setState(() => _loading = true);
    unawaited(_load());
  }

  void _bindPersonalSource() {
    final personal = widget.runtime.personal;
    if (personal == null) return;
    _personalSource = personal.watchMeSource().listen((source) {
      if (!mounted || _space) return;
      if (source.invalidated) {
        _generation++;
        _denied = true;
        _busy = false;
        _snapshots.clear();
        _errors.clear();
        _knownFamilies.clear();
        _pendingKeys.clear();
        setState(() {});
        final store = widget.runtime.store;
        if (store != null) {
          for (final family in families) {
            unawaited(
              store.deleteProjection('appuis.$family', resourceKey: 'personal'),
            );
          }
        }
      } else if (_denied) {
        _denied = false;
        unawaited(_load());
      }
    });
  }

  @override
  void didUpdateWidget(covariant MeSupportScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.runtime != widget.runtime) {
      oldWidget.runtime.actorContext?.removeListener(_actorChanged);
      unawaited(_personalSource?.cancel());
      widget.runtime.actorContext?.addListener(_actorChanged);
      _bindPersonalSource();
      _generation++;
      _actor =
          widget.runtime.actorContext?.value ?? const PersonalActorContext();
      _snapshots.clear();
      _errors.clear();
      _knownFamilies.clear();
      _pendingKeys.clear();
      _partnerCreationPath = null;
      _loyaltyCreationPath = null;
      _denied = false;
      _busy = false;
      _loading = true;
      unawaited(_load());
    }
  }

  bool _current(int generation, ActorContext actor) =>
      mounted &&
      generation == _generation &&
      _actor == actor &&
      (widget.runtime.actorContext?.value ?? const PersonalActorContext()) ==
          actor;

  String _path(String family, ActorContext actor) {
    if (actor is SpaceActorContext) {
      final space = actor.space;
      return switch (family) {
        'recognition' => 'api/v1/recognition/spaces/${space.id}/',
        'loyalty' =>
          'api/v1/loyalty/organizations/${Uri.encodeComponent(space.slug)}/?scope=space',
        'partners' =>
          'api/v1/partners/partners/?organization=${Uri.encodeQueryComponent(space.id)}&scope=space',
        _ => throw ArgumentError.value(family),
      };
    }
    return switch (family) {
      'recognition' => 'api/v1/recognition/me/',
      'loyalty' => 'api/v1/loyalty/me/',
      'partners' => 'api/v1/me/partners/',
      _ => throw ArgumentError.value(family),
    };
  }

  Future<void> _load() async {
    final generation = ++_generation;
    final actor = _actor;
    final store = widget.runtime.store;
    final profileId = widget.runtime.session?.profileId;
    if (_denied ||
        store == null ||
        widget.runtime.api == null ||
        profileId == null) {
      if (_current(generation, actor)) setState(() => _loading = false);
      return;
    }
    if (!await _profileCurrent(profileId, generation, actor)) return;
    if (actor is SpaceActorContext) {
      final workspace = widget.runtime.space;
      final authorized =
          workspace != null &&
          await workspace.hasAcquiredSpaceContext(actor.space);
      if (!await _profileCurrent(profileId, generation, actor)) return;
      if (!authorized) {
        for (final family in families) {
          if (!_current(generation, actor)) return;
          await store.deleteProjection(
            'appuis.$family',
            resourceKey: _familyScope(family, actor),
          );
        }
        if (mounted && _current(generation, actor)) {
          setState(() {
            _denied = true;
            _loading = false;
          });
        }
        return;
      }
    }
    if (actor is SpaceActorContext) {
      await store.deleteProjection(
        'appuis.partners',
        resourceKey: 'space:${actor.space.id}',
      );
      if (!_current(generation, actor)) return;
    }
    for (final family in families) {
      try {
        final saved = await store.readProjection(
          'appuis.$family',
          resourceKey: _familyScope(family, actor),
        );
        if (!await _profileCurrent(profileId, generation, actor)) return;
        if (saved != null) {
          _snapshots[family] = saved.payload;
          _knownFamilies.add(family);
        }
      } on Object {
        // The other family snapshots remain available.
      }
    }
    if (!await _profileCurrent(profileId, generation, actor)) return;
    setState(() => _loading = false);
    await _refresh();
  }

  Future<void> _refresh() async {
    final actor = _actor;
    final generation = _generation;
    final api = widget.runtime.api;
    final store = widget.runtime.store;
    if (_denied ||
        _busy ||
        api == null ||
        store == null ||
        !_current(generation, actor)) {
      return;
    }
    setState(() {
      _busy = true;
      _partnerCreationPath = null;
      _loyaltyCreationPath = null;
    });
    try {
      for (final family in families) {
        if (!_current(generation, actor)) break;
        try {
          final response = await _ownedGet(api, _path(family, actor));
          if (!mounted || !_current(generation, actor)) return;
          final decoded = jsonDecode(response.body);
          final body = family == 'partners' && !_space && decoded is Map
              ? decoded['data']
              : decoded;
          if (body is! Map && body is! List) {
            throw const FormatException('Invalid owner projection');
          }
          final payload = body is List
              ? <String, dynamic>{'relationships': body}
              : Map<String, dynamic>.from(body as Map);
          String? partnerCreationPath;
          if (family == 'partners') {
            await _includePartnerActivity(payload, actor, generation);
            if (actor is SpaceActorContext) {
              partnerCreationPath = await _readPartnerCreationPath(
                actor,
                generation,
              );
            }
          }
          if (!mounted || !_current(generation, actor)) return;
          await store.putProjection(
            kind: 'appuis.$family',
            resourceKey: _familyScope(family, actor),
            schemaVersion: 1,
            payload: _cacheSafe(payload),
            lastVerifiedOnlineAt: DateTime.now().toUtc(),
            freshnessPolicyId: 'swr',
          );
          if (!mounted || !_current(generation, actor)) return;
          setState(() {
            _snapshots[family] = payload;
            _knownFamilies.add(family);
            _errors.remove(family);
            if (family == 'partners') {
              _partnerCreationPath = partnerCreationPath;
            }
          });
        } on MakoloApiError catch (error) {
          if (!mounted || !_current(generation, actor)) return;
          if (family == 'loyalty' &&
              error.statusCode == 404 &&
              actor is SpaceActorContext) {
            final path = await _readLoyaltyCreationPath(actor, generation);
            if (!mounted || !_current(generation, actor)) return;
            _loyaltyCreationPath = path;
          }
          if (error.statusCode == 401 ||
              error.statusCode == 403 ||
              error.statusCode == 404) {
            await store.deleteProjection(
              'appuis.$family',
              resourceKey: _familyScope(family, actor),
            );
            if (!mounted || !_current(generation, actor)) return;
            setState(() {
              _snapshots.remove(family);
              _knownFamilies.remove(family);
              if (error.statusCode == 404) {
                _errors.remove(family);
              } else {
                _errors[family] = 'Accès retiré ou non autorisé.';
              }
            });
          } else {
            // Passive transport failure: retain acquired family data silently.
          }
        } on Object {
          // A failed automatic refresh does not change the visible content.
        }
      }
    } finally {
      if (_current(generation, actor)) setState(() => _busy = false);
    }
  }

  /// The workspace owner establishes collective management separately from
  /// a finance-only read, a personal partnership or a cached projection.
  Future<String?> _readPartnerCreationPath(
    SpaceActorContext actor,
    int generation,
  ) async {
    final api = widget.runtime.api;
    if (api == null || !_current(generation, actor)) return null;
    try {
      final response = await _ownedGet(
        api,
        'api/v1/organizations/workspaces/${Uri.encodeComponent(actor.space.slug)}/',
      );
      if (!_current(generation, actor)) return null;
      final payload = response.jsonObject();
      final space = _map(payload['space']);
      if (space['id'] != actor.space.id ||
          space['slug'] != actor.space.slug ||
          _map(payload['authority'])['scope'] != 'space') {
        return null;
      }
      for (final module in _rows(payload['modules'])) {
        if (module['key'] != 'partners' ||
            module['scope'] != 'space' ||
            module['contract_status'] != 'active' ||
            module['capabilities'] is! List ||
            !(module['capabilities'] as List).contains('manage_partners')) {
          continue;
        }
        final raw = _map(module['links'])['partners'];
        if (raw is! String) continue;
        final uri = Uri.tryParse(raw);
        if (uri == null ||
            uri.hasScheme ||
            uri.hasAuthority ||
            uri.hasFragment ||
            uri.path != '/api/v1/partners/partners/' ||
            uri.queryParametersAll.length != 2 ||
            uri.queryParametersAll['organization']?.length != 1 ||
            uri.queryParametersAll['scope']?.length != 1 ||
            uri.queryParameters['organization'] != actor.space.id ||
            uri.queryParameters['scope'] != 'space') {
          continue;
        }
        return raw.substring(1);
      }
    } on Object {
      // Do not advertise a mutation from an old or failed authorization read.
    }
    return null;
  }

  // Runtime.session is immutable for this screen incarnation. A same-Profile
  // login is not the lineage that opened an old dialog or acquired its facts.
  Future<bool> _profileCurrent(
    String profileId,
    int generation,
    ActorContext actor,
  ) async {
    final runtime = widget.runtime;
    final expected = runtime.session;
    if (!_current(generation, actor) ||
        expected == null ||
        expected.profileId != profileId) {
      return false;
    }
    final active = await runtime.tokens.readSession();
    if (!identical(runtime, widget.runtime) || !_current(generation, actor)) {
      return false;
    }
    if (!expected.sameLineage(active)) {
      // Invalidate only this incarnation's visible state. The durable cache
      // belongs to its original Profile; a new login must reacquire it.
      setState(() {
        _generation++;
        _snapshots.clear();
        _errors.clear();
        _knownFamilies.clear();
        _pendingKeys.clear();
        _partnerCreationPath = null;
        _loyaltyCreationPath = null;
        _denied = true;
        _busy = false;
        _loading = false;
      });
      return false;
    }
    return true;
  }

  Future<ApiResponse> _ownedGet(
    MakoloApiClient api,
    String path, {
    String? expectedProfileId,
  }) async {
    final runtime = widget.runtime;
    final session = runtime.session;
    final generation = _generation;
    final actor = _actor;
    if (session == null ||
        session.profileId == null ||
        (expectedProfileId != null && expectedProfileId != session.profileId) ||
        !_current(generation, actor) ||
        _denied ||
        !await _profileCurrent(session.profileId!, generation, actor)) {
      throw const MakoloRequestCancelled();
    }
    try {
      final result = await api.getForSession(path, expectedSession: session);
      if (!await _profileCurrent(session.profileId!, generation, actor)) {
        throw const MakoloRequestCancelled();
      }
      return result;
    } on Object {
      if (!await _profileCurrent(session.profileId!, generation, actor)) {
        throw const MakoloRequestCancelled();
      }
      rethrow;
    }
  }

  Future<ApiResponse> _ownedPost(
    MakoloApiClient api,
    String path, {
    required String expectedProfileId,
    required Map<String, dynamic> body,
  }) async {
    final runtime = widget.runtime;
    final session = runtime.session;
    final generation = _generation;
    final actor = _actor;
    if (session == null ||
        session.profileId != expectedProfileId ||
        !_current(generation, actor) ||
        _denied ||
        !await _profileCurrent(expectedProfileId, generation, actor)) {
      throw const MakoloRequestCancelled();
    }
    try {
      final result = await api.postForSession(
        path,
        expectedSession: session,
        body: body,
      );
      if (!await _profileCurrent(expectedProfileId, generation, actor)) {
        throw const MakoloRequestCancelled();
      }
      return result;
    } on Object {
      if (!await _profileCurrent(expectedProfileId, generation, actor)) {
        throw const MakoloRequestCancelled();
      }
      rethrow;
    }
  }

  /// The direct Workspace capacity and an empty owner collection are both
  /// required. The absence of an active program alone is insufficient.
  Future<String?> _readLoyaltyCreationPath(
    SpaceActorContext actor,
    int generation,
  ) async {
    final api = widget.runtime.api;
    final profileId = widget.runtime.session?.profileId;
    if (api == null ||
        profileId == null ||
        !await _profileCurrent(profileId, generation, actor)) {
      return null;
    }
    try {
      final response = await _ownedGet(
        api,
        'api/v1/organizations/workspaces/${Uri.encodeComponent(actor.space.slug)}/',
      );
      if (!await _profileCurrent(profileId, generation, actor)) return null;
      final payload = response.jsonObject();
      final space = _map(payload['space']);
      if (space['id'] != actor.space.id ||
          space['slug'] != actor.space.slug ||
          _map(payload['authority'])['scope'] != 'space') {
        return null;
      }
      for (final module in _rows(payload['modules'])) {
        if (module['key'] != 'loyalty' ||
            module['scope'] != 'space' ||
            module['contract_status'] != 'active' ||
            module['capabilities'] is! List ||
            !(module['capabilities'] as List).contains('manage')) {
          continue;
        }
        final raw = _map(module['links'])['create_program'];
        if (raw is! String) continue;
        final uri = Uri.tryParse(raw);
        if (uri == null ||
            uri.hasScheme ||
            uri.hasAuthority ||
            uri.hasFragment ||
            uri.path != '/api/v1/loyalty/programs/' ||
            uri.queryParametersAll.length != 2 ||
            uri.queryParametersAll['organization']?.length != 1 ||
            uri.queryParametersAll['scope']?.length != 1 ||
            uri.queryParameters['organization'] != actor.space.id ||
            uri.queryParameters['scope'] != 'space') {
          continue;
        }
        final path = raw.substring(1);
        final programs = await _ownedGet(api, path);
        if (!await _profileCurrent(profileId, generation, actor)) return null;
        final rows = jsonDecode(programs.body);
        if (rows is List && rows.isEmpty) return path;
        return null;
      }
    } on Object {
      // Failed owner read must never imply permission or an empty program.
    }
    return null;
  }

  Future<void> _createLoyaltyProgram() async {
    final actor = _actor;
    final generation = _generation;
    final api = widget.runtime.api;
    final profileId = widget.runtime.session?.profileId;
    if (actor is! SpaceActorContext ||
        api == null ||
        profileId == null ||
        profileId.isEmpty ||
        _denied ||
        _busy ||
        _loyaltyCreationPath == null ||
        SyncStatusScope.maybeOf(context)?.state == SyncVisualState.offline) {
      return;
    }
    final input = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (_) => const _CreateLoyaltyProgramDialog(),
    );
    if (input == null || !_current(generation, actor) || _busy || _denied) {
      return;
    }
    setState(() => _busy = true);
    var confirmed = false;
    try {
      if (!await _profileCurrent(profileId, generation, actor)) return;
      final path = await _readLoyaltyCreationPath(actor, generation);
      if (!mounted || !_current(generation, actor)) return;
      if (path == null || path != _loyaltyCreationPath) {
        if (await _profileCurrent(profileId, generation, actor) && mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              content: Text('Création non disponible. Actualisez cet Espace.'),
            ),
          );
        }
        return;
      }
      final response = await _ownedPost(
        api,
        path,
        expectedProfileId: profileId,
        body: {'organization_id': actor.space.id, ...input},
      );
      if (!await _profileCurrent(profileId, generation, actor) || !mounted) {
        return;
      }
      final row = response.jsonObject();
      if (response.statusCode != 201 ||
          row['organization_id'] != actor.space.id ||
          row['id'] is! String ||
          (row['id'] as String).isEmpty ||
          row['is_active'] != true ||
          row['name'] != input['name']) {
        throw const FormatException('Création non confirmée');
      }
      setState(() {
        // The server has confirmed the program, not management capabilities
        // for its depth. Those are read from its owner when entered.
        _snapshots['loyalty'] = {'program': row};
        _knownFamilies.add('loyalty');
      });
      confirmed = true;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Programme de fidélité créé.')),
      );
    } on MakoloRequestCancelled {
      // Account changed; no foreign write, no replay.
    } on MakoloApiError catch (error) {
      if (mounted && _current(generation, actor)) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              const {400, 401, 403, 404, 409}.contains(error.statusCode)
                  ? error.message
                  : 'Création non confirmée. Actualisez avant de réessayer.',
            ),
          ),
        );
      }
    } on Object {
      if (mounted && _current(generation, actor)) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text(
              'Création non confirmée. Actualisez avant de réessayer.',
            ),
          ),
        );
      }
    } finally {
      if (_current(generation, actor)) {
        setState(() {
          _loyaltyCreationPath = null;
          _busy = false;
        });
        if (confirmed) unawaited(_refresh());
      }
    }
  }

  Future<void> _createPartner() async {
    final actor = _actor;
    final generation = _generation;
    final api = widget.runtime.api;
    final profileId = widget.runtime.session?.profileId;
    if (actor is! SpaceActorContext ||
        api == null ||
        profileId == null ||
        profileId.isEmpty ||
        _denied ||
        _busy ||
        _partnerCreationPath == null ||
        SyncStatusScope.maybeOf(context)?.state == SyncVisualState.offline) {
      return;
    }
    final input = await showDialog<Map<String, String>>(
      context: context,
      builder: (_) => const _CreatePartnerDialog(),
    );
    if (input == null || !_current(generation, actor) || _busy || _denied) {
      return;
    }
    setState(() => _busy = true);
    var confirmed = false;
    try {
      if (!await _profileCurrent(profileId, generation, actor)) {
        if (_current(generation, actor)) {
          setState(() => _partnerCreationPath = null);
        }
        return;
      }
      final path = await _readPartnerCreationPath(actor, generation);
      if (!mounted || !_current(generation, actor)) return;
      if (path == null || path != _partnerCreationPath) {
        setState(() => _partnerCreationPath = null);
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Création non disponible. Actualisez cet Espace.'),
          ),
        );
        return;
      }
      final response = await _ownedPost(
        api,
        path,
        expectedProfileId: profileId,
        body: {'organization_id': actor.space.id, ...input},
      );
      if (!await _profileCurrent(profileId, generation, actor)) {
        if (_current(generation, actor)) {
          setState(() => _partnerCreationPath = null);
        }
        return;
      }
      if (!mounted) return;
      final row = response.jsonObject();
      if (response.statusCode != 201 ||
          row['organization'] != actor.space.id ||
          row['id'] is! String ||
          (row['id'] as String).isEmpty ||
          row['status'] != 'active' ||
          row['name'] != input['name']) {
        throw const FormatException(
          'Création non confirmée par le propriétaire',
        );
      }
      // A confirmed owner response is a real fact. Keep it visible if the
      // subsequent owner collection refresh fails; never fabricate a record.
      setState(() {
        final current = _snapshots['partners'] ?? <String, dynamic>{};
        final rows = _rows(current['relationships'])
            .where((item) => item['id'] != row['id'])
            .toList();
        _snapshots['partners'] = {
          ...current,
          'relationships': [...rows, row],
        };
        _knownFamilies.add('partners');
      });
      confirmed = true;
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Partenaire ajouté.')));
    } on MakoloRequestCancelled {
      if (_current(generation, actor)) {
        setState(() => _partnerCreationPath = null);
      }
    } on MakoloApiError catch (error) {
      if (!mounted || !_current(generation, actor)) return;
      // A refused write is not a success; an unknown result is never retried
      // silently. Reacquire the collection before another attempted creation.
      setState(() => _partnerCreationPath = null);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            const {400, 401, 403, 404, 409}.contains(error.statusCode)
                ? error.message
                : 'Création non confirmée. Actualisez la liste avant de réessayer.',
          ),
        ),
      );
    } on Object {
      if (!mounted || !_current(generation, actor)) return;
      setState(() => _partnerCreationPath = null);
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Création non confirmée. Actualisez la liste avant de réessayer.',
          ),
        ),
      );
    } finally {
      if (_current(generation, actor)) {
        setState(() => _busy = false);
        if (confirmed) unawaited(_refresh());
      }
    }
  }

  /// Voucher codes are private owner secrets; do not persist their raw value
  /// in the general-purpose projection snapshot (online reads remain intact).
  static Map<String, dynamic> _cacheSafe(Map<String, dynamic> payload) {
    Object? clean(Object? value) {
      if (value is List) return value.map(clean).toList(growable: false);
      if (value is Map) {
        return <String, dynamic>{
          for (final entry in value.entries)
            if (entry.key != 'benefit_code' && entry.key != 'promotion_code')
              entry.key.toString(): clean(entry.value),
        };
      }
      return value;
    }

    // Monetary valuation can change on Platform without a member action;
    // unlike the personal facts, it must be read freshly from Recognition.
    final safe = clean(payload) as Map<String, dynamic>;
    safe.remove('monetary_equivalent');
    return safe;
  }

  /// Owner datasets stay separate, filtered by this actor's Partner IDs.
  Future<void> _includePartnerActivity(
    Map<String, dynamic> payload,
    ActorContext actor,
    int generation,
  ) async {
    final api = widget.runtime.api;
    if (api == null) return;
    final ids = _rows(payload['relationships'])
        .map((row) => _text(row['id']))
        .where((id) => id.isNotEmpty)
        .toSet();
    if (ids.isEmpty) return;
    final organization = actor is SpaceActorContext
        ? '?organization=${Uri.encodeQueryComponent(actor.space.id)}&scope=space'
        : '';
    for (final family in ['codes', 'commissions', 'payouts']) {
      if (!mounted || !_current(generation, actor)) return;
      try {
        final response = await _ownedGet(
          api,
          'api/v1/partners/$family/$organization',
        );
        if (!mounted || !_current(generation, actor)) return;
        final decoded = jsonDecode(response.body);
        if (decoded is! List) continue;
        payload[family] = decoded
            .whereType<Map>()
            .map(_map)
            .where((row) => ids.contains(_text(row['partner'])))
            .toList(growable: false);
      } on Object {
        // No optional failure can invalidate the established relation.
      }
    }
    final campaigns = _rows(payload['codes'])
        .map((row) => _text(row['campaign']))
        .where((id) => id.isNotEmpty)
        .toSet();
    if (campaigns.isNotEmpty && _current(generation, actor)) {
      try {
        final response = await _ownedGet(
          api,
          'api/v1/partners/campaigns/$organization',
        );
        final decoded = jsonDecode(response.body);
        if (decoded is List && _current(generation, actor)) {
          payload['campaigns'] = decoded
              .whereType<Map>()
              .map(_map)
              .where((row) => campaigns.contains(_text(row['id'])))
              .toList(growable: false);
        }
      } on Object {
        // Keep the valid owner rows already acquired.
      }
    }
  }

  static Map<String, dynamic> _map(Object? value) => value is Map
      ? value.map((key, value) => MapEntry(key.toString(), value))
      : {};
  static List<Map<String, dynamic>> _rows(Object? value) {
    final entries = value is Map ? value['items'] : value;
    return entries is List
        ? entries.whereType<Map>().map(_map).toList(growable: false)
        : const [];
  }

  static String _text(Object? value) => value == null ? '' : value.toString();
  static String _label(Map<String, dynamic> row) {
    final achievement = _map(row['achievement']);
    final reward = _map(row['reward']);
    for (final value in [
      row['name'],
      row['code'],
      row['reward_name'],
      row['display_name'],
      row['program_name'],
      row['plan_name'],
      achievement['name'],
      reward['name'],
      row['description'],
    ]) {
      if (_text(value).isNotEmpty) return _text(value);
    }
    return 'Élément disponible';
  }

  String? _action(Map<String, dynamic> row, String family, String name) {
    if (family != 'recognition' && family != 'loyalty') return null;
    if (SyncStatusScope.maybeOf(context)?.state == SyncVisualState.offline) {
      return null;
    }
    if (row['capabilities'] is! List ||
        !(row['capabilities'] as List).contains(name)) {
      return null;
    }
    final raw = _map(row['links'])[name];
    if (raw is! String) return null;
    final uri = Uri.tryParse(raw);
    if (uri == null ||
        uri.hasScheme ||
        uri.hasAuthority ||
        uri.hasQuery ||
        uri.hasFragment ||
        uri.pathSegments.contains('..')) {
      return null;
    }
    if (!uri.path.startsWith('/api/v1/$family/') || !uri.path.endsWith('/')) {
      return null;
    }
    if (family == 'recognition') {
      if (_space) {
        final id = (_actor as SpaceActorContext).space.id;
        if (!uri.path.startsWith('/api/v1/recognition/spaces/$id/')) {
          return null;
        }
      } else if (uri.path.contains('/spaces/')) {
        return null;
      }
    }
    return uri.path.substring(1);
  }

  Future<Map<String, dynamic>?> _readProgram(String programId) async {
    final actor = _actor;
    final generation = _generation;
    final api = widget.runtime.api;
    final profileId = widget.runtime.session?.profileId;
    if (api == null || programId.isEmpty || _denied || profileId == null) {
      return null;
    }
    final path = actor is SpaceActorContext
        ? _path('loyalty', actor)
        : 'api/v1/loyalty/me/programs/${Uri.encodeComponent(programId)}/';
    try {
      final response = await _ownedGet(api, path, expectedProfileId: profileId);
      if (!await _profileCurrent(profileId, generation, actor)) return null;
      final decoded = response.jsonObject();
      final program = _map(decoded['program']);
      if (_text(program['id']) != programId ||
          (actor is SpaceActorContext &&
              _text(program['organization_id']) != actor.space.id)) {
        return null;
      }
      return decoded;
    } on Object {
      // The owner's last known personal or Space projection stays usable.
      return null;
    }
  }

  Future<Map<String, dynamic>> _readSpaceMemberships(
    String programId,
    String ownerUrl,
    String? cursor,
  ) async {
    final actor = _actor;
    final generation = _generation;
    final runtime = widget.runtime;
    final api = runtime.api;
    final session = runtime.session;
    if (actor is! SpaceActorContext ||
        api == null ||
        session == null ||
        _denied) {
      throw StateError('Contexte indisponible');
    }
    final path =
        '/api/v1/loyalty/organizations/${Uri.encodeComponent(actor.space.slug)}/programs/${Uri.encodeComponent(programId)}/memberships/';
    if (ownerUrl != path) {
      throw const FormatException('Adhésions hors contexte');
    }
    Future<bool> current() async {
      final active = await runtime.tokens.readSession();
      return identical(runtime, widget.runtime) &&
          _current(generation, actor) &&
          !_denied &&
          session.sameLineage(active);
    }

    if (!await current()) throw StateError('Contexte changé');
    final uri = Uri(
      path: path.substring(1),
      queryParameters: {'cursor': ?cursor},
    );
    final response = await _ownedGet(
      api,
      uri.toString(),
      expectedProfileId: session.profileId,
    );
    if (!await current()) throw StateError('Contexte changé');
    final payload = response.jsonObject();
    if (payload['organization_id'] != actor.space.id ||
        payload['program_id'] != programId ||
        payload['results'] is! List) {
      throw const FormatException('Adhésions hors contexte');
    }
    return payload;
  }

  Future<bool> _createSpaceProgramItem(
    Map<String, dynamic> owner,
    String action,
    Map<String, dynamic> body,
  ) async {
    final actor = _actor;
    final generation = _generation;
    final api = widget.runtime.api;
    if (actor is! SpaceActorContext ||
        api == null ||
        _busy ||
        _denied ||
        SyncStatusScope.maybeOf(context)?.state == SyncVisualState.offline) {
      return false;
    }
    final profileId = widget.runtime.session?.profileId;
    if (profileId == null || profileId.isEmpty) return false;
    final path = _text(_map(owner['links'])[action]);
    final capabilities = owner['capabilities'];
    final suffix =
        '?organization=${Uri.encodeQueryComponent(actor.space.id)}&scope=space';
    final allowed = <String, String>{
      'create_tier': '/api/v1/loyalty/tiers/$suffix',
      'create_plan': '/api/v1/loyalty/plans/$suffix',
      'create_reward': '/api/v1/loyalty/rewards/$suffix',
    };
    if (capabilities is! List ||
        !capabilities.contains(action) ||
        path != allowed[action] ||
        _text(body['program_id']) != _text(_map(owner['program'])['id']) ||
        _text(_map(owner['program'])['organization_id']) != actor.space.id) {
      return false;
    }
    setState(() => _busy = true);
    try {
      if (!await _profileCurrent(profileId, generation, actor)) return false;
      final fresh = await _readProgram(_text(body['program_id']));
      if (fresh == null ||
          fresh['capabilities'] is! List ||
          !(fresh['capabilities'] as List).contains(action) ||
          _text(_map(fresh['links'])[action]) != path ||
          !await _profileCurrent(profileId, generation, actor)) {
        return false;
      }
      final response = await _ownedPost(
        api,
        path.substring(1),
        expectedProfileId: profileId,
        body: body,
      );
      if (!mounted || !await _profileCurrent(profileId, generation, actor)) {
        return false;
      }
      final row = response.jsonObject();
      if (response.statusCode != 201 ||
          _text(row['id']).isEmpty ||
          row['program_id'] != body['program_id'] ||
          row['name'] != body['name']) {
        throw const FormatException('Création non confirmée');
      }
      if (!mounted) return false;
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Ajout confirmé.')));
      return true;
    } on MakoloApiError catch (error) {
      if (mounted && _current(generation, actor)) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(error.message)));
      }
      return false;
    } on Object {
      if (mounted && _current(generation, actor)) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text(
              'Résultat non confirmé. Vérifiez avant de recommencer.',
            ),
          ),
        );
      }
      return false;
    } finally {
      if (_current(generation, actor)) {
        setState(() => _busy = false);
        unawaited(_refresh());
      }
    }
  }

  Future<List<Map<String, dynamic>>> _searchGiftRecipients(String query) async {
    final actor = _actor;
    final generation = _generation;
    final profileId = widget.runtime.session?.profileId;
    final api = widget.runtime.api;
    if (api == null ||
        profileId == null ||
        !await _profileCurrent(profileId, generation, actor)) {
      throw StateError('Contexte changé');
    }
    final path =
        'api/v1/sharing/recipients/?q=${Uri.encodeQueryComponent(query)}';
    final payload = (await _ownedGet(
      api,
      path,
      expectedProfileId: profileId,
    )).jsonObject();
    if (!await _profileCurrent(profileId, generation, actor)) {
      throw StateError('Contexte changé');
    }
    return _rows(payload['results'])
        .where(
          (row) =>
              _text(row['id']).isNotEmpty &&
              _text(row['name']).isNotEmpty &&
              _text(row['username']).isNotEmpty,
        )
        .map(
          (row) => {
            'id': row['id'],
            'name': row['name'],
            'username': row['username'],
          },
        )
        .toList();
  }

  Future<Map<String, dynamic>?> _redeemRecognition(
    Map<String, dynamic> reward,
  ) async {
    final actor = _actor;
    final generation = _generation;
    final profileId = widget.runtime.session?.profileId;
    final gift = _text(reward['beneficiary_public_profile_id']);
    final action = gift.isEmpty ? 'redeem' : 'gift_profile';
    final path = _action(reward, 'recognition', action);
    final api = widget.runtime.api;
    final rewardId = _text(reward['id']);
    final cost = int.tryParse(_text(reward['points_cost']));
    final expected = actor is SpaceActorContext
        ? 'api/v1/recognition/spaces/${actor.space.id}/rewards/$rewardId/redeem/'
        : 'api/v1/recognition/rewards/$rewardId/redeem/';
    if (path == null ||
        path != expected ||
        api == null ||
        profileId == null ||
        rewardId.isEmpty ||
        cost == null ||
        cost < 1 ||
        _busy ||
        _denied ||
        !await _profileCurrent(profileId, generation, actor) ||
        !mounted) {
      return null;
    }
    final operation = 'recognition:$rewardId:$action:$gift:$cost';
    final key = _pendingKeys.putIfAbsent(operation, () {
      final random = Random.secure();
      return List<int>.generate(
        16,
        (_) => random.nextInt(256),
      ).map((b) => b.toRadixString(16).padLeft(2, '0')).join();
    });
    setState(() => _busy = true);
    try {
      // An old catalog does not authorize new spending. This direct read
      // does not update the cache until actor and Profile still match.
      final payload = (await _ownedGet(
        api,
        _path('recognition', actor),
        expectedProfileId: profileId,
      )).jsonObject();
      if (!await _profileCurrent(profileId, generation, actor) || !mounted) {
        return null;
      }
      if (actor is SpaceActorContext &&
          _map(payload['space'])['id'] != actor.space.id) {
        return null;
      }
      final candidate = _rows(payload['rewards'])
          .where((row) => row['id'] == rewardId)
          .firstOrNull;
      if (candidate == null ||
          int.tryParse(_text(candidate['points_cost'])) != cost ||
          candidate['acceptance_required'] != reward['acceptance_required'] ||
          candidate['name'] != reward['name'] ||
          _action(candidate, 'recognition', action) != path) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text(
              'Cet avantage a changé. Vérifiez avant de confirmer.',
            ),
          ),
        );
        return null;
      }
      final response = await _ownedPost(
        api,
        path,
        expectedProfileId: profileId,
        body: {
          'idempotency_key': key,
          'expected_points_cost': cost,
          if (gift.isNotEmpty) 'beneficiary_public_profile_id': gift,
        },
      );
      if (!await _profileCurrent(profileId, generation, actor)) return null;
      final decoded = response.jsonObject();
      if (!{200, 201}.contains(response.statusCode) ||
          _text(decoded['id']).isEmpty ||
          _map(decoded['reward'])['id'] != rewardId ||
          int.tryParse(_text(decoded['points_cost'])) != cost ||
          (gift.isNotEmpty &&
              decoded['beneficiary_public_profile_id'] != gift) ||
          !{
            'requested',
            'fulfilled',
            'cancelled',
          }.contains(decoded['status'])) {
        throw const FormatException('Utilisation non confirmée');
      }
      _pendingKeys.remove(operation);
      return decoded;
    } on MakoloRequestCancelled {
      // A Profile change cancels this gesture without replay.
    } on MakoloApiError catch (error) {
      if (mounted && _current(generation, actor)) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(error.message)));
      }
    } on Object {
      if (mounted && _current(generation, actor)) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text(
              'Résultat non confirmé. Vérifiez avant de réessayer.',
            ),
          ),
        );
      }
    } finally {
      if (_current(generation, actor)) setState(() => _busy = false);
    }
    return null;
  }

  Future<Map<String, dynamic>?> _reloadRecognition() async {
    final actor = _actor;
    final generation = _generation;
    final api = widget.runtime.api;
    final store = widget.runtime.store;
    final profileId = widget.runtime.session?.profileId;
    if (_denied ||
        api == null ||
        store == null ||
        profileId == null ||
        !_current(generation, actor)) {
      return null;
    }
    try {
      final response = await _ownedGet(
        api,
        _path('recognition', actor),
        expectedProfileId: profileId,
      );
      if (!await _profileCurrent(profileId, generation, actor)) return null;
      final decoded = jsonDecode(response.body);
      if (decoded is! Map) return null;
      final payload = _map(decoded);
      if (actor is SpaceActorContext &&
          _map(payload['space'])['id'] != actor.space.id) {
        return null;
      }
      await store.putProjection(
        kind: 'appuis.recognition',
        resourceKey: _familyScope('recognition', actor),
        schemaVersion: 1,
        payload: _cacheSafe(payload),
        lastVerifiedOnlineAt: DateTime.now().toUtc(),
        freshnessPolicyId: 'swr',
      );
      if (!_current(generation, actor)) return null;
      setState(() {
        _snapshots['recognition'] = payload;
        _knownFamilies.add('recognition');
        _errors.remove('recognition');
      });
      return payload;
    } on MakoloApiError catch (error) {
      if (_current(generation, actor) &&
          {401, 403, 404}.contains(error.statusCode)) {
        await store.deleteProjection(
          'appuis.recognition',
          resourceKey: _familyScope('recognition', actor),
        );
        if (_current(generation, actor)) {
          setState(() {
            _snapshots.remove('recognition');
            _knownFamilies.remove('recognition');
            _errors['recognition'] = 'Accès non autorisé.';
          });
        }
      }
    } on Object {
      // Preserve the last acquired facts silently; never fabricate a balance.
    }
    return null;
  }

  Future<void> _execute(
    Map<String, dynamic> row,
    String family,
    String action,
  ) async {
    final path = _action(row, family, action);
    if (path == null || _busy) return;
    if (family == 'loyalty' &&
        action == 'join' &&
        (row['price'] == null ||
            row['currency'] == null ||
            row['duration_days'] == null)) {
      return;
    }
    final generation = _generation;
    final actor = _actor;
    final profileId = widget.runtime.session?.profileId;
    if (profileId == null || profileId.isEmpty) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialog) => AlertDialog(
        title: Text(
          action == 'redeem'
              ? 'Utiliser cet avantage ?'
              : action == 'cancel'
              ? 'Mettre fin à cette adhésion ?'
              : action == 'join'
              ? 'Rejoindre ce programme ?'
              : 'Confirmer la réponse ?',
        ),
        content: Text(
          action == 'cancel'
              ? '${_label(row)}\nLes avantages liés à cette adhésion peuvent cesser immédiatement.'
              : action == 'join' && row['is_free'] == false
              ? '${_label(row)}\n${row['price']} ${row['currency']} · ${row['duration_days']} jours.\nVotre demande restera en attente de validation Finance. Aucun paiement automatique.'
              : _label(row),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialog, false),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialog, true),
            child: const Text('Confirmer'),
          ),
        ],
      ),
    );
    if (confirmed != true ||
        !await _profileCurrent(profileId, generation, actor) ||
        !mounted) {
      return;
    }
    final api = widget.runtime.api;
    if (api == null) return;
    final operation = '$family:${_text(row['id'])}:$action';
    final key = _pendingKeys.putIfAbsent(operation, () {
      final random = Random.secure();
      return List<int>.generate(
        16,
        (_) => random.nextInt(256),
      ).map((b) => b.toRadixString(16).padLeft(2, '0')).join();
    });
    setState(() => _busy = true);
    try {
      final response = await _ownedPost(
        api,
        path,
        expectedProfileId: profileId,
        body: action == 'redeem'
            ? {'idempotency_key': key}
            : action == 'join'
            ? {
                'plan_id': row['id'],
                'expected_price': row['price'],
                'expected_currency': row['currency'],
                'expected_duration_days': row['duration_days'],
              }
            : {},
      );
      if (!await _profileCurrent(profileId, generation, actor) || !mounted) {
        return;
      }
      var message = 'Réponse confirmée par le serveur.';
      if (family == 'loyalty' && action == 'join') {
        final result = response.jsonObject();
        if (response.statusCode != 201 ||
            result['plan'] != row['id'] ||
            _text(result['id']).isEmpty ||
            !{'active', 'pending'}.contains(result['status'])) {
          throw const FormatException('Adhésion non confirmée');
        }
        message = result['status'] == 'pending'
            ? 'Demande enregistrée, en attente de validation Finance.'
            : 'Adhésion active.';
      }
      _pendingKeys.remove(operation);
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(message)));
    } on MakoloApiError catch (error) {
      if (mounted && _current(generation, actor)) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(error.message)));
      }
    } on Object {
      if (mounted && _current(generation, actor)) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text(
              'Résultat non confirmé. Vérifiez avant de réessayer.',
            ),
          ),
        );
      }
    } finally {
      if (mounted && _current(generation, actor)) {
        setState(() => _busy = false);
        unawaited(_refresh());
      }
    }
  }

  /// A family is an entry point, not an endless list. Detail stays folded
  /// until the participant explicitly wants it.
  @override
  Widget build(BuildContext context) {
    final offline =
        SyncStatusScope.maybeOf(context)?.state == SyncVisualState.offline;
    final hasRows = AppuisViewData.available(_snapshots, _space).isNotEmpty;
    final currentScope = _scope;
    final openingActor = _actor;
    final openingGeneration = _generation;
    final openingRuntime = widget.runtime;
    final openingSession = openingRuntime.session;
    bool currentOpening() =>
        mounted &&
        _current(openingGeneration, openingActor) &&
        identical(openingRuntime, widget.runtime) &&
        openingSession?.sameLineage(widget.runtime.session) == true;
    final canCreatePartner = _space && _partnerCreationPath != null && !offline;
    final canCreateLoyalty = _space && _loyaltyCreationPath != null && !offline;
    return Scaffold(
      appBar: AppBar(
        title: Text(_space ? 'Nos appuis' : 'Mes appuis'),
        actions: [
          IconButton(
            tooltip: 'Actualiser',
            icon: const Icon(Icons.refresh_outlined),
            onPressed: offline || _busy ? null : _refresh,
          ),
        ],
      ),
      body: _denied
          ? const Center(child: Text('Ces appuis ne sont plus accessibles.'))
          : _loading && !hasRows
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: offline ? () async {} : _refresh,
              child: ListView(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
                children: [
                  AppuisDashboard(
                    key: ValueKey('appuis:$_scope'),
                    snapshots: _snapshots,
                    space: _space,
                    actorKey: _scope,
                    busy: _busy,
                    onAction: (row, family, action) async {
                      if (currentOpening()) await _execute(row, family, action);
                    },
                    onReadProgram: (id) async =>
                        currentOpening() ? _readProgram(id) : null,
                    onReadSpaceMemberships: (program, url, cursor) async {
                      if (!currentOpening()) {
                        throw StateError('Contexte changé');
                      }
                      return _readSpaceMemberships(program, url, cursor);
                    },
                    onCreateSpaceItem: (owner, action, body) async =>
                        currentOpening()
                        ? _createSpaceProgramItem(owner, action, body)
                        : false,
                    canMutate: !offline && !_denied && !_busy,
                    canSpendRecognition: () =>
                        !_denied &&
                        !_busy &&
                        SyncStatusScope.maybeOf(context)?.state !=
                            SyncVisualState.offline &&
                        currentOpening() &&
                        _scope == currentScope,
                    onRedeemRecognition: (reward) async =>
                        currentOpening() ? _redeemRecognition(reward) : null,
                    onReloadRecognition: () async =>
                        currentOpening() ? _reloadRecognition() : null,
                    onSearchGiftRecipients: (query) async {
                      if (!currentOpening()) {
                        throw StateError('Contexte changé');
                      }
                      return _searchGiftRecipients(query);
                    },
                    onCreatePartner: canCreatePartner ? _createPartner : null,
                    onCreateLoyaltyProgram: canCreateLoyalty
                        ? _createLoyaltyProgram
                        : null,
                    actorChanges: widget.runtime.actorContext,
                    actorIsCurrent: () =>
                        currentOpening() && !_denied && _scope == currentScope,
                    allowed: (row, family, action) =>
                        _action(row, family, action) != null,
                  ),
                  if (_errors.isNotEmpty)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: Text(
                        'Certains appuis ne sont plus accessibles.',
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.error,
                        ),
                      ),
                    ),
                  if (!hasRows &&
                      !canCreatePartner &&
                      !canCreateLoyalty &&
                      !_busy &&
                      _errors.isEmpty)
                    Center(
                      child: Padding(
                        padding: const EdgeInsets.symmetric(vertical: 24),
                        child: Text(
                          _knownFamilies.length == families.length
                              ? 'Aucun appui à afficher.'
                              : 'Appuis indisponibles.',
                        ),
                      ),
                    ),
                ],
              ),
            ),
    );
  }
}

/// Form for the existing Partner owner; it neither invites a user nor grants
/// rights in Makolo. Account linking and campaign management stay distinct.
class _CreatePartnerDialog extends StatefulWidget {
  const _CreatePartnerDialog();
  @override
  State<_CreatePartnerDialog> createState() => _CreatePartnerDialogState();
}

class _CreatePartnerDialogState extends State<_CreatePartnerDialog> {
  final form = GlobalKey<FormState>();
  String name = '';
  String kind = 'ambassador';
  String contact = '';
  String phone = '';
  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Ajouter un partenaire'),
    scrollable: true,
    content: Form(
      key: form,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          TextFormField(
            autofocus: true,
            decoration: const InputDecoration(labelText: 'Nom du partenaire'),
            maxLength: 180,
            textCapitalization: TextCapitalization.sentences,
            onChanged: (value) => name = value.trim(),
            validator: (value) =>
                (value?.trim().isEmpty ?? true) ? 'Indiquez un nom.' : null,
          ),
          DropdownButtonFormField<String>(
            isExpanded: true,
            initialValue: kind,
            decoration: const InputDecoration(labelText: 'Type de partenaire'),
            items: const [
              DropdownMenuItem(value: 'ambassador', child: Text('Ambassadeur')),
              DropdownMenuItem(
                value: 'influencer',
                child: Text('Influenceur / créateur'),
              ),
              DropdownMenuItem(value: 'agency', child: Text('Agence')),
              DropdownMenuItem(value: 'media', child: Text('Média')),
              DropdownMenuItem(value: 'community', child: Text('Communauté')),
              DropdownMenuItem(
                value: 'business',
                child: Text('Entreprise / partenaire'),
              ),
              DropdownMenuItem(value: 'other', child: Text('Autre')),
            ],
            onChanged: (value) {
              if (value != null) setState(() => kind = value);
            },
          ),
          TextFormField(
            decoration: const InputDecoration(
              labelText: 'E-mail de contact (facultatif)',
            ),
            keyboardType: TextInputType.emailAddress,
            onChanged: (value) => contact = value.trim(),
          ),
          TextFormField(
            decoration: const InputDecoration(
              labelText: 'Téléphone (facultatif)',
            ),
            keyboardType: TextInputType.phone,
            maxLength: 40,
            onChanged: (value) => phone = value.trim(),
          ),
        ],
      ),
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.of(context).pop(),
        child: const Text('Annuler'),
      ),
      FilledButton(
        onPressed: () {
          if (form.currentState?.validate() != true) return;
          Navigator.of(context).pop({
            'name': name,
            'kind': kind,
            if (contact.isNotEmpty) 'email': contact,
            if (phone.isNotEmpty) 'phone': phone,
          });
        },
        child: const Text('Ajouter'),
      ),
    ],
  );
}

class _CreateLoyaltyProgramDialog extends StatefulWidget {
  const _CreateLoyaltyProgramDialog();

  @override
  State<_CreateLoyaltyProgramDialog> createState() =>
      _CreateLoyaltyProgramDialogState();
}

class _CreateLoyaltyProgramDialogState
    extends State<_CreateLoyaltyProgramDialog> {
  final form = GlobalKey<FormState>();
  String name = '';
  String pointsName = 'points';
  String description = '';
  final rates = {
    'points_per_order': 10,
    'points_per_ticket': 5,
    'points_per_checkin': 20,
  };

  Widget rateField(String key, String label) => TextFormField(
    initialValue: rates[key].toString(),
    keyboardType: TextInputType.number,
    decoration: InputDecoration(labelText: label),
    validator: (value) {
      final count = int.tryParse(value ?? '');
      return count == null || count < 0 || count > 2147483647
          ? 'Indiquez un entier positif ou nul.'
          : null;
    },
    onSaved: (value) => rates[key] = int.parse(value!),
  );

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Créer le programme de fidélité'),
    scrollable: true,
    content: Form(
      key: form,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          TextFormField(
            decoration: const InputDecoration(labelText: 'Nom du programme'),
            maxLength: 160,
            onChanged: (value) => name = value.trim(),
            validator: (value) =>
                (value?.trim().isEmpty ?? true) ? 'Indiquez un nom.' : null,
          ),
          TextFormField(
            decoration: const InputDecoration(
              labelText: 'Description (facultative)',
            ),
            onChanged: (value) => description = value.trim(),
          ),
          TextFormField(
            initialValue: pointsName,
            maxLength: 40,
            decoration: const InputDecoration(labelText: 'Nom des points'),
            onChanged: (value) => pointsName = value.trim(),
            validator: (value) =>
                (value?.trim().isEmpty ?? true) ? 'Indiquez un nom.' : null,
          ),
          rateField('points_per_order', 'Points par commande'),
          rateField('points_per_ticket', 'Points par billet'),
          rateField('points_per_checkin', 'Points par contrôle d’accès'),
        ],
      ),
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.of(context).pop(),
        child: const Text('Annuler'),
      ),
      FilledButton(
        onPressed: () {
          if (form.currentState?.validate() != true) return;
          form.currentState!.save();
          Navigator.of(context).pop({
            'name': name,
            'description': description,
            'points_name': pointsName,
            ...rates,
            'is_active': true,
          });
        },
        child: const Text('Créer'),
      ),
    ],
  );
}
