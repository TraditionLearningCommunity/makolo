import 'dart:async';

import 'package:flutter/material.dart';

import '../../design/action_controls.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../auth/token_store.dart';
import '../../network/api_error.dart';
import '../../platform/scanner/code_scanner.dart';

/// Secure, owner-backed Occurrence Scanner. Never stores or logs raw QR data.
/// Camera decoding is optional: manual entry remains available.
class OccurrenceScannerScreen extends StatefulWidget {
  const OccurrenceScannerScreen({
    super.key,
    required this.runtime,
    required this.occurrenceId,
    this.actorSpaceId,
    this.cameraBuilder,
  });

  final AppRuntime runtime;
  final String occurrenceId;
  final String? actorSpaceId;
  final Widget Function(ValueChanged<ScannedCode>)? cameraBuilder;

  @override
  State<OccurrenceScannerScreen> createState() =>
      _OccurrenceScannerScreenState();
}

class _OccurrenceScannerScreenState extends State<OccurrenceScannerScreen>
    with WidgetsBindingObserver {
  final TextEditingController _code = TextEditingController();
  Map<String, dynamic>? _context;
  Map<String, dynamic>? _result;
  bool _busy = false;
  bool _checking = false;
  bool _camera = false;
  bool _confirming = false;
  // A POST can commit while a page closes or the app backgrounds. The
  // nonsecret review hold lives with the authenticated runtime, not the
  // route or camera. No QR, token, owner result or history is persisted.
  static final _reviewHolds = Expando<Set<String>>();
  Set<String> get _holds => _reviewHolds[widget.runtime] ??= <String>{};
  bool get _needsReview => _holds.contains(widget.occurrenceId);
  bool _denied = false;
  String? _unavailable;
  int _epoch = 0;
  int _attempt = 0;

  bool get _actorValid {
    if (widget.runtime.isClosed || widget.runtime.session?.profileId == null) {
      return false;
    }
    final actor = widget.runtime.actorContext?.value;
    final space = widget.actorSpaceId;
    return space == null
        ? actor is! SpaceActorContext
        : actor is SpaceActorContext && actor.space.id == space;
  }

  String get _contextPath =>
      'api/v1/scanner/occurrences/${widget.occurrenceId}/context/';
  String get _controlPath =>
      'api/v1/scanner/occurrences/${widget.occurrenceId}/control/';

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    widget.runtime.actorContext?.addListener(_onActorChanged);
    unawaited(_load());
  }

  @override
  void didUpdateWidget(covariant OccurrenceScannerScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.runtime.actorContext != widget.runtime.actorContext) {
      oldWidget.runtime.actorContext?.removeListener(_onActorChanged);
      widget.runtime.actorContext?.addListener(_onActorChanged);
    }
    if (oldWidget.occurrenceId != widget.occurrenceId ||
        oldWidget.actorSpaceId != widget.actorSpaceId ||
        oldWidget.runtime != widget.runtime) {
      _onActorChanged();
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      // Resume always obtains a fresh owner check, even if an older request
      // has not completed yet.
      _epoch++;
      _checking = false;
      _code.clear();
      unawaited(_load());
    } else if (state == AppLifecycleState.paused ||
        state == AppLifecycleState.detached) {
      _epoch++;
      _code.clear();
      if (mounted) {
        setState(() {
          _camera = false;
          _context = null;
          _result = null;
          _busy = false;
          _confirming = false;
          _checking = false;
        });
      }
    }
  }

  void _onActorChanged() {
    _epoch++;
    _code.clear();
    if (!mounted) return;
    setState(() {
      _context = null;
      _result = null;
      _camera = false;
      _checking = false;
      _busy = false;
      _confirming = false;
      _denied = false;
      _unavailable = null;
    });
    if (_actorValid) unawaited(_load());
  }

  @override
  void dispose() {
    _epoch++;
    widget.runtime.actorContext?.removeListener(_onActorChanged);
    WidgetsBinding.instance.removeObserver(this);
    _code.dispose();
    super.dispose();
  }

  Future<void> _load({bool resumeAfterReview = false}) async {
    if (!_actorValid || _checking) return;
    final epoch = ++_epoch;
    setState(() {
      _checking = true;
      _denied = false;
      _unavailable = null;
      _context = null;
      _camera = false;
    });
    try {
      final api = widget.runtime.api;
      final profile = widget.runtime.session?.profileId;
      if (api == null || profile == null) {
        throw StateError('Service Scanner indisponible');
      }
      final result = (await api.get(
        _contextPath,
        expectedProfileId: profile,
      )).jsonObject();
      final payload = result['data'];
      if (payload is! Map) throw const FormatException('Contexte absent');
      final data = Map<String, dynamic>.from(payload);
      final identity = data['identity'];
      final links = data['links'];
      final space = data['space'];
      if (!mounted || epoch != _epoch || !_actorValid) return;
      if (identity is! Map ||
          identity['id']?.toString() != widget.occurrenceId ||
          (widget.actorSpaceId != null &&
              (space is! Map ||
                  space['id']?.toString() != widget.actorSpaceId))) {
        throw const FormatException('Contexte Scanner incohérent');
      }
      final next = data['next_scan'];
      if (next is Map && next['reason'] == 'occurrence_cancelled') {
        setState(() => _unavailable = 'Cette activité est annulée.');
        return;
      }
      if (links is! Map ||
          links['scan'] != '/$_controlPath' ||
          !(data['capabilities'] is List &&
              (data['capabilities'] as List).contains('scan'))) {
        throw const FormatException('Contexte Scanner incohérent');
      }
      setState(() {
        _context = data;
        // Rechecking the mandate alone says nothing about the previous POST.
        if (resumeAfterReview) {
          _holds.remove(widget.occurrenceId);
          _result = null;
        }
      });
    } on Object catch (error) {
      if (!mounted || epoch != _epoch) return;
      setState(() {
        _denied =
            error is MakoloApiError &&
            const {401, 403, 404}.contains(error.statusCode);
        _context = null;
      });
    } finally {
      if (mounted && epoch == _epoch) setState(() => _checking = false);
    }
  }

  Future<void> _offerToken(String raw, {bool fromCamera = false}) async {
    final token = raw.trim();
    if (token.isEmpty ||
        token.length > 1024 ||
        _busy ||
        _confirming ||
        _checking ||
        _needsReview ||
        !_actorValid ||
        _context == null) {
      return;
    }
    final revision = _epoch;
    final session = widget.runtime.session;
    if (session == null || session.profileId == null) return;
    setState(() {
      _confirming = !fromCamera;
      _camera = false;
    });
    // Starting the camera is the deliberate operator gesture. A manual
    // code, unlike a camera detection, still requires explicit confirmation.
    if (fromCamera) {
      await _submit(token, session);
      return;
    }
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Confirmer le contrôle'),
        content: const Text(
          'Contrôler ce justificatif maintenant ? '
          'Une acceptation peut consommer un accès individuel.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(false),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(dialogContext).pop(true),
            child: const Text('Contrôler'),
          ),
        ],
      ),
    );
    if (!mounted ||
        _epoch != revision ||
        !_actorValid ||
        !session.sameLineage(widget.runtime.session)) {
      return;
    }
    setState(() => _confirming = false);
    if (confirmed != true) return;
    await _submit(token, session);
  }

  Future<void> _submit(String token, AuthSession session) async {
    final profile = session.profileId!;
    final currentEpoch = _epoch;
    final occurrenceId = widget.occurrenceId;
    final actorSpaceId = widget.actorSpaceId;
    final contextPath = _contextPath;
    final controlPath = _controlPath;
    final holds = _holds;
    var dispatched = false;
    if (_busy ||
        _checking ||
        _needsReview ||
        _context == null ||
        !_actorValid) {
      return;
    }
    setState(() {
      _busy = true;
      _result = null;
    });
    try {
      // Reconfirm owner authority immediately before every sensitive mutation.
      final api = widget.runtime.api;
      if (api == null ||
          !session.sameLineage(await widget.runtime.tokens.readSession())) {
        throw const MakoloRequestCancelled();
      }
      final verified = (await api.get(
        contextPath,
        expectedProfileId: profile,
      )).jsonObject()['data'];
      // A context check is asynchronous. Never dispatch a previously confirmed
      // mutation after the user has switched actor, occurrence or screen.
      if (!mounted ||
          _epoch != currentEpoch ||
          !_actorValid ||
          !session.sameLineage(await widget.runtime.tokens.readSession())) {
        return;
      }
      if (!mounted || _epoch != currentEpoch || !_actorValid) return;
      if (verified is! Map ||
          (verified['identity'] is! Map ||
              (verified['identity'] as Map)['id']?.toString() !=
                  occurrenceId) ||
          (verified['capabilities'] is! List ||
              !(verified['capabilities'] as List).contains('scan')) ||
          (verified['links'] is! Map ||
              (verified['links'] as Map)['scan'] != '/$controlPath') ||
          (actorSpaceId != null &&
              (verified['space'] is! Map ||
                  (verified['space'] as Map)['id']?.toString() !=
                      actorSpaceId))) {
        throw StateError('Mandat Scanner à renouveler');
      }
      // Mark dispatch before awaiting the response. A late response from an
      // obsolete screen cannot release the review hold without an operator
      // acknowledging the result; a refreshed GET cannot release it either.
      holds.add(occurrenceId);
      dispatched = true;
      final result = (await api.postForSession(
        controlPath,
        expectedSession: session,
        body: {
          'token': token,
          'client_reference':
              'mobile-${DateTime.now().microsecondsSinceEpoch}-${++_attempt}',
        },
      )).jsonObject();
      if (!mounted || _epoch != currentEpoch || !_actorValid) return;
      if (result['accepted'] is! bool ||
          result['result'] is! String ||
          result['message'] is! String ||
          (result['accepted'] == true &&
              (result['result'] != 'accepted' ||
                  result['controlled_at'] is! String))) {
        throw const FormatException('Résultat du propriétaire incomplet');
      }
      setState(() {
        holds.remove(occurrenceId);
        _result = result;
      });
    } on Object catch (error) {
      if (!mounted || _epoch != currentEpoch) return;
      final invalidRequest =
          dispatched &&
          error is MakoloApiError &&
          const {400, 422}.contains(error.statusCode);
      final denied =
          error is MakoloApiError &&
          const {401, 403, 404}.contains(error.statusCode);
      setState(() {
        if (invalidRequest) holds.remove(occurrenceId);
        _result = {
          // Failure before dispatch is a non-attempt, not a refused QR.
          'accepted': invalidRequest ? false : null,
          'message': !dispatched
              ? 'Contrôle non envoyé. Vérifiez les autorisations et la connexion.'
              : invalidRequest
              ? 'Code refusé. Corrigez la saisie avant un nouveau contrôle.'
              : 'Contrôle non confirmé. Vérifiez le contrôle précédent avant de reprendre.',
        };
        if (denied) {
          _context = null;
          _denied = true;
        }
      });
    } finally {
      if (mounted && _epoch == currentEpoch) {
        _code.clear();
        setState(() => _busy = false);
      }
    }
  }

  Future<void> _resumeAfterReview() async {
    if (!_needsReview || _checking || _busy || !_actorValid) return;
    final epoch = _epoch;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Vérifier le contrôle précédent'),
        content: const Text(
          'Avez-vous vérifié le contrôle précédent dans le registre autorisé '
          'ou auprès du responsable compétent, sans rescanner ? '
          'Reprendre ne confirme pas son résultat.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(false),
            child: const Text('Pas encore'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(dialogContext).pop(true),
            child: const Text('Reprendre les contrôles'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted || epoch != _epoch || !_actorValid) {
      return;
    }
    await _load(resumeAfterReview: true);
  }

  void _onCameraCode(ScannedCode code) {
    if (_camera && !_busy && !_needsReview) {
      unawaited(_offerToken(code.value, fromCamera: true));
    }
  }

  @override
  Widget build(BuildContext context) {
    final data = _context;
    final occurrence = data?['occurrence'];
    final title = occurrence is Map
        ? occurrence['label']?.toString() ?? 'Contrôle d’accès'
        : 'Contrôle d’accès';
    return Scaffold(
      appBar: AppBar(
        title: const Text('Scanner'),
        actions: [
          IconButton(
            tooltip: 'Vérifier les autorisations',
            onPressed: _busy || _checking ? null : _load,
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      body: !_actorValid || _denied
          ? const Center(
              child: Text(
                'Ce Scanner n’est plus autorisé dans le contexte actif.',
              ),
            )
          : data == null
          ? Center(
              child: _checking
                  ? const CircularProgressIndicator()
                  : _unavailable != null
                  ? Text(_unavailable!)
                  : TextButton(
                      onPressed: _load,
                      child: const Text('Réessayer'),
                    ),
            )
          : ListView(
              padding: const EdgeInsets.all(20),
              children: [
                Text(title, style: Theme.of(context).textTheme.headlineSmall),
                const SizedBox(height: 8),
                const Text('Autorisation confirmée pour cette Occurrence.'),
                if (_checking || _busy) const LinearProgressIndicator(),
                const SizedBox(height: 18),
                if (_result != null)
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Row(
                        children: [
                          Icon(
                            _result!['accepted'] == true
                                ? Icons.check_circle_outline
                                : Icons.warning_amber_outlined,
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Text(
                              _result!['message']?.toString() ??
                                  'Résultat du contrôle à vérifier.',
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                const SizedBox(height: 12),
                MakoloActionButton(
                  onPressed: _busy || _checking || _confirming || _needsReview
                      ? null
                      : () => setState(() => _camera = !_camera),
                  icon: _camera ? Icons.close : Icons.qr_code_scanner_rounded,
                  label: _camera ? 'Fermer la caméra' : 'Scanner un QR',
                  appearance: MakoloActionAppearance.primary,
                  phase: _busy || _confirming
                      ? MakoloActionPhase.processing
                      : _needsReview
                      ? MakoloActionPhase.failed
                      : _checking
                      ? MakoloActionPhase.unavailable
                      : MakoloActionPhase.available,
                ),
                if (_camera) ...[
                  const Text(
                    'Le code lu déclenche le contrôle. Une acceptation peut consommer un accès individuel.',
                  ),
                  const SizedBox(height: 12),
                  SizedBox(
                    height: 280,
                    child:
                        widget.cameraBuilder?.call(_onCameraCode) ??
                        MakoloCodeScanner(onCode: _onCameraCode),
                  ),
                ],
                const SizedBox(height: 20),
                TextField(
                  controller: _code,
                  enabled: !_busy && !_checking && !_needsReview,
                  decoration: const InputDecoration(
                    labelText: 'Saisie manuelle du justificatif',
                    hintText: 'Code de contrôle',
                    border: OutlineInputBorder(),
                  ),
                  maxLines: 1,
                  autocorrect: false,
                  enableSuggestions: false,
                  obscureText: true,
                ),
                const SizedBox(height: 12),
                MakoloActionButton(
                  onPressed: _busy || _checking || _confirming || _needsReview
                      ? null
                      : () => _offerToken(_code.text),
                  label: 'Contrôler ce code',
                  icon: Icons.verified_outlined,
                  phase: _busy || _confirming
                      ? MakoloActionPhase.processing
                      : _needsReview
                      ? MakoloActionPhase.failed
                      : _checking
                      ? MakoloActionPhase.unavailable
                      : MakoloActionPhase.available,
                ),
                if (_needsReview && !_busy) ...[
                  const SizedBox(height: 8),
                  const Text(
                    'Résultat non confirmé. Consultez les contrôles existants '
                    'avant de reprendre. Un nouveau scan ne confirme pas la tentative précédente.',
                  ),
                  MakoloActionButton(
                    label: 'Contrôle précédent vérifié : reprendre',
                    icon: Icons.refresh_rounded,
                    onPressed: _checking || _busy ? null : _resumeAfterReview,
                  ),
                ],
                const SizedBox(height: 16),
                const Text(
                  'Le code n’est pas conservé sur cet écran. '
                  'Un contrôle déjà accepté peut refuser un nouveau passage.',
                ),
              ],
            ),
    );
  }
}
