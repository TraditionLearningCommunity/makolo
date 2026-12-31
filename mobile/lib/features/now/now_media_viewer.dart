import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:video_player/video_player.dart';

import '../../network/makolo_api_client.dart';
import '../../network/api_error.dart';
import '../../data/files/profile_paths.dart';
import '../../data/files/profile_recognition_image_store.dart';
import '../../platform/media/private_media_views.dart';
import '../../platform/downloads/device_downloads.dart';
import '../../platform/sharing/share_gateway.dart';
import '../../presentation/contracts/now_presentation.dart';

/// Only first-party authenticated API paths may be downloaded from Now.
/// Neither a media reference nor a presentation authorization flag is a URL.
String? nowAuthorizedMediaPath(
  NowMediaBindingPresentation binding, {
  String? actorSpaceId,
}) {
  if (!binding.canRender) return null;
  final raw = binding.url;
  if (raw == null || raw.trim().isEmpty) return null;
  final uri = Uri.tryParse(raw);
  if (uri == null ||
      uri.hasScheme ||
      uri.hasAuthority ||
      raw.startsWith('//') ||
      uri.pathSegments.any((part) => part == '..' || part == '.')) {
    return null;
  }
  final permitted = RegExp(
    r'^/api/v1/me/now/media/journey-artifacts/'
    r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-'
    r'[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/$',
  );
  final publicUseId = binding.resourceRef.startsWith('presentation_media_use:')
      ? binding.resourceRef.substring('presentation_media_use:'.length)
      : null;
  final published = RegExp(
    r'^/presentation/media/uses/'
    r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-'
    r'[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/file/$',
  );
  final publicRecognition =
      publicUseId != null &&
      uri.path == '/presentation/media/uses/$publicUseId/file/' &&
      binding.kind == NowMediaKind.image &&
      binding.purpose == NowMediaPurpose.recognize &&
      published.hasMatch(uri.path) &&
      !uri.hasQuery &&
      !uri.hasFragment;
  final privateArtifact =
      actorSpaceId == null &&
      binding.resourceRef.startsWith('journey_artifact:') &&
      uri.path ==
          '/api/v1/me/now/media/journey-artifacts/${binding.resourceRef.substring('journey_artifact:'.length)}/' &&
      permitted.hasMatch(uri.path) &&
      !uri.hasFragment &&
      (binding.kind == NowMediaKind.document
          ? uri.query == 'view=text'
          : !uri.hasQuery);
  if (!publicRecognition && !privateArtifact) return null;
  return uri.toString().substring(1);
}

/// The active Now scope is a read-only catalogue, not an authorization
/// provider. An open viewer must lose its content when the selected occurrence,
/// Profile or Space no longer exposes that binding. No cached private bytes
/// cross that boundary.
class NowMediaAccessScope extends ChangeNotifier {
  Map<(String, String, String?, String?), int> _bindings = {};
  int _leaseSequence = 0;
  String? _profileId;
  String? _spaceId;
  bool _notifying = false;
  int _generation = 0;
  int get generation => _generation;

  void replace(
    List<NowSituationPresentation> situations,
    String? profile,
    String? space,
  ) {
    final next = <(String, String, String?, String?)>{
      for (final situation in situations)
        for (final binding in situation.mediaBindings)
          if (nowAuthorizedMediaPath(binding, actorSpaceId: space) != null)
            (
              situation.identity,
              binding.resourceRef,
              binding.url,
              binding.downloadUrl,
            ),
    };
    if (_profileId == profile &&
        _spaceId == space &&
        next.length == _bindings.length &&
        next.containsAll(_bindings.keys)) {
      return;
    }
    final changedActor = _profileId != profile || _spaceId != space;
    if (changedActor) _generation++;
    final previous = changedActor
        ? const <(String, String, String?, String?), int>{}
        : _bindings;
    _profileId = profile;
    _spaceId = space;
    _bindings = {
      for (final key in next) key: previous[key] ?? ++_leaseSequence,
    };
    _changed();
  }

  int? leaseFor(
    String situation,
    NowMediaBindingPresentation media,
    String? profile,
    String? space,
  ) => profile == _profileId && space == _spaceId
      ? _bindings[(situation, media.resourceRef, media.url, media.downloadUrl)]
      : null;

  bool allows(
    String situation,
    NowMediaBindingPresentation media,
    String? profile,
    String? space, {
    int? lease,
  }) {
    final current = leaseFor(situation, media, profile, space);
    return current != null && (lease == null || lease == current);
  }

  void invalidate() {
    _bindings = {};
    _generation++;
    _changed();
  }

  // The owner can update while building its surface underneath an open route.
  // Notify after that synchronous build; the authorization predicate changes
  // immediately and is also checked before opening/exporting a file.
  void _changed() {
    if (_notifying) return;
    _notifying = true;
    scheduleMicrotask(() {
      _notifying = false;
      notifyListeners();
    });
  }
}

/// A separate owner-issued route allows saving the original DOCX instead of
/// exporting the plain-text reading projection. No arbitrary URL is trusted.
String? nowAuthorizedOriginalDownloadPath(NowMediaBindingPresentation binding) {
  final preview = nowAuthorizedMediaPath(binding);
  final original = binding.downloadUrl;
  if (preview == null || original == null || !original.startsWith('/')) {
    return null;
  }
  final uri = Uri.tryParse(original);
  if (uri == null || uri.hasScheme || uri.hasAuthority || uri.hasQuery) {
    return null;
  }
  final source = binding.url?.split('?').first;
  if (source != original) return null;
  return original.substring(1);
}

String nowOriginalDocumentExtension(NowMediaBindingPresentation media) {
  return media.mimeType == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
      ? 'docx'
      : 'txt';
}

String nowMediaExtension(NowMediaBindingPresentation media) {
  return switch (media.kind) {
    NowMediaKind.image => switch (media.mimeType) {
      'image/png' => 'png',
      'image/webp' => 'webp',
      'image/gif' => 'gif',
      _ => 'jpg',
    },
    NowMediaKind.pdf => 'pdf',
    NowMediaKind.document => 'txt',
    NowMediaKind.video => 'mp4',
    NowMediaKind.audio => 'mp3',
    _ => 'bin',
  };
}

/// A transient authenticated reader. No media is saved to the user's
/// documents or exposed through an external player without an explicit tap.
class NowMediaViewer extends StatefulWidget {
  const NowMediaViewer({
    super.key,
    required this.media,
    required this.api,
    this.sharing = const SystemShareGateway(),
    this.downloads = const AndroidDeviceDownloads(),
    this.temporaryDirectory,
    this.profileId,
    this.actorSpaceId,
    this.scope,
    this.situationIdentity,
    this.scopeGeneration,
    this.scopeLease,
    this.gallery = const [],
    this.onGalleryOpen,
  });

  final NowMediaBindingPresentation media;
  final MakoloApiClient api;
  final ShareGateway sharing;
  final DeviceDownloads downloads;
  final Directory? temporaryDirectory;
  final String? profileId;
  final String? actorSpaceId;
  final NowMediaAccessScope? scope;
  final String? situationIdentity;
  final int? scopeGeneration;
  final int? scopeLease;
  final List<NowMediaBindingPresentation> gallery;
  final ValueChanged<NowMediaBindingPresentation>? onGalleryOpen;

  @override
  State<NowMediaViewer> createState() => _NowMediaViewerState();
}

class _NowMediaViewerState extends State<NowMediaViewer> {
  File? _file;
  VideoPlayerController? _player;
  String? _error;
  bool _loading = true;
  bool _sharing = false;
  final MakoloCancelHandle _cancel = MakoloCancelHandle();

  @override
  void initState() {
    super.initState();
    widget.scope?.addListener(_scopeChanged);
    _load();
  }

  bool get _authorized =>
      widget.scope == null ||
      (widget.scopeGeneration == widget.scope!.generation &&
          widget.scopeLease != null &&
          widget.situationIdentity != null &&
          widget.scope!.allows(
            widget.situationIdentity!,
            widget.media,
            widget.profileId,
            widget.actorSpaceId,
            lease: widget.scopeLease,
          ));

  void _scopeChanged() {
    if (!mounted || _authorized) return;
    _cancel.cancel();
    final player = _player;
    _player = null;
    final file = _file;
    if (player != null) {
      unawaited(player.dispose().whenComplete(() => _removeFile(file)));
    } else {
      unawaited(_removeFile(file));
    }
    setState(() {
      _file = null;
      _loading = false;
      _error = 'Ce média n’est plus disponible dans ce contexte.';
    });
  }

  Future<ApiResponse> _download(String path, String destination) {
    final profile = widget.profileId;
    return profile == null
        ? widget.api.download(
            path,
            destinationPath: destination,
            cancel: _cancel,
          )
        : widget.api.downloadForProfile(
            path,
            destinationPath: destination,
            expectedProfileId: profile,
            cancel: _cancel,
          );
  }

  Future<void> _load() async {
    final path = nowAuthorizedMediaPath(
      widget.media,
      actorSpaceId: widget.actorSpaceId,
    );
    if (path == null || !_authorized) {
      if (mounted) {
        setState(() {
          _loading = false;
          _error = 'Ce média ne dispose pas d’un accès autorisé.';
        });
      }
      return;
    }
    File? file;
    try {
      final profile = widget.profileId;
      if (widget.temporaryDirectory == null && profile == null) {
        throw StateError('Authenticated profile required for private media.');
      }
      final Directory temporary;
      if (widget.temporaryDirectory != null) {
        temporary = widget.temporaryDirectory!;
      } else {
        temporary = await ProfilePaths.reconstructibleCache(profile!);
      }
      final dir = Directory('${temporary.path}/makolo-now-media');
      if (!dir.existsSync()) await dir.create(recursive: true);
      file = File(
        '${dir.path}/now-${DateTime.now().microsecondsSinceEpoch}.${nowMediaExtension(widget.media)}',
      );
      // Published recognition photos already seen in Now remain readable
      // without a server. Private Journey files never enter this store.
      final published =
          widget.media.kind == NowMediaKind.image &&
          widget.media.purpose == NowMediaPurpose.recognize &&
          widget.media.resourceRef.startsWith('presentation_media_use:') &&
          profile != null;
      final recognition = published
          ? ProfileRecognitionImageStore(profileId: profile)
          : null;
      final mediaKey = '/$path';
      final local = await recognition?.read(mediaKey);
      // A published picture can remain usable offline; an explicit owner
      // denial evicts the retained copy. A private artifact is never retained.
      try {
        await _download(path, file.path);
        if (recognition != null &&
            _authorized &&
            !_cancel.isCancelled &&
            await file.length() <= ProfileRecognitionImageStore.maxImageBytes) {
          try {
            await recognition.save(mediaKey, await file.readAsBytes());
          } on Object {
            // Filesystem quota failures never suppress an acquired photo.
          }
        }
      } on MakoloApiError catch (error) {
        if (const {401, 403, 404, 410}.contains(error.statusCode)) {
          await recognition?.remove(mediaKey);
          rethrow;
        }
        if (error.statusCode < 500 ||
            local == null ||
            !_authorized ||
            _cancel.isCancelled) {
          rethrow;
        }
        await file.writeAsBytes(local, flush: true);
      } on MakoloTransportError {
        if (local == null || !_authorized || _cancel.isCancelled) rethrow;
        await file.writeAsBytes(local, flush: true);
      }
      if (!mounted || !_authorized || _cancel.isCancelled) {
        await file.delete();
        return;
      }
      VideoPlayerController? controller;
      if (widget.media.kind == NowMediaKind.video ||
          widget.media.kind == NowMediaKind.audio) {
        controller = await const PrivateVideoControllerFactory().open(
          file.path,
        );
      }
      if (!mounted || !_authorized || _cancel.isCancelled) {
        await controller?.dispose();
        await file.delete();
        return;
      }
      setState(() {
        _file = file;
        _player = controller;
        _loading = false;
      });
    } on Object {
      if (file != null && await file.exists()) await file.delete();
      if (mounted && _authorized && !_cancel.isCancelled) {
        setState(() {
          _error = 'Impossible de charger ce média. Vérifiez votre connexion et vos droits.';
          _loading = false;
        });
      }
    }
  }

  Future<void> _save() async {
    final file = _file;
    if (file == null || _sharing || !_authorized) return;
    setState(() => _sharing = true);
    File? original;
    try {
      // For text-rendered documents, allow the person to export the original
      // bytes, not only the safe plain-text projection used for reading.
      final originalPath =
          widget.actorSpaceId == null &&
              widget.media.kind == NowMediaKind.document
          ? nowAuthorizedOriginalDownloadPath(widget.media)
          : null;
      if (originalPath != null) {
        original = File(
          '${file.parent.path}/original-${DateTime.now().microsecondsSinceEpoch}.'
          '${nowOriginalDocumentExtension(widget.media)}',
        );
        await _download(originalPath, original.path);
      }
      // Only an explicit download tap exports the authorized bytes.
      final source = original ?? file;
      final extension = original != null
          ? nowOriginalDocumentExtension(widget.media)
          : nowMediaExtension(widget.media);
      final mime = original != null
          ? (widget.media.mimeType ?? 'application/octet-stream')
          : widget.media.kind == NowMediaKind.document
          ? 'text/plain'
          : (widget.media.mimeType ?? 'application/octet-stream');
      if (!_authorized || _cancel.isCancelled) return;
      final name = await widget.downloads.save(
        source: source,
        fileName: makoloDownloadName(
          widget.media.label ?? 'Média Makolo',
          extension,
        ),
        mimeType: mime,
      );
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Enregistré dans Téléchargements : $name')),
        );
      }
    } on Object {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text(
              'Téléchargement impossible. Vérifiez les droits et l’appareil.',
            ),
          ),
        );
      }
    } finally {
      if (original != null) {
        try {
          if (await original.exists()) await original.delete();
        } on FileSystemException {
          // The original copy is transient even if the share sheet fails.
        }
      }
      if (mounted) setState(() => _sharing = false);
    }
  }

  @override
  void dispose() {
    widget.scope?.removeListener(_scopeChanged);
    _cancel.cancel();
    final player = _player;
    if (player != null) {
      player.dispose().whenComplete(_deleteFile);
    } else {
      _deleteFile();
    }
    super.dispose();
  }

  Future<void> _deleteFile() => _removeFile(_file);

  Future<void> _removeFile(File? file) async {
    if (file != null) {
      try {
        await FileImage(file).evict();
        if (await file.exists()) await file.delete();
      } on FileSystemException {
        /* Temporary cleanup. */
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final media = widget.media;
    final images = widget.gallery
        .where(
          (item) =>
              widget.scope?.allows(
                widget.situationIdentity ?? '',
                item,
                widget.profileId,
                widget.actorSpaceId,
              ) ??
              true,
        )
        .toList();
    final index = images.indexWhere(
      (item) => item.resourceRef == media.resourceRef,
    );
    return Scaffold(
      appBar: AppBar(
        title: Text(media.label ?? 'Média'),
        actions: [
          if (_authorized && index >= 0 && images.length > 1) ...[
            IconButton(
              tooltip: 'Image précédente',
              onPressed: index > 0
                  ? () => widget.onGalleryOpen?.call(images[index - 1])
                  : null,
              icon: const Icon(Icons.chevron_left),
            ),
            IconButton(
              tooltip: 'Image suivante',
              onPressed: index + 1 < images.length
                  ? () => widget.onGalleryOpen?.call(images[index + 1])
                  : null,
              icon: const Icon(Icons.chevron_right),
            ),
          ],
          if (_file != null && _authorized)
            IconButton(
              tooltip: 'Télécharger dans Téléchargements',
              icon: const Icon(Icons.download_outlined),
              onPressed: _sharing ? null : _save,
            ),
        ],
      ),
      body: SafeArea(
        child: !_authorized
            ? const Center(
                child: Text('Ce média n’est plus disponible dans ce contexte.'),
              )
            : _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
            ? Center(
                child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: Text(_error!, textAlign: TextAlign.center),
                ),
              )
            : _content(),
      ),
    );
  }

  Widget _content() {
    final file = _file;
    if (file == null) return const Center(child: Text('Média indisponible.'));
    return switch (widget.media.kind) {
      NowMediaKind.image => InteractiveViewer(
        minScale: 0.5,
        maxScale: 5,
        child: Center(
          child: Image.file(
            file,
            errorBuilder: (context, error, stack) =>
                const Text('Image illisible.'),
          ),
        ),
      ),
      NowMediaKind.pdf => PrivatePdfView(path: file.path),
      NowMediaKind.document => FutureBuilder<String>(
        future: file.readAsString(),
        builder: (context, snapshot) => snapshot.hasError
            ? const Center(child: Text('Document illisible.'))
            : snapshot.hasData
            ? SingleChildScrollView(
                padding: const EdgeInsets.all(24),
                child: SelectableText(snapshot.data!),
              )
            : const Center(child: CircularProgressIndicator()),
      ),
      NowMediaKind.video || NowMediaKind.audio => _videoOrAudio(),
      _ => const Center(
        child: Text('Ce type de média n’est pas encore lisible ici.'),
      ),
    };
  }

  Widget _videoOrAudio() {
    final player = _player;
    if (player == null || !player.value.isInitialized) {
      return const Center(child: Text('Lecture indisponible.'));
    }
    final isAudio = widget.media.kind == NowMediaKind.audio;
    return Center(
      child: ValueListenableBuilder<VideoPlayerValue>(
        valueListenable: player,
        builder: (context, state, child) {
          final total = state.duration.inMilliseconds.toDouble();
          final current = state.position.inMilliseconds.toDouble();
          return Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (!isAudio)
                AspectRatio(
                  aspectRatio: state.aspectRatio > 0
                      ? state.aspectRatio
                      : 16 / 9,
                  child: VideoPlayer(player),
                )
              else
                const Icon(Icons.audiotrack_outlined, size: 80),
              const SizedBox(height: 16),
              Row(
                children: [
                  IconButton.filledTonal(
                    tooltip: state.isPlaying ? 'Pause' : 'Lire',
                    onPressed: () =>
                        state.isPlaying ? player.pause() : player.play(),
                    icon: Icon(
                      state.isPlaying ? Icons.pause : Icons.play_arrow,
                    ),
                  ),
                  Expanded(
                    child: Slider(
                      value: total > 0 ? current.clamp(0.0, total) : 0,
                      max: total > 0 ? total : 1,
                      onChanged: total > 0
                          ? (value) => player.seekTo(
                              Duration(milliseconds: value.toInt()),
                            )
                          : null,
                    ),
                  ),
                ],
              ),
            ],
          );
        },
      ),
    );
  }
}
