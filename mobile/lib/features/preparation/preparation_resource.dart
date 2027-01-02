import '../../data/local/profile_store.dart';
import '../../sync/freshness.dart';
import '../../sync/owner_source_state.dart';

/// One decoder for the Preparation owner's list. The N3 preview and its
/// dedicated depth use the same identities, labels and resource kinds.
/// A malformed or partially usable list is not evidence of an empty list.
class PreparationResourceProjection {
  const PreparationResourceProjection(this.items, {required this.complete});

  final List<PreparationResource> items;
  final bool complete;

  static bool ownerDenied(OwnerSourceState source) =>
      source.invalidated &&
      const {'permission_denied', 'not_found'}.contains(source.lastErrorCode);

  static bool needsAcquisition(
    StoredProjection? projection,
    OwnerSourceState source,
    FreshnessPolicy policy, {
    String itemsKey = 'items',
  }) =>
      projection == null ||
      !decode(projection, itemsKey: itemsKey).complete ||
      policy.evaluate(
            projection,
            now: DateTime.now(),
            invalidated: source.invalidated,
          ) !=
          FreshnessState.fresh;

  static PreparationResourceProjection decode(
    StoredProjection? projection, {
    String itemsKey = 'items',
  }) => decodeItems(projection?.payload[itemsKey]);

  static PreparationResourceProjection decodeItems(Object? raw) {
    if (raw is! List) {
      return const PreparationResourceProjection([], complete: false);
    }
    final items = <PreparationResource>[];
    final seen = <String>{};
    var complete = true;
    for (final value in raw) {
      if (value is! Map) {
        complete = false;
        continue;
      }
      final id = value['id'];
      if (id is! String || id.trim().isEmpty || !seen.add(id.trim())) {
        complete = false;
        continue;
      }
      final kind = _string(value['kind']) ?? 'resource';
      final version = value['version'] == null
          ? 1
          : _wholeNumber(value['version']);
      // Missing version means the historical initial version; a corrupt
      // non-positive version is not a legitimate file version or complete list.
      if (version == null || version <= 0) {
        complete = false;
        continue;
      }
      items.add(
        PreparationResource(
          id: id.trim(),
          title: _string(value['title']) ?? 'Ressource',
          description: _string(value['description']),
          kind: kind,
          version: version,
          occurrenceId: _string(value['occurrence_id']),
          text: _string(value['text']),
          externalUrl: _string(value['external_url']),
          downloadUrl: _string(value['download_url']),
          mimeType: _string(value['mime_type']),
          size: _wholeNumber(value['size']),
        ),
      );
    }
    return PreparationResourceProjection(
      List.unmodifiable(items),
      complete: complete,
    );
  }
}

class PreparationResource {
  const PreparationResource({
    required this.id,
    required this.title,
    required this.kind,
    required this.version,
    this.description,
    this.occurrenceId,
    this.text,
    this.externalUrl,
    this.downloadUrl,
    this.mimeType,
    this.size,
  });

  final String id;
  final String title;
  final String kind;
  final int version;
  final String? description;
  final String? occurrenceId;
  final String? text;
  final String? externalUrl;
  final String? downloadUrl;
  final String? mimeType;
  final int? size;
}

String? _string(Object? value) {
  final text = value?.toString().trim();
  return text == null || text.isEmpty ? null : text;
}

int? _wholeNumber(Object? value) {
  if (value is int) return value;
  if (value is num && value.isFinite && value == value.truncate()) {
    return value.toInt();
  }
  if (value is String) return int.tryParse(value);
  return null;
}
