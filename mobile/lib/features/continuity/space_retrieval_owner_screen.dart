import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../design/makolo_components.dart';
import '../../design/makolo_patterns.dart';
import '../../network/api_error.dart';
import '../../network/makolo_api_client.dart';
import '../../presentation/contracts/space_presentation.dart';
import '../../presentation/fields/work_journey_milestone.dart';
import '../../presentation/mps/mps_models.dart';
import '../../presentation/mps/mps_native_renderer.dart';
import '../space/space_crm_contact_tags.dart';
import '../space/space_work_g1_realizations.dart';
import '../space/space_work_g2_depth.dart';
import '../space/space_work_g3_depth.dart';
import '../space/space_work_g4_depth.dart';
import '../space/space_work_owner_actions.dart';

/// Owner-backed Space N3. A search result is never an authorization grant:
/// every opening re-reads the source using the current account and actor.
class SpaceRetrievalOwnerScreen extends StatefulWidget {
  const SpaceRetrievalOwnerScreen({
    super.key,
    required this.runtime,
    required this.spaceActor,
    required this.kind,
    required this.id,
    this.workSection,
    this.fromWorkCollection = false,
  });

  final AppRuntime runtime;
  final SpaceActorContext spaceActor;
  final String kind;
  final String id;
  final String? workSection;
  final bool fromWorkCollection;

  @override
  State<SpaceRetrievalOwnerScreen> createState() =>
      _SpaceRetrievalOwnerScreenState();
}

class _SpaceRetrievalOwnerScreenState extends State<SpaceRetrievalOwnerScreen> {
  late Future<Map<String, dynamic>> _result;
  int _relatedOffset = 0;
  int _relatedWorkOffset = 0;
  int _g3Offset = 0;
  int _g3SecondaryOffset = 0;

  bool get _actorValid =>
      widget.runtime.actorContext?.value == widget.spaceActor;

  String? get _workSection => spaceWorkSectionKeys.contains(widget.workSection)
      ? widget.workSection
      : null;

  String get _depthTitle => _workSection == null
      ? 'Détail de mon Espace'
      : switch (widget.kind) {
          'activity' => 'Activité',
          'occurrence' => 'Réalisation',
          'journey' => 'Démarche',
          'offer' => 'Offre',
          'transport_route' => 'Itinéraire',
          'vehicle' => 'Véhicule',
          'commerce_order' => 'Commande',
          'payment_obligation' => 'Obligation financière',
          _ => 'Détail',
        };

  String get _workDestinationLabel => widget.fromWorkCollection
      ? 'Ouvrir la collection Métier'
      : 'Ouvrir Métier';

  void _returnToWork() {
    if (!_actorValid) return;
    // This is an explicit Métier destination, not a generic Navigator back:
    // the previous route may be Search, History or a nested N3.
    final criteria = GoRouterState.of(context).uri.queryParameters;
    context.go(
      spaceWorkReturnRoute(
        slug: widget.spaceActor.space.slug,
        section: _workSection,
        fromCollection: widget.fromWorkCollection,
        query: criteria['q'] ?? '',
        titleOnly: criteria['title_only'] == '1',
      ),
    );
  }

  @override
  void initState() {
    super.initState();
    widget.runtime.actorContext?.addListener(_onActorChanged);
    _result = _readOwner();
  }

  void _onActorChanged() {
    if (!mounted) return;
    setState(() {
      _relatedOffset = 0;
      _relatedWorkOffset = 0;
      _g3Offset = 0;
      _g3SecondaryOffset = 0;
      // A return to this Space also forces owner revalidation.
      _result = _actorValid
          ? _readOwner()
          : Future.value(const <String, dynamic>{});
    });
  }

  @override
  void dispose() {
    widget.runtime.actorContext?.removeListener(_onActorChanged);
    super.dispose();
  }

  @override
  void didUpdateWidget(covariant SpaceRetrievalOwnerScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.runtime.actorContext != widget.runtime.actorContext) {
      oldWidget.runtime.actorContext?.removeListener(_onActorChanged);
      widget.runtime.actorContext?.addListener(_onActorChanged);
    }
    if (oldWidget.runtime != widget.runtime ||
        oldWidget.spaceActor != widget.spaceActor ||
        oldWidget.kind != widget.kind ||
        oldWidget.id != widget.id ||
        oldWidget.workSection != widget.workSection ||
        oldWidget.fromWorkCollection != widget.fromWorkCollection) {
      _relatedOffset = 0;
      _relatedWorkOffset = 0;
      _g3Offset = 0;
      _g3SecondaryOffset = 0;
      _result = _readOwner();
    }
  }

  String get _spacePath =>
      'api/v1/organizations/workspaces/'
      '${Uri.encodeComponent(widget.spaceActor.space.slug)}/';

  Future<Map<String, dynamic>> _readOwner() async {
    if (!_actorValid) throw StateError('Space actor context changed');
    final api = widget.runtime.api;
    if (api == null) throw StateError('Owner API unavailable');
    final kind = widget.kind;
    final id = Uri.encodeComponent(widget.id);
    final data = switch (kind) {
      'activity' ||
      'occurrence' ||
      'offer' ||
      'journey' ||
      'transport_route' ||
      'vehicle' => await _readWorkOwner(api, kind),
      'commerce_order' => await _readOrderOwner(api, id),
      'payment_obligation' => await _readPayerObligationOwner(api, id),
      'team_member' ||
      'group' ||
      'crm_contact' ||
      'audience' ||
      'partner' => await _readRelationshipOwner(api, kind, id),
      _ => throw const FormatException('Unknown owner'),
    };
    if (!_actorValid) throw StateError('Space actor context changed');
    return data;
  }

  Future<Map<String, dynamic>> _readWorkOwner(dynamic api, String kind) async {
    final perspective = widget.spaceActor.perspective;
    final path = Uri(
      path: '${_spacePath}work/',
      queryParameters: {
        'kind': kind,
        'id': widget.id,
        if (kind == 'activity' && _relatedOffset > 0)
          'related_offset': '$_relatedOffset',
        if (kind == 'activity' && _relatedWorkOffset > 0)
          'related_work_offset': '$_relatedWorkOffset',
        if (_g3Offset > 0) 'g3_offset': '$_g3Offset',
        if (_g3SecondaryOffset > 0)
          'g3_secondary_offset': '$_g3SecondaryOffset',
        if (!perspective.isAll) 'responsibility': perspective.id!,
      },
    ).toString();
    final payload = (await api.get(path)).jsonObject();
    final item = spaceMap(payload['selection']);
    final source = spaceMap(item?['source']);
    final space = spaceMap(payload['space']);
    if (space?['id'] != widget.spaceActor.space.id ||
        payload['responsibility'] != (perspective.id ?? 'all') ||
        source?['kind'] != kind ||
        source?['id'] != widget.id) {
      throw const FormatException(
        'Owner unavailable in current responsibility',
      );
    }
    MpsPresentationPackage? presentation;
    var presentationUnavailable = false;
    final mps = widget.runtime.mps;
    if (kind == 'activity' && mps != null) {
      try {
        await mps.refreshActivity(widget.id, 'public_page');
        if (!_actorValid) throw StateError('Actor changed');
        presentation = await mps.readActivityPackage(widget.id, 'public_page');
      } on Object {
        // Do not expose an older artifact after failed owner revalidation.
        presentationUnavailable = true;
      }
    }
    return {
      'title': item!['title'],
      'type':
          spaceText(spaceMap(item['context'])?['work_label']) ?? _depthTitle,
      'status': item['state'],
      'summary': item['summary'],
      'timing': item['timing'],
      'context': item['context'],
      'presentation': presentation,
      'presentation_unavailable': presentationUnavailable,
      'continuity_facet': item['continuity_facet'],
      'related_occurrences': item['related_occurrences'],
      'related_work': item['related_work'],
      'g4_detail': item['g4_detail'],
      'media_bindings': item['media_bindings'],
      'owner_depth': item['owner_depth'],
      'space_archetype': payload['archetype'],
      'owner_handoffs': item['owner_handoffs'],
      'day_of':
          (item['capabilities'] is List &&
          (item['capabilities'] as List).contains('open_day_of')),
    };
  }

  Future<Map<String, dynamic>> _readRelationshipOwner(
    MakoloApiClient api,
    String kind,
    String id,
  ) async {
    final path = Uri(
      path: '${_spacePath}relationships/',
      queryParameters: {'kind': kind, 'id': id},
    ).toString();
    final profileId = widget.runtime.session?.profileId;
    if (kind == 'crm_contact' && (profileId == null || profileId.isEmpty)) {
      throw StateError('Profile absent');
    }
    final payload = (await api.get(
      path,
      expectedProfileId: kind == 'crm_contact' ? profileId : null,
    )).jsonObject();
    final selection = payload['selection'];
    if (selection is! Map ||
        selection['kind'] != kind ||
        selection['id'] != widget.id) {
      throw const FormatException('Relation unavailable in Space scope');
    }
    final profile = selection['profile'];
    Map<String, dynamic>? crm;
    String? crmPath;
    if (kind == 'crm_contact') {
      final space = widget.spaceActor.space.id;
      final expected =
          '/api/v1/crm/contacts/$id/360/?organization=${Uri.encodeQueryComponent(space)}&scope=space';
      if (spaceMap(selection['links'])?['owner_api'] != expected ||
          spaceMap(payload['authority'])?['scope'] != 'space' ||
          !_actorValid) {
        throw const FormatException('Owner CRM hors du contexte');
      }
      crmPath = expected.substring(1);
      final detail = (await api.get(
        crmPath,
        expectedProfileId: profileId,
      )).jsonObject();
      final active = await widget.runtime.tokens.readSession();
      if (!_actorValid ||
          active?.profileId != profileId ||
          spaceMap(detail['scope'])?['kind'] != 'space' ||
          spaceMap(detail['scope'])?['organization_id'] != space ||
          spaceMap(detail['contact'])?['id'] != widget.id ||
          spaceMap(detail['contact'])?['organization_id'] != space) {
        throw const FormatException('Contact CRM hors du contexte');
      }
      crm = detail;
    }
    return {
      'title':
          (profile is Map ? profile['name'] : null) ??
          selection['name'] ??
          selection['label'] ??
          selection['owner_identity'] ??
          'Relation',
      'type': selection['relation_type'] ?? 'Relation',
      'status': selection['status'],
      'summary': selection['owner_identity'],
      'crm': ?crm,
      'crm_path': ?crmPath,
      if (crm != null) 'crm_profile': profileId,
    };
  }

  Future<Map<String, dynamic>> _readOrderOwner(dynamic api, String id) async {
    final perspective = widget.spaceActor.perspective;
    final path = Uri(
      path: '${_spacePath}commerce/orders/$id/',
      queryParameters: perspective.isAll
          ? null
          : {'responsibility': perspective.id!},
    ).toString();
    final payload = (await api.get(path)).jsonObject();
    final actor = payload['actor_context'];
    if (actor is! Map ||
        actor['kind'] != 'space' ||
        actor['id'] != widget.spaceActor.space.id ||
        payload['kind'] != 'commerce_order' ||
        payload['id'] != widget.id) {
      throw const FormatException('Order owner does not match context');
    }
    // Commerce owns this order. Work adds historical order lines and
    // amounts only after an independent Space/responsibility owner selection.
    final selectionPath = Uri(
      path: '${_spacePath}work/',
      queryParameters: {
        'kind': 'commerce_order',
        'id': widget.id,
        if (_g3Offset > 0) 'g3_offset': '$_g3Offset',
        if (!perspective.isAll) 'responsibility': perspective.id!,
      },
    ).toString();
    final work = (await api.get(selectionPath)).jsonObject();
    final selected = spaceMap(work['selection']);
    final selectedSource = spaceMap(selected?['source']);
    final selectedSpace = spaceMap(work['space']);
    if (selectedSpace?['id'] != widget.spaceActor.space.id ||
        work['responsibility'] != (perspective.id ?? 'all') ||
        selectedSource?['kind'] != 'commerce_order' ||
        selectedSource?['id'] != widget.id) {
      throw const FormatException('Commerce owner no longer selectable');
    }
    final activity = payload['activity'];
    return {
      'title': payload['title'],
      'type': 'Commande',
      'status': payload['status'],
      'summary': activity is Map ? activity['title'] : null,
      'timing': payload['cancelled_at'],
      'context': {
        'owner_state_label': spaceMap(
          selected?['context'],
        )?['owner_state_label'],
      },
      'owner_depth': selected?['owner_depth'],
      'space_archetype': work['archetype'],
    };
  }

  Future<Map<String, dynamic>> _readPayerObligationOwner(
    dynamic api,
    String id,
  ) async {
    final perspective = widget.spaceActor.perspective;
    final path = Uri(
      path: '${_spacePath}payment-obligations/$id/',
      queryParameters: perspective.isAll
          ? null
          : {'responsibility': perspective.id!},
    ).toString();
    final payload = (await api.get(path)).jsonObject();
    final space = spaceMap(payload['space']);
    if (space?['id'] != widget.spaceActor.space.id ||
        payload['kind'] != 'payment_obligation' ||
        payload['id'] != widget.id ||
        payload['responsibility'] != (perspective.id ?? 'all')) {
      throw const FormatException(
        'Payment obligation owner is no longer available in this Space',
      );
    }
    return {
      'title': payload['label'],
      'type': 'Obligation financière',
      'status': payload['status'],
      'summary': '${payload['amount']} ${payload['currency']}',
      'timing': payload['due_at'],
    };
  }

  @override
  Widget build(BuildContext context) {
    final canPop = ModalRoute.of(context)?.canPop ?? false;
    final hasWorkDestination = _actorValid && _workSection != null;
    return Scaffold(
      appBar: AppBar(
        title: Text(_depthTitle),
        // Keep conventional back when a previous screen exists. A direct
        // link has no stack: its bounded Work destination supplies the back
        // action instead. For a nested N3, Work is a separate destination,
        // not a second back arrow in the body.
        leading: hasWorkDestination && !canPop
            ? IconButton(
                tooltip: _workDestinationLabel,
                icon: const Icon(Icons.arrow_back),
                onPressed: _returnToWork,
              )
            : null,
        actions: [
          if (hasWorkDestination && canPop)
            PopupMenuButton<String>(
              tooltip: 'Navigation',
              onSelected: (_) => _returnToWork(),
              itemBuilder: (_) => [
                PopupMenuItem(
                  value: 'work',
                  child: Text(_workDestinationLabel),
                ),
              ],
            ),
        ],
      ),
      body: !_actorValid
          ? const Center(
              child: Text('Revenez à l’Espace autorisé pour ce détail.'),
            )
          : FutureBuilder<Map<String, dynamic>>(
              future: _result,
              builder: (context, snapshot) {
                if (snapshot.connectionState != ConnectionState.done) {
                  return const Center(child: CircularProgressIndicator());
                }
                if (!snapshot.hasData) {
                  final error = snapshot.error;
                  final denied =
                      error is MakoloApiError &&
                      const {401, 403, 404}.contains(error.statusCode);
                  return Center(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          denied
                              ? 'Ce détail n’est plus autorisé dans ce contexte.'
                              : 'Impossible de vérifier ce détail pour le moment. '
                                    'Aucune ancienne copie ne sera présentée.',
                          textAlign: TextAlign.center,
                        ),
                        TextButton(
                          onPressed: () =>
                              setState(() => _result = _readOwner()),
                          child: const Text('Actualiser'),
                        ),
                      ],
                    ),
                  );
                }
                final data = snapshot.data!;
                final itemContext = spaceMap(data['context']);
                final activity = spaceMap(itemContext?['activity']);
                final activityRoute = spaceWorkOwnerRoute(
                  slug: widget.spaceActor.space.slug,
                  kind: 'activity',
                  id: spaceText(activity?['id']),
                  section: _workSection,
                  fromCollection: widget.fromWorkCollection,
                );
                final ownerStateLabel = spaceWorkDisplayState(
                  data['status'],
                  itemContext,
                );
                final milestone = widget.kind == 'journey'
                    ? spaceMap(itemContext?['journey_milestone'])
                    : null;
                final milestoneLine = spaceJourneyMilestoneLine(
                  context,
                  milestone,
                );
                final timing = spaceMap(data['timing']);
                if (milestoneLine != null && timing != null) {
                  timing.remove(spaceText(milestone?['field']));
                }
                final blockers = spaceMap(
                  data['continuity_facet'],
                )?['blockers'];
                return ListView(
                  padding: const EdgeInsets.all(24),
                  children: [
                    MakoloDetailHeader(
                      title: spaceText(data['title']) ?? 'Détail',
                      eyebrow: spaceText(data['type']),
                      subtitle:
                          spaceText(data['summary']) == spaceText(data['title'])
                          ? null
                          : spaceText(data['summary']),
                      status: ownerStateLabel == null
                          ? null
                          : MakoloStatus(label: ownerStateLabel),
                    ),
                    if (data['crm'] case final Map<String, dynamic> crm)
                      SpaceCrmContactTags(
                        key: ValueKey(
                          '${data['crm_profile']}:${widget.spaceActor.space.id}:${widget.id}',
                        ),
                        runtime: widget.runtime,
                        actor: widget.spaceActor,
                        profileId: data['crm_profile'] as String,
                        contactId: widget.id,
                        detailPath: data['crm_path'] as String,
                        initial: crm,
                      ),
                    for (final key in ['place'])
                      if (data[key] != null)
                        Padding(
                          padding: const EdgeInsets.only(top: 14),
                          child: Text(data[key].toString()),
                        ),
                    if (milestoneLine != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 12),
                        child: Text(milestoneLine),
                      ),
                    for (final line in spaceTimingLines(timing))
                      Padding(
                        padding: const EdgeInsets.only(top: 12),
                        child: Text(line),
                      ),
                    if (itemContext?['passenger_capacity'] is num)
                      Text(
                        '${itemContext!['passenger_capacity']} places dans le véhicule',
                      ),
                    if (spaceMap(itemContext?['pricing'])
                        case final Map<String, dynamic> pricing)
                      if (pricing['unit_price'] is String &&
                          pricing['currency'] is String)
                        ListTile(
                          leading: const Icon(Icons.payments_outlined),
                          title: Text(
                            'Prix unitaire : ${pricing['unit_price']} ${pricing['currency']}',
                          ),
                        ),
                    if (spaceText(spaceMap(itemContext?['place'])?['name'])
                        case final String place)
                      ListTile(
                        leading: const Icon(Icons.place_outlined),
                        title: Text(place),
                      ),
                    if (itemContext?['stops'] case final List stops)
                      for (final stop in stops)
                        if (spaceMap(stop)
                            case final Map<String, dynamic> place)
                          ListTile(
                            leading: const Icon(Icons.place_outlined),
                            title: Text(spaceText(place['name']) ?? 'Arrêt'),
                            subtitle: Text(
                              [
                                if (place['boarding_allowed'] == true)
                                  'Embarquement',
                                if (place['alighting_allowed'] == true)
                                  'Descente',
                              ].join(' · '),
                            ),
                          ),
                    if (blockers is List && blockers.isNotEmpty)
                      MakoloAttentionBlock(
                        title: 'Points à examiner',
                        body:
                            '${blockers.length} blocage(s) actif(s) dans cette démarche.',
                      ),
                    if ((data['space_archetype'] == 'commerce' ||
                            data['space_archetype'] == 'transport_operator') &&
                        spaceMap(data['owner_depth']) != null)
                      SpaceWorkG3Depth(
                        slug: widget.spaceActor.space.slug,
                        ownerId: widget.id,
                        payload: spaceMap(data['owner_depth'])!,
                        onPageChange: (nextOffset) {
                          if (!_actorValid) return;
                          setState(() {
                            _g3Offset = nextOffset;
                            _result = _readOwner();
                          });
                        },
                        workSection: _workSection,
                        fromWorkCollection: widget.fromWorkCollection,
                        onSecondaryPageChange: (nextOffset) {
                          if (!_actorValid) return;
                          setState(() {
                            _g3SecondaryOffset = nextOffset;
                            _result = _readOwner();
                          });
                        },
                      ),
                    if ((widget.kind == 'activity' ||
                            widget.kind == 'occurrence') &&
                        (data['space_archetype'] == 'creative' ||
                            data['space_archetype'] == 'media'))
                      SpaceWorkG4Depth(
                        slug: widget.spaceActor.space.slug,
                        sourceKind: widget.kind,
                        sourceId: widget.id,
                        archetype: data['space_archetype'] as String,
                        isActivity: widget.kind == 'activity',
                        detail:
                            spaceMap(data['g4_detail']) ??
                            const <String, dynamic>{},
                        related: spaceMap(data['related_occurrences']),
                        mediaBindings: data['media_bindings'] is List
                            ? data['media_bindings'] as List
                            : const [],
                        nextOccurrence: spaceMap(
                          itemContext?['next_occurrence'],
                        ),
                        mediaBaseUri: widget.runtime.api?.baseUri,
                        workSection: _workSection,
                        fromWorkCollection: widget.fromWorkCollection,
                        onPageChange: (nextOffset) {
                          if (!_actorValid) return;
                          setState(() {
                            _relatedOffset = nextOffset;
                            _result = _readOwner();
                          });
                        },
                      ),
                    if (widget.kind == 'activity' &&
                        (data['space_archetype'] == 'education' ||
                            data['space_archetype'] == 'service_provider') &&
                        spaceMap(data['related_occurrences']) != null &&
                        spaceMap(data['related_work']) != null)
                      SpaceWorkG2Depth(
                        slug: widget.spaceActor.space.slug,
                        archetype: data['space_archetype'] as String,
                        occurrences: spaceMap(data['related_occurrences'])!,
                        work: spaceMap(data['related_work'])!,
                        workSection: _workSection,
                        fromWorkCollection: widget.fromWorkCollection,
                        onOccurrencesPageChange: (nextOffset) {
                          if (!_actorValid) return;
                          setState(() {
                            _relatedOffset = nextOffset;
                            _result = _readOwner();
                          });
                        },
                        onWorkPageChange: (nextOffset) {
                          if (!_actorValid) return;
                          setState(() {
                            _relatedWorkOffset = nextOffset;
                            _result = _readOwner();
                          });
                        },
                      ),
                    if (widget.kind == 'activity' &&
                        (data['space_archetype'] == 'generic' ||
                            data['space_archetype'] == 'community') &&
                        spaceMap(data['related_occurrences']) != null)
                      SpaceWorkG1Realizations(
                        payload: spaceMap(data['related_occurrences'])!,
                        slug: widget.spaceActor.space.slug,
                        isCommunity: data['space_archetype'] == 'community',
                        workSection: _workSection,
                        fromWorkCollection: widget.fromWorkCollection,
                        onPageChange: (nextOffset) {
                          if (!_actorValid) return;
                          setState(() {
                            _relatedOffset = nextOffset;
                            _result = _readOwner();
                          });
                        },
                      ),
                    if (data['owner_handoffs'] is List)
                      SpaceWorkOwnerActions(
                        slug: widget.spaceActor.space.slug,
                        sourceKind: widget.kind,
                        sourceId: widget.id,
                        archetype: spaceText(data['space_archetype']),
                        handoffs: data['owner_handoffs'] as List,
                        canOpenDayOf: data['day_of'] == true,
                      ),
                    if (activityRoute != null)
                      ListTile(
                        title: Text(
                          spaceText(activity?['title']) ==
                                  spaceText(data['title'])
                              ? 'Voir l’activité liée'
                              : spaceText(activity?['title']) ??
                                    'Activité liée',
                        ),
                        trailing: const Icon(Icons.chevron_right),
                        onTap: () {
                          final criteria = GoRouterState.of(context)
                              .uri
                              .queryParameters;
                          final linked = Uri.parse(activityRoute);
                          final fields = {
                            ...linked.queryParameters,
                            if (widget.fromWorkCollection &&
                                (criteria['q'] ?? '').isNotEmpty)
                              'q': criteria['q']!,
                            if (widget.fromWorkCollection &&
                                criteria['title_only'] == '1')
                              'title_only': '1',
                          };
                          context.push(
                            fields.isEmpty
                                ? activityRoute
                                : linked
                                      .replace(queryParameters: fields)
                                      .toString(),
                          );
                        },
                      ),
                    if (data['presentation']
                        case final MpsPresentationPackage package)
                      if (spaceMap(package.artifact.context['editorial'])
                              ?.isNotEmpty ==
                          true)
                        ExpansionTile(
                          title: const Text('Présentation'),
                          children: [
                            MpsNativeRenderer(
                              package: package,
                              mediaBaseUri: widget.runtime.api?.baseUri,
                              mediaScopeKey:
                                  '${widget.runtime.session?.profileId}:${widget.spaceActor.space.id}:${widget.spaceActor.perspective.id ?? 'all'}',
                            ),
                          ],
                        ),
                    if (data['presentation_unavailable'] == true)
                      const Text(
                        'La présentation associée est indisponible. Actualisez pour réessayer.',
                      ),
                  ],
                );
              },
            ),
    );
  }
}
