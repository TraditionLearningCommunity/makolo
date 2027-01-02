import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:flutter/foundation.dart' show mapEquals;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:just_audio/just_audio.dart';
import 'package:path/path.dart' as p;
import 'package:go_router/go_router.dart';

import '../../navigation/primary_navigation.dart';
import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../data/files/profile_file_store.dart';
import '../../data/files/file_download_coordinator.dart';
import '../../data/local/profile_store.dart';
import '../../network/makolo_api_client.dart';
import '../../design/action_controls.dart';
import '../../design/makolo_mark.dart';
import '../../design/makolo_theme.dart';
import '../../navigation/avatar_sheet.dart';
import '../../navigation/active_context_avatar.dart';
import '../../navigation/destination.dart';
import '../../navigation/shell_header.dart';
import '../../navigation/space_context_bar.dart';
import '../../platform/camera/system_media_picker.dart';
import '../../platform/files/native_file_acquisition.dart';
import '../../platform/files/system_file_picker.dart';
import '../../platform/media/private_media_views.dart';
import '../../platform/downloads/device_downloads.dart';
import '../../platform/permissions/permission_gateway.dart';
import '../../platform/sharing/shared_payload_coordinator.dart';
import '../../platform/sharing/system_share_receiver.dart';
import '../../runtime/runtime_ingress.dart';
import '../../runtime/runtime_providers.dart';
import 'mark_dictation_capture.dart';
import 'mark_navigation.dart';
import 'mark_repository.dart';
import 'mark_receipt_panel.dart';
import 'mark_drafts_screen.dart';
import 'mark_recorded_audio_transcriber.dart';
import 'mark_team_member_clarification.dart';
import 'mark_transcript_composition.dart';
import 'mark_voice_capture.dart';

class MarkScreen extends StatefulWidget {
  const MarkScreen({
    super.key,
    required this.runtime,
    this.selectedContext,
    this.onSwitchAccount,
    this.onLogout,
  });
  final AppRuntime runtime;
  final VoidCallback? onSwitchAccount;
  final VoidCallback? onLogout;
  final Map<String, String>? selectedContext;

  @override
  State<MarkScreen> createState() => _MarkScreenState();
}

class _MarkScreenState extends State<MarkScreen> {
  late final TextEditingController _input;
  final FocusNode _inputFocus = FocusNode();
  late MarkRepository _repository;
  int _draftRevision = 0;
  ActorContext _actor = const PersonalActorContext();
  MarkResult? _result;
  String? _currentReceiptId;
  bool _busy = false;
  MakoloCancelHandle? _transferCancel;
  bool _cancellingTransfer = false;
  bool _restoring = true;
  List<Map<String, dynamic>> _attachments = const [];
  List<String> _links = const [];
  Map<String, String>? _selectedContext;
  Map<String, String>? _teamMember;
  NativeFileAcquisitionCoordinator? _files;
  ProfileFileStore? _voiceStore;
  MarkRecordedAudioTranscriber? _audioTranscriber;
  bool _canTranscribeAudio = false;
  bool _voiceCapture = false;
  bool _dictating = false;
  String? _dictationBase;
  String? _pendingConfirmationCode;
  String? _pendingConfirmationKey;
  Stream<StoredProjection?>? _meStream;
  RuntimeIngress? _ingress;
  StreamSubscription<void>? _shareSubscription;
  bool _processingShare = false;
  bool _textOnlyConsent = false;
  bool _editing = false;
  bool _draftSaved = false;
  int _draftSaveToken = 0;
  String? _appliedTranscriptFileId;
  String? _submissionKey;
  String? _submissionFingerprint;

  @override
  void initState() {
    super.initState();
    _input = TextEditingController();
    _inputFocus.addListener(_onInputFocus);
    _repository = MarkRepository(widget.runtime);
    _audioTranscriber = widget.runtime.api == null
        ? null
        : MarkRecordedAudioTranscriber(widget.runtime.api!);
    _meStream = widget.runtime.personal?.watchMe();
    widget.runtime.actorContext?.addListener(_onActorChanged);
    _actor = widget.runtime.actorContext?.value ?? const PersonalActorContext();
    _selectedContext = widget.selectedContext;
    _restoreDraft();
    unawaited(_refreshAudioTranscriptionCapability());
  }

  void _onInputFocus() {
    if (mounted) setState(() => _editing = _inputFocus.hasFocus);
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    RuntimeIngress? next;
    try {
      next = ProviderScope.containerOf(context).read(runtimeIngressProvider);
    } on StateError {
      // Embedded previews and widget tests can omit the runtime container.
      next = null;
    }
    if (identical(next, _ingress)) return;
    _shareSubscription?.cancel();
    _ingress = next;
    _shareSubscription = next?.sharesChanged.listen((_) {
      unawaited(_drainSharedInputs());
    });
    unawaited(_drainSharedInputs());
  }

  @override
  void didUpdateWidget(covariant MarkScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!identical(oldWidget.runtime, widget.runtime)) {
      _transferCancel?.cancel();
      _transferCancel = null;
      _cancellingTransfer = false;
      oldWidget.runtime.actorContext?.removeListener(_onActorChanged);
      widget.runtime.actorContext?.addListener(_onActorChanged);
      _draftRevision++;
      _repository = MarkRepository(widget.runtime);
      _audioTranscriber = widget.runtime.api == null
          ? null
          : MarkRecordedAudioTranscriber(widget.runtime.api!);
      _canTranscribeAudio = false;
      _files = null;
      _actor =
          widget.runtime.actorContext?.value ?? const PersonalActorContext();
      _result = null;
      _currentReceiptId = null;
      _attachments = const [];
      _links = const [];
      _textOnlyConsent = false;
      _draftSaved = false;
      _voiceCapture = false;
      _dictating = false;
      _voiceStore = null;
      _canTranscribeAudio = false;
      _appliedTranscriptFileId = null;
      _pendingConfirmationCode = null;
      _pendingConfirmationKey = null;
      _submissionKey = null;
      _submissionFingerprint = null;
      // A route selection is specific to its initial actor. Restore only
      // a selection saved under the new exact context.
      _selectedContext = null;
      _teamMember = null;
      _restoring = true;
      _busy = false;
      _input.clear();
      _meStream = widget.runtime.personal?.watchMe();
      unawaited(_restoreDraft());
      unawaited(_refreshAudioTranscriptionCapability());
    } else {
      if (oldWidget.runtime.personal != widget.runtime.personal) {
        _meStream = widget.runtime.personal?.watchMe();
      }
      if (!mapEquals(oldWidget.selectedContext, widget.selectedContext)) {
        _selectedContext = widget.selectedContext;
        _result = null;
        unawaited(_saveDraft());
      }
    }
  }

  @override
  void dispose() {
    _transferCancel?.cancel();
    widget.runtime.actorContext?.removeListener(_onActorChanged);
    _shareSubscription?.cancel();
    _input.dispose();
    _inputFocus.removeListener(_onInputFocus);
    _inputFocus.dispose();
    super.dispose();
  }

  void _onActorChanged() {
    final actor = widget.runtime.actorContext?.value;
    if (actor == null || actor == _actor) return;
    _transferCancel?.cancel();
    _transferCancel = null;
    _cancellingTransfer = false;
    _draftRevision++;
    setState(() {
      _actor = actor;
      _result = null;
      _currentReceiptId = null;
      _attachments = const [];
      _links = const [];
      _textOnlyConsent = false;
      _draftSaved = false;
      _voiceCapture = false;
      _dictating = false;
      _voiceStore = null;
      _canTranscribeAudio = false;
      _appliedTranscriptFileId = null;
      _pendingConfirmationCode = null;
      _pendingConfirmationKey = null;
      _submissionKey = null;
      _submissionFingerprint = null;
      // A route selection is specific to its initial actor. Restore only
      // a selection saved under the new exact context.
      _selectedContext = null;
      _teamMember = null;
      _restoring = true;
      _busy = false;
    });
    _input.clear();
    _restoreDraft();
    unawaited(_refreshAudioTranscriptionCapability());
  }

  Future<void> _refreshAudioTranscriptionCapability() async {
    final actor = _actor;
    final revision = _draftRevision;
    final transcriber = _audioTranscriber;
    final available =
        actor is PersonalActorContext &&
        widget.runtime.drafts != null &&
        transcriber != null &&
        await transcriber.available();
    if (!mounted ||
        revision != _draftRevision ||
        actor != _actor ||
        transcriber != _audioTranscriber) {
      return;
    }
    if (_canTranscribeAudio != available) {
      setState(() => _canTranscribeAudio = available);
    }
  }

  Future<void> _transcribeVoiceFile(StoredLocalFile file) async {
    final transcriber = _audioTranscriber;
    final revision = _draftRevision;
    final actor = _actor;
    final profileId = widget.runtime.session?.profileId;
    if (actor is! PersonalActorContext ||
        transcriber == null ||
        !_voiceCapture ||
        profileId == null ||
        widget.runtime.drafts == null) {
      throw StateError('Transcription unavailable for this Profile.');
    }
    // Only request transcription once per staged recording. When a local
    // save fails, the next tap retries the save without duplicating the text.
    if (_appliedTranscriptFileId != file.fileId) {
      final recognized = await transcriber.transcribe(
        file,
        activeProfileId: profileId,
      );
      if (!mounted ||
          revision != _draftRevision ||
          actor != _actor ||
          !_voiceCapture ||
          transcriber != _audioTranscriber) {
        throw StateError('Mark context changed during transcription.');
      }
      // Append to the latest user edit AFTER the remote request.
      final combined = appendMarkTranscript(_input.text, recognized);
      setState(() {
        _input.value = TextEditingValue(
          text: combined,
          selection: TextSelection.collapsed(offset: combined.length),
        );
        _appliedTranscriptFileId = file.fileId;
        _draftSaved = false;
        _result = null;
        _pendingConfirmationCode = null;
        _pendingConfirmationKey = null;
      });
    }
    await _saveDraft();
    if (!mounted || revision != _draftRevision || actor != _actor) return;
    setState(() {
      _voiceCapture = false;
      _voiceStore = null;
    });
    _inputFocus.requestFocus();
  }

  Future<void> _restoreDraft() async {
    final revision = _draftRevision;
    final actor = _actor;
    final repository = _repository;
    final draft = await repository.readDraft(actor);
    MarkResult? priorReceipt;
    try {
      priorReceipt = await repository.currentReceipt(actor);
    } on Object {
      // A local receipt pointer is optional and never supplies authority.
    }
    if (!mounted ||
        revision != _draftRevision ||
        repository != _repository ||
        actor != _actor) {
      return;
    }
    if (draft != null) {
      _pendingConfirmationCode = draft['pending_confirmation_code']?.toString();
      _pendingConfirmationKey = draft['pending_confirmation_key']?.toString();
      _submissionKey = draft['submission_key']?.toString();
      _submissionFingerprint = draft['submission_fingerprint']?.toString();
      final priorTeam = draft['team_member'];
      if (priorTeam is Map &&
          priorTeam['email'] is String &&
          priorTeam['role'] is String) {
        _teamMember = {
          'email': priorTeam['email'] as String,
          'role': priorTeam['role'] as String,
        };
      }
      _input.text = draft['input']?.toString() ?? '';
      final rawSelected = draft['selected'];
      if (_selectedContext == null && rawSelected is Map) {
        _selectedContext = {
          for (final entry in rawSelected.entries)
            if (entry.key is String && entry.value is String)
              entry.key as String: entry.value as String,
        };
      }
      final rawLinks = draft['links'];
      if (rawLinks is List) {
        _links = [
          for (final link in rawLinks)
            if (link is String && _isSafeLink(link)) link,
        ];
      }
      final raw = draft['attachments'];
      if (raw is List) {
        _attachments = [
          for (final item in raw)
            if (item is Map)
              {
                for (final entry in item.entries)
                  if (entry.key is String) entry.key as String: entry.value,
              },
        ];
      }
    }
    setState(() {
      _restoring = false;
      _currentReceiptId ??= priorReceipt?.raw['receipt_id']?.toString();
      _draftSaved =
          draft != null &&
          (_input.text.trim().isNotEmpty ||
              _attachments.isNotEmpty ||
              _links.isNotEmpty);
    });
    unawaited(_drainSharedInputs());
  }

  Future<NativeFileAcquisitionCoordinator?> _fileCoordinator() async {
    if (_files != null) return _files;
    final database = widget.runtime.database;
    final profileId = widget.runtime.session?.profileId;
    if (database == null || profileId == null) return null;
    final runtime = widget.runtime;
    final store = await ProfileFileStore.open(
      database: database,
      profileId: profileId,
    );
    if (!mounted || !identical(runtime, widget.runtime)) return null;
    _files = NativeFileAcquisitionCoordinator(
      store: store,
      permissions: const PermissionHandlerGateway(),
      mediaPicker: ImagePickerSystemMediaPicker(),
      filePicker: const NativeSystemFilePicker(allowMultiple: true),
    );
    return _files;
  }

  bool _isSafeLink(String raw) {
    if (raw.isEmpty || raw.length > 2048) return false;
    final uri = Uri.tryParse(raw);
    return uri != null &&
        (uri.scheme == 'https' || uri.scheme == 'http') &&
        uri.host.isNotEmpty &&
        uri.userInfo.isEmpty;
  }

  // Only observe explicit http(s) URLs already typed or pasted by the person.
  // This is a visual affordance, not fetching, analysis, or owner submission.
  List<String> get _typedLinks {
    final found = <String>{};
    final pattern = RegExp(r'https?://\S+', caseSensitive: false);
    for (final match in pattern.allMatches(_input.text)) {
      final raw = match.group(0);
      if (raw == null) continue;
      final url = raw.replaceFirst(RegExp(r'[.,;!?)]+$'), '');
      if (_isSafeLink(url) && !_links.contains(url)) found.add(url);
    }
    return found.take(6).toList();
  }

  Future<void> _openAttachmentPicker() async {
    if (_busy || _restoring || _voiceCapture || _dictating) return;
    final actor = _actor;
    final revision = _draftRevision;
    _inputFocus.unfocus();
    final choice = await showModalBottomSheet<String>(
      context: context,
      showDragHandle: true,
      builder: (sheetContext) => SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(18, 4, 18, 20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                children: [
                  _MarkMediaSource(
                    icon: Icons.photo_camera_outlined,
                    label: 'Appareil photo',
                    onTap: () => Navigator.pop(sheetContext, 'camera'),
                  ),
                  const SizedBox(width: 8),
                  _MarkMediaSource(
                    icon: Icons.photo_library_outlined,
                    label: 'Photos',
                    onTap: () => Navigator.pop(sheetContext, 'gallery'),
                  ),
                  const SizedBox(width: 8),
                  _MarkMediaSource(
                    icon: Icons.attach_file_rounded,
                    label: 'Fichiers',
                    onTap: () => Navigator.pop(sheetContext, 'files'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
    if (!mounted || actor != _actor || revision != _draftRevision) return;
    switch (choice) {
      case 'camera':
        await _capturePhoto();
      case 'gallery':
        await _pickPhoto();
      case 'files':
        await _pickFiles();
      default:
        break;
    }
  }

  Future<void> _removeLink(String link) async {
    setState(() {
      _links = [
        for (final item in _links)
          if (item != link) item,
      ];
      _result = null;
    });
    _textOnlyConsent = false;
    await _saveDraft();
  }

  Future<void> _drainSharedInputs() async {
    if (_processingShare ||
        _restoring ||
        _busy ||
        _voiceCapture ||
        _dictating ||
        !mounted ||
        widget.runtime.drafts == null) {
      return;
    }
    final ingress = _ingress;
    final profileId = widget.runtime.session?.profileId;
    if (ingress == null ||
        !ingress.hasPendingShare ||
        profileId == null ||
        profileId.isEmpty) {
      return;
    }
    // Reserve the processor before the first asynchronous acquisition to
    // prevent two share signals from writing the same Mark draft concurrently.
    _processingShare = true;
    final revision = _draftRevision;
    final actor = _actor;
    try {
      final coordinator = await _fileCoordinator();
      if (!mounted ||
          coordinator == null ||
          _restoring ||
          revision != _draftRevision ||
          actor != _actor) {
        return;
      }
      SharedPayload? payload;
      while (mounted &&
          revision == _draftRevision &&
          actor == _actor &&
          (payload = ingress.takeShare(profileId: profileId)) != null) {
        final item = payload!;
        if (item.kind == SharedPayloadKind.text) {
          final incoming = item.text?.trim() ?? '';
          if (incoming.isEmpty) continue;
          setState(() {
            _input.text = [
              if (_input.text.trim().isNotEmpty) _input.text.trim(),
              incoming,
            ].join('\n');
            _result = null;
            _textOnlyConsent = false;
          });
          await _saveDraft();
          if (_input.text.length > 600) {
            _show(
              'Texte conservé. Raccourcissez votre demande avant de continuer.',
            );
          }
          continue;
        }
        if (item.kind == SharedPayloadKind.url) {
          final link = item.url?.toString() ?? '';
          if (!_isSafeLink(link)) {
            _show('Ce lien partagé n’est pas pris en charge.');
            continue;
          }
          if (!_links.contains(link)) {
            setState(() {
              _links = [..._links, link];
              _result = null;
              _textOnlyConsent = false;
            });
            await _saveDraft();
          }
          continue;
        }
        if (item.files.length > 4) {
          _show('Sélectionnez au maximum quatre fichiers à la fois.');
          continue;
        }
        List<StoredLocalFile> acquired = const [];
        try {
          final captured = await SharedPayloadCoordinator(coordinator.store)
              .capture(
                item,
                owner: _owner,
                purpose: 'mark_intake',
                sensitivity: 'private',
                fileIdFor: (index, source) =>
                    'mark-share-${DateTime.now().microsecondsSinceEpoch}-$index',
              );
          acquired = captured.files;
          final tooLarge = <StoredLocalFile>[];
          for (final file in acquired) {
            if (await File(file.path).length() > 25 * 1024 * 1024) {
              tooLarge.add(file);
            }
          }
          if (tooLarge.isNotEmpty ||
              !mounted ||
              revision != _draftRevision ||
              actor != _actor) {
            throw StateError('Shared file invalid or Mark actor changed');
          }
          setState(() {
            _attachments = [
              ..._attachments,
              for (var index = 0; index < acquired.length; index++)
                {
                  'file_id': acquired[index].fileId,
                  'name': p.basename(item.files[index].name),
                  'purpose': acquired[index].purpose,
                  if ({
                    '.png',
                    '.jpg',
                    '.jpeg',
                  }.contains(p.extension(acquired[index].path).toLowerCase()))
                    'kind': 'photo',
                },
            ];
            _result = null;
            _textOnlyConsent = false;
          });
          await _saveDraft();
        } on Object {
          for (final file in acquired) {
            try {
              await coordinator.store.remove(file.fileId);
            } on Object {
              // Unreferenced Profile staging remains for routine cleanup.
            }
          }
          if (mounted && revision == _draftRevision) {
            _show(
              'Le fichier partagé n’a pas été conservé. Réessayez depuis le partage.',
            );
          }
        }
      }
    } on Object {
      if (mounted && revision == _draftRevision) {
        _show('Ce contenu partagé n’a pas pu être ajouté.');
      }
    } finally {
      _processingShare = false;
    }
  }

  Future<void> _openVoiceInput() async {
    if (_busy || _restoring || _voiceCapture || _dictating) return;
    if (_attachments.length >= 10 && !_canTranscribeAudio) {
      _show('10 pièces maximum pour une demande.');
      return;
    }
    _inputFocus.unfocus();
    // One microphone entry: a silence never finishes the recording.
    await _openVoiceCapture();
  }

  void _previewDictation(String value) {
    if (!mounted || !_dictating) return;
    final base = _dictationBase ?? '';
    final composed = [
      if (base.isNotEmpty) base,
      if (value.trim().isNotEmpty) value.trim(),
    ].join(' ');
    setState(() {
      _input.value = TextEditingValue(
        text: composed,
        selection: TextSelection.collapsed(offset: composed.length),
      );
    });
  }

  void _acceptDictation(String value) {
    if (!mounted || !_dictating || value.trim().isEmpty) return;
    // A preview is transient. Commit against the original draft so the same
    // recognized words are not duplicated and no existing text is replaced.
    final composed = appendMarkTranscript(_dictationBase ?? '', value);
    setState(() {
      _input.value = TextEditingValue(
        text: composed,
        selection: TextSelection.collapsed(offset: composed.length),
      );
      _dictating = false;
      _dictationBase = null;
      _draftSaved = false;
      _result = null;
      _pendingConfirmationCode = null;
      _pendingConfirmationKey = null;
      _textOnlyConsent = false;
    });
    unawaited(_saveDraft());
    _inputFocus.requestFocus();
    if (composed.length > 600) {
      _show('Votre texte est conservé. Raccourcissez-le pour l’envoi.');
    }
    unawaited(_drainSharedInputs());
  }

  void _cancelDictation() {
    if (!mounted || !_dictating) return;
    final base = _dictationBase ?? '';
    setState(() {
      _input.value = TextEditingValue(
        text: base,
        selection: TextSelection.collapsed(offset: base.length),
      );
      _dictating = false;
      _dictationBase = null;
    });
    unawaited(_drainSharedInputs());
  }

  Future<void> _openVoiceCapture() async {
    if (_busy || _voiceCapture) return;
    final revision = _draftRevision;
    final actor = _actor;
    final files = await _fileCoordinator();
    if (!mounted || revision != _draftRevision || actor != _actor) return;
    if (files == null) {
      _show('L’enregistrement n’est pas disponible dans cette session.');
      return;
    }
    setState(() {
      _voiceStore = files.store;
      _voiceCapture = true;
      _appliedTranscriptFileId = null;
    });
    unawaited(_refreshAudioTranscriptionCapability());
  }

  Future<void> _acceptVoiceFile(StoredLocalFile file) async {
    final revision = _draftRevision;
    final actor = _actor;
    if (_attachments.length >= 10) {
      _show('10 pièces maximum pour une demande.');
      throw StateError('Mark attachment limit reached.');
    }
    if (!mounted ||
        !_voiceCapture ||
        widget.runtime.session?.profileId != file.profileId) {
      // The recorder still owns this staged file and cleans it on disposal.
      throw StateError('Mark actor changed before audio draft adoption');
    }
    setState(() {
      _attachments = [
        ..._attachments,
        {
          'file_id': file.fileId,
          'name': 'Enregistrement audio',
          'purpose': file.purpose,
          'kind': 'audio',
        },
      ];
      _result = null;
    });
    _textOnlyConsent = false;
    await _saveDraft();
    if (!mounted || revision != _draftRevision || actor != _actor) return;
    setState(() {
      _voiceCapture = false;
      _dictating = false;
      _voiceStore = null;
    });
  }

  Future<void> _pickFiles() async {
    final remaining = 10 - _attachments.length;
    if (remaining <= 0) {
      _show('10 pièces maximum pour une demande.');
      return;
    }
    final revision = _draftRevision;
    final coordinator = await _fileCoordinator();
    if (revision != _draftRevision || !mounted) return;
    if (coordinator == null) {
      _show(
        'Les pièces jointes locales ne sont pas disponibles dans cette session.',
      );
      return;
    }
    final selectedNames = <String>[];
    final result = await coordinator.pickFiles(
      owner: _owner,
      purpose: 'mark_intake',
      maxFiles: remaining,
      fileIdFor: (index, file) {
        selectedNames.add(file.name);
        return 'mark-${DateTime.now().microsecondsSinceEpoch}-$index';
      },
    );
    if (!mounted || revision != _draftRevision) return;
    if (!result.acquired) {
      if (result.status == FileAcquisitionStatus.limitExceeded) {
        _show('10 pièces maximum pour une demande.');
      } else if (result.status != FileAcquisitionStatus.cancelled) {
        _show('Impossible d’ajouter ce fichier.');
      }
      return;
    }
    setState(() {
      _attachments = [
        ..._attachments,
        ...result.files.asMap().entries.map(
          (entry) => {
            'file_id': entry.value.fileId,
            'name':
                entry.key < selectedNames.length &&
                    selectedNames[entry.key].trim().isNotEmpty
                ? selectedNames[entry.key].trim()
                : 'Document',
            'purpose': entry.value.purpose,
          },
        ),
      ];
      _result = null;
    });
    _textOnlyConsent = false;
    await _saveDraft();
  }

  Future<void> _capturePhoto() => _acquirePhoto(capture: true);

  Future<void> _pickPhoto() async {
    final remaining = 10 - _attachments.length;
    if (remaining <= 0) {
      _show('10 pièces maximum pour une demande.');
      return;
    }
    final actor = _actor;
    final revision = _draftRevision;
    final coordinator = await _fileCoordinator();
    if (!mounted || revision != _draftRevision || actor != _actor) return;
    if (coordinator == null) {
      _show('Impossible d’ouvrir les photos.');
      return;
    }
    final timestamp = DateTime.now().microsecondsSinceEpoch;
    final result = await coordinator.pickPhotos(
      owner: _owner,
      purpose: 'mark_intake',
      maxFiles: remaining,
      fileIdFor: (index, image) => 'mark-gallery-$timestamp-$index',
    );
    if (!mounted || revision != _draftRevision || actor != _actor) return;
    if (!result.acquired) {
      if (result.status == FileAcquisitionStatus.limitExceeded) {
        _show('10 pièces maximum pour une demande.');
      } else if (result.status != FileAcquisitionStatus.cancelled) {
        _show('Impossible d’ajouter les images.');
      }
      return;
    }
    setState(() {
      _attachments = [
        ..._attachments,
        for (final image in result.files)
          {
            'file_id': image.fileId,
            'name': 'Image',
            'purpose': image.purpose,
            'kind': 'photo',
          },
      ];
      _textOnlyConsent = false;
      _result = null;
    });
    await _saveDraft();
  }

  Future<void> _acquirePhoto({required bool capture}) async {
    if (_attachments.length >= 10) {
      _show('10 pièces maximum pour une demande.');
      return;
    }
    final revision = _draftRevision;
    final actor = _actor;
    final coordinator = await _fileCoordinator();
    if (!mounted || revision != _draftRevision || actor != _actor) return;
    if (coordinator == null) {
      _show('Impossible d’ouvrir l’appareil photo.');
      return;
    }
    // The camera application owns capture, review, and orientation metadata.
    // Mark avoids a redundant second approval and shows the retained thumbnail.
    final result = await coordinator.capturePhoto(
      fileId: 'mark-photo-${DateTime.now().microsecondsSinceEpoch}',
      owner: _owner,
      purpose: 'mark_intake',
    );
    if (!mounted || revision != _draftRevision || actor != _actor) return;
    if (!result.acquired) {
      if (result.status != FileAcquisitionStatus.cancelled) {
        _show('Impossible d’ajouter la photo.');
      }
      return;
    }
    final staged = result.files.single;
    setState(() {
      _attachments = [
        ..._attachments,
        {
          'file_id': staged.fileId,
          'name': 'Photo',
          'purpose': staged.purpose,
          'kind': 'photo',
        },
      ];
      _textOnlyConsent = false;
      _result = null;
    });
    await _saveDraft();
  }

  bool _isVisualAttachment(Map<String, dynamic> item) {
    if (item['kind'] == 'photo') return true;
    final name = (item['name'] ?? '').toString().toLowerCase();
    return const {'.jpg', '.jpeg', '.png', '.webp'}.contains(p.extension(name));
  }

  Future<String?> _localThumbnailPath(String fileId) async {
    final coordinator = await _fileCoordinator();
    final file = await coordinator?.store.read(fileId);
    if (file == null || !await File(file.path).exists()) return null;
    return file.path;
  }

  Future<void> _transcribeAttachedAudio(
    StoredLocalFile file,
    Map<String, dynamic> item,
    int revision,
    ActorContext actor,
  ) async {
    final transcriber = _audioTranscriber;
    final profileId = widget.runtime.session?.profileId;
    if (!_canTranscribeAudio ||
        actor is! PersonalActorContext ||
        transcriber == null ||
        profileId == null ||
        item['transcribed'] == true ||
        _busy) {
      return;
    }
    setState(() => _busy = true);
    try {
      final recognized = await transcriber.transcribe(
        file,
        activeProfileId: profileId,
      );
      if (!mounted ||
          revision != _draftRevision ||
          actor != _actor ||
          transcriber != _audioTranscriber) {
        return;
      }
      final combined = appendMarkTranscript(_input.text, recognized);
      setState(() {
        _input.value = TextEditingValue(
          text: combined,
          selection: TextSelection.collapsed(offset: combined.length),
        );
        item['transcribed'] = true;
        _draftSaved = false;
        _result = null;
        _pendingConfirmationCode = null;
        _pendingConfirmationKey = null;
      });
      await _saveDraft();
    } on Object {
      if (mounted && revision == _draftRevision && actor == _actor) {
        _show('Transcription indisponible. L’audio est conservé.');
      }
    } finally {
      if (mounted && revision == _draftRevision && actor == _actor) {
        setState(() => _busy = false);
      }
    }
  }

  Future<void> _previewAttachment(
    Map<String, dynamic> item, {
    bool received = false,
  }) async {
    final id = item['file_id']?.toString();
    if (id == null || id.isEmpty) return;
    final revision = _draftRevision;
    final actor = _actor;
    try {
      final coordinator = await _fileCoordinator();
      if (!mounted || revision != _draftRevision || actor != _actor) return;
      final file = await coordinator?.store.read(id);
      if (!mounted || revision != _draftRevision || actor != _actor) return;
      if (file == null ||
          file.owner != _owner ||
          file.purpose != (received ? 'mark_receipt' : 'mark_intake') ||
          !await File(file.path).exists()) {
        _show('Cette pièce locale n’est plus disponible.');
        return;
      }
      // File existence was checked asynchronously: a draft or actor may have
      // changed while awaiting the platform filesystem.
      if (!mounted || revision != _draftRevision || actor != _actor) return;
      final canConserve =
          !received &&
          actor is PersonalActorContext &&
          widget.runtime.resources != null &&
          item['kind'] != 'audio' &&
          item['saved_asset_id'] == null;
      if (item['kind'] == 'audio') {
        final player = AudioPlayer();
        String? choice;
        try {
          await player.setFilePath(file.path);
          if (!mounted || revision != _draftRevision || actor != _actor) return;
          choice = await showDialog<String>(
            context: context,
            builder: (dialogContext) => AlertDialog(
              title: const Text('Enregistrement audio'),
              actions: [
                TextButton.icon(
                  icon: const Icon(Icons.play_arrow_rounded),
                  onPressed: () => unawaited(player.play()),
                  label: const Text('Écouter'),
                ),
                if (!received &&
                    _canTranscribeAudio &&
                    actor is PersonalActorContext &&
                    item['transcribed'] != true)
                  TextButton.icon(
                    icon: const Icon(Icons.text_fields_rounded),
                    onPressed: () => Navigator.pop(dialogContext, 'transcribe'),
                    label: const Text('Transcrire'),
                  ),
                TextButton(
                  onPressed: () => Navigator.pop(dialogContext),
                  child: const Text('Fermer'),
                ),
              ],
            ),
          );
        } finally {
          await player.dispose();
        }
        if (choice == 'transcribe' &&
            mounted &&
            revision == _draftRevision &&
            actor == _actor) {
          await _transcribeAttachedAudio(file, item, revision, actor);
        }
        return;
      }

      final filename = item['name']?.toString() ?? 'Document';
      final isPdf = p.extension(filename).toLowerCase() == '.pdf';
      final choice = await showDialog<String>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          title: Text(_isVisualAttachment(item) ? 'Image' : filename),
          content: _isVisualAttachment(item)
              ? ConstrainedBox(
                  constraints: const BoxConstraints(
                    maxWidth: 500,
                    maxHeight: 540,
                  ),
                  child: Image.file(
                    File(file.path),
                    fit: BoxFit.contain,
                    errorBuilder: (_, _, _) =>
                        const Icon(Icons.broken_image_outlined),
                  ),
                )
              : isPdf
              ? SizedBox(
                  width: 470,
                  height: MediaQuery.sizeOf(dialogContext).height * 0.55,
                  child: PrivatePdfView(path: file.path),
                )
              : const Icon(Icons.description_outlined, size: 64),
          actions: [
            if (canConserve)
              TextButton.icon(
                icon: const Icon(Icons.save_alt_outlined),
                onPressed: () => Navigator.pop(dialogContext, 'save'),
                label: const Text('Conserver dans Mes documents'),
              ),
            TextButton(
              onPressed: () => Navigator.pop(dialogContext),
              child: const Text('Fermer'),
            ),
          ],
        ),
      );
      if (choice == 'save' &&
          mounted &&
          revision == _draftRevision &&
          actor == _actor) {
        await _saveToPersonalResources(item);
      }
    } on Object {
      if (mounted) _show('Impossible d’ouvrir cette pièce locale.');
    }
  }

  Future<void> _openReceiptFile(
    ActorContext actor,
    String receiptId,
    Map<String, dynamic> item, {
    bool export = false,
  }) async {
    final revision = _draftRevision;
    final runtime = widget.runtime;
    final owner = _owner;
    final repository = _repository;
    final coordinator = await _fileCoordinator();
    final api = runtime.api;
    if (coordinator == null ||
        api == null ||
        !mounted ||
        revision != _draftRevision ||
        actor != _actor) {
      throw StateError('File unavailable');
    }
    final captureId = item['capture_id']?.toString();
    if (captureId == null || captureId.isEmpty) {
      throw StateError('File unavailable');
    }
    final fileName = item['filename']?.toString() ?? 'Document';
    final fileId =
        'mark-receipt:${coordinator.store.profileId}:$receiptId:$captureId';
    // Never reuse a stale private preview in place of current server authority.
    await coordinator.store.remove(fileId);
    if (!mounted ||
        revision != _draftRevision ||
        actor != _actor ||
        runtime != widget.runtime) {
      return;
    }
    final path =
        '${repository.receiptPath(actor, receiptId)}?download_capture=${Uri.encodeComponent(captureId)}';
    final file = await FileDownloadCoordinator(coordinator.store).download(
      fileId: fileId,
      owner: owner,
      sourceFilename: fileName,
      purpose: 'mark_receipt',
      sensitivity: 'private',
      downloadTo: (target) async {
        await api.download(path, destinationPath: target);
      },
    );
    try {
      if (!mounted ||
          revision != _draftRevision ||
          actor != _actor ||
          runtime != widget.runtime) {
        return;
      }
      if (export) {
        final saved = await const AndroidDeviceDownloads().save(
          source: File(file.path),
          fileName: makoloDownloadName(
            p.basenameWithoutExtension(fileName),
            p.extension(fileName),
          ),
          mimeType: item['mime_type']?.toString() ?? 'application/octet-stream',
        );
        if (mounted && actor == _actor && revision == _draftRevision) {
          _show('Enregistré : $saved');
        }
        return;
      }
      await _previewAttachment({
        'file_id': file.fileId,
        'name': fileName,
        'kind': item['mime_type'].toString().startsWith('audio/')
            ? 'audio'
            : 'document',
      }, received: true);
    } finally {
      await coordinator.store.remove(file.fileId);
    }
  }

  Future<void> _saveToPersonalResources(Map<String, dynamic> item) async {
    final actor = _actor;
    final runtime = widget.runtime;
    if (actor is! PersonalActorContext ||
        _busy ||
        _restoring ||
        _voiceCapture ||
        runtime.resources == null ||
        runtime.session?.profileId != runtime.resources?.profileId) {
      return;
    }
    final fileId = item['file_id']?.toString();
    if (fileId == null || fileId.isEmpty) return;
    final revision = _draftRevision;
    try {
      final coordinator = await _fileCoordinator();
      if (!mounted || revision != _draftRevision || actor != _actor) return;
      final file = await coordinator?.store.read(fileId);
      if (file == null ||
          file.owner != 'profile' ||
          file.purpose != 'mark_intake' ||
          !await File(file.path).exists()) {
        _show('Ce document local n’est plus accessible.');
        return;
      }
      const supported = {
        '.pdf',
        '.docx',
        '.doc',
        '.txt',
        '.jpg',
        '.jpeg',
        '.png',
      };
      final extension = p.extension(file.path).toLowerCase();
      if (!supported.contains(extension)) {
        _show('Ce format ne peut pas être conservé comme document.');
        return;
      }
      final candidate = p.basename(item['name']?.toString() ?? '');
      final fileName = p.extension(candidate).toLowerCase() == extension
          ? candidate
          : 'Document$extension';
      final destination = Uri(
        path: '/me/resources/documents/add',
        queryParameters: {'mark_file': fileId, 'mark_name': fileName},
      ).toString();
      if (!mounted ||
          revision != _draftRevision ||
          actor != _actor ||
          !identical(runtime, widget.runtime)) {
        return;
      }
      final savedId = await context.push<String>(destination);
      if (!mounted ||
          revision != _draftRevision ||
          actor != _actor ||
          !identical(runtime, widget.runtime) ||
          savedId == null ||
          savedId.trim().isEmpty) {
        return;
      }
      setState(() {
        _attachments = [
          for (final attachment in _attachments)
            if (attachment['file_id'] == fileId)
              {...attachment, 'saved_asset_id': savedId}
            else
              attachment,
        ];
        _result = MarkResult(
          state: 'completed',
          message: 'Document confirmé dans Mes ressources.',
          handoff: const {
            'owner': 'personal_assets',
            'surface': 'resource_detail',
          },
          raw: {
            'result': {'kind': 'personal_asset', 'id': savedId},
          },
        );
      });
      await _saveDraft();
    } on Object {
      if (mounted && revision == _draftRevision) {
        _show('La conservation du document n’a pas été confirmée.');
      }
    }
  }

  Future<void> _removeAttachment(Map<String, dynamic> item) async {
    final revision = _draftRevision;
    final actor = _actor;
    final fileId = item['file_id']?.toString();
    setState(() {
      _attachments = [
        for (final entry in _attachments)
          if (entry['file_id'] != fileId) entry,
      ];
      _result = null;
    });
    _textOnlyConsent = false;
    await _saveDraft();
    if (!mounted || revision != _draftRevision || actor != _actor) return;
    if (fileId == null || fileId.isEmpty) return;
    try {
      final coordinator = await _fileCoordinator();
      if (!mounted || revision != _draftRevision || actor != _actor) return;
      final staged = await coordinator?.store.read(fileId);
      if (staged != null &&
          staged.owner == _owner &&
          staged.purpose == 'mark_intake') {
        await coordinator!.store.remove(fileId);
      }
    } on Object {
      if (mounted) _show('La copie locale n’a pas pu être supprimée.');
    }
  }

  Future<void> _removeSelectedContext() async {
    setState(() {
      _selectedContext = null;
      _result = null;
    });
    await _saveDraft();
  }

  Future<void> _submitTeamMember(String email, String role) async {
    if (_actor is! SpaceActorContext || _busy || _restoring) return;
    setState(() {
      _teamMember = {'email': email, 'role': role};
      _result = null;
      _pendingConfirmationCode = null;
      _pendingConfirmationKey = null;
    });
    await _saveDraft();
    if (mounted) await _submit();
  }

  Future<void> _chooseOption(Map option) async {
    if (_busy || _restoring) return;
    final selected = markClarificationSelection(option);
    if (selected == null) return;
    setState(() {
      _selectedContext = selected;
      _result = null;
      _pendingConfirmationCode = null;
      _pendingConfirmationKey = null;
    });
    await _saveDraft();
    if (mounted) await _submit();
  }

  String get _owner => switch (_actor) {
    PersonalActorContext() => 'profile',
    SpaceActorContext(:final space) => 'space:${space.slug}',
  };

  Future<void> _saveDraft() async {
    final token = ++_draftSaveToken;
    final actor = _actor;
    final revision = _draftRevision;
    if (mounted && _draftSaved) setState(() => _draftSaved = false);
    await _repository.saveDraft(
      actor: actor,
      input: _input.text,
      inputKind: _attachments.isEmpty ? 'text' : 'document',
      attachments: List<Map<String, dynamic>>.of(_attachments),
      links: List<String>.of(_links),
      selected: _selectedContext,
      teamMember: _teamMember,
      pendingConfirmationCode: _pendingConfirmationCode,
      pendingConfirmationKey: _pendingConfirmationKey,
      submissionKey: _submissionKey,
      submissionFingerprint: _submissionFingerprint,
    );
    if (mounted &&
        token == _draftSaveToken &&
        actor == _actor &&
        revision == _draftRevision) {
      setState(() {
        _draftSaved =
            widget.runtime.drafts != null &&
            (_input.text.trim().isNotEmpty ||
                _attachments.isNotEmpty ||
                _links.isNotEmpty);
      });
    }
  }

  void _resetDraftComposition() {
    _draftRevision++;
    _input.clear();
    setState(() {
      _attachments = const [];
      _links = const [];
      _selectedContext = null;
      _teamMember = null;
      _result = null;
      _pendingConfirmationCode = null;
      _pendingConfirmationKey = null;
      _submissionKey = null;
      _submissionFingerprint = null;
      _appliedTranscriptFileId = null;
      _textOnlyConsent = false;
      _draftSaved = false;
    });
  }

  Future<void> _saveIntent() async {
    if (_busy ||
        _restoring ||
        _voiceCapture ||
        _dictating ||
        _processingShare) {
      return;
    }
    if (widget.runtime.drafts == null) {
      _show('Impossible d’enregistrer ce brouillon.');
      return;
    }
    final actor = _actor;
    final repository = _repository;
    final revision = _draftRevision;
    setState(() => _busy = true);
    try {
      await _saveDraft();
      await repository.archiveDraft(actor, _newIdempotencyKey());
      if (!mounted ||
          actor != _actor ||
          repository != _repository ||
          revision != _draftRevision) {
        return;
      }
      _resetDraftComposition();
      _show('Brouillon enregistré sur cet appareil.');
    } on Object {
      if (mounted && actor == _actor) {
        _show('Impossible d’enregistrer ce brouillon. Réessayez.');
      }
    } finally {
      if (mounted && actor == _actor && repository == _repository) {
        setState(() => _busy = false);
        unawaited(_drainSharedInputs());
      }
    }
  }

  Future<void> _openDrafts() async {
    if (_busy ||
        _restoring ||
        _voiceCapture ||
        _dictating ||
        _processingShare) {
      return;
    }
    if (widget.runtime.drafts == null) {
      _show('Brouillons indisponibles dans cette session.');
      return;
    }
    final actor = _actor;
    final repository = _repository;
    final revision = _draftRevision;
    _inputFocus.unfocus();
    setState(() => _busy = true);
    try {
      final selected = await Navigator.of(context).push<String>(
        MaterialPageRoute(
          builder: (_) =>
              MarkDraftsScreen(repository: repository, actor: actor),
        ),
      );
      if (!mounted ||
          actor != _actor ||
          repository != _repository ||
          revision != _draftRevision ||
          selected == null) {
        return;
      }
      await _saveDraft();
      await repository.resumeArchivedDraft(
        actor,
        selected,
        _newIdempotencyKey(),
      );
      if (!mounted ||
          actor != _actor ||
          repository != _repository ||
          revision != _draftRevision) {
        return;
      }
      _resetDraftComposition();
      setState(() => _restoring = true);
      await _restoreDraft();
      if (mounted && actor == _actor) _inputFocus.requestFocus();
    } on Object {
      if (mounted && actor == _actor) {
        _show('Impossible de reprendre ce brouillon.');
      }
    } finally {
      if (mounted && actor == _actor && repository == _repository) {
        setState(() => _busy = false);
        unawaited(_drainSharedInputs());
      }
    }
  }

  String _newIdempotencyKey() {
    final random = Random.secure();
    return List.generate(
      4,
      (_) => random.nextInt(1 << 32).toRadixString(16).padLeft(8, '0'),
    ).join();
  }

  void _cancelConfirmation() {
    setState(() {
      _result = null;
      _pendingConfirmationCode = null;
      _pendingConfirmationKey = null;
    });
    unawaited(_saveDraft());
  }

  Future<void> _confirmAction() async {
    final proposal = _result;
    if (_busy || proposal?.state != 'needs_confirmation') return;
    final action = proposal?.action;
    if (action?['code'] == 'add_team_member' && _actor is SpaceActorContext) {
      final target = action?['target'];
      if (target is! Map ||
          target['email'] is! String ||
          target['role'] is! String) {
        _show('Cette proposition ne peut pas être confirmée ici.');
        return;
      }
      final email = (target['email'] as String).trim().toLowerCase();
      final role = (target['role'] as String).trim();
      if (email.isEmpty || role.isEmpty) return;
      final revision = _draftRevision;
      final actor = _actor;
      final repository = _repository;
      setState(() {
        _busy = true;
        _teamMember = {'email': email, 'role': role};
        _pendingConfirmationCode = 'add_team_member';
      });
      final result = await repository.submit(
        actor: actor,
        input: _input.text.trim(),
        selected: _selectedContext,
        teamMember: {'email': email, 'role': role},
        attachments: _attachments,
        links: _links,
        allowTextOnly: _attachments.isNotEmpty || _links.isNotEmpty,
        confirmation: {'code': 'add_team_member', 'email': email, 'role': role},
      );
      if (!mounted ||
          revision != _draftRevision ||
          repository != _repository ||
          actor != _actor) {
        return;
      }
      setState(() {
        _busy = false;
        _result = result;
        if (result.state == 'completed') {
          _pendingConfirmationCode = null;
        }
      });
      if (result.state == 'completed' &&
          (_attachments.isNotEmpty || _links.isNotEmpty)) {
        await _saveDraft();
      }
      unawaited(_drainSharedInputs());
      return;
    }
    if (action?['code'] != 'redeem_recognition' ||
        _actor is! PersonalActorContext) {
      return;
    }
    final target = action?['target'];
    if (target is! Map ||
        target['kind'] != 'recognition_reward' ||
        target['id'] is! String) {
      _show('Cette confirmation ne peut pas être exécutée ici.');
      return;
    }
    final id = target['id'] as String;
    final operationKey = _pendingConfirmationKey ?? _newIdempotencyKey();
    final revision = _draftRevision;
    final actor = _actor;
    final repository = _repository;
    setState(() {
      _busy = true;
      _pendingConfirmationCode = 'redeem_recognition';
      _pendingConfirmationKey = operationKey;
    });
    final result = await repository.submit(
      actor: actor,
      input: _input.text.trim(),
      selected: {'kind': 'recognition_reward', 'id': id},
      attachments: _attachments,
      links: _links,
      allowTextOnly: _attachments.isNotEmpty || _links.isNotEmpty,
      confirmation: {'code': 'redeem_recognition', 'target_id': id},
      idempotencyKey: operationKey,
    );
    if (!mounted ||
        revision != _draftRevision ||
        repository != _repository ||
        actor != _actor) {
      return;
    }
    setState(() {
      _busy = false;
      _result = result;
      if (result.state == 'completed') {
        _pendingConfirmationCode = null;
        _pendingConfirmationKey = null;
      }
    });
    if (result.state == 'completed' &&
        (_attachments.isNotEmpty || _links.isNotEmpty)) {
      await _saveDraft();
    }
    unawaited(_drainSharedInputs());
  }

  /// Resolve only files staged for the active actor in the private Profile
  /// sandbox. No arbitrary path from the draft or from the UI reaches the API.
  Future<List<MakoloUploadFile>> _prepareIntakeUploads(
    List<Map<String, dynamic>> items,
  ) async {
    final coordinator = await _fileCoordinator();
    final profileId = widget.runtime.session?.profileId;
    if (coordinator == null || profileId == null) {
      throw StateError('Pièces indisponibles pour cette session.');
    }
    const types = <String, String>{
      '.jpg': 'image/jpeg',
      '.jpeg': 'image/jpeg',
      '.png': 'image/png',
      '.webp': 'image/webp',
      '.pdf': 'application/pdf',
      '.txt': 'text/plain',
      '.doc': 'application/msword',
      '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      '.m4a': 'audio/mp4',
      '.mp4': 'audio/mp4',
      '.webm': 'audio/webm',
      '.wav': 'audio/wav',
      '.mp3': 'audio/mpeg',
      '.aac': 'audio/aac',
      '.ogg': 'audio/ogg',
    };
    if (items.length > 10) throw StateError('10 pièces maximum.');
    final seen = <String>{};
    var totalBytes = 0;
    final uploads = <MakoloUploadFile>[];
    for (var index = 0; index < items.length; index++) {
      final id = items[index]['file_id']?.toString() ?? '';
      if (id.isEmpty || !seen.add(id)) {
        throw StateError('Une pièce de la demande est invalide.');
      }
      final file = await coordinator.store.read(id);
      if (file == null ||
          file.profileId != profileId ||
          file.owner != _owner ||
          file.purpose != 'mark_intake' ||
          file.sensitivity != 'private') {
        throw StateError('Cette pièce n’est pas disponible pour cet acteur.');
      }
      final source = File(file.path);
      if (!await source.exists()) {
        throw StateError('Une pièce doit être sélectionnée à nouveau.');
      }
      final extension = p.extension(file.path).toLowerCase();
      final type = types[extension];
      if (type == null) {
        throw StateError('Ce format de pièce n’est pas accepté.');
      }
      final size = await source.length();
      final maxSize = type.startsWith('audio/') || type == 'image/webp'
          ? 25 * 1024 * 1024
          : 12 * 1024 * 1024;
      if (size <= 0 || size > maxSize) {
        throw StateError('Une pièce est trop volumineuse.');
      }
      totalBytes += size;
      if (totalBytes > 60 * 1024 * 1024) {
        throw StateError('La demande contient trop de données.');
      }
      final declared = p.basename(items[index]['name']?.toString() ?? '');
      final filename = p.extension(declared).toLowerCase() == extension
          ? declared
          : 'piece-${index + 1}$extension';
      uploads.add(
        MakoloUploadFile(
          fieldName: 'files',
          path: file.path,
          filename: filename,
          contentType: type,
        ),
      );
    }
    return uploads;
  }

  Future<void> _submit() async {
    if (_busy || _restoring || _voiceCapture || _dictating) return;
    final input = _input.text;
    final attachments = List<Map<String, dynamic>>.of(_attachments);
    final links = {..._links, ..._typedLinks}.toList(growable: false);
    final hasReferences = attachments.isNotEmpty || links.isNotEmpty;
    if (input.trim().isEmpty && !hasReferences) return;
    if (input.length > (hasReferences && !_textOnlyConsent ? 20000 : 600)) {
      _show('Raccourcissez votre demande avant l’envoi.');
      return;
    }
    final revision = _draftRevision;
    final actor = _actor;
    final repository = _repository;
    // A submitted expression has finished editing. Retain the draft, but do
    // not leave the keyboard covering the owner's response or clarification.
    _inputFocus.unfocus();
    final selected = _selectedContext == null
        ? null
        : Map<String, String>.of(_selectedContext!);
    setState(() {
      _busy = true;
      _cancellingTransfer = false;
      _result = null;
    });
    late final MarkResult result;
    try {
      if (hasReferences && !_textOnlyConsent) {
        final uploads = await _prepareIntakeUploads(attachments);
        if (!mounted ||
            revision != _draftRevision ||
            repository != _repository ||
            actor != _actor) {
          return;
        }
        // The payload identity survives a transport timeout and app restart.
        // A changed input gets a different key on the next attempt.
        final fingerprint = jsonEncode({
          'owner': _owner,
          'text': input,
          'links': links,
          'files': [for (final item in attachments) item['file_id']],
          'selected': selected,
        });
        if (_submissionKey == null || _submissionFingerprint != fingerprint) {
          _submissionKey = _newIdempotencyKey();
          _submissionFingerprint = fingerprint;
        }
        final transferCancel = MakoloCancelHandle();
        setState(() => _transferCancel = transferCancel);
        result = await repository.submitIntake(
          actor: actor,
          input: input,
          attachments: attachments,
          links: links,
          uploads: uploads,
          requestKey: _submissionKey!,
          submissionFingerprint: _submissionFingerprint!,
          selected: selected,
          cancel: transferCancel,
        );
      } else {
        result = await repository.submit(
          actor: actor,
          input: input.trim(),
          inputKind: 'text',
          attachments: attachments,
          links: links,
          selected: selected,
          teamMember: actor is SpaceActorContext ? _teamMember : null,
          allowTextOnly: _textOnlyConsent,
        );
      }
    } on Object {
      result = const MarkResult(
        state: 'failed',
        message: 'Envoi impossible. Vérifiez les pièces et réessayez.',
      );
    }
    if (!mounted ||
        revision != _draftRevision ||
        repository != _repository ||
        actor != _actor) {
      return;
    }
    _transferCancel = null;
    setState(() {
      _busy = false;
      _cancellingTransfer = false;
      _result = result;
      if (result.state == 'received') {
        _currentReceiptId = result.raw['receipt_id']?.toString();
        // Sharing confirmed receipt of this exact bundle, not execution of
        // any Mark business action. Reset the composer for a new intention.
        // Do not remove private staged files: a receipt does not authorize
        // deleting the user's original media.
        _input.clear();
        _attachments = const [];
        _links = const [];
        _selectedContext = null;
        _teamMember = null;
        _appliedTranscriptFileId = null;
        _draftSaved = false;
        _submissionKey = null;
        _submissionFingerprint = null;
        _textOnlyConsent = false;
      }
      if (result.state == 'needs_confirmation' &&
          result.action?['code'] == 'redeem_recognition') {
        if (_pendingConfirmationCode != 'redeem_recognition') {
          _pendingConfirmationKey = null;
        }
        _pendingConfirmationCode = 'redeem_recognition';
        _pendingConfirmationKey ??= _newIdempotencyKey();
      } else if (result.state != 'confirmation_unknown') {
        _pendingConfirmationCode = null;
        _pendingConfirmationKey = null;
      }
    });
    if (_pendingConfirmationCode != null) await _saveDraft();
    unawaited(_drainSharedInputs());
  }

  void _cancelTransfer() {
    final transfer = _transferCancel;
    if (transfer == null || !_busy || _cancellingTransfer) return;
    setState(() => _cancellingTransfer = true);
    // A transport cancel is not a server-side revocation. The repository
    // verifies the stable request key before reporting any receipt.
    transfer.cancel();
  }

  void _show(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _leaveMark(MakoloDestination destination) async {
    if (_voiceCapture || _dictating) {
      _show('Terminez ou annulez la voix avant de changer d’écran.');
      return;
    }
    if (_busy || _restoring) return;
    final actor = _actor;
    final revision = _draftRevision;
    try {
      await _saveDraft();
    } on Object {
      _show('Votre brouillon n’a pas pu être enregistré. Réessayez.');
      return;
    }
    if (!mounted || revision != _draftRevision || actor != _actor) return;
    if ((_input.text.trim().isNotEmpty || _attachments.isNotEmpty) &&
        widget.runtime.drafts == null) {
      _show('Impossible de conserver cette demande pour le moment.');
      return;
    }
    context.go(destination.path);
  }

  void _openAvatar() {
    showMakoloAvatarSheet(
      context,
      runtime: widget.runtime,
      onConnections: () => context.push(connectionsRouteForActor(_actor)),
      onEditProfile: () => context.push('/me/profile'),
      onBilling: () => context.push(subscriptionRouteForActor(_actor)),
      onSettings: () => context.push('/settings'),
      onSwitchAccount:
          widget.onSwitchAccount ??
          () {
            widget.runtime.recovery.markAccountSwitch();
            context.push('/accounts');
          },
      onLogout: widget.onLogout,
    );
  }

  @override
  Widget build(BuildContext context) {
    final actor = _actor;
    final receiptId = _currentReceiptId;
    final receiptRepository = _repository;
    final useRail = MakoloLayout.useNavigationRail(MediaQuery.sizeOf(context));
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      bottomNavigationBar: useRail
          ? null
          : MakoloMarkPrimaryNavigation(
              actor: actor,
              onDestination: (destination) =>
                  unawaited(_leaveMark(destination)),
            ),
      appBar: PreferredSize(
        preferredSize: const Size.fromHeight(64),
        child: StreamBuilder<StoredProjection?>(
          stream: _meStream,
          builder: (context, snapshot) {
            final identity = snapshot.data?.payload['identity'];
            final name = identity is Map ? identity['display_name'] : null;
            final avatarUrl = identity is Map ? identity['avatar_url'] : null;
            final baseUri = widget.runtime.api?.baseUri;
            final resolved =
                avatarUrl is String && avatarUrl.isNotEmpty && baseUri != null
                ? baseUri.resolve(avatarUrl)
                : null;
            final safeAvatar =
                resolved != null &&
                (resolved.scheme == 'https' || resolved.scheme == 'http') &&
                resolved.host == baseUri!.host;
            return MakoloPrimaryHeader(
              kind: MakoloHeaderKind.mark,
              avatarLetter: name is String && name.trim().isNotEmpty
                  ? name.trim().substring(0, 1).toUpperCase()
                  : null,
              avatarVisual: actor is SpaceActorContext
                  ? ActiveContextAvatar(
                      runtime: widget.runtime,
                      actor: actor,
                      size: 36,
                    )
                  : null,
              avatarProfileId: actor is PersonalActorContext
                  ? widget.runtime.personal?.store.profileId
                  : null,
              avatarUrl: actor is PersonalActorContext && safeAvatar
                  ? resolved.toString()
                  : null,
              avatarApi: widget.runtime.api,
              avatarRevision: snapshot.data?.receivedAt,
              onAvatar: _openAvatar,
              onDrafts: _openDrafts,
            );
          },
        ),
      ),
      body: DecoratedBox(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [
              scheme.surface,
              Color.lerp(scheme.surface, scheme.primary, 0.065)!,
              scheme.surfaceContainerLow,
            ],
          ),
        ),
        child: Row(
          children: [
            if (useRail)
              MakoloMarkPrimaryNavigation(
                actor: actor,
                asRail: true,
                onDestination: (destination) =>
                    unawaited(_leaveMark(destination)),
              ),
            Expanded(
              child: SafeArea(
                top: false,
                child: ListView(
                  padding: const EdgeInsets.fromLTRB(16, 20, 16, 32),
                  children: [
                    if (actor is SpaceActorContext)
                      MakoloSpaceContextBar(
                        runtime: widget.runtime,
                        actor: actor,
                      ),
                    AnimatedSize(
                      duration: const Duration(milliseconds: 240),
                      curve: Curves.easeOutCubic,
                      child: Visibility(
                        visible: !_editing && !_dictating && !_voiceCapture,
                        maintainState: true,
                        child: Padding(
                          padding: const EdgeInsets.symmetric(vertical: 18),
                          child: Center(
                            child: DecoratedBox(
                              decoration: BoxDecoration(
                                color: scheme.primary.withValues(alpha: 0.07),
                                shape: BoxShape.circle,
                              ),
                              child: const Padding(
                                padding: EdgeInsets.all(18),
                                child: MakoloMark(size: 54),
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                    Center(
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 720),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Visibility(
                              visible:
                                  !_editing && !_dictating && !_voiceCapture,
                              maintainState: true,
                              child: Column(
                                children: [
                                  Text(
                                    'Qu’est-ce que vous avez en tête ?',
                                    textAlign: TextAlign.center,
                                    style: Theme.of(context)
                                        .textTheme
                                        .headlineSmall,
                                  ),
                                  const SizedBox(height: 22),
                                ],
                              ),
                            ),
                            Container(
                              decoration: BoxDecoration(
                                color: scheme.surface,
                                borderRadius: BorderRadius.circular(28),
                                border: Border.all(
                                  color: scheme.outlineVariant.withValues(
                                    alpha: 0.65,
                                  ),
                                ),
                                boxShadow: [
                                  BoxShadow(
                                    color: scheme.shadow.withValues(
                                      alpha: 0.10,
                                    ),
                                    blurRadius: 26,
                                    offset: const Offset(0, 9),
                                  ),
                                ],
                              ),
                              padding: const EdgeInsets.fromLTRB(12, 8, 12, 10),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.stretch,
                                children: [
                                  TextField(
                                    controller: _input,
                                    focusNode: _inputFocus,
                                    readOnly: _busy || _restoring || _dictating,
                                    minLines: 1,
                                    maxLines: 7,
                                    textInputAction: TextInputAction.newline,
                                    decoration: const InputDecoration(
                                      hintText: 'Décrivez ce que vous souhaitez faire…',
                                      alignLabelWithHint: true,
                                      border: InputBorder.none,
                                      enabledBorder: InputBorder.none,
                                      focusedBorder: InputBorder.none,
                                    ),
                                    onChanged: (_) {
                                      setState(() {
                                        _draftSaved = false;
                                        _result = null;
                                        _pendingConfirmationCode = null;
                                        _pendingConfirmationKey = null;
                                        _teamMember = null;
                                      });
                                      unawaited(_saveDraft());
                                    },
                                  ),
                                  if (_selectedContext != null ||
                                      _attachments.isNotEmpty ||
                                      _links.isNotEmpty ||
                                      _typedLinks.isNotEmpty) ...[
                                    if (_selectedContext != null)
                                      Padding(
                                        padding: const EdgeInsets.only(
                                          bottom: 8,
                                        ),
                                        child: Row(
                                          children: [
                                            Expanded(
                                              child: Text(
                                                'Élément sélectionné pour cette demande',
                                                style: Theme.of(context)
                                                    .textTheme
                                                    .bodySmall,
                                              ),
                                            ),
                                            MakoloIconActionButton(
                                              icon: Icons.close,
                                              tooltip: 'Retirer le contexte sélectionné',
                                              onPressed: _busy
                                                  ? null
                                                  : () => unawaited(
                                                      _removeSelectedContext(),
                                                    ),
                                            ),
                                          ],
                                        ),
                                      ),
                                    const SizedBox(height: 12),
                                    ConstrainedBox(
                                      constraints: const BoxConstraints(
                                        maxHeight: 210,
                                      ),
                                      child: SingleChildScrollView(
                                        child: Wrap(
                                          spacing: 8,
                                          runSpacing: 8,
                                          children: [
                                            for (final detected in _typedLinks)
                                              Tooltip(
                                                message: 'Lien reconnu dans votre texte',
                                                child: Chip(
                                                  avatar: const Icon(
                                                    Icons.link,
                                                    size: 18,
                                                  ),
                                                  label: ConstrainedBox(
                                                    constraints:
                                                        const BoxConstraints(
                                                          maxWidth: 200,
                                                        ),
                                                    child: Text(
                                                      detected,
                                                      overflow:
                                                          TextOverflow.ellipsis,
                                                      maxLines: 1,
                                                    ),
                                                  ),
                                                ),
                                              ),
                                            for (final link in _links)
                                              Chip(
                                                avatar: const Icon(
                                                  Icons.link,
                                                  size: 18,
                                                ),
                                                label: ConstrainedBox(
                                                  constraints:
                                                      const BoxConstraints(
                                                        maxWidth: 280,
                                                      ),
                                                  child: Text(
                                                    link,
                                                    maxLines: 1,
                                                    overflow:
                                                        TextOverflow.ellipsis,
                                                  ),
                                                ),
                                                onDeleted: _busy
                                                    ? null
                                                    : () => unawaited(
                                                        _removeLink(link),
                                                      ),
                                                deleteButtonTooltipMessage:
                                                    'Retirer ce lien',
                                              ),
                                            for (final item
                                                in _attachments) ...[
                                              if (_isVisualAttachment(item))
                                                _MarkImageThumbnail(
                                                  key: ValueKey(
                                                    'mark-thumb:$_draftRevision:${item['file_id']}',
                                                  ),
                                                  loadPath: () =>
                                                      _localThumbnailPath(
                                                        item['file_id']
                                                                ?.toString() ??
                                                            '',
                                                      ),
                                                  name:
                                                      item['name']
                                                          ?.toString() ??
                                                      'Image',
                                                  onOpen: _busy
                                                      ? null
                                                      : () => unawaited(
                                                          _previewAttachment(
                                                            item,
                                                          ),
                                                        ),
                                                  onRemove: _busy
                                                      ? null
                                                      : () => unawaited(
                                                          _removeAttachment(
                                                            item,
                                                          ),
                                                        ),
                                                )
                                              else if (item['kind'] != 'audio')
                                                _MarkDocumentThumbnail(
                                                  key: ValueKey(
                                                    'mark-file:$_draftRevision:${item['file_id']}',
                                                  ),
                                                  filename:
                                                      item['name']
                                                          ?.toString() ??
                                                      'Document',
                                                  onOpen: _busy
                                                      ? null
                                                      : () => unawaited(
                                                          _previewAttachment(
                                                            item,
                                                          ),
                                                        ),
                                                  onRemove: _busy
                                                      ? null
                                                      : () => unawaited(
                                                          _removeAttachment(
                                                            item,
                                                          ),
                                                        ),
                                                )
                                              else
                                                InputChip(
                                                  avatar: Icon(
                                                    item['kind'] == 'audio'
                                                        ? Icons.mic_none
                                                        : item['kind'] ==
                                                              'photo'
                                                        ? Icons.image_outlined
                                                        : Icons.attach_file,
                                                    size: 18,
                                                  ),
                                                  label: Text(
                                                    '${item['name']?.toString() ?? 'Pièce'}'
                                                    '${item['saved_asset_id'] != null ? ' ✓' : ''}',
                                                  ),
                                                  onPressed: _busy
                                                      ? null
                                                      : () => unawaited(
                                                          _previewAttachment(
                                                            item,
                                                          ),
                                                        ),
                                                  onDeleted: _busy
                                                      ? null
                                                      : () => unawaited(
                                                          _removeAttachment(
                                                            item,
                                                          ),
                                                        ),
                                                  deleteButtonTooltipMessage:
                                                      'Retirer cette pièce',
                                                ),
                                            ],
                                          ],
                                        ),
                                      ),
                                    ),
                                  ],
                                  if (_voiceCapture && _voiceStore != null) ...[
                                    const SizedBox(height: 8),
                                    MarkVoiceCapture(
                                      key: ValueKey(
                                        'voice:${widget.runtime.session?.profileId}:$_owner',
                                      ),
                                      store: _voiceStore!,
                                      owner: _owner,
                                      onCaptured: (file) async {
                                        final revision = _draftRevision;
                                        await _acceptVoiceFile(file);
                                        if (mounted &&
                                            actor == _actor &&
                                            revision == _draftRevision) {
                                          await _submit();
                                        }
                                      },
                                      onTranscribe:
                                          actor is PersonalActorContext &&
                                              _audioTranscriber != null
                                          ? _transcribeVoiceFile
                                          : null,
                                      onClose: () {
                                        if (mounted) {
                                          setState(() {
                                            _voiceCapture = false;
                                            _voiceStore = null;
                                          });
                                        }
                                      },
                                    ),
                                  ],
                                  const SizedBox(height: 8),
                                  Row(
                                    children: [
                                      MakoloIconActionButton(
                                        tooltip: 'Ajouter une pièce',
                                        icon: Icons.add_rounded,
                                        onPressed: _busy || _restoring
                                            ? null
                                            : _openAttachmentPicker,
                                      ),
                                      MakoloIconActionButton(
                                        tooltip: 'Dicter ou enregistrer',
                                        icon: Icons.mic_none_rounded,
                                        onPressed: _busy || _restoring
                                            ? null
                                            : _openVoiceInput,
                                      ),
                                      const Spacer(),
                                      IconButton(
                                        key: const ValueKey('mark-save'),
                                        tooltip: 'Brouillon',
                                        onPressed:
                                            _busy ||
                                                _restoring ||
                                                (_input.text.trim().isEmpty &&
                                                    _attachments.isEmpty &&
                                                    _links.isEmpty)
                                            ? null
                                            : () => unawaited(_saveIntent()),
                                        icon: const Icon(
                                          Icons.edit_note_outlined,
                                        ),
                                        constraints: const BoxConstraints(
                                          minWidth: 44,
                                          minHeight: 44,
                                        ),
                                      ),
                                      if (_input.text.length >=
                                          ((_attachments.isNotEmpty ||
                                                      _links.isNotEmpty ||
                                                      _typedLinks.isNotEmpty) &&
                                                  !_textOnlyConsent
                                              ? 19900
                                              : 500))
                                        Padding(
                                          padding: const EdgeInsets.only(
                                            right: 6,
                                          ),
                                          child: Text(
                                            '${_input.text.length}/${((_attachments.isNotEmpty || _links.isNotEmpty || _typedLinks.isNotEmpty) && !_textOnlyConsent) ? 20000 : 600}',
                                            style: Theme.of(context)
                                                .textTheme
                                                .labelSmall,
                                          ),
                                        ),
                                      IconButton.filled(
                                        key: const ValueKey('mark-submit'),
                                        tooltip: 'Envoyer la demande',
                                        onPressed:
                                            _busy ||
                                                _restoring ||
                                                _voiceCapture ||
                                                _dictating ||
                                                _result?.state == 'received' ||
                                                (_input.text.trim().isEmpty &&
                                                    _attachments.isEmpty &&
                                                    _links.isEmpty &&
                                                    _typedLinks.isEmpty)
                                            ? null
                                            : _submit,
                                        icon: _busy
                                            ? const SizedBox(
                                                width: 18,
                                                height: 18,
                                                child:
                                                    CircularProgressIndicator(
                                                      strokeWidth: 2,
                                                    ),
                                              )
                                            : const Icon(
                                                Icons.arrow_upward_rounded,
                                              ),
                                        style: IconButton.styleFrom(
                                          minimumSize: const Size(48, 48),
                                        ),
                                      ),
                                    ],
                                  ),
                                ],
                              ),
                            ),
                            if (_busy && _transferCancel != null)
                              Padding(
                                padding: const EdgeInsets.only(top: 6),
                                child: Align(
                                  alignment: Alignment.centerRight,
                                  child: _cancellingTransfer
                                      ? const Text(
                                          'Vérification de la réception…',
                                        )
                                      : TextButton.icon(
                                          onPressed: _cancelTransfer,
                                          icon: const Icon(
                                            Icons.stop_circle_outlined,
                                          ),
                                          label: const Text('Annuler l’envoi'),
                                        ),
                                ),
                              ),
                            if (_dictating) ...[
                              const SizedBox(height: 12),
                              MarkDictationCapture(
                                key: ValueKey(
                                  'dictation:${widget.runtime.session?.profileId}:$_owner',
                                ),
                                onText: _acceptDictation,
                                onPreview: _previewDictation,
                                onClose: _cancelDictation,
                              ),
                            ],
                            if (receiptId != null)
                              MarkReceiptPanel(
                                key: ValueKey('$_owner:$receiptId'),
                                inspect: () => receiptRepository.inspectReceipt(
                                  actor,
                                  receiptId,
                                ),
                                onAttach: (capture, journey) =>
                                    receiptRepository.attachReceiptItem(
                                      actor,
                                      receiptId,
                                      capture,
                                      journey,
                                    ),
                                onSaveSpaceDocument: actor is SpaceActorContext
                                    ? (capture) =>
                                          receiptRepository.saveSpaceDocument(
                                            actor,
                                            receiptId,
                                            capture,
                                          )
                                    : null,
                                onOpenSpaceDocument: actor is SpaceActorContext
                                    ? (id) => context.push(
                                        '/space/${Uri.encodeComponent(actor.space.slug)}/us/documents/${Uri.encodeComponent(id)}',
                                      )
                                    : null,
                                onOpenOwnerReference: (kind, id) {
                                  final route = switch (kind) {
                                    'journey'
                                        when actor is PersonalActorContext =>
                                      '/journeys',
                                    'dossier' => '/dossiers',
                                    'project' => '/projects',
                                    _ => null,
                                  };
                                  if (route != null) {
                                    context.push(
                                      '$route/${Uri.encodeComponent(id)}',
                                    );
                                  }
                                },
                                onLinkDossier: actor is PersonalActorContext
                                    ? (capture, journey, dossier) =>
                                          receiptRepository
                                              .linkReceiptJourneyToDossier(
                                                actor,
                                                receiptId,
                                                capture,
                                                journey,
                                                dossier,
                                              )
                                    : null,
                                onOpenJourney: (id) {
                                  if (actor is PersonalActorContext) {
                                    context.push(
                                      '/journeys/${Uri.encodeComponent(id)}',
                                    );
                                  } else if (actor is SpaceActorContext) {
                                    context.push(
                                      '/space/${Uri.encodeComponent(actor.space.slug)}/beneficiary/journeys/${Uri.encodeComponent(id)}/artifacts',
                                    );
                                  }
                                },
                                onOpenDiscovery: (family, id) {
                                  context.push(
                                    Uri(
                                      path:
                                          '/discover/items/${Uri.encodeComponent(family)}/${Uri.encodeComponent(id)}',
                                      queryParameters:
                                          actor is SpaceActorContext
                                          ? {
                                              'context': 'space',
                                              'space': actor.space.slug,
                                            }
                                          : null,
                                    ).toString(),
                                  );
                                },
                                onOpenFile: (item) =>
                                    _openReceiptFile(actor, receiptId, item),
                                onDownloadFile: Platform.isAndroid
                                    ? (item) => _openReceiptFile(
                                        actor,
                                        receiptId,
                                        item,
                                        export: true,
                                      )
                                    : null,
                                onReuseText: (text) {
                                  if (_input.text.trim().isNotEmpty &&
                                      _input.text != text) {
                                    _show(
                                      'Enregistrez ou effacez votre brouillon avant de reprendre ce texte.',
                                    );
                                  } else {
                                    _input.text = text;
                                    _inputFocus.requestFocus();
                                    unawaited(_saveDraft());
                                  }
                                },
                                onDismiss: () {
                                  unawaited(
                                    receiptRepository.dismissReceipt(actor),
                                  );
                                  setState(() {
                                    _currentReceiptId = null;
                                    if (_result?.state == 'received') {
                                      _result = null;
                                    }
                                  });
                                },
                              ),
                            if (const {
                              'offline_draft',
                              'receipt_unknown',
                            }.contains(_result?.state))
                              Padding(
                                padding: const EdgeInsets.only(top: 10),
                                child: Row(
                                  mainAxisAlignment: MainAxisAlignment.end,
                                  children: [
                                    Icon(
                                      Icons.error_outline_rounded,
                                      size: 18,
                                      color: Theme.of(context)
                                          .colorScheme
                                          .error,
                                    ),
                                    const SizedBox(width: 6),
                                    Text(
                                      _result?.state == 'receipt_unknown'
                                          ? 'À confirmer'
                                          : 'Non envoyé',
                                    ),
                                    TextButton(
                                      onPressed: _busy
                                          ? null
                                          : () => unawaited(_submit()),
                                      child: const Text('Réessayer'),
                                    ),
                                  ],
                                ),
                              ),
                            if (_result?.state == 'failed' &&
                                (_attachments.isNotEmpty || _links.isNotEmpty))
                              Padding(
                                padding: const EdgeInsets.only(top: 8),
                                child: Text(
                                  _result?.message ??
                                      'Vérifiez les pièces et réessayez.',
                                  style: Theme.of(context).textTheme.bodySmall
                                      ?.copyWith(color: scheme.error),
                                ),
                              ),
                            if (_result != null &&
                                !(_result!.state == 'failed' &&
                                    (_attachments.isNotEmpty ||
                                        _links.isNotEmpty)) &&
                                !const {
                                  'offline_draft',
                                  'receipt_unknown',
                                  'received',
                                  'local_attachments_only',
                                  'local_references_only',
                                }.contains(_result!.state)) ...[
                              const SizedBox(height: 24),
                              _MarkResultView(
                                result: _result!,
                                onChooseOption: (option) =>
                                    unawaited(_chooseOption(option)),
                                onTeamMember: (email, role) =>
                                    unawaited(_submitTeamMember(email, role)),
                                onEdit: () => _inputFocus.requestFocus(),
                                onCancel: _result!.state == 'needs_confirmation'
                                    ? _cancelConfirmation
                                    : null,
                                onConfirm:
                                    _result!.state == 'needs_confirmation' &&
                                        ((_result!.action?['code'] ==
                                                    'redeem_recognition' &&
                                                actor
                                                    is PersonalActorContext) ||
                                            (_result!.action?['code'] ==
                                                    'add_team_member' &&
                                                actor is SpaceActorContext))
                                    ? () => unawaited(_confirmAction())
                                    : null,
                                onOpenHandoff: switch (markHandoffRoute(
                                  _result!,
                                  actor,
                                )) {
                                  final String path => () => context.push(path),
                                  null => null,
                                },
                              ),
                            ],
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _MarkMediaSource extends StatelessWidget {
  const _MarkMediaSource({
    required this.icon,
    required this.label,
    required this.onTap,
  });

  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Expanded(
      child: Material(
        color: scheme.surfaceContainerLow,
        borderRadius: BorderRadius.circular(20),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: SizedBox(
            height: 106,
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(icon, size: 28),
                const SizedBox(height: 10),
                Text(
                  label,
                  textAlign: TextAlign.center,
                  maxLines: 2,
                  style: Theme.of(context).textTheme.labelMedium,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _MarkDocumentThumbnail extends StatelessWidget {
  const _MarkDocumentThumbnail({
    super.key,
    required this.filename,
    required this.onOpen,
    required this.onRemove,
  });

  final String filename;
  final VoidCallback? onOpen;
  final VoidCallback? onRemove;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final ext = p.extension(filename).replaceFirst('.', '').toUpperCase();
    final label = ext.isEmpty ? 'Fichier' : ext;
    return SizedBox(
      width: 88,
      height: 96,
      child: Stack(
        children: [
          Positioned.fill(
            bottom: 8,
            child: Material(
              color: scheme.surfaceContainerLow,
              borderRadius: BorderRadius.circular(16),
              clipBehavior: Clip.antiAlias,
              child: InkWell(
                onTap: onOpen,
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(6, 8, 6, 4),
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Icon(
                        label == 'PDF'
                            ? Icons.picture_as_pdf_outlined
                            : Icons.description_outlined,
                        size: 27,
                        color: scheme.primary,
                      ),
                      const SizedBox(height: 4),
                      Text(
                        filename,
                        textAlign: TextAlign.center,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: Theme.of(context).textTheme.labelSmall,
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
          Positioned(
            top: 0,
            right: 0,
            child: IconButton(
              tooltip: 'Retirer $filename',
              onPressed: onRemove,
              icon: const Icon(Icons.close_rounded, size: 16),
              padding: EdgeInsets.zero,
              constraints: const BoxConstraints(minWidth: 36, minHeight: 36),
            ),
          ),
        ],
      ),
    );
  }
}

/// Thumbnail reads only the active Profile's locally staged file.
/// No network request, image upload or inferred owner state is involved.
class _MarkImageThumbnail extends StatefulWidget {
  const _MarkImageThumbnail({
    super.key,
    required this.loadPath,
    required this.name,
    required this.onOpen,
    required this.onRemove,
  });

  final Future<String?> Function() loadPath;
  final String name;
  final VoidCallback? onOpen;
  final VoidCallback? onRemove;

  @override
  State<_MarkImageThumbnail> createState() => _MarkImageThumbnailState();
}

class _MarkImageThumbnailState extends State<_MarkImageThumbnail> {
  late Future<String?> _path;

  @override
  void initState() {
    super.initState();
    _path = widget.loadPath();
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return SizedBox(
      width: 92,
      height: 100,
      child: Stack(
        children: [
          Positioned(
            left: 0,
            right: 0,
            top: 0,
            bottom: 8,
            child: Material(
              color: scheme.surfaceContainerLow,
              borderRadius: BorderRadius.circular(16),
              clipBehavior: Clip.antiAlias,
              child: InkWell(
                onTap: widget.onOpen,
                child: FutureBuilder<String?>(
                  future: _path,
                  builder: (context, snapshot) {
                    final path = snapshot.data;
                    return path == null
                        ? Center(
                            child: Icon(
                              Icons.image_outlined,
                              color: scheme.onSurfaceVariant,
                            ),
                          )
                        : Image.file(
                            File(path),
                            key: ValueKey(path),
                            fit: BoxFit.cover,
                            cacheWidth: 260,
                            errorBuilder: (_, _, _) => Center(
                              child: Icon(
                                Icons.broken_image_outlined,
                                color: scheme.onSurfaceVariant,
                              ),
                            ),
                          );
                  },
                ),
              ),
            ),
          ),
          Positioned(
            top: 0,
            right: 0,
            child: IconButton(
              tooltip: 'Retirer ${widget.name}',
              onPressed: widget.onRemove,
              icon: CircleAvatar(
                radius: 13,
                backgroundColor: scheme.surface,
                child: const Icon(Icons.close_rounded, size: 16),
              ),
              padding: EdgeInsets.zero,
              constraints: const BoxConstraints(minWidth: 44, minHeight: 44),
            ),
          ),
        ],
      ),
    );
  }
}

class _MarkResultView extends StatelessWidget {
  const _MarkResultView({
    required this.result,
    required this.onChooseOption,
    required this.onTeamMember,
    required this.onEdit,
    this.onOpenHandoff,
    this.onConfirm,
    this.onCancel,
  });

  final MarkResult result;
  final ValueChanged<Map> onChooseOption;
  final void Function(String email, String role) onTeamMember;
  final VoidCallback onEdit;
  final VoidCallback? onOpenHandoff;
  final VoidCallback? onConfirm;
  final VoidCallback? onCancel;

  @override
  Widget build(BuildContext context) {
    final question = result.question;
    final action = result.action;
    final handoff = result.handoff;
    final label = switch (result.state) {
      'needs_clarification' => 'Précision nécessaire',
      'needs_confirmation' => 'Confirmation nécessaire',
      'offline_draft' => 'Brouillon local',
      'local_attachments_only' => 'Pièces conservées localement',
      'local_references_only' => 'Liens conservés localement',
      'confirmation_unknown' => 'Résultat à vérifier',
      'completed' => 'Terminé',
      'forbidden' => 'Action non autorisée',
      'unsupported' => 'Pas encore disponible',
      'unknown' => 'À préciser',
      'failed' => 'Échec',
      _ => 'Makolo',
    };

    return Semantics(
      liveRegion: true,
      label: label,
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(label, style: Theme.of(context).textTheme.titleMedium),
              if (result.message != null) ...[
                const SizedBox(height: 8),
                Text(result.message!),
              ],
              if (question?['summary'] != null &&
                  question!['summary'].toString().trim() !=
                      result.message?.trim()) ...[
                const SizedBox(height: 12),
                Text(question['summary'].toString()),
              ],
              if (question?['options'] is List)
                for (final option in question!['options'] as List)
                  if (option is Map)
                    Padding(
                      padding: const EdgeInsets.only(top: 6),
                      child: markClarificationSelection(option) == null
                          ? Text(option['label']?.toString() ?? '')
                          : MakoloActionButton(
                              label:
                                  option['label']?.toString() ??
                                  'Choisir cet élément',
                              onPressed: () => onChooseOption(option),
                              appearance: MakoloActionAppearance.secondary,
                            ),
                    ),
              if (result.needsInput &&
                  (question?['code'] ==
                          'team_member_identity_and_responsibility' ||
                      question?['code'] == 'team_member_details_invalid'))
                MarkTeamMemberClarification(onSubmit: onTeamMember),
              if (result.needsInput)
                Padding(
                  padding: const EdgeInsets.only(top: 12),
                  child: MakoloActionButton(
                    label: 'Préciser ma demande',
                    onPressed: onEdit,
                    appearance: MakoloActionAppearance.quiet,
                    icon: Icons.edit_outlined,
                  ),
                ),
              if (action?['consequence'] != null) ...[
                const SizedBox(height: 12),
                Text(action!['consequence'].toString()),
              ],
              if (onConfirm != null) ...[
                const SizedBox(height: 12),
                MakoloActionButton(
                  label: action?['code'] == 'add_team_member'
                      ? 'Confirmer l’ajout'
                      : 'Confirmer cette utilisation',
                  onPressed: onConfirm,
                  appearance: MakoloActionAppearance.primary,
                  icon: Icons.check_circle_outline,
                ),
              ],
              if (onCancel != null) ...[
                const SizedBox(height: 8),
                MakoloActionButton(
                  label: 'Annuler cette proposition',
                  onPressed: onCancel,
                  appearance: MakoloActionAppearance.quiet,
                ),
              ],
              if (onOpenHandoff != null) ...[
                const SizedBox(height: 12),
                MakoloActionButton(
                  label: switch (handoff?['surface']) {
                    'personal_create' ||
                    'space_create' ||
                    'space_create_g2' => 'Préparer la création',
                    'ongoing' =>
                      handoff?['owner'] == 'journey'
                          ? 'Voir mes démarches'
                          : 'Voir En cours',
                    'space_work' => 'Ouvrir Métier',
                    'space_published_activities' =>
                      'Voir les activités publiées',
                    'personal_activities' => 'Voir mes activités',
                    'personal_accesses' => 'Voir mes accès',
                    'projects' => 'Voir mes projets',
                    'dossiers' => 'Voir mes dossiers',
                    _ => 'Ouvrir la suite',
                  },
                  onPressed: onOpenHandoff,
                  appearance: MakoloActionAppearance.primary,
                  icon: Icons.arrow_forward_rounded,
                ),
              ] else if (handoff?['surface'] != null &&
                  result.state == 'resolved') ...[
                const SizedBox(height: 12),
                const Text(
                  'Cette destination n’est pas accessible ici pour le moment.',
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
