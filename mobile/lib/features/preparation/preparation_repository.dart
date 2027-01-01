import 'dart:io';
import 'dart:convert';

import '../../data/local/makolo_database.dart';
import '../../data/files/file_download_coordinator.dart';
import '../../data/files/profile_file_store.dart';
import '../../data/local/profile_store.dart';
import '../../network/makolo_api_client.dart';
import '../../sync/freshness.dart';
import '../../sync/owner_source_state.dart';
import '../../sync/projection_contract.dart';
import '../../sync/sync_engine.dart';
import '../../sync/sync_source.dart';
import 'preparation_resource.dart';

class RequirementRepository {
  RequirementRepository({
    required this.database,
    required this.store,
    required this.profileId,
    this.sync,
  });

  static const projectionKind = 'personal.journey.requirement.detail';
  static const freshnessPolicy = FreshnessPolicy(
    id: 'requirement-contextual',
    refreshRecommendedAfter: Duration(hours: 1),
    usableButOldAfter: Duration(hours: 24),
  );

  final MakoloDatabase database;
  final ProfileStore store;
  final String profileId;
  final SyncEngine? sync;

  SyncSourceDefinition sourceFor({
    required String journeyId,
    required String assessmentId,
    String? detailPath,
  }) {
    final path =
        '/api/v1/me/journeys/${Uri.encodeComponent(journeyId)}/requirements/${Uri.encodeComponent(assessmentId)}/';
    if (detailPath != null &&
        _relativeApiPath(detailPath) != _relativeApiPath(path)) {
      throw const FormatException('Unexpected Requirement owner path.');
    }
    return SyncSourceDefinition(
      sourceKey: 'requirement:$assessmentId',
      owner: 'Requirements',
      path: _relativeApiPath(path),
      projectionKind: projectionKind,
      resourceKey: assessmentId,
      category: SyncSourceCategory.keyedDetail,
      freshnessPolicy: freshnessPolicy,
      parser: (response) {
        final envelope = ProjectionEnvelope.parse(
          response.jsonObject(),
          expectedProjection: projectionKind,
        );
        if (!matchesIdentity(
          envelope.data,
          journeyId: journeyId,
          assessmentId: assessmentId,
        )) {
          throw const FormatException('Mismatched Requirement owner identity.');
        }
        return AcquiredProjection(
          schemaVersion: envelope.schemaVersion,
          payload: envelope.data,
          sourceGeneratedAt: envelope.generatedAt,
        );
      },
      applier: applyProjectionSnapshot,
    );
  }

  static bool matchesIdentity(
    Map<String, dynamic> payload, {
    required String journeyId,
    required String assessmentId,
  }) {
    final identity = payload['identity'];
    return identity is Map &&
        identity['kind'] == 'requirement_assessment' &&
        identity['id'] == assessmentId &&
        identity['journey_id'] == journeyId;
  }

  Stream<StoredProjection?> watchDetail(String assessmentId) =>
      store.watchProjection(projectionKind, resourceKey: assessmentId);

  Future<StoredProjection?> readDetail(String assessmentId) =>
      store.readProjection(projectionKind, resourceKey: assessmentId);

  Stream<OwnerSourceState> watchSource(String assessmentId) =>
      watchOwnerSourceState(
        database: database,
        profileId: profileId,
        sourceKey: 'requirement:$assessmentId',
      );

  Future<OwnerSourceState> readSource(String assessmentId) =>
      readOwnerSourceState(
        database: database,
        profileId: profileId,
        sourceKey: 'requirement:$assessmentId',
      );

  Future<void> refresh({
    required String journeyId,
    required String assessmentId,
    String? detailPath,
  }) async {
    final engine = sync;
    if (engine == null) {
      throw StateError('Remote Requirements owner is not configured.');
    }
    await engine.refreshSource(
      sourceFor(
        journeyId: journeyId,
        assessmentId: assessmentId,
        detailPath: detailPath,
      ),
    );
  }
}

class PreparationResourcesRepository {
  PreparationResourcesRepository({
    required this.database,
    required this.store,
    required this.profileId,
    this.api,
    this.sync,
  });

  static const projectionKind = 'preparation.journey.resources';
  static const freshnessPolicy = FreshnessPolicy(
    id: 'preparation-resources-contextual',
    refreshRecommendedAfter: Duration(hours: 1),
    usableButOldAfter: Duration(hours: 24),
  );

  final MakoloDatabase database;
  final ProfileStore store;
  final String profileId;
  final MakoloApiClient? api;
  final SyncEngine? sync;

  SyncSourceDefinition sourceFor({
    required String journeyId,
    String? resourcesPath,
  }) {
    final path = ownerPath(journeyId);
    if (resourcesPath != null && !acceptsOwnerPath(journeyId, resourcesPath)) {
      throw const FormatException('Unexpected Preparation owner path.');
    }
    return SyncSourceDefinition(
      sourceKey: 'preparation-resources:$journeyId',
      owner: 'Preparation',
      path: _relativeApiPath(path),
      projectionKind: projectionKind,
      resourceKey: journeyId,
      category: SyncSourceCategory.keyedDetail,
      freshnessPolicy: freshnessPolicy,
      parser: (response) {
        final decoded = jsonDecode(response.body);
        if (decoded is! List) {
          throw const FormatException(
            'Expected Preparation owner resources list.',
          );
        }
        final items = decoded
            .map((value) {
              if (value is Map<String, dynamic>) return value;
              if (value is Map) {
                return value.map((key, item) => MapEntry(key.toString(), item));
              }
              throw const FormatException(
                'Expected Preparation resource object.',
              );
            })
            .toList(growable: false);
        if (!PreparationResourceProjection.decodeItems(items).complete) {
          throw const FormatException(
            'Incomplete Preparation owner resources list.',
          );
        }
        return AcquiredProjection(schemaVersion: 1, payload: {'items': items});
      },
      applier: applyProjectionSnapshot,
    );
  }

  static String ownerPath(String journeyId) =>
      '/api/v1/preparation/journeys/${Uri.encodeComponent(journeyId)}/resources/';

  static bool acceptsOwnerPath(String journeyId, String path) =>
      _relativeApiPath(path) == _relativeApiPath(ownerPath(journeyId));

  static bool ownerDenied(OwnerSourceState source) =>
      PreparationResourceProjection.ownerDenied(source);

  /// Shared acquisition boundary for the N3 preview and dedicated depth.
  /// Fresh complete local data is sufficient; an incomplete/missing/invalidated
  /// list asks the owner, through the existing Sync Kernel deduplication.
  Future<void> acquireIfNeeded({
    required String journeyId,
    String? resourcesPath,
  }) async {
    if (resourcesPath != null && !acceptsOwnerPath(journeyId, resourcesPath)) {
      throw const FormatException('Unexpected Preparation owner path.');
    }
    final local = await readResources(journeyId);
    final source = await readSource(journeyId);
    if (!PreparationResourceProjection.needsAcquisition(
      local,
      source,
      freshnessPolicy,
    )) {
      return;
    }
    await refresh(journeyId: journeyId, resourcesPath: resourcesPath);
  }

  Stream<StoredProjection?> watchResources(String journeyId) =>
      store.watchProjection(projectionKind, resourceKey: journeyId);

  Future<StoredProjection?> readResources(String journeyId) =>
      store.readProjection(projectionKind, resourceKey: journeyId);

  Stream<OwnerSourceState> watchSource(String journeyId) =>
      watchOwnerSourceState(
        database: database,
        profileId: profileId,
        sourceKey: 'preparation-resources:$journeyId',
      );

  Future<OwnerSourceState> readSource(String journeyId) => readOwnerSourceState(
    database: database,
    profileId: profileId,
    sourceKey: 'preparation-resources:$journeyId',
  );

  Future<void> refresh({
    required String journeyId,
    String? resourcesPath,
  }) async {
    final engine = sync;
    if (engine == null) {
      throw StateError('Remote Preparation owner is not configured.');
    }
    await engine.refreshSource(
      sourceFor(journeyId: journeyId, resourcesPath: resourcesPath),
    );
  }

  /// An already acquired private file belongs to the Profile and remains
  /// available across restarts, independently of the transport.
  Future<StoredLocalFile?> readLocalResourceFile(
    String resourceId, {
    int version = 1,
  }) async {
    final fileStore = await ProfileFileStore.open(
      database: database,
      profileId: profileId,
    );
    final record = await fileStore.read(_resourceFileId(resourceId, version));
    if (record == null ||
        record.owner != 'Preparation' ||
        record.purpose != 'journey_preparation' ||
        record.sensitivity != 'private') {
      return null;
    }
    return await File(record.path).exists() ? record : null;
  }

  Future<StoredLocalFile> downloadResource({
    required String resourceId,
    required String downloadPath,
    required String title,
    int version = 1,
    String? mimeType,
  }) async {
    final existing = await readLocalResourceFile(resourceId, version: version);
    if (existing != null) return existing;
    final client = api;
    if (client == null) {
      throw StateError('Remote Preparation owner is not configured.');
    }
    final fileStore = await ProfileFileStore.open(
      database: database,
      profileId: profileId,
    );
    final coordinator = FileDownloadCoordinator(fileStore);
    return coordinator.download(
      fileId: _resourceFileId(resourceId, version),
      owner: 'Preparation',
      sourceFilename: _resourceFilename(
        resourceId: resourceId,
        title: title,
        mimeType: mimeType,
      ),
      purpose: 'journey_preparation',
      sensitivity: 'private',
      downloadTo: (destinationPath) async {
        await client.download(
          _relativeApiPath(downloadPath),
          destinationPath: destinationPath,
        );
      },
    );
  }
}

String _resourceFileId(String resourceId, int version) {
  if (version <= 0) throw ArgumentError.value(version, 'version');
  // Version 1 keeps the previously stored private bytes and file records.
  return version == 1
      ? 'preparation-resource:$resourceId'
      : 'preparation-resource:$resourceId:v$version';
}

String _relativeApiPath(String value) {
  final trimmed = value.trim();
  if (trimmed.startsWith('/')) return trimmed.substring(1);
  return trimmed;
}

String _resourceFilename({
  required String resourceId,
  required String title,
  required String? mimeType,
}) {
  final extension = switch ((mimeType ?? '').toLowerCase()) {
    'application/pdf' => '.pdf',
    'image/jpeg' => '.jpg',
    'image/png' => '.png',
    'image/webp' => '.webp',
    'text/plain' => '.txt',
    _ => '',
  };
  final safeTitle = title
      .trim()
      .replaceAll(RegExp(r'[^A-Za-z0-9_-]+'), '_')
      .replaceAll(RegExp(r'_+'), '_');
  final stem = safeTitle.isEmpty ? resourceId : safeTitle;
  return '$stem$extension';
}
