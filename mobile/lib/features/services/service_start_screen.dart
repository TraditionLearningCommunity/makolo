import 'dart:async';
import 'dart:math';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/runtime/app_runtime.dart';
import '../../app/runtime/actor_context.dart';
import '../../design/action_controls.dart';
import '../../network/api_error.dart';

/// Client handling of the server response; never a substitute for its decision.
enum ServiceStartFailureKind { rejected, conflict, unavailable, retryable }

ServiceStartFailureKind classifyServiceStartFailure(Object error) {
  if (error is MakoloApiError) {
    if (error.statusCode == 400 || error.statusCode == 422) {
      return ServiceStartFailureKind.rejected;
    }
    if (error.statusCode == 409) {
      return ServiceStartFailureKind.conflict;
    }
    if (error.statusCode == 401 ||
        error.statusCode == 403 ||
        error.statusCode == 404) {
      return ServiceStartFailureKind.unavailable;
    }
  }
  return ServiceStartFailureKind.retryable;
}

/// Native Services owner handoff. The server owns eligibility, idempotence
/// and the actual Journey; Discovery only provides the typed Service identity.
class ServiceStartScreen extends StatefulWidget {
  const ServiceStartScreen({
    super.key,
    required this.runtime,
    required this.serviceId,
    this.space,
    this.initialOpportunityId,
  });

  final AppRuntime runtime;
  final String serviceId;
  final String? initialOpportunityId;

  /// Explicitly selected applicant Space. Never inferred from the API body.
  final SpaceActorIdentity? space;

  @override
  State<ServiceStartScreen> createState() => _ServiceStartScreenState();
}

class _ServiceStartScreenState extends State<ServiceStartScreen> {
  final _objective = TextEditingController();
  final _opportunitySearch = TextEditingController();
  List<Map<String, dynamic>> _opportunities = const [];
  String? _selectedOpportunity;
  bool _searchingOpportunities = false;
  bool _loading = true;
  bool _submitting = false;
  bool _attempted = false;
  bool _conflicted = false;
  String? _error;
  Map<String, dynamic>? _requirements;
  String? _serviceTitle;
  String? _serviceSummary;
  String _operationKey = _newOperationKey();

  String get _interactionId =>
      'services.start:${widget.runtime.session?.profileId ?? 'guest'}:'
      '${widget.space?.id ?? 'personal'}:${widget.serviceId}'
      '${widget.initialOpportunityId == null ? '' : ':opportunity:${widget.initialOpportunityId}'}';

  bool get _actorValid {
    if (widget.space == null) return true;
    final context = widget.runtime.actorContext?.value;
    return context is SpaceActorContext && context.space == widget.space;
  }

  String get _startPath => widget.space == null
      ? 'api/v1/services/${Uri.encodeComponent(widget.serviceId)}/start/'
      : 'api/v1/organizations/workspaces/${Uri.encodeComponent(widget.space!.slug)}/beneficiary/services/${Uri.encodeComponent(widget.serviceId)}/start/';

  Future<void> _initialize() async {
    if (widget.runtime.isAuthenticated && widget.runtime.interactions != null) {
      try {
        final previous = await widget.runtime.interactions!.read(
          _interactionId,
        );
        final key = previous['idempotency_key'];
        if (key is String && key.isNotEmpty) {
          _operationKey = key;
          _objective.text = previous['objective'] is String
              ? previous['objective'] as String
              : '';
          _selectedOpportunity = previous['opportunity'] as String?;
          // Missing flag means a legacy saved operation pending replay.
          _attempted = previous['attempted'] != false;
        }
      } on Object {
        // Idempotence is still enforced by the owner when a retry is possible.
      }
    }
    if (_selectedOpportunity == null && !_attempted) {
      _selectedOpportunity = widget.initialOpportunityId;
    }
    if (mounted) await _prevalidate();
  }

  static String _newOperationKey() {
    const chars = 'abcdefghijklmnopqrstuvwxyz0123456789';
    final random = Random.secure();
    return List.generate(32, (_) => chars[random.nextInt(chars.length)]).join();
  }

  @override
  void initState() {
    super.initState();
    unawaited(_initialize());
  }

  @override
  void dispose() {
    _objective.dispose();
    _opportunitySearch.dispose();
    super.dispose();
  }

  Future<void> _prevalidate() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final api = widget.runtime.api;
      if (api == null) throw StateError('Session unavailable');
      if (!_actorValid) throw StateError('Selected Space changed');
      final explicit = !_attempted ? _selectedOpportunity : null;
      final response = await api.get(
        explicit == null
            ? _startPath
            : '$_startPath?opportunity=${Uri.encodeQueryComponent(explicit)}',
      );
      final body = response.jsonObject();
      final requirements = body['requirements'];
      final representation = body['representation'];
      final service = body['service'];
      final capabilities = body['capabilities'];
      if (requirements is! Map ||
          service is! Map ||
          service['id'] != widget.serviceId ||
          capabilities is! List ||
          !capabilities.contains('start')) {
        throw const FormatException('Service prevalidation invalid');
      }
      if (!mounted) return;
      final choices = body['opportunities'];
      final results = choices is Map ? choices['results'] : null;
      setState(() {
        final title = representation is Map ? representation['title'] : null;
        final summary = representation is Map
            ? representation['summary']
            : null;
        _serviceTitle = title is String && title.trim().isNotEmpty
            ? title.trim()
            : null;
        _serviceSummary = summary is String && summary.trim().isNotEmpty
            ? summary.trim()
            : null;
        _requirements = Map<String, dynamic>.from(requirements);
        _opportunities = results is List
            ? results
                  .whereType<Map>()
                  .map((value) => Map<String, dynamic>.from(value))
                  .toList(growable: false)
            : const [];
        _loading = false;
      });
    } on Object {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = 'Impossible de vérifier les conditions de ce Service.';
      });
    }
  }

  Future<void> _searchOpportunities() async {
    if (_searchingOpportunities || _attempted) return;
    setState(() => _searchingOpportunities = true);
    try {
      final query = Uri.encodeQueryComponent(_opportunitySearch.text.trim());
      if (!_actorValid) return;
      final response = await widget.runtime.api!.get('$_startPath?q=$query');
      final choices = response.jsonObject()['opportunities'];
      final results = choices is Map ? choices['results'] : null;
      if (results is! List) throw const FormatException('Invalid choices');
      if (!mounted) return;
      setState(() {
        _opportunities = results
            .whereType<Map>()
            .map((value) => Map<String, dynamic>.from(value))
            .toList(growable: false);
        _selectedOpportunity = null;
      });
    } on Object {
      if (mounted) {
        setState(
          () =>
              _error = 'Impossible de rechercher les opportunités disponibles.',
        );
      }
    } finally {
      if (mounted) setState(() => _searchingOpportunities = false);
    }
  }

  Future<void> _newIntention() async {
    if (!mounted || _submitting) return;
    final key = _newOperationKey();
    setState(() {
      _operationKey = key;
      _attempted = false;
      _conflicted = false;
      _error = null;
    });
    try {
      await widget.runtime.interactions?.save(_interactionId, {
        'idempotency_key': key,
        'objective': _objective.text.trim(),
        'opportunity': _selectedOpportunity,
        'attempted': false,
      });
    } on Object {
      if (mounted) {
        setState(() {
          _error = 'Votre brouillon reste visible, mais son enregistrement local a échoué.';
        });
      }
    }
  }

  Future<void> _start() async {
    if (_loading || _submitting || _requirements == null || !_actorValid) {
      return;
    }
    if (_requirements!['opportunity_required'] == true &&
        _selectedOpportunity == null) {
      return;
    }
    var requestDispatched = false;
    setState(() {
      _submitting = true;
      _error = null;
      _attempted = true;
      _conflicted = false;
    });
    try {
      final store = widget.runtime.interactions;
      if (store != null) {
        await store.save(_interactionId, {
          'idempotency_key': _operationKey,
          'objective': _objective.text.trim(),
          'opportunity': _selectedOpportunity,
          'attempted': true,
        });
      }
      final api = widget.runtime.api;
      if (api == null) throw StateError('Session unavailable');
      // A response can be lost after a successful owner mutation. Retry with
      // the same key and payload as soon as transport dispatch begins.
      requestDispatched = true;
      final response = await api.post(
        _startPath,
        headers: {'Idempotency-Key': _operationKey},
        body: {
          'objective': _objective.text.trim(),
          if (_selectedOpportunity != null) 'opportunity': _selectedOpportunity,
        },
      );
      final data = response.jsonObject();
      final journey = data['journey'];
      if (journey is! Map ||
          journey['kind'] != 'journey' ||
          journey['id'] is! String) {
        throw const FormatException('Service start response invalid');
      }
      if (!mounted) return;
      if (store != null) {
        unawaited(store.clear(_interactionId).catchError((Object _) {}));
      }
      if (widget.space == null) {
        context.push('/journeys/${journey['id']}');
      } else if (_actorValid) {
        context.push(
          '/space/${Uri.encodeComponent(widget.space!.slug)}/beneficiary/journeys/${journey['id']}',
        );
      }
    } on MakoloApiError catch (error) {
      if (!mounted) return;
      switch (classifyServiceStartFailure(error)) {
        case ServiceStartFailureKind.rejected:
          // The server explicitly rejected this payload. A corrected
          // attempt requires a fresh key while retaining the editable draft.
          setState(() {
            _attempted = false;
            _operationKey = _newOperationKey();
            _error = 'Cette demande doit être corrigée avant de continuer.';
          });
          try {
            await widget.runtime.interactions?.save(_interactionId, {
              'idempotency_key': _operationKey,
              'objective': _objective.text.trim(),
              'opportunity': _selectedOpportunity,
              'attempted': false,
            });
          } on Object {
            if (mounted) {
              setState(() {
                _error = 'La demande doit être corrigée. Le brouillon local n’a pas pu être enregistré.';
              });
            }
          }
        case ServiceStartFailureKind.conflict:
          setState(() {
            _conflicted = true;
            _error = 'Cette clé correspond à une autre demande. Vérifiez vos démarches en cours avant de recommencer.';
          });
        case ServiceStartFailureKind.unavailable:
          setState(() {
            _error =
                'Ce Service n’est plus accessible avec votre compte actuel.';
          });
        case ServiceStartFailureKind.retryable:
          setState(() {
            _error = 'Aucune confirmation reçue. Réessayez sans modifier la demande.';
          });
      }
    } on Object {
      if (!mounted) return;
      if (!requestDispatched) {
        // No API call started: a local save/session failure is not a Journey.
        setState(() {
          _attempted = false;
          _error = 'La demande n’a pas été envoyée. Vérifiez votre session ou le stockage local.';
        });
        try {
          await widget.runtime.interactions?.save(_interactionId, {
            'idempotency_key': _operationKey,
            'objective': _objective.text.trim(),
            'opportunity': _selectedOpportunity,
            'attempted': false,
          });
        } on Object {
          if (mounted) {
            setState(() {
              _error = 'La demande n’a pas été envoyée. Son brouillon local n’a pas pu être enregistré.';
            });
          }
        }
      } else {
        setState(() {
          _error =
              'Aucune confirmation reçue. Réessayez sans modifier la demande.';
        });
      }
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final needsOpportunity = _requirements?['opportunity_required'] == true;
    return Scaffold(
      appBar: AppBar(title: Text(_serviceTitle ?? 'Commencer')),
      body: !_actorValid
          ? const Center(
              child: Padding(
                padding: EdgeInsets.all(24),
                child: Text(
                  'Sélectionnez de nouveau cet Espace pour poursuivre la demande.',
                ),
              ),
            )
          : ListView(
              padding: const EdgeInsets.all(20),
              children: [
                if (_loading)
                  const Center(child: CircularProgressIndicator())
                else if (_requirements == null)
                  MakoloActionButton(
                    onPressed: _prevalidate,
                    icon: Icons.refresh_rounded,
                    label: 'Réessayer',
                    appearance: MakoloActionAppearance.secondary,
                  )
                else ...[
                  if (widget.space != null) ...[
                    Text(
                      'Demande au nom de l’Espace sélectionné',
                      style: Theme.of(context).textTheme.titleSmall,
                    ),
                    const SizedBox(height: 12),
                    MakoloActionButton(
                      label: 'Retrouver les demandes de cet Espace',
                      icon: Icons.history_rounded,
                      appearance: MakoloActionAppearance.quiet,
                      onPressed: () => context.push(
                        '/space/${Uri.encodeComponent(widget.space!.slug)}/beneficiary/journeys',
                      ),
                    ),
                    const SizedBox(height: 12),
                  ] else if (widget.runtime.actorContext?.value
                      case SpaceActorContext(:final space)) ...[
                    MakoloActionButton(
                      label: 'Commencer au nom de cet Espace',
                      icon: Icons.business_rounded,
                      appearance: MakoloActionAppearance.secondary,
                      onPressed: () => context.push(
                        '/space/${Uri.encodeComponent(space.slug)}/services/${Uri.encodeComponent(widget.serviceId)}/start',
                      ),
                    ),
                    const SizedBox(height: 12),
                    MakoloActionButton(
                      label: 'Voir les demandes de cet Espace',
                      icon: Icons.history_rounded,
                      appearance: MakoloActionAppearance.quiet,
                      onPressed: () => context.push(
                        '/space/${Uri.encodeComponent(space.slug)}/beneficiary/journeys',
                      ),
                    ),
                    const SizedBox(height: 12),
                  ],
                  if (_serviceSummary != null) ...[
                    Text(_serviceSummary!),
                    const SizedBox(height: 16),
                  ],
                  Text(
                    'Votre objectif',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: _objective,
                    maxLength: 1000,
                    enabled: !_attempted,
                    maxLines: 5,
                    decoration: const InputDecoration(
                      hintText: 'Quel résultat souhaitez-vous obtenir ?',
                      border: OutlineInputBorder(),
                    ),
                  ),
                  if (_requirements?['opportunity_policy'] != 'none') ...[
                    const SizedBox(height: 12),
                    TextField(
                      controller: _opportunitySearch,
                      enabled: !_attempted,
                      decoration: InputDecoration(
                        labelText: 'Rechercher une opportunité',
                        suffixIcon: IconButton(
                          tooltip: 'Rechercher',
                          onPressed: _searchingOpportunities || _attempted
                              ? null
                              : _searchOpportunities,
                          icon: const Icon(Icons.search),
                        ),
                      ),
                      onSubmitted: (_) => _searchOpportunities(),
                    ),
                    DropdownButtonFormField<String>(
                      key: ValueKey(
                        'service-opportunity-${_selectedOpportunity ?? 'none'}',
                      ),
                      initialValue: _selectedOpportunity,
                      isExpanded: true,
                      decoration: InputDecoration(
                        labelText: needsOpportunity
                            ? 'Opportunité requise'
                            : 'Opportunité (facultatif)',
                      ),
                      items: [
                        if (_selectedOpportunity != null &&
                            !_opportunities.any(
                              (row) => row['id'] == _selectedOpportunity,
                            ))
                          DropdownMenuItem<String>(
                            value: _selectedOpportunity,
                            child: const Text('Choix précédent'),
                          ),
                        if (!needsOpportunity)
                          const DropdownMenuItem<String>(
                            value: '',
                            child: Text('Sans opportunité'),
                          ),
                        for (final opportunity in _opportunities)
                          DropdownMenuItem<String>(
                            value: opportunity['id']?.toString() ?? '',
                            child: Text(
                              opportunity['title']?.toString() ?? 'Opportunité',
                            ),
                          ),
                      ],
                      onChanged: _attempted
                          ? null
                          : (value) => setState(
                              () => _selectedOpportunity =
                                  value == null || value.isEmpty ? null : value,
                            ),
                    ),
                  ],
                  const SizedBox(height: 16),
                  MakoloActionButton(
                    onPressed:
                        _submitting ||
                            _conflicted ||
                            (needsOpportunity && _selectedOpportunity == null)
                        ? null
                        : _start,
                    icon: Icons.play_arrow_rounded,
                    appearance: MakoloActionAppearance.primary,
                    label: _submitting
                        ? 'Démarrage…'
                        : _attempted
                        ? 'Reprendre la demande'
                        : 'Commencer',
                  ),
                ],
                if (_conflicted) ...[
                  const SizedBox(height: 12),
                  Text(
                    'Une demande a peut-être déjà été enregistrée. Consultez En cours avant d’en créer une autre.',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                  const SizedBox(height: 8),
                  MakoloActionButton(
                    onPressed: _submitting ? null : _newIntention,
                    label: 'Créer une nouvelle demande',
                    appearance: MakoloActionAppearance.secondary,
                  ),
                ],
                if (_error != null) ...[
                  const SizedBox(height: 12),
                  Text(
                    _error!,
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.error,
                    ),
                  ),
                ],
              ],
            ),
    );
  }
}
