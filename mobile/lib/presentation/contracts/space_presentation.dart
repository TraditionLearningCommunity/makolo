/// Ephemeral language and navigation assembled from authorized owner data.
/// No business state or permission is inferred here.
String? spaceText(Object? value) =>
    value is String && value.trim().isNotEmpty ? value.trim() : null;

Map<String, dynamic>? spaceMap(Object? value) =>
    value is Map ? Map<String, dynamic>.from(value) : null;

String spaceStateLabel(String state) =>
    const {
      'draft': 'À préparer',
      'published': 'Publié',
      'scheduled': 'Prévu',
      'active': 'Actif',
      'inactive': 'Inactif',
      'completed': 'Terminé',
      'archived': 'Archivé',
      'cancelled': 'Annulé',
      'expired': 'Expiré',
      'submitted': 'Soumis',
      'pending': 'En attente',
      'pending_approval': 'En attente de validation',
      'pending_payment': 'En attente de paiement',
      'approved': 'Validé',
      'confirmed': 'Confirmé',
      'in_progress': 'En cours',
      'fulfilled': 'Accompli',
      'rejected': 'Refusé',
      'refunded': 'Remboursé',
      'unknown': 'Inconnu',
      'unavailable': 'Indisponible',
      'insufficient_data': 'Données insuffisantes',
    }[state] ??
    state;

const spaceMetricLabels = {
  'activities_count': 'Activités',
  'activities_published': 'Activités publiées',
  'occurrences_count': 'Réalisations et créneaux',
  'journeys_count': 'Démarches',
  'journeys_fulfilled': 'Démarches réalisées',
  'services_count': 'Prestations',
  'service_journeys_count': 'Démarches de prestation',
  'service_journeys_fulfilled': 'Démarches de prestation réalisées',
  'events_count': 'Événements couverts',
  'published_count': 'Événements publiés',
  'upcoming_count': 'Événements à venir',
  'active_tickets': 'Accès actifs',
  'used_tickets': 'Accès utilisés',
  'confirmed_orders': 'Commandes confirmées',
  'waitlist_waiting': 'Demandes en liste d’attente',
  'attendance_percent': 'Présence observée',
};

String spaceMetricValue(Map<String, dynamic> metric) {
  final state = spaceText(metric['state']) ?? 'unknown';
  if (state != 'known' || metric['value'] == null) {
    return spaceStateLabel(state == 'known' ? 'unknown' : state);
  }
  return '${metric['value']}${metric['unit'] == 'percent' ? ' %' : ''}';
}

String? spaceOwnerRoute({
  required String? slug,
  required String? kind,
  required String? id,
}) {
  if (slug == null ||
      id == null ||
      !const {
        'activity',
        'occurrence',
        'offer',
        'journey',
        'commerce_order',
        'transport_route',
        'vehicle',
        'team_member',
        'group',
        'crm_contact',
        'audience',
        'partner',
      }.contains(kind)) {
    return null;
  }
  return '/space/${Uri.encodeComponent(slug)}/retrieval/'
      '${Uri.encodeComponent(kind!)}/${Uri.encodeComponent(id)}';
}

/// The origin is presentation-only. It never grants a Space permission or
/// changes the owner selected by the server. Only known Work sections can
/// become a return destination.
const spaceWorkSectionKeys = <String>{
  'preparation',
  'upcoming',
  'active',
  'blocked',
  'completed',
  'activities',
  'offers',
  'routes',
  'vehicles',
  'requests',
};

/// Describe an existing owner destination; never infer a capability from it.
String spaceWorkDestinationLabel(String? kind, String? archetype) =>
    switch (kind) {
      'activity' => switch (archetype) {
        'community' => 'Voir l’initiative',
        'education' => 'Voir le programme',
        'service_provider' => 'Voir la prestation',
        'creative' => 'Voir la création',
        'media' => 'Voir la production',
        'transport_operator' => 'Voir le service',
        _ => 'Voir l’activité',
      },
      'occurrence' => switch (archetype) {
        'education' => 'Voir la session',
        'transport_operator' => 'Voir le départ',
        _ => 'Voir la réalisation',
      },
      'journey' => 'Ouvrir la démarche',
      'offer' => 'Voir l’offre',
      'commerce_order' => 'Voir la commande',
      'transport_route' => 'Voir la route',
      'vehicle' => 'Voir le véhicule',
      _ => 'Voir le détail',
    };

/// Keep the owner's exact state vocabulary when it is disclosed. This
/// includes the Journey's actual workflow, not an inferred inscription.
String? spaceWorkDisplayState(Object? state, Object? ownerContext) {
  final ownerLabel = spaceText(spaceMap(ownerContext)?['owner_state_label']);
  final value = spaceText(state);
  return ownerLabel ?? (value == null ? null : spaceStateLabel(value));
}

String? spaceWorkOwnerRoute({
  required String? slug,
  required String? kind,
  required String? id,
  String? section,
  bool fromCollection = false,
  String query = '',
  bool titleOnly = false,
}) {
  final route = spaceOwnerRoute(slug: slug, kind: kind, id: id);
  if (route == null) return null;
  if (!spaceWorkSectionKeys.contains(section)) return route;
  return Uri.parse(route)
      .replace(
        queryParameters: {
          'work_section': section!,
          if (fromCollection) 'work_collection': '1',
          if (fromCollection && query.trim().isNotEmpty) 'q': query.trim(),
          if (fromCollection && titleOnly) 'title_only': '1',
        },
      )
      .toString();
}

String spaceWorkReturnRoute({
  required String slug,
  String? section,
  bool fromCollection = false,
  String query = '',
  bool titleOnly = false,
}) {
  if (fromCollection && spaceWorkSectionKeys.contains(section)) {
    final path =
        '/space/${Uri.encodeComponent(slug)}/work/'
        '${Uri.encodeComponent(section!)}';
    if (query.trim().isEmpty && !titleOnly) return path;
    return Uri.parse(path)
        .replace(
          queryParameters: {
            if (query.trim().isNotEmpty) 'q': query.trim(),
            if (titleOnly) 'title_only': '1',
          },
        )
        .toString();
  }
  return '/space/work';
}

/// Keep planned dates, availability and lifecycle instants distinct.
List<String> spaceTimingLines(Object? value) {
  final timing = spaceMap(value);
  if (timing == null) return const [];
  final day = spaceText(timing['start_date']);
  final clock = spaceText(timing['start_time']);
  final zone = spaceText(timing['timezone']);
  return [
    if (day != null)
      'Prévu le $day${clock == null ? '' : ' à $clock'}'
          '${zone == null ? '' : ' · $zone'}',
    for (final entry in const {
      'end_date': 'Fin prévue',
      'available_from': 'Disponible à partir du',
      'available_until': 'Disponible jusqu’au',
      'expires_at': 'Expire le',
      'started_at': 'Commencé le',
      'fulfilled_at': 'Accompli le',
      'confirmed_at': 'Confirmé le',
    }.entries)
      if (spaceText(timing[entry.key]) case final String instant)
        '${entry.value} $instant',
  ];
}
