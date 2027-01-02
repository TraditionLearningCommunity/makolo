import 'dart:io';

import 'package:path_provider/path_provider.dart';

import '../../auth/token_store.dart';
import '../environment.dart';

/// The existing stores are Profile-scoped, not backend-scoped. Changing the
/// server on a single installation is not a supported storage migration.
class BackendStorageBindingRequired implements Exception {
  const BackendStorageBindingRequired();
}

/// A persistent, write-once installation binding. No identifiers, credentials
/// or owner data are read to infer which backend owns legacy data.
class BackendStorageBinding {
  const BackendStorageBinding({
    required this.support,
    required this.hasLegacyInstallation,
  });

  final Directory support;
  final Future<bool> Function() hasLegacyInstallation;

  static const _fileName = 'makolo-backend-binding-v1';
  static final Map<String, Future<void>> _tails = {};

  static Future<void> verify(MakoloRuntimeConfig config) async {
    final support = await getApplicationSupportDirectory();
    final binding = BackendStorageBinding(
      support: support,
      hasLegacyInstallation: () => detectLegacyData(
        support: support,
        documents: getApplicationDocumentsDirectory,
        temporary: getTemporaryDirectory,
        hasIdentity: FlutterSecureTokenStore.hasInstallationIdentity,
      ),
    );
    await binding.ensure(config);
  }

  /// Presence only: never read DB, drafts, QR credentials or bearer tokens.
  static Future<bool> detectLegacyData({
    required Directory support,
    required Future<Directory> Function() documents,
    required Future<Directory> Function() temporary,
    required Future<bool> Function() hasIdentity,
  }) async {
    for (final path in [
      'profiles',
      'discovery',
      'makolo-launch-preferences-v1.json',
      'makolo-resumable-interactions-v1.json',
    ]) {
      if (await FileSystemEntity.type('${support.path}/$path') !=
          FileSystemEntityType.notFound) {
        return true;
      }
    }
    if (await Directory('${(await documents()).path}/makolo').exists()) {
      return true;
    }
    final cache = await temporary();
    if (await Directory('${cache.path}/makolo').exists()) return true;
    if (await cache.exists()) {
      await for (final item in cache.list(followLinks: false)) {
        if (item.path
            .split(Platform.pathSeparator)
            .last
            .startsWith('questionnaire-')) {
          return true;
        }
      }
    }
    return hasIdentity();
  }

  static String? _baseKey(Uri? uri) {
    if (uri == null) return null;
    if (!uri.hasScheme ||
        uri.host.isEmpty ||
        (uri.scheme != 'http' && uri.scheme != 'https') ||
        uri.userInfo.isNotEmpty ||
        uri.hasQuery ||
        uri.hasFragment) {
      throw const BackendStorageBindingRequired();
    }
    final path = uri.normalizePath().path;
    // Also distinguish different API mounts at the same origin. Ignore a
    // redundant trailing slash and default port, as the API client does.
    return '${uri.origin}${path.endsWith('/') ? path : '$path/'}';
  }

  Future<void> ensure(MakoloRuntimeConfig config) {
    final path = support.absolute.path;
    final previous = _tails[path] ?? Future<void>.value();
    final next = previous
        .catchError((Object _) {})
        .then((_) => _ensure(config));
    _tails[path] = next;
    return next.whenComplete(() {
      if (identical(_tails[path], next)) _tails.remove(path);
    });
  }

  Future<void> _ensure(MakoloRuntimeConfig config) async {
    try {
      final base = _baseKey(config.api.baseUri);
      final key = '${config.environment.name}\n${base ?? 'unconfigured'}';
      await support.create(recursive: true);
      final marker = File('${support.path}/$_fileName');
      final lock = await File('${marker.path}.lock')
          .open(mode: FileMode.append);
      try {
        await lock.lock(FileLock.blockingExclusive);
        if (await marker.exists()) {
          // A corrupt or different binding is a refusal; never overwrite it.
          if (await marker.readAsString() != key) {
            throw const BackendStorageBindingRequired();
          }
          return;
        }
        if (await hasLegacyInstallation()) {
          // No guess from current configuration or matching Profile IDs.
          // An operator must know which origin created this installation.
          if (base == null || _baseKey(config.legacyStorageBaseUri) != base) {
            throw const BackendStorageBindingRequired();
          }
        }
        // Persistent before any runtime reads the session or opens its stores.
        await marker.writeAsString(key, flush: true);
        if (await marker.readAsString() != key) {
          throw const BackendStorageBindingRequired();
        }
      } finally {
        await lock.close();
      }
    } on Object {
      // Filesystem or secure-storage failures also fail closed. No recovery
      // path may remove, rename or overwrite an existing database/outbox.
      throw const BackendStorageBindingRequired();
    }
  }
}
