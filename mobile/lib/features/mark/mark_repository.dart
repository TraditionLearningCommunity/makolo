import 'dart:async';
import 'dart:convert';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../data/files/profile_file_store.dart';
import '../../network/api_error.dart';
import '../../repositories/draft_repository.dart';
import '../../network/makolo_api_client.dart';

class MarkResult {
  const MarkResult({
    required this.state,
    this.message,
    this.question,
    this.action,
    this.handoff,
    this.links = const {},
    this.raw = const {},
    this.offline = false,
  });

  final String state;
  final String? message;
  final Map<String, dynamic>? question;
  final Map<String, dynamic>? action;
  final Map<String, dynamic>? handoff;
  final Map<String, dynamic> links;
  final Map<String, dynamic> raw;
  final bool offline;

  bool get needsInput => state == 'needs_clarification';
}

class MarkRepository {
  MarkRepository(this.runtime);

  final AppRuntime runtime;
  final Map<String, Future<void>> _draftWrites = {};

  String _draftId(ActorContext actor) => switch (actor) {
    PersonalActorContext() => 'mark:personal',
    SpaceActorContext(:final space) => 'mark:space:${space.slug}',
  };

  String _owner(ActorContext actor) => switch (actor) {
    PersonalActorContext() => 'profile',
    SpaceActorContext(:final space) => 'space:${space.slug}',
  };

  Future<void> saveDraft({
    required ActorContext actor,
    required String input,
    required String inputKind,
    Map<String, String>? selected,
    List<Map<String, dynamic>> attachments = const [],
    List<String> links = const [],
    Map<String, String>? teamMember,
    String? pendingConfirmationCode,
    String? pendingConfirmationKey,
    String? submissionKey,
    String? submissionFingerprint,
  }) {
    final drafts = runtime.drafts;
    if (drafts == null) return Future<void>.value();
    final id = _draftId(actor);
    final payload = <String, dynamic>{
      'version': 1,
      'actor_context': ActorContextCodec.encode(actor),
      'input': input,
      'input_kind': inputKind,
      'selected': selected == null ? null : Map<String, String>.of(selected),
      'attachments': [
        for (final item in attachments) Map<String, dynamic>.of(item),
      ],
      'links': List<String>.of(links),
      if (teamMember != null) 'team_member': Map<String, String>.of(teamMember),
      'pending_confirmation_code': ?pendingConfirmationCode,
      'pending_confirmation_key': ?pendingConfirmationKey,
      'submission_key': ?submissionKey,
      'submission_fingerprint': ?submissionFingerprint,
    };
    // Autosave, share ingress, confirmation and deletion can interleave.
    // Serialize by actor and snapshot each payload before it is enqueued.
    final previous = _draftWrites[id] ?? Future<void>.value();
    final write = previous
        .catchError((Object _) {})
        .then(
          (_) => drafts.saveLocal(
            draftId: id,
            owner: _owner(actor),
            resourceKind: 'mark_intake',
            resourceId: id,
            payload: payload,
          ),
        );
    _draftWrites[id] = write;
    return write;
  }

  Future<Map<String, dynamic>?> readDraft(ActorContext actor) async {
    final drafts = runtime.drafts;
    if (drafts == null) return null;
    final id = _draftId(actor);
    final pending = _draftWrites[id];
    if (pending != null) {
      await pending.catchError((Object _) {});
    }
    final draft = await drafts.read(
      owner: _owner(actor),
      resourceKind: 'mark_intake',
      resourceId: id,
    );
    return draft?.payload;
  }

  Future<void> clearDraft(ActorContext actor) async {
    final drafts = runtime.drafts;
    if (drafts == null) return;
    final id = _draftId(actor);
    final pending = _draftWrites[id];
    if (pending != null) {
      await pending.catchError((Object _) {});
    }
    await drafts.delete(
      owner: _owner(actor),
      resourceKind: 'mark_intake',
      resourceId: id,
    );
  }

  static const _archiveKind = 'mark_intake_archive';

  bool _hasContent(Map<String, dynamic> payload) =>
      (payload['input']?.toString().trim().isNotEmpty ?? false) ||
      (payload['attachments'] is List &&
          (payload['attachments'] as List).isNotEmpty) ||
      (payload['links'] is List && (payload['links'] as List).isNotEmpty);

  Future<List<StoredLocalDraft>> archivedDrafts(ActorContext actor) async {
    final drafts = runtime.drafts;
    if (drafts == null) return const [];
    final rows = await drafts.listForOwner(
      owner: _owner(actor),
      resourceKind: _archiveKind,
    );
    return rows
        .where(
          (row) =>
              ActorContextCodec.decode(row.payload['actor_context']) == actor,
        )
        .toList(growable: false);
  }

  // Move rather than copy. Only one local record owns the working media
  // references; the existing active-intake APIs retain their original key.
  Future<void> archiveDraft(ActorContext actor, String archiveKey) async {
    final drafts = runtime.drafts;
    if (drafts == null) throw StateError('Local storage unavailable');
    final id = _draftId(actor);
    final pending = _draftWrites[id];
    if (pending != null) await pending;
    await drafts.database.transaction(() async {
      final current = await drafts.read(
        owner: _owner(actor),
        resourceKind: 'mark_intake',
        resourceId: id,
      );
      if (current == null || !_hasContent(current.payload)) return;
      final archiveId = '$id:archive:$archiveKey';
      await drafts.saveLocal(
        draftId: archiveId,
        owner: _owner(actor),
        resourceKind: _archiveKind,
        resourceId: archiveId,
        payload: current.payload,
      );
      await drafts.delete(
        owner: _owner(actor),
        resourceKind: 'mark_intake',
        resourceId: id,
      );
    });
  }

  Future<void> resumeArchivedDraft(
    ActorContext actor,
    String archiveId,
    String currentArchiveKey,
  ) async {
    final drafts = runtime.drafts;
    if (drafts == null) throw StateError('Local storage unavailable');
    final id = _draftId(actor);
    final pending = _draftWrites[id];
    if (pending != null) await pending;
    await drafts.database.transaction(() async {
      final saved = await drafts.read(
        owner: _owner(actor),
        resourceKind: _archiveKind,
        resourceId: archiveId,
      );
      if (saved == null ||
          ActorContextCodec.decode(saved.payload['actor_context']) != actor) {
        throw StateError('Draft unavailable for this actor');
      }
      await archiveDraft(actor, currentArchiveKey);
      await drafts.saveLocal(
        draftId: id,
        owner: _owner(actor),
        resourceKind: 'mark_intake',
        resourceId: id,
        payload: saved.payload,
      );
      await drafts.delete(
        owner: _owner(actor),
        resourceKind: _archiveKind,
        resourceId: archiveId,
      );
    });
  }

  Future<void> deleteArchivedDraft(ActorContext actor, String archiveId) async {
    final drafts = runtime.drafts;
    if (drafts == null) throw StateError('Local storage unavailable');
    final removed = await drafts.database.transaction(() async {
      final saved = await drafts.read(
        owner: _owner(actor),
        resourceKind: _archiveKind,
        resourceId: archiveId,
      );
      if (saved == null ||
          ActorContextCodec.decode(saved.payload['actor_context']) != actor) {
        throw StateError('Draft unavailable for this actor');
      }
      await drafts.delete(
        owner: _owner(actor),
        resourceKind: _archiveKind,
        resourceId: archiveId,
      );
      return saved;
    });
    // Shared cleanup checks remaining draft and outbox references.
    final attachments = removed.payload['attachments'];
    if (attachments is List && runtime.session?.profileId == drafts.profileId) {
      final ids = {
        for (final item in attachments)
          if (item is Map && item['file_id'] is String)
            item['file_id'] as String,
      };
      if (ids.isNotEmpty) {
        try {
          final store = await ProfileFileStore.open(
            database: drafts.database,
            profileId: drafts.profileId,
          );
          await store.cleanupStaging(
            canRemove: (file) =>
                ids.contains(file.fileId) &&
                file.owner == _owner(actor) &&
                file.purpose == 'mark_intake' &&
                file.sensitivity == 'private',
          );
        } on Object {
          // Unreferenced staging uses normal cleanup.
        }
      }
    }
  }

  Future<MarkResult> submit({
    required ActorContext actor,
    required String input,
    String inputKind = 'text',
    Map<String, String>? selected,
    List<Map<String, dynamic>> attachments = const [],
    List<String> links = const [],
    Map<String, String>? teamMember,
    bool allowTextOnly = false,
    Map<String, dynamic>? confirmation,
    String? idempotencyKey,
  }) async {
    await saveDraft(
      actor: actor,
      input: input,
      inputKind: inputKind,
      selected: selected,
      attachments: attachments,
      links: links,
      teamMember: teamMember,
      pendingConfirmationCode: confirmation?['code']?.toString(),
      pendingConfirmationKey: idempotencyKey,
    );

    // FileRecords are local references. Neither Mark owner API accepts media
    // yet: never silently claim to have submitted these attachments.
    if ((attachments.isNotEmpty || links.isNotEmpty) &&
        (!allowTextOnly || input.trim().isEmpty)) {
      if (attachments.isNotEmpty) {
        return const MarkResult(
          state: 'local_attachments_only',
          message: 'Pièces conservées sur cet appareil. Aucun fichier n’a été transmis à Makolo.',
        );
      }
      return const MarkResult(
        state: 'local_references_only',
        message: 'Liens conservés dans le brouillon. Ils ne sont pas interprétés ni transmis automatiquement.',
      );
    }

    final api = runtime.api;
    if (api == null) {
      return const MarkResult(
        state: 'offline_draft',
        message: 'Enregistré sur cet appareil. L’action sera possible lorsque Makolo pourra revalider le contexte.',
        offline: true,
      );
    }

    final context = <String, dynamic>{
      ...?selected == null ? null : {'selected': selected},
      'confirmation': ?confirmation,
      'idempotency_key': ?idempotencyKey,
    };

    try {
      final response = switch (actor) {
        PersonalActorContext() => await api.post(
          'api/v1/me/mark/',
          body: {
            'input': {
              'kind': allowTextOnly ? 'text' : inputKind,
              'value': input,
            },
            'context': context,
          },
        ),
        SpaceActorContext(:final space, :final perspective) => await api.post(
          'api/v1/organizations/workspaces/${space.slug}/mark/',
          body: {
            'input': {
              'kind': allowTextOnly ? 'text' : inputKind,
              'value': input,
            },
            'context': {
              ...context,
              'team_member': ?teamMember,
              if (!perspective.isAll) 'responsibility': perspective.id,
            },
          },
        ),
      };

      final envelope = response.jsonObject();
      final data = envelope['data'] is Map<String, dynamic>
          ? envelope['data'] as Map<String, dynamic>
          : envelope;
      final result = MarkResult(
        state: data['state']?.toString() ?? 'unknown',
        message: data['message']?.toString(),
        question: _map(data['question']),
        action: _map(data['action']),
        handoff: _map(data['handoff']),
        links: _map(data['links']) ?? const {},
        raw: data,
      );
      // A completed text-only action does not dispose of unsent local media.
      if (result.state == 'completed' && attachments.isEmpty && links.isEmpty) {
        await clearDraft(actor);
      }
      return result;
    } on MakoloTransportError {
      if (confirmation != null) {
        // The owner may have committed the mutation before transport failed.
        // Do not label it a draft or retry it blindly.
        return const MarkResult(
          state: 'confirmation_unknown',
          message:
              'Le résultat n’a pas pu être vérifié. Consultez le propriétaire '
              'avant de renouveler cette action.',
          offline: true,
        );
      }
      return const MarkResult(
        state: 'offline_draft',
        message: 'Enregistré sur cet appareil. Makolo n’a pas pu revalider le contexte à distance.',
        offline: true,
      );
    } on MakoloApiError catch (error) {
      return MarkResult(
        state: error.statusCode == 403 ? 'forbidden' : 'failed',
        message: error.message,
      );
    }
  }

  static const _receiptProjection = 'mark.current_receipt';

  Future<void> rememberReceipt(
    ActorContext actor,
    Map<String, dynamic> receipt,
  ) async {
    final id = receipt['receipt_id'];
    if (id is! String || id.isEmpty) return;
    try {
      await runtime.store?.putProjection(
        kind: _receiptProjection,
        resourceKey: _owner(actor),
        schemaVersion: 1,
        payload: {'receipt_id': id},
        expiresAt: DateTime.tryParse(receipt['expires_at']?.toString() ?? ''),
      );
    } on Object {
      // The receipt still exists; a local write failure is not a failed send.
    }
  }

  Future<MarkResult?> currentReceipt(ActorContext actor) async {
    final saved = await runtime.store?.readProjection(
      _receiptProjection,
      resourceKey: _owner(actor),
    );
    if (saved == null ||
        (saved.expiresAt != null &&
            !saved.expiresAt!.isAfter(DateTime.now()))) {
      return null;
    }
    return MarkResult(
      state: 'received',
      message: 'Demande reçue.',
      raw: saved.payload,
    );
  }

  Future<void> dismissReceipt(ActorContext actor) async {
    await runtime.store?.deleteProjection(
      _receiptProjection,
      resourceKey: _owner(actor),
    );
  }

  String receiptPath(ActorContext actor, String receiptId) {
    final id = Uri.encodeComponent(receiptId);
    return switch (actor) {
      PersonalActorContext() => 'api/v1/me/mark/intake/$id/',
      SpaceActorContext(:final space) =>
        'api/v1/organizations/workspaces/${Uri.encodeComponent(space.slug)}/mark/intake/$id/',
    };
  }

  Future<Map<String, dynamic>> inspectReceipt(
    ActorContext actor,
    String receiptId,
  ) async {
    final api = runtime.api;
    if (api == null) throw StateError('Receipt unavailable');
    final reply = await api.get('${receiptPath(actor, receiptId)}?inspect=1');
    final result = _map(reply.jsonObject()['data']);
    final inspection = _map(result?['inspection']);
    if (result?['state'] != 'received' || inspection == null) {
      throw StateError('Receipt unavailable');
    }
    return inspection;
  }

  Future<void> attachReceiptItem(
    ActorContext actor,
    String receiptId,
    String captureId,
    String journeyId,
  ) async {
    final api = runtime.api;
    final profileId = runtime.session?.profileId;
    final currentActor = runtime.actorContext?.value;
    if (api == null ||
        profileId == null ||
        profileId.isEmpty ||
        (currentActor != null && _owner(currentActor) != _owner(actor))) {
      throw StateError('Action unavailable');
    }
    final reply = await api.postForProfile(
      receiptPath(actor, receiptId),
      expectedProfileId: profileId,
      body: {
        'action': 'add_to_journey',
        'capture_id': captureId,
        'journey_id': journeyId,
      },
    );
    final data = _map(reply.jsonObject()['data']);
    if (data?['action_confirmed'] != true ||
        data?['capture_id'] != captureId ||
        data?['journey_id'] != journeyId ||
        (actor is SpaceActorContext && data?['artifact_id'] is! String)) {
      throw StateError('Action unconfirmed');
    }
  }

  Future<void> linkReceiptJourneyToDossier(
    ActorContext actor,
    String receiptId,
    String captureId,
    String journeyId,
    String dossierId,
  ) async {
    final api = runtime.api;
    final profileId = runtime.session?.profileId;
    final currentActor = runtime.actorContext?.value;
    if (api == null ||
        profileId == null ||
        profileId.isEmpty ||
        actor is! PersonalActorContext ||
        (currentActor != null && currentActor is! PersonalActorContext)) {
      throw StateError('Action unavailable');
    }
    final reply = await api.postForProfile(
      receiptPath(actor, receiptId),
      expectedProfileId: profileId,
      body: {
        'action': 'link_journey_to_dossier',
        'capture_id': captureId,
        'dossier_id': dossierId,
      },
    );
    final data = _map(reply.jsonObject()['data']);
    if (data?['action_confirmed'] != true ||
        data?['capture_id'] != captureId ||
        data?['journey_id'] != journeyId ||
        data?['dossier_id'] != dossierId ||
        data?['link_id'] is! String) {
      throw StateError('Action unconfirmed');
    }
  }

  Future<void> saveSpaceDocument(
    ActorContext actor,
    String receiptId,
    String captureId,
  ) async {
    final api = runtime.api;
    if (api == null || actor is! SpaceActorContext) {
      throw StateError('Action unavailable');
    }
    final reply = await api.post(
      receiptPath(actor, receiptId),
      body: {'action': 'save_space_document', 'capture_id': captureId},
    );
    final data = _map(reply.jsonObject()['data']);
    if (data?['action_confirmed'] != true ||
        data?['capture_id'] != captureId ||
        data?['space_document_id'] is! String) {
      throw StateError('Action unconfirmed');
    }
  }

  Future<MarkResult?> _verifyIntakeReceipt({
    required MakoloApiClient api,
    required ActorContext actor,
    required String intakePath,
    required String requestKey,
  }) async {
    try {
      final response = await api.get(
        '$intakePath?request_key=${Uri.encodeQueryComponent(requestKey)}',
      );
      final envelope = response.jsonObject();
      final data = envelope['data'];
      if (data is! Map ||
          data['state'] != 'received' ||
          data['receipt_id'] is! String) {
        return null;
      }
      await rememberReceipt(actor, Map<String, dynamic>.from(data));
      try {
        await clearDraft(actor);
      } on Object {
        // A later retry can still resolve the same receipt.
      }
      return MarkResult(
        state: 'received',
        message: data['message']?.toString() ?? 'Demande reçue.',
        raw: Map<String, dynamic>.from(data),
      );
    } on Object {
      // A missing or unreachable receipt is not evidence of a failed send.
      return null;
    }
  }

  Future<MarkResult> _resolveUncertainIntake({
    required MakoloApiClient api,
    required ActorContext actor,
    required String intakePath,
    required String requestKey,
    String message = 'Réception à confirmer. Vous pouvez réessayer.',
  }) async {
    final confirmed = await _verifyIntakeReceipt(
      api: api,
      actor: actor,
      intakePath: intakePath,
      requestKey: requestKey,
    );
    if (confirmed != null) return confirmed;
    return MarkResult(
      state: 'receipt_unknown',
      message: message,
      offline: true,
    );
  }

  /// Submit a complete request to Sharing's private intake owner. A receipt
  /// means received into staging, never a completed Mark business action.
  Future<MarkResult> submitIntake({
    required ActorContext actor,
    required String input,
    required List<Map<String, dynamic>> attachments,
    required List<String> links,
    required List<MakoloUploadFile> uploads,
    required String requestKey,
    required String submissionFingerprint,
    Map<String, String>? selected,
    MakoloCancelHandle? cancel,
  }) async {
    await saveDraft(
      actor: actor,
      input: input,
      inputKind: uploads.isEmpty ? 'text' : 'document',
      attachments: attachments,
      links: links,
      selected: selected,
      submissionKey: requestKey,
      submissionFingerprint: submissionFingerprint,
    );
    final api = runtime.api;
    if (api == null) {
      return const MarkResult(state: 'offline_draft', offline: true);
    }
    final context = <String, dynamic>{
      'selected': ?selected,
      if (actor case SpaceActorContext(:final perspective))
        if (!perspective.isAll) 'responsibility': perspective.id,
    };
    final path = switch (actor) {
      PersonalActorContext() => 'api/v1/me/mark/intake/',
      SpaceActorContext(:final space) =>
        'api/v1/organizations/workspaces/${space.slug}/mark/intake/',
    };
    try {
      final response = await api.upload(
        path,
        fields: {
          'request_key': requestKey,
          'text': input,
          'links': jsonEncode(links),
          'context': jsonEncode(context),
        },
        files: uploads,
        cancel: cancel,
        transferTimeout: const Duration(minutes: 5),
      );
      final envelope = response.jsonObject();
      final data = envelope['data'] is Map<String, dynamic>
          ? envelope['data'] as Map<String, dynamic>
          : envelope;
      if (data['state'] != 'received' || data['receipt_id'] is! String) {
        return const MarkResult(
          state: 'receipt_unknown',
          message: 'Réception non confirmée. Réessayez.',
          offline: true,
        );
      }
      // Only an authoritative receipt allows clearing the local intent.
      // Physical private file copies are not destroyed here.
      await rememberReceipt(actor, data);
      try {
        await clearDraft(actor);
      } on Object {
        // Leave the same request key in the local draft for safe retry.
      }
      return MarkResult(
        state: 'received',
        message: data['message']?.toString() ?? 'Demande reçue.',
        raw: data,
      );
    } on TimeoutException {
      return _resolveUncertainIntake(
        api: api,
        actor: actor,
        intakePath: path,
        requestKey: requestKey,
      );
    } on MakoloTransportError {
      return _resolveUncertainIntake(
        api: api,
        actor: actor,
        intakePath: path,
        requestKey: requestKey,
      );
    } on MakoloRequestCancelled {
      // Stopping the phone does not revoke an already committed receipt.
      return _resolveUncertainIntake(
        api: api,
        actor: actor,
        intakePath: path,
        requestKey: requestKey,
        message: 'Envoi interrompu. Réception à confirmer.',
      );
    } on FormatException {
      // An unreadable success response is not proof of a failed receipt.
      return _resolveUncertainIntake(
        api: api,
        actor: actor,
        intakePath: path,
        requestKey: requestKey,
      );
    } on MakoloApiError catch (error) {
      if (error.statusCode >= 500 ||
          error.statusCode == 408 ||
          error.statusCode == 409 ||
          error.statusCode == 425 ||
          error.statusCode == 429) {
        return _resolveUncertainIntake(
          api: api,
          actor: actor,
          intakePath: path,
          requestKey: requestKey,
        );
      }
      return MarkResult(
        state: error.statusCode == 403 ? 'forbidden' : 'failed',
        message: error.message,
      );
    }
  }

  static Map<String, dynamic>? _map(Object? value) {
    if (value is! Map) return null;
    return {
      for (final entry in value.entries)
        if (entry.key is String) entry.key as String: entry.value,
    };
  }
}
