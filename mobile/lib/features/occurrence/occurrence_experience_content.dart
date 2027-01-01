import 'package:flutter/material.dart';

import '../../design/makolo_components.dart';
import '../../design/makolo_theme.dart';
import 'occurrence_fact_presentation.dart';

/// A single renderer for Jour J / Makolo Live, independent of Profile/Space
/// navigation. The server owns which sections and actions can be displayed.
class OccurrenceExperienceContent extends StatelessWidget {
  const OccurrenceExperienceContent({
    super.key,
    required this.payload,
    required this.live,
    this.remoteActionsAvailable = true,
    this.liveWindowEnded = false,
    this.readOnlyReason,
    this.lastKnownAt,
    this.onOpenAccess,
    this.onPresentCredential,
    this.onOpenLive,
    this.onOpenScanner,
    this.onOpenDepth,
    this.onOpenHistory,
    this.onBackToDayOf,
  });

  final Map<String, dynamic> payload;
  final bool live;
  final bool remoteActionsAvailable;
  final bool liveWindowEnded;
  final String? readOnlyReason;
  final DateTime? lastKnownAt;
  final void Function(String accessId, String path)? onOpenAccess;
  final void Function(String accessId, String path)? onPresentCredential;
  final ValueChanged<String>? onOpenLive;
  final VoidCallback? onOpenScanner;
  final ValueChanged<String>? onOpenDepth;
  final VoidCallback? onOpenHistory;
  final VoidCallback? onBackToDayOf;

  static Map<String, dynamic> _map(Object? value) =>
      value is Map ? Map<String, dynamic>.from(value) : <String, dynamic>{};

  static List<Map<String, dynamic>> _rows(Object? value) => value is List
      ? value.whereType<Map>().map((value) => _map(value)).toList()
      : const [];

  static String? _text(Object? value) {
    final valueText = value?.toString().trim();
    return valueText == null || valueText.isEmpty ? null : valueText;
  }

  static String _phase(String? phase) => switch (phase) {
    'before' => 'À préparer',
    'arrival' => 'Accueil / arrivée',
    'live' => 'En cours',
    'after' => 'Terminé',
    'cancelled' => 'Annulé',
    _ => 'Situation à confirmer',
  };

  static String _truth(String? truth) => switch (truth) {
    'planned' => 'Prévu',
    'estimated' => 'Estimé',
    'observed' => 'Observé',
    'live' => 'Observé actuellement',
    'unknown' => 'Inconnu',
    'unavailable' => 'Indisponible',
    _ => 'À vérifier',
  };

  static String _value(Object? value) {
    if (value == null) return 'Non renseigné';
    if (value is Map) {
      final entries = value.entries
          .where((entry) => entry.value != null)
          .map((entry) => '${entry.key} : ${_value(entry.value)}');
      return entries.isEmpty ? 'Non renseigné' : entries.join(' · ');
    }
    if (value is List) return value.map(_value).join(', ');
    if (value is bool) return value ? 'Oui' : 'Non';
    return value.toString();
  }

  static String _accessStateLabel(String? state) => switch (state) {
    'pending' => 'En préparation',
    'valid' => 'Valide à la dernière vérification',
    'used' => 'Déjà utilisé',
    'revoked' => 'Révoqué',
    'expired' => 'Expiré',
    'cancelled' => 'Annulé',
    'transferred' => 'Transféré',
    _ => 'À vérifier',
  };

  static String _liveFactValue(Map<String, dynamic> fact) {
    final kind = fact['kind'];
    final value = fact['value'];
    final data = _map(value);
    switch (kind) {
      case 'queue_status':
        final state = data['status'];
        return [
          OccurrenceFactPresentation.queueEntry(state),
          if (state == 'waiting' && data['position'] is num)
            'Position : ${data['position']}',
        ].join(' · ');
      case 'access_status':
        return _accessStateLabel(_text(value));
      case 'placement':
        return OccurrenceFactPresentation.text(value) ?? 'Place à vérifier';
      case 'checkpoint_completed':
        return value == true ? 'Accomplie' : 'Situation à vérifier';
      case 'queue_snapshot':
        final counts = _map(data['counts']);
        return [
          OccurrenceFactPresentation.checkpoint(data['status']),
          if (counts['waiting'] is num) "${counts['waiting']} en attente",
          if (counts['called'] is num) "${counts['called']} appelées",
          if (counts['served'] is num) "${counts['served']} servies",
          if (counts['expired'] is num) "${counts['expired']} expirées",
          if (counts['cancelled'] is num) "${counts['cancelled']} annulées",
          if (counts['served_last_hour'] is num)
            "${counts['served_last_hour']} servies cette dernière heure",
          if (counts['average_wait_seconds'] is num)
            "Attente moyenne : ${counts['average_wait_seconds']} s",
        ].join(' · ');
      case 'capacity_snapshot':
        return [
          _capacityValue(data),
          if (data['total'] is num) "Total : ${data['total']}",
          if (data['committed'] is num) "${data['committed']} confirmées",
        ].join(' · ');
      case 'readiness':
        return OccurrenceFactPresentation.readiness(value);
      case 'journey_status':
        return switch (data['status']) {
          'draft' => 'En préparation',
          'submitted' => 'Demande soumise',
          'confirmed' => 'Confirmée',
          'rejected' => 'Refusée',
          'cancelled' => 'Annulée',
          'expired' => 'Expirée',
          'pending_approval' => 'En attente d’approbation',
          'approved' => 'Approuvée',
          'pending_payment' => 'En attente de paiement',
          'in_progress' => 'En cours',
          'fulfilled' => 'Réalisée',
          _ => 'Situation à vérifier',
        };
      default:
        return 'Situation à vérifier';
    }
  }

  static bool _hasCredentialOwnerLink(Map<String, dynamic> access) {
    final id = _text(_map(access['identity'])['id']);
    final path = _text(_map(access['links'])['credential']);
    // Navigation only: the Access repository determines whether the
    // underlying credential is retained and still eligible for display.
    return id != null &&
        RegExp(r'^[A-Za-z0-9_-]+$').hasMatch(id) &&
        path == '/api/v1/me/accesses/${Uri.encodeComponent(id)}/credential/';
  }

  static String _capacityValue(Map<String, dynamic> item) {
    if (item['unlimited'] == true) return 'sans limite configurée';
    return '${item['available'] ?? 'à vérifier'} disponible(s)';
  }

  static String _capabilityLabel(String capability) => switch (capability) {
    'scanner' => 'Scanner',
    'finance_view' => 'Consulter les finances',
    'finance_manage' => 'Gérer les finances',
    'operations_view' => 'Consulter les opérations',
    'operations_manage' => 'Gérer les opérations',
    'capacity_view' => 'Consulter la capacité',
    'capacity_manage' => 'Gérer la capacité',
    'commerce_view' => 'Consulter le commerce',
    'commerce_manage' => 'Gérer le commerce',
    'access_control_view' => 'Contrôler les accès',
    'access_control_manage' => 'Gérer les accès',
    'place_view' => 'Consulter les lieux',
    'place_manage' => 'Gérer les lieux',
    'institutional_journey_view' => 'Démarche de mon Espace',
    _ => capability.replaceAll('_', ' '),
  };

  @override
  Widget build(BuildContext context) {
    final contextData = _map(payload['context']);
    final activity = _map(contextData['activity']);
    final occurrence = _map(contextData['occurrence']);
    final title =
        _text(occurrence['label']) ?? _text(activity['title']) ?? 'Occurrence';
    final previouslyLive = _map(payload['live'])['available'] == true;
    final livePhaseExpired = previouslyLive && liveWindowEnded;
    final hasRemoteWork =
        live ||
        _rows(payload['depths']).isNotEmpty ||
        _rows(payload['actions'])
            .any((item) => item['kind'] == 'owner_handoff') ||
        _map(_map(payload['sections'])['participant'])['access'] != null ||
        _map(payload['live'])['available'] == true;
    return ListView(
      key: PageStorageKey<String>(
        'occurrence:${_text(_map(payload['identity'])['id']) ?? 'unknown'}:'
        '${_text(_map(payload['context'])['viewer_profile_id']) ?? 'viewer'}:'
        '${_text(_map(payload['context'])['actor_space_id']) ?? 'personal'}:'
        '${live ? 'live' : 'day_of'}',
      ),
      padding: const EdgeInsets.all(MakoloSpacing.lg),
      children: [
        if (live && onBackToDayOf != null)
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton.icon(
              onPressed: onBackToDayOf,
              icon: const Icon(Icons.arrow_back_rounded),
              label: const Text('Retour au Jour J'),
            ),
          ),
        Text(title, style: Theme.of(context).textTheme.headlineSmall),
        const SizedBox(height: MakoloSpacing.xs),
        Text(
          '${_text(activity['title']) ?? ''} · ${livePhaseExpired
              ? 'Fenêtre Live terminée — à actualiser'
              : live && _text(payload['phase']) == 'live'
              ? 'Fenêtre de suivi ouverte'
              : _phase(_text(payload['phase']))}',
          style: Theme.of(context).textTheme.bodyMedium,
        ),
        const SizedBox(height: MakoloSpacing.lg),
        // Local-first: background refresh failures stay quiet while content is
        // useful. Explain only the unavailable action or sensitive Live read.
        if (readOnlyReason != null && hasRemoteWork) ...[
          Semantics(
            liveRegion: live,
            label: live
                ? 'Fraîcheur de la situation'
                : 'Disponibilité des actions',
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: MakoloSpacing.xs),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(
                    Icons.info_outline_rounded,
                    size: 18,
                    color: Theme.of(context).colorScheme.onSurfaceVariant,
                  ),
                  const SizedBox(width: MakoloSpacing.sm),
                  Expanded(
                    child: Text(
                      readOnlyReason!,
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: MakoloSpacing.sm),
        ],
        if (live) ..._liveSections(context) else ..._dayOfSections(context),
      ],
    );
  }

  List<Widget> _dayOfSections(BuildContext context) {
    final sections = _map(payload['sections']);
    final participant = _map(sections['participant']);
    final operator = _map(sections['organizer']);
    final platform = _map(sections['platform']);
    final institutional = _rows(sections['institutional']);
    final actions = _rows(payload['actions']);
    final knowledge = _map(payload['knowledge']);
    final observedFacts = _rows(knowledge['facts']);
    final links = _map(payload['links']);
    final liveStatus = _map(payload['live']);
    final capabilities = _map(payload['capabilities']);

    return [
      if (actions.isNotEmpty) ...[
        MakoloSection(
          title: 'À faire maintenant',
          child: LayoutBuilder(
            builder: (context, constraints) {
              final width = constraints.maxWidth;
              final cardWidth = width < 700
                  ? width
                  : (width - MakoloSpacing.sm) / 2;
              return Wrap(
                spacing: MakoloSpacing.sm,
                runSpacing: MakoloSpacing.sm,
                children: [
                  for (final action in actions)
                    SizedBox(
                      width: cardWidth,
                      child: Semantics(
                        container: true,
                        child: MakoloCard(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                switch (_text(action['territory'])) {
                                  'participant' => 'Mon accomplissement',
                                  'organizer' => 'Organisation',
                                  'platform' => 'Supervision',
                                  _ => 'Action autorisée',
                                },
                                style: Theme.of(context).textTheme.labelMedium,
                              ),
                              const SizedBox(height: MakoloSpacing.xs),
                              Text(
                                _text(action['label']) ?? 'Action à vérifier',
                                style: Theme.of(context).textTheme.titleMedium,
                              ),
                              if (action['kind'] == 'owner_handoff' &&
                                  action['type'] == 'scanner' &&
                                  capabilities.containsKey('scanner') &&
                                  onOpenScanner != null) ...[
                                const SizedBox(height: MakoloSpacing.md),
                                FilledButton.icon(
                                  onPressed: remoteActionsAvailable
                                      ? onOpenScanner
                                      : null,
                                  style: FilledButton.styleFrom(
                                    minimumSize: const Size(0, 48),
                                  ),
                                  icon: const Icon(
                                    Icons.qr_code_scanner_rounded,
                                  ),
                                  label: const Text('Ouvrir Scanner'),
                                ),
                              ],
                            ],
                          ),
                        ),
                      ),
                    ),
                ],
              );
            },
          ),
        ),
        const SizedBox(height: MakoloSpacing.lg),
      ],
      if (participant.isNotEmpty) ...[
        MakoloSection(
          title: 'Mon accomplissement',
          child: _participantSection(context, participant),
        ),
        const SizedBox(height: MakoloSpacing.lg),
      ],
      if (institutional.isNotEmpty) ...[
        MakoloSection(
          title: 'Démarches de mon Espace',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              for (final journey in institutional)
                Padding(
                  padding: const EdgeInsets.only(bottom: MakoloSpacing.sm),
                  child: MakoloCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          _text(_map(journey['beneficiary'])['name']) ??
                              'Espace',
                          style: Theme.of(context).textTheme.titleMedium,
                        ),
                        Text(
                          '${_text(journey['workflow']) ?? 'Démarche'} · ${_text(journey['status']) ?? 'À vérifier'}',
                        ),
                      ],
                    ),
                  ),
                ),
            ],
          ),
        ),
        const SizedBox(height: MakoloSpacing.lg),
      ],
      if (operator.isNotEmpty || platform.isNotEmpty) ...[
        MakoloSection(
          title: operator.isNotEmpty
              ? 'Conduite de l’Occurrence'
              : 'Supervision autorisée',
          child: _operatorSection(
            context,
            operator.isNotEmpty ? operator : platform,
          ),
        ),
        const SizedBox(height: MakoloSpacing.lg),
      ],
      if (capabilities.isNotEmpty) ...[
        MakoloSection(
          title: 'Mes autres responsabilités',
          child: MakoloCard(
            child: Wrap(
              spacing: MakoloSpacing.sm,
              runSpacing: MakoloSpacing.sm,
              children: [
                for (final capability in capabilities.keys)
                  Chip(label: Text(_capabilityLabel(capability))),
              ],
            ),
          ),
        ),
        const SizedBox(height: MakoloSpacing.lg),
      ],
      if (_rows(payload['depths']).any((depth) => depth['kind'] != 'scanner') &&
          onOpenDepth != null) ...[
        _depthSection(context),
        const SizedBox(height: MakoloSpacing.lg),
      ],
      if (const {'after', 'cancelled'}.contains(_text(payload['phase'])) &&
          onOpenHistory != null)
        MakoloSection(
          title: 'La suite',
          child: OutlinedButton.icon(
            onPressed: onOpenHistory,
            icon: const Icon(Icons.history_rounded),
            label: const Text('Consulter l’historique'),
          ),
        ),
      if (!liveWindowEnded &&
          liveStatus['available'] == true &&
          links['live'] is String &&
          onOpenLive != null) ...[
        MakoloSection(
          title: 'Suivi de la situation',
          child: MakoloCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(_liveCoverageLabel(knowledge)),
                if (observedFacts.isEmpty)
                  const Text('Aucun fait reçu dans cette lecture.'),
                if (observedFacts.isNotEmpty) ...[
                  const SizedBox(height: MakoloSpacing.sm),
                  Text(
                    _text(observedFacts.first['label']) ?? 'Fait disponible',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  Text(_liveFactValue(observedFacts.first)),
                  Text(
                    _liveTruth(observedFacts.first),
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
                const SizedBox(height: MakoloSpacing.md),
                FilledButton.icon(
                  onPressed: remoteActionsAvailable
                      ? () => onOpenLive!(_text(links['live'])!)
                      : null,
                  style: FilledButton.styleFrom(minimumSize: const Size(0, 48)),
                  icon: const Icon(Icons.visibility_outlined),
                  label: const Text('Consulter Makolo Live'),
                ),
              ],
            ),
          ),
        ),
      ],
    ];
  }

  Widget _depthSection(BuildContext context) {
    final depths = _rows(payload['depths'])
        .where((item) => item['kind'] != 'scanner')
        .toList();
    return MakoloSection(
      title: 'Approfondir et agir',
      child: MakoloCard(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final width = constraints.maxWidth;
            final buttonWidth = width < 700
                ? width
                : (width - MakoloSpacing.sm) / 2;
            return Wrap(
              spacing: MakoloSpacing.sm,
              runSpacing: MakoloSpacing.sm,
              children: [
                for (final depth in depths)
                  SizedBox(
                    width: buttonWidth,
                    child: OutlinedButton.icon(
                      onPressed: !remoteActionsAvailable || onOpenDepth == null
                          ? null
                          : () => onOpenDepth!(_text(depth['kind'])!),
                      style: OutlinedButton.styleFrom(
                        minimumSize: const Size(0, 48),
                      ),
                      icon: const Icon(Icons.open_in_new_rounded),
                      label: Text(_text(depth['label']) ?? 'Consulter'),
                    ),
                  ),
              ],
            );
          },
        ),
      ),
    );
  }

  Widget _participantSection(
    BuildContext context,
    Map<String, dynamic> participant,
  ) {
    final accesses = _rows(participant['access']);
    final queue = _rows(participant['queue']);
    final placements = _rows(participant['placement']);
    final spatial = _map(participant['spatial']);
    final timing = _map(participant['timing']);
    final destination = _map(spatial['destination']);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (_text(timing['start_date']) != null)
          MakoloCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Horaire prévu'),
                Text(
                  [
                    _text(timing['start_date']),
                    _text(timing['start_time']) ?? 'Heure à confirmer',
                    _text(timing['timezone']),
                  ].whereType<String>().join(' · '),
                ),
              ],
            ),
          ),
        if (destination.isNotEmpty)
          MakoloCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Destination prévue'),
                Text(
                  [
                    _text(destination['name']),
                    _text(destination['address_line']),
                    _text(destination['locality']),
                  ].whereType<String>().join(' · '),
                ),
                if (_text(destination['access_instructions']) != null)
                  Text(_text(destination['access_instructions'])!),
              ],
            ),
          ),
        for (final access in accesses) ...[
          const SizedBox(height: MakoloSpacing.sm),
          MakoloCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  'Mon accès · ${_accessStateLabel(_text(access['state']))}',
                ),
                Text(
                  !remoteActionsAvailable
                      ? 'La dernière observation ne confirme pas la validité actuelle.'
                      : access['usable'] == true
                      ? 'Utilisable selon ses conditions'
                      : 'État d’utilisation à vérifier',
                ),
                if (_map(access['credential'])['presentable'] == true &&
                    _hasCredentialOwnerLink(access) &&
                    onPresentCredential != null) ...[
                  const SizedBox(height: MakoloSpacing.sm),
                  FilledButton.icon(
                    onPressed: () => onPresentCredential!(
                      _text(_map(access['identity'])['id'])!,
                      _text(_map(access['links'])['credential'])!,
                    ),
                    icon: const Icon(Icons.qr_code_2_rounded),
                    label: const Text('Présenter mon accès'),
                  ),
                ],
                if (_text(_map(access['links'])['detail']) != null &&
                    onOpenAccess != null) ...[
                  const SizedBox(height: MakoloSpacing.sm),
                  OutlinedButton(
                    onPressed: () => onOpenAccess!(
                      _text(_map(access['identity'])['id']) ?? '',
                      _text(_map(access['links'])['detail'])!,
                    ),
                    child: const Text('Détail du droit'),
                  ),
                ],
              ],
            ),
          ),
        ],
        for (final item in queue) ...[
          const SizedBox(height: MakoloSpacing.sm),
          MakoloCard(
            child: Text(
              'Ma file : ${_text(item['label']) ?? 'File'} · ${OccurrenceFactPresentation.queueEntry(item['status'] ?? item['state'])}'
              '${item['position'] == null ? '' : ' · Position ${item['position']}'}',
            ),
          ),
        ],
        for (final placement in placements) ...[
          const SizedBox(height: MakoloSpacing.sm),
          MakoloCard(
            child: Text(
              'Mon placement : ${_text(placement['unit']) ?? 'à vérifier'}',
            ),
          ),
        ],
      ],
    );
  }

  Widget _operatorSection(BuildContext context, Map<String, dynamic> operator) {
    final readiness = _map(operator['operational_readiness']);
    final queue = _rows(operator['queue']);
    final capacity = _rows(operator['capacity']);
    final checkpoints = _rows(operator['checkpoints']);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        MakoloCard(
          child: Text(
            'Préparation : ${OccurrenceFactPresentation.readiness(readiness['state'])}',
          ),
        ),
        for (final item in queue) ...[
          const SizedBox(height: MakoloSpacing.sm),
          MakoloCard(
            child: Text(
              'File ${_text(item['label']) ?? ''} · ${_text(item['status']) ?? 'à vérifier'}'
              '${item['counts'] == null ? '' : ' · ${_value(item['counts'])}'}',
            ),
          ),
        ],
        for (final item in capacity) ...[
          const SizedBox(height: MakoloSpacing.sm),
          MakoloCard(
            child: Text(
              'Capacité ${_text(item['label']) ?? ''} : ${_capacityValue(item)}',
            ),
          ),
        ],
        for (final item in checkpoints) ...[
          const SizedBox(height: MakoloSpacing.sm),
          MakoloCard(
            child: Text(
              'Contrôle ${_text(item['label']) ?? ''} · ${_text(item['status']) ?? 'à vérifier'}',
            ),
          ),
        ],
      ],
    );
  }

  static String _liveCoverageLabel(Map<String, dynamic> knowledge) =>
      switch (_text(_map(knowledge['coverage'])['state'])) {
        'ESTABLISHED' => 'Couverture établie',
        'PARTIAL' => 'Observations partielles',
        'UNAVAILABLE' => 'Observations indisponibles',
        _ => 'Couverture non établie',
      };

  String _liveTruth(Map<String, dynamic> fact) =>
      (readOnlyReason != null || liveWindowEnded) &&
          _text(fact['truth']) == 'live'
      ? 'Dernière observation connue'
      : _truth(_text(fact['truth']));

  Widget _liveFactGroup(
    BuildContext context,
    String title,
    List<Map<String, dynamic>> facts,
  ) => MakoloSection(
    title: title,
    child: MakoloCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (var index = 0; index < facts.length; index++) ...[
            if (index > 0) const Divider(height: MakoloSpacing.lg),
            Text(
              _text(facts[index]['label']) ?? 'Observation',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            Text(_liveFactValue(facts[index])),
            const SizedBox(height: MakoloSpacing.xs),
            Text(
              '${_liveTruth(facts[index])}'
              '${OccurrenceFactPresentation.time(context, facts[index]['occurred_at']) == null ? '' : ' · ${OccurrenceFactPresentation.time(context, facts[index]['occurred_at'])}'}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ],
      ),
    ),
  );

  List<Widget> _liveSections(BuildContext context) {
    final knowledge = _map(payload['knowledge']);
    final planned = _map(knowledge['planned_timing']);
    final temporal = _map(knowledge['temporal_observation']);
    final spatial = _map(knowledge['spatial']);
    final facts = _rows(knowledge['facts']);
    // Group only the owner's already projected observations. Neither a
    // role nor the absence of a group implies a new permission or no event.
    const domains = {
      'participant': 'Ma situation',
      'organizer': 'Opérations',
      'institutional': 'Démarche de mon Espace',
    };
    final other = facts
        .where((fact) => !domains.containsKey(_text(fact['domain'])))
        .toList();
    final start = OccurrenceFactPresentation.time(
      context,
      planned['start_at'] ?? planned['start_date'],
    );
    final end = OccurrenceFactPresentation.time(
      context,
      planned['end_at'] ?? planned['end_date'],
    );
    final lastRead = OccurrenceFactPresentation.time(
      context,
      lastKnownAt?.toUtc().toIso8601String(),
    );
    return [
      Text(
        _liveCoverageLabel(knowledge),
        style: Theme.of(context).textTheme.titleMedium,
      ),
      if (lastRead != null && (readOnlyReason != null || liveWindowEnded))
        Text(
          'Dernière lecture : $lastRead',
          style: Theme.of(context).textTheme.bodySmall,
        ),
      if (facts.isEmpty) const Text('Aucun fait reçu dans cette lecture.'),
      for (final entry in domains.entries)
        if (facts.any((fact) => fact['domain'] == entry.key)) ...[
          const SizedBox(height: MakoloSpacing.lg),
          _liveFactGroup(
            context,
            entry.value,
            facts.where((fact) => fact['domain'] == entry.key).toList(),
          ),
        ],
      if (other.isNotEmpty) ...[
        const SizedBox(height: MakoloSpacing.lg),
        _liveFactGroup(context, 'Autres observations', other),
      ],
      // Scheduled timing and orientation are useful context, not proof of
      // an actual departure, arrival, position or operational transition.
      if (start != null ||
          end != null ||
          temporal.isNotEmpty ||
          spatial.values.any(
            (value) => _text(_map(_map(value)['destination'])['name']) != null,
          )) ...[
        const SizedBox(height: MakoloSpacing.lg),
        MakoloSection(
          title: 'Temps et lieux',
          child: MakoloCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (start != null) Text('Début prévu : $start'),
                if (end != null) Text('Fin prévue : $end'),
                if (temporal.isNotEmpty)
                  Text(
                    'Début réellement observé : ${_truth(_text(temporal['truth']))}',
                  ),
                for (final entry in spatial.entries)
                  if (_text(_map(_map(entry.value)['destination'])['name'])
                      case final name?) ...[
                    const SizedBox(height: MakoloSpacing.sm),
                    Text(
                      entry.key == 'participant'
                          ? 'Mon orientation'
                          : 'Orientation opérationnelle',
                    ),
                    Text('Destination prévue : $name'),
                  ],
              ],
            ),
          ),
        ),
      ],
      if (_rows(payload['depths']).any((depth) => depth['kind'] != 'scanner') &&
          onOpenDepth != null) ...[
        const SizedBox(height: MakoloSpacing.lg),
        _depthSection(context),
      ],
    ];
  }
}
