import 'package:intl/intl.dart';

import '../../data/local/profile_store.dart';
import '../../design/surface_states.dart';
import '../../navigation/destination.dart';
import '../../presentation/contracts/now_presentation.dart';
import '../../sync/freshness.dart';

class NowSelection {
  const NowSelection({
    required this.situations,
    required this.state,
    this.selectionState,
    this.actorAttentionState,
    this.serverFreshnessState,
    this.coverageState,
    this.coverageScope,
    this.continuation = const NowContinuationPresentation(
      state: NowContinuationState.unknown,
    ),
    this.calmIsCurrent = true,
  });

  final List<NowSituationPresentation> situations;
  final MakoloSurfacePresentation state;
  final String? selectionState;
  final String? actorAttentionState;
  final String? serverFreshnessState;
  final String? coverageState;
  final String? coverageScope;
  bool get coverageComplete =>
      coverageState == 'complete' &&
      coverageScope == 'owner_traversal' &&
      continuation.state == NowContinuationState.end &&
      state.failure == MakoloFailureCue.none &&
      state.freshness != MakoloFreshnessCue.revalidationRequired &&
      state.freshness != MakoloFreshnessCue.expired;
  final NowContinuationPresentation continuation;
  final bool calmIsCurrent;

  bool get isCalm =>
      selectionState == 'empty' &&
      actorAttentionState == 'calm' &&
      calmIsCurrent &&
      state.availability == MakoloAvailabilityCue.empty &&
      state.failure == MakoloFailureCue.none &&
      state.reachability != MakoloReachabilityCue.temporarilyUnavailable &&
      situations.isEmpty;
}

class NowSelector {
  const NowSelector();

  static const FreshnessPolicy _freshnessPolicy = FreshnessPolicy(
    id: 'personal.now',
    revalidateAfterFreshUntil: true,
  );

  NowSelection select({
    required StoredProjection? projection,
    required DateTime now,
    MakoloReachabilityCue reachability = MakoloReachabilityCue.unknown,
    MakoloCommitCue commit = MakoloCommitCue.none,
    MakoloFailureCue failure = MakoloFailureCue.none,
    bool refreshing = false,
    bool sourceInvalidated = false,
  }) {
    if (projection == null) {
      return NowSelection(
        situations: const [],
        state: MakoloSurfacePresentation(
          availability: MakoloAvailabilityCue.initial,
          reachability: reachability,
          commit: commit,
          failure: failure,
          refreshing: refreshing,
        ),
      );
    }

    final items = projection.payload['items'];
    if (items is! List) {
      return NowSelection(
        situations: const [],
        state: MakoloSurfacePresentation(
          availability: MakoloAvailabilityCue.empty,
          failure: MakoloFailureCue.blocking,
          freshness: _freshnessCue(
            _freshnessPolicy.evaluate(projection, now: now),
          ),
          reachability: reachability,
          commit: commit,
          refreshing: refreshing,
        ),
      );
    }

    final situations = <NowSituationPresentation>[];
    for (var index = 0; index < items.length; index++) {
      final situation = _situation(items[index], index: index);
      if (situation != null) situations.add(situation);
    }

    final continuation = _continuation(projection.payload['continuation']);
    final coverageState = situations.length == items.length
        ? _string(projection.payload['coverage_state'])
        : null;
    final scope = projection.payload['coverage_scope'];
    final coverageScope = scope is Map && _string(scope['started_at']) != null
        ? _string(scope['kind'])
        : null;
    final canContinue = continuation.state == NowContinuationState.more;
    final malformedOnly = items.isNotEmpty && situations.isEmpty;
    final isC0 = _string(projection.payload['surface']) == 'now_me';
    final selectionState =
        _nestedString(projection.payload, 'selection', 'state') ??
        (!isC0 ? (items.isEmpty ? 'empty' : 'ready') : null);
    final serverFreshnessState = _nestedString(
      projection.payload,
      'freshness',
      'state',
    );
    final terminalState =
        _nestedString(projection.payload, 'terminal', 'state') ??
        (!isC0 && items.isEmpty ? 'empty' : null);
    final actorAttentionState =
        _string(projection.payload['actor_attention_state']) ??
        (!isC0 && items.isEmpty ? 'calm' : null);
    final freshness = _freshnessPolicy.evaluate(
      projection,
      now: now,
      invalidated: sourceInvalidated,
    );
    final calmIsCurrent =
        selectionState == 'empty' &&
        terminalState == 'empty' &&
        situations.isEmpty &&
        !canContinue &&
        coverageState != 'partial' &&
        (!isC0 || coverageState == 'complete') &&
        freshness != FreshnessState.revalidationRequired &&
        freshness != FreshnessState.expired;
    var contractFailure = failure;
    if (malformedOnly) {
      contractFailure = MakoloFailureCue.blocking;
    } else if (selectionState == 'unavailable' ||
        serverFreshnessState == 'unavailable') {
      contractFailure = situations.isEmpty
          ? MakoloFailureCue.blocking
          : MakoloFailureCue.recoverable;
    } else if ((selectionState == 'partial' ||
            serverFreshnessState == 'partial') &&
        failure == MakoloFailureCue.none) {
      contractFailure = MakoloFailureCue.recoverable;
    }

    return NowSelection(
      situations: List.unmodifiable(situations),
      selectionState: selectionState,
      actorAttentionState: actorAttentionState,
      serverFreshnessState: serverFreshnessState,
      continuation: continuation,
      coverageState: coverageState,
      coverageScope: coverageScope,
      calmIsCurrent: calmIsCurrent,
      state: MakoloSurfacePresentation(
        availability:
            situations.isEmpty && !canContinue && coverageState != 'partial'
            ? MakoloAvailabilityCue.empty
            : MakoloAvailabilityCue.content,
        freshness: _freshnessCue(freshness),
        reachability: reachability,
        commit: commit,
        failure: contractFailure,
        refreshing: refreshing,
      ),
    );
  }

  NowSituationPresentation? _situation(Object? raw, {required int index}) {
    if (raw is! Map) return null;

    final c0Identity = _string(raw['id']);
    final identity = c0Identity ?? _string(raw['key']);
    final sourceRaw = raw['source'];
    final legacySource = sourceRaw is Map ? sourceRaw : const {};
    final handoff = _ownerHandoff(raw['handoffs']);
    final kind = _string(handoff?['target']) ?? _string(legacySource['kind']);
    final id = _string(handoff?['id']) ?? _string(legacySource['id']);
    final title = _string(raw['title']);
    final summary = _string(raw['summary']);
    final humanContext = _string(raw['human_context']) ?? title;
    final serverState = _semanticString(raw['state'], 'value');
    final meaning = c0Identity != null
        ? _string(raw['state_meaning']) ?? summary ?? serverState ?? title
        : summary ?? title;
    if (identity == null || humanContext == null || meaning == null) {
      return null;
    }

    final capabilities = _strings(raw['capabilities']);
    final links = raw['links'] is Map ? raw['links'] as Map : const {};
    final detailLink = _string(handoff?['link']) ?? _string(links['detail']);
    // A retained pre-category projection can already expose an owner-confirmed
    // Jour J handoff. Preserve that local fact, but never infer Makolo Live.
    final quickFilters = raw['quick_filters'] is List
        ? _strings(raw['quick_filters'])
        : [
            if (const {
                  'occurrence_day_of',
                  'space_occurrence_day_of',
                }.contains(handoff?['target']) ||
                (capabilities.contains('open_day_of') &&
                    _string(links['day_of']) != null))
              'day_of',
          ];

    final timing = raw['timing'];
    final metadata = <String>[];
    final whyNowRaw = raw['why_now'];
    final whyNowReason = _semanticString(whyNowRaw, 'reason');
    String? whyNow = _semanticString(whyNowRaw, 'meaning');
    if (timing is Map) {
      whyNow ??= _string(timing['label']) ?? _string(timing['why_now']);
      // Only owner-provided deadline states may qualify a date. Never infer
      // overdue from a timestamp that could mean a start or observation.
      if (_string(timing['deadline_state']) == 'overdue') {
        metadata.add('Échéance dépassée');
      } else if (_string(timing['deadline_state']) == 'due_today') {
        metadata.add('Échéance aujourd’hui');
      }
      for (final key in const [
        'deadline_at',
        'due_at',
        'starts_at',
        'deadline',
      ]) {
        final value = _string(timing[key]);
        if (value != null) {
          final readable = _readableTiming(value);
          if (!metadata.contains(readable)) metadata.add(readable);
        }
      }
    }

    final reference = StructuredDestination(kind: 'now', id: identity);
    final ownerDestination = kind == null || id == null
        ? null
        : StructuredDestination(kind: kind, id: id, link: detailLink);
    final response = raw['response'] is Map ? raw['response'] as Map : const {};
    final responseType = _string(response['type']);
    final responseLabel = _string(response['label']);
    final businessActions = raw['business_actions'];
    String? businessCapability;
    if (businessActions is List) {
      for (final action in businessActions) {
        if (action is! Map) continue;
        if (_string(action['label']) == null && responseLabel == null) continue;
        businessCapability = _string(action['capability']);
        if (businessCapability != null) break;
      }
    }
    final legacyCanOpen = capabilities.contains('open_detail');

    final parsedActions = <NowBusinessActionPresentation>[];
    if (businessActions is List) {
      for (final item in businessActions) {
        if (item is! Map) continue;
        final capability = _string(item['capability']);
        final label = _string(item['label']) ?? responseLabel;
        if (capability == null || label == null) continue;
        parsedActions.add(
          NowBusinessActionPresentation(
            capability: capability,
            label: label,
            href: _string(item['href']),
            presentationRank: _string(item['presentation_rank']),
            confirmationRequired: item['confirmation_required'] == true,
            interactionDepth: switch (_string(item['interaction_depth'])) {
              'direct_now' => NowInteractionDepth.directNow,
              'focused' => NowInteractionDepth.focused,
              'domain_depth' => NowInteractionDepth.domainDepth,
              'none' => NowInteractionDepth.none,
              _ => NowInteractionDepth.unknown,
            },
          ),
        );
      }
    }
    final parsedMedia = <NowMediaBindingPresentation>[];
    final rawMedia = raw['media_bindings'];
    if (rawMedia is List) {
      for (final item in rawMedia) {
        if (item is! Map) continue;
        final ref = _string(item['resource_ref']);
        if (ref == null) continue;
        parsedMedia.add(
          NowMediaBindingPresentation(
            resourceRef: ref,
            target: switch (_string(item['target'])) {
              'situation' => NowMediaTarget.situation,
              'subject' => NowMediaTarget.subject,
              'human_context' => NowMediaTarget.humanContext,
              'state' => NowMediaTarget.state,
              'delta' => NowMediaTarget.delta,
              'turn' => NowMediaTarget.turn,
              'makolo_preparation' => NowMediaTarget.makoloPreparation,
              'action' => NowMediaTarget.action,
              _ => NowMediaTarget.unknown,
            },
            purpose: switch (_string(item['purpose'])) {
              'recognize' => NowMediaPurpose.recognize,
              'understand' => NowMediaPurpose.understand,
              'establish' => NowMediaPurpose.establish,
              'prepare' => NowMediaPurpose.prepare,
              'act' => NowMediaPurpose.act,
              _ => NowMediaPurpose.unknown,
            },
            kind: switch (_string(item['kind'])) {
              'image' => NowMediaKind.image,
              'pdf' => NowMediaKind.pdf,
              'document' => NowMediaKind.document,
              'video' => NowMediaKind.video,
              'audio' => NowMediaKind.audio,
              'coordinates' => NowMediaKind.coordinates,
              _ => NowMediaKind.unknown,
            },
            mimeType: _string(item['mime_type']),
            url: _string(item['url']),
            downloadUrl: _string(item['download_url']),
            localPath: _string(item['local_path']),
            label: _string(item['label']),
            aspect: _string(item['aspect']),
            cached: item['cached'] == true,
            authorized: item['authorized'] == true,
            presentationRank: _string(item['presentation_rank']),
          ),
        );
      }
    }
    final members = <NowRelationMemberPresentation>[];
    final rawMembers = raw['relation_members'];
    if (rawMembers is List) {
      for (final item in rawMembers) {
        if (item is! Map) continue;
        final id = _string(item['id']);
        final label = _string(item['label']);
        if (id != null && label != null) {
          members.add(
            NowRelationMemberPresentation(
              id: id,
              label: label,
              subtext: _string(item['subtext']),
              knowledgeState: _string(item['knowledge_state']),
            ),
          );
        }
      }
    }
    final relations = <NowRelationPresentation>[];
    final rawRelations = raw['relations'];
    if (rawRelations is List) {
      for (final item in rawRelations) {
        if (item is! Map) continue;
        final kind = _string(item['kind']);
        if (kind != null) {
          relations.add(
            NowRelationPresentation(
              kind: kind,
              memberIds: _strings(item['member_ids']),
              summary: _string(item['summary']),
            ),
          );
        }
      }
    }
    return NowSituationPresentation(
      identity: identity,
      quickFilters: List.unmodifiable(quickFilters),
      reference: reference,
      humanContext: humanContext,
      meaning: meaning,
      whyNow: whyNow,
      whyNowReason: whyNowReason,
      serverState: serverState,
      subject:
          _semanticString(raw['subject'], 'label') ?? _string(raw['subject']),
      delta: _semanticString(raw['delta'], 'meaning') ?? _string(raw['delta']),
      exitCondition:
          _semanticString(raw['exit_condition'], 'label') ??
          _string(raw['exit_condition']),
      consequence: _semanticString(raw['consequence'], 'effect'),
      consequenceState: _semanticString(raw['consequence'], 'state'),
      turn: _semanticString(raw['turn'], 'type'),
      responseType: responseType,
      horizon: _horizonLabel(raw['horizon']),
      turnLabel: _semanticString(raw['turn'], 'label'),
      mediaBindings: List.unmodifiable(parsedMedia),
      businessActions: List.unmodifiable(parsedActions),
      relationMembers: List.unmodifiable(members),
      relations: List.unmodifiable(relations),
      makoloPreparation: List.unmodifiable(_strings(raw['makolo_preparation'])),
      knowledgeState:
          _nestedString(raw, 'knowledge_context', 'knowledge_state') ??
          _string(raw['knowledge_state']),
      attentionLevel: _semanticString(raw['attention'], 'level'),
      emphasis:
          (_semanticString(raw['attention'], 'level') == 'foreground' ||
              (_semanticString(raw['attention'], 'level') == null &&
                  index == 0))
          ? NowPresentationEmphasis.primary
          : NowPresentationEmphasis.secondary,
      responseLabel: responseLabel ?? (legacyCanOpen ? 'Ouvrir' : null),
      responseCapability:
          businessCapability ?? (legacyCanOpen ? 'open_detail' : null),
      metadata: List.unmodifiable(metadata),
      freshness: MakoloFreshnessCue.unknown,
      ownerDestination: ownerDestination,
    );
  }

  Map? _ownerHandoff(Object? value) {
    if (value is! List) return null;
    for (final item in value) {
      if (item is Map && _string(item['type']) == 'owner') return item;
    }
    return null;
  }

  String? _horizonLabel(Object? value) {
    final display = _semanticString(value, 'label');
    if (display != null) return display;
    final text = _semanticString(value, 'text');
    if (text != null) return text;
    if (value is! Map || value['type'] != 'temporal') return null;
    final at = DateTime.tryParse(_string(value['at']) ?? '');
    if (at == null) return null;
    final formatted = DateFormat('dd/MM/yyyy · HH:mm').format(at.toLocal());
    return value['state'] == 'overdue'
        ? 'Échéance dépassée : $formatted'
        : 'Échéance : $formatted';
  }

  // Dates are display-only; server timestamps remain authoritative.
  String _readableTiming(String raw) {
    final instant = DateTime.tryParse(raw);
    if (instant == null) return raw;
    if (RegExp(r'^\d{4}-\d{2}-\d{2}$').hasMatch(raw)) {
      return DateFormat('dd/MM/yyyy').format(instant);
    }
    return DateFormat('dd/MM/yyyy · HH:mm').format(instant.toLocal());
  }

  String? _nestedString(Map payload, String parent, String child) {
    final value = payload[parent];
    return value is Map ? _string(value[child]) : null;
  }

  String? _semanticString(Object? value, String field) {
    if (value is Map) return _string(value[field]);
    return _string(value);
  }

  NowContinuationPresentation _continuation(Object? raw) {
    if (raw == null) {
      return const NowContinuationPresentation(
        state: NowContinuationState.unknown,
      );
    }
    if (raw is! Map) {
      return const NowContinuationPresentation(
        state: NowContinuationState.unknown,
      );
    }
    final state = switch (_string(raw['state'])?.toLowerCase()) {
      'more' when _string(raw['token']) != null => NowContinuationState.more,
      'end' => NowContinuationState.end,
      _ => NowContinuationState.unknown,
    };
    return NowContinuationPresentation(
      state: state,
      token: state == NowContinuationState.more ? _string(raw['token']) : null,
    );
  }

  String? _string(Object? value) {
    if (value is! String) return null;
    final trimmed = value.trim();
    return trimmed.isEmpty ? null : trimmed;
  }

  List<String> _strings(Object? value) {
    if (value is! List) return const [];
    return value
        .whereType<String>()
        .map((item) => item.trim())
        .where((item) => item.isNotEmpty)
        .toList(growable: false);
  }

  MakoloFreshnessCue _freshnessCue(FreshnessState state) {
    return switch (state) {
      FreshnessState.fresh => MakoloFreshnessCue.current,
      FreshnessState.usableButOld => MakoloFreshnessCue.oldObservation,
      FreshnessState.refreshRecommended =>
        MakoloFreshnessCue.refreshRecommended,
      FreshnessState.revalidationRequired =>
        MakoloFreshnessCue.revalidationRequired,
      FreshnessState.expired => MakoloFreshnessCue.expired,
    };
  }
}
