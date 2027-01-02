import 'dart:async';

import 'package:flutter/material.dart';

import '../../app/providers.dart';
import '../../app/runtime/actor_context.dart';
import '../../auth/token_store.dart';
import '../../repositories/interoperability_repository.dart';
import 'connection_detail_screen.dart';
import 'interoperability_presentation.dart';

/// Owner-specific credential controls. Secrets are never written to ProfileStore
/// and provider endpoints are never supplied by the client.
class IntelligenceConnectionControls extends StatefulWidget {
  const IntelligenceConnectionControls({
    super.key,
    required this.runtime,
    required this.path,
    required this.connections,
    required this.onChanged,
    this.mutationsEnabled = true,
    this.collective = false,
  });

  final AppRuntime runtime;
  final String path;
  final List<InteroperabilityConnectionProjection> connections;
  final Future<void> Function() onChanged;
  final bool mutationsEnabled;
  final bool collective;

  @override
  State<IntelligenceConnectionControls> createState() =>
      _IntelligenceConnectionControlsState();
}

class _ConnectionOwner {
  const _ConnectionOwner({
    required this.path,
    required this.runtime,
    required this.session,
    required this.actor,
    required this.epoch,
    required this.collective,
  });
  final String path;
  final AppRuntime runtime;
  final AuthSession session;
  final ActorContext? actor;
  final int epoch;
  final bool collective;
}

class _IntelligenceConnectionControlsState
    extends State<IntelligenceConnectionControls> {
  final _ownerRevision = ValueNotifier(0);
  List<Map<String, dynamic>> _offers = const [];
  bool _busy = false;
  bool _catalogLoading = true;
  int _catalogGeneration = 0;
  int _mutationGeneration = 0;
  String? _catalogError;
  String _view = 'discover';
  String _query = '';
  String _capabilityFilter = '';

  @override
  void initState() {
    super.initState();
    widget.runtime.actorContext?.addListener(_actorChanged);
    if (widget.runtime.api == null && widget.connections.isNotEmpty) {
      _view = 'manage';
    }
    unawaited(_loadCatalog());
  }

  void _invalidateOwner() {
    _ownerRevision.value++;
    _catalogGeneration++;
    _mutationGeneration++;
    _busy = false;
    _offers = const [];
    _catalogLoading = true;
    _catalogError = null;
    _view = 'discover';
    _query = '';
    _capabilityFilter = '';
  }

  void _actorChanged() {
    if (!mounted) return;
    setState(_invalidateOwner);
    unawaited(_loadCatalog());
  }

  @override
  void didUpdateWidget(covariant IntelligenceConnectionControls oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!identical(oldWidget.runtime, widget.runtime)) {
      oldWidget.runtime.actorContext?.removeListener(_actorChanged);
      widget.runtime.actorContext?.addListener(_actorChanged);
    }
    if (oldWidget.path != widget.path ||
        oldWidget.collective != widget.collective ||
        !identical(oldWidget.runtime, widget.runtime)) {
      _invalidateOwner();
      unawaited(_loadCatalog());
    }
  }

  @override
  void dispose() {
    widget.runtime.actorContext?.removeListener(_actorChanged);
    _ownerRevision.value++;
    _ownerRevision.dispose();
    super.dispose();
  }

  _ConnectionOwner? _capture() {
    final runtime = widget.runtime;
    final session = runtime.session;
    if (session == null || session.profileId == null) return null;
    final owner = _ConnectionOwner(
      path: widget.path,
      runtime: runtime,
      session: session,
      actor: runtime.actorContext?.value,
      epoch: _ownerRevision.value,
      collective: widget.collective,
    );
    return _scopeUnchanged(owner) ? owner : null;
  }

  bool _scopeUnchanged(_ConnectionOwner owner) {
    if (!mounted ||
        owner.runtime.isClosed ||
        owner.epoch != _ownerRevision.value ||
        owner.path != widget.path ||
        owner.collective != widget.collective ||
        !identical(widget.runtime, owner.runtime) ||
        !owner.session.sameLineage(widget.runtime.session) ||
        widget.runtime.actorContext?.value != owner.actor) {
      return false;
    }
    if (!owner.collective) return true;
    final actor = owner.actor;
    return actor is SpaceActorContext &&
        owner.path ==
            'api/v1/organizations/workspaces/${Uri.encodeComponent(actor.space.slug)}/intelligence/connections/';
  }

  Future<bool> _current(_ConnectionOwner owner) async {
    if (!_scopeUnchanged(owner)) return false;
    try {
      return owner.session.sameLineage(
            await owner.runtime.tokens.readSession(),
          ) &&
          _scopeUnchanged(owner);
    } on Object {
      return false;
    }
  }

  Future<void> _loadCatalog() async {
    final generation = ++_catalogGeneration;
    final owner = _capture();
    final api = widget.runtime.api;
    bool relevant() => mounted && generation == _catalogGeneration;
    if (api == null || owner == null) {
      if (relevant()) {
        setState(() {
          _offers = const [];
          _catalogLoading = false;
          _catalogError = 'Service Connexions indisponible.';
        });
      }
      return;
    }
    try {
      if (!await _current(owner)) throw StateError('Session indisponible');
      final result = (await api.getForSession(
        owner.path,
        expectedSession: owner.session,
      )).jsonObject();
      if (!relevant() || !await _current(owner) || !relevant()) return;
      final offers = result['offers'];
      if (offers is! List) throw const FormatException('Invalid owner catalog');
      setState(() {
        _offers = offers.whereType<Map<String, dynamic>>().toList(
          growable: false,
        );
        _catalogLoading = false;
        _catalogError = null;
      });
    } on Object {
      if (!relevant() || !_scopeUnchanged(owner)) return;
      setState(() {
        _offers = const [];
        _catalogLoading = false;
        _catalogError =
            'Catalogue indisponible. Vérifiez votre connexion ou vos droits.';
      });
    } finally {
      if (relevant() && _scopeUnchanged(owner) && _catalogLoading) {
        setState(() {
          _offers = const [];
          _catalogLoading = false;
          _catalogError =
              'Catalogue indisponible. Vérifiez votre connexion ou vos droits.';
        });
      }
    }
  }

  void _notice(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<bool> _submit({
    required _ConnectionOwner owner,
    String? id,
    required String method,
    required Map<String, dynamic> body,
  }) async {
    if (_busy ||
        !_scopeUnchanged(owner) ||
        !widget.mutationsEnabled ||
        owner.runtime.api == null) {
      return false;
    }
    final mutationVersion = ++_mutationGeneration;
    setState(() => _busy = true);
    if (!await _current(owner) ||
        !widget.mutationsEnabled ||
        mutationVersion != _mutationGeneration) {
      if (_scopeUnchanged(owner) && mutationVersion == _mutationGeneration) {
        setState(() => _busy = false);
      }
      return false;
    }
    var committed = false;
    try {
      final api = owner.runtime.api!;
      final path = id == null
          ? owner.path
          : '${owner.path}${Uri.encodeComponent(id)}/';
      if (method == 'POST') {
        await api.postForSession(
          path,
          expectedSession: owner.session,
          body: body,
        );
      } else if (method == 'PATCH') {
        await api.patch(path, expectedSession: owner.session, body: body);
      } else {
        await api.deleteForSession(path, expectedSession: owner.session);
      }
      committed = true;
    } on Object {
      // Server failure or unknown result: never write optimistic local state.
    }

    var refreshed = false;
    try {
      if (await _current(owner) && mutationVersion == _mutationGeneration) {
        await widget.onChanged();
        refreshed = true;
      }
    } on Object {
      // Server commit and local projection refresh are separate outcomes.
    }
    if (!await _current(owner) || mutationVersion != _mutationGeneration) {
      if (_scopeUnchanged(owner) && mutationVersion == _mutationGeneration) {
        setState(() => _busy = false);
      }
      return false;
    }
    if (!committed) {
      _notice(
        'Opération non confirmée par le serveur. Vérifiez votre autorité.',
      );
    } else if (!refreshed) {
      _notice(
        'Modification enregistrée sur le serveur, mais l’actualisation de cet écran est indisponible.',
      );
    } else {
      _notice(
        method == 'DELETE'
            ? 'Connexion retirée de Makolo. Révoquez aussi la clé chez le fournisseur.'
            : 'Connexion enregistrée sur le serveur.',
      );
    }
    if (_scopeUnchanged(owner) && mutationVersion == _mutationGeneration) {
      setState(() => _busy = false);
    }
    return committed;
  }

  Future<void> _openOffer(Map<String, dynamic> offer) async {
    final owner = _capture();
    if (owner == null) return;
    await Navigator.of(context).push<void>(
      MaterialPageRoute(
        builder: (_) => ConnectionDetailScreen.offer(
          offer: offer,
          mutationsEnabled: widget.mutationsEnabled,
          ownerChanges: _ownerRevision,
          isOwnerCurrent: () => _scopeUnchanged(owner),
          isOwnerSessionCurrent: () => _current(owner),
          onConnect: (fields) async {
            if (!_scopeUnchanged(owner) || !widget.mutationsEnabled) {
              return false;
            }
            return _submit(
              owner: owner,
              method: 'POST',
              body: {
                'provider': offer['code'],
                'name': fields['name'],
                'model': fields['model'],
                'api_key': fields['api_key'],
                'consent': true,
              },
            );
          },
        ),
      ),
    );
  }

  Future<void> _openConnection(
    InteroperabilityConnectionProjection connection,
  ) async {
    final owner = _capture();
    // Cached read-only details remain available without an API; no mutation
    // or provider continuation is granted by a missing owner session.
    final enabled =
        owner != null && owner.runtime.api != null && widget.mutationsEnabled;
    await Navigator.of(context).push<void>(
      MaterialPageRoute(
        builder: (_) => ConnectionDetailScreen.connected(
          connection: connection,
          ownerChanges: _ownerRevision,
          isOwnerCurrent: () => owner != null && _scopeUnchanged(owner),
          isOwnerSessionCurrent: owner == null ? null : () => _current(owner),
          mutationsEnabled: enabled,
          onManage: (action, secret) async {
            if (owner == null ||
                !_scopeUnchanged(owner) ||
                !widget.mutationsEnabled) {
              return false;
            }
            if (action == 'rotate') {
              if (secret == null || secret.trim().isEmpty) return false;
              return _submit(
                owner: owner,
                id: connection.id,
                method: 'PATCH',
                body: {'api_key': secret.trim()},
              );
            }
            if (action == 'disconnect') {
              return _submit(
                owner: owner,
                id: connection.id,
                method: 'DELETE',
                body: const {},
              );
            }
            return _submit(
              owner: owner,
              id: connection.id,
              method: 'PATCH',
              body: {'enabled': action == 'enable'},
            );
          },
        ),
      ),
    );
  }

  Widget _serviceIcon(BuildContext context, {required bool connected}) {
    return Container(
      width: 48,
      height: 48,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surfaceContainerHighest,
        borderRadius: BorderRadius.circular(14),
      ),
      child: Icon(
        connected ? Icons.link_outlined : Icons.extension_outlined,
        color: Theme.of(context).colorScheme.onSurfaceVariant,
      ),
    );
  }

  Widget _offerRow(BuildContext context, Map<String, dynamic> offer) {
    final title = offer['label'] as String? ?? 'Service';
    final description = offer['description'] as String? ?? '';
    final enabled = offer['can_connect'] == true;
    return ListTile(
      key: Key('connection-offer-${offer['code']}'),
      contentPadding: const EdgeInsets.symmetric(vertical: 6),
      minVerticalPadding: 10,
      leading: _serviceIcon(context, connected: false),
      title: Text(
        title,
        maxLines: 2,
        overflow: TextOverflow.ellipsis,
        style: Theme.of(context).textTheme.titleMedium,
      ),
      subtitle: Text(
        description.isEmpty
            ? (enabled ? 'Service connectable' : 'Non connectable actuellement')
            : description,
        maxLines: 2,
        overflow: TextOverflow.ellipsis,
      ),
      trailing: const Icon(Icons.chevron_right),
      onTap: () => unawaited(_openOffer(offer)),
    );
  }

  Widget _connectionRow(
    BuildContext context,
    InteroperabilityConnectionProjection connection,
  ) {
    return ListTile(
      key: Key('manage-connection-${connection.id}'),
      contentPadding: const EdgeInsets.symmetric(vertical: 6),
      minVerticalPadding: 10,
      leading: _serviceIcon(context, connected: true),
      title: Text(
        connection.displayName,
        maxLines: 2,
        overflow: TextOverflow.ellipsis,
        style: Theme.of(context).textTheme.titleMedium,
      ),
      subtitle: Text(
        connectionStatusLabel(connection),
        maxLines: 2,
        overflow: TextOverflow.ellipsis,
      ),
      trailing: const Icon(Icons.chevron_right),
      onTap: () => unawaited(_openConnection(connection)),
    );
  }

  @override
  Widget build(BuildContext context) {
    final connections = widget.connections;
    final availableCapabilities = <String>{
      for (final offer in _offers)
        ...((offer['capabilities'] as List?)?.whereType<String>() ??
            <String>[]),
    }.toList()..sort();
    final query = _query.trim().toLowerCase();
    final visibleOffers = _offers
        .where((offer) {
          final capabilities =
              (offer['capabilities'] as List?)?.whereType<String>() ??
              <String>[];
          if (_capabilityFilter.isNotEmpty &&
              !capabilities.contains(_capabilityFilter)) {
            return false;
          }
          return [
            offer['label'] as String? ?? '',
            offer['description'] as String? ?? '',
            ...capabilities,
          ].join(' ').toLowerCase().contains(query);
        })
        .toList(growable: false);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SizedBox(height: 20),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            ChoiceChip(
              label: const Text('Découvrir'),
              selected: _view == 'discover',
              showCheckmark: false,
              onSelected: (_) => setState(() => _view = 'discover'),
            ),
            ChoiceChip(
              label: Text(
                widget.collective ? 'Nos connexions' : 'Mes connexions',
              ),
              selected: _view == 'manage',
              showCheckmark: false,
              onSelected: (_) => setState(() => _view = 'manage'),
            ),
          ],
        ),
        const SizedBox(height: 24),
        if (_view == 'discover') ...[
          Row(
            children: [
              Expanded(
                child: Text(
                  'Services à découvrir',
                  style: Theme.of(context).textTheme.titleLarge,
                ),
              ),
              IconButton(
                tooltip: 'Actualiser les services',
                onPressed: _catalogLoading
                    ? null
                    : () => unawaited(_loadCatalog()),
                icon: const Icon(Icons.refresh_outlined),
              ),
            ],
          ),
          const SizedBox(height: 12),
          TextField(
            key: const Key('connection-catalog-search'),
            onChanged: (value) => setState(() => _query = value),
            decoration: const InputDecoration(
              prefixIcon: Icon(Icons.search),
              hintText: 'Rechercher un service',
              border: OutlineInputBorder(),
            ),
          ),
          if (availableCapabilities.isNotEmpty) ...[
            const SizedBox(height: 12),
            SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: [
                  ChoiceChip(
                    label: const Text('Tous'),
                    selected: _capabilityFilter.isEmpty,
                    onSelected: (_) => setState(() => _capabilityFilter = ''),
                  ),
                  for (final capability in availableCapabilities) ...[
                    const SizedBox(width: 8),
                    ChoiceChip(
                      label: Text(connectionCapabilityLabel(capability)),
                      selected: _capabilityFilter == capability,
                      onSelected: (_) =>
                          setState(() => _capabilityFilter = capability),
                    ),
                  ],
                ],
              ),
            ),
          ],
          if (_catalogLoading)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 16),
              child: LinearProgressIndicator(minHeight: 2),
            ),
          if (_catalogError != null)
            TextButton.icon(
              onPressed: () => unawaited(_loadCatalog()),
              icon: const Icon(Icons.refresh),
              label: Text(_catalogError!),
            ),
          if (!_catalogLoading &&
              _catalogError == null &&
              visibleOffers.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 20),
              child: Text('Aucun service ne correspond à votre recherche.'),
            ),
          for (var index = 0; index < visibleOffers.length; index++) ...[
            _offerRow(context, visibleOffers[index]),
            if (index < visibleOffers.length - 1) const Divider(height: 1),
          ],
        ] else ...[
          Text(
            widget.collective
                ? 'Nos services connectés'
                : 'Mes services connectés',
            style: Theme.of(context).textTheme.titleLarge,
          ),
          const SizedBox(height: 8),
          if (connections.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 16),
              child: Text(
                'Aucune connexion établie. Découvrez un service pour commencer.',
              ),
            ),
          for (var index = 0; index < connections.length; index++) ...[
            _connectionRow(context, connections[index]),
            if (index < connections.length - 1) const Divider(height: 1),
          ],
          if (!widget.mutationsEnabled &&
              connections.any(
                (connection) =>
                    connection.owner == 'intelligence' && connection.manageable,
              ))
            Padding(
              padding: const EdgeInsets.only(top: 16),
              child: Text(
                'La gestion de ces connexions nécessite une vérification.',
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ),
        ],
      ],
    );
  }
}
