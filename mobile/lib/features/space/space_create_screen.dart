import 'dart:async';

import 'package:flutter/material.dart';

import '../../design/action_controls.dart';

import 'package:go_router/go_router.dart';

import '../../app/runtime/app_runtime.dart';
import '../../app/runtime/actor_context.dart';
import '../../design/makolo_theme.dart';
import '../../network/api_error.dart';

/// Native creation through the canonical Organizations owner contract.
class SpaceCreateScreen extends StatelessWidget {
  const SpaceCreateScreen({super.key, required this.runtime});

  final AppRuntime runtime;

  @override
  Widget build(BuildContext context) =>
      _SpaceCreateForm(key: ObjectKey(runtime), runtime: runtime);
}

class _SpaceCreateForm extends StatefulWidget {
  const _SpaceCreateForm({super.key, required this.runtime});
  final AppRuntime runtime;

  @override
  State<_SpaceCreateForm> createState() => _SpaceCreateScreenState();
}

class _SpaceCreateScreenState extends State<_SpaceCreateForm> {
  static const _draftOwner = 'Organizations';
  static const _draftKind = 'space.creation';
  static const _draftResourceId = 'new';
  static const _draftId = 'space:create';
  Timer? _autosave;
  Future<void> _draftTail = Future<void>.value();
  bool _restoring = true;
  bool _contextInvalid = false;
  bool _dirty = false;
  late final AppRuntime _runtime = widget.runtime;
  int _actorRevision = 0;

  final _form = GlobalKey<FormState>();
  final _name = TextEditingController();
  bool _publicProfile = true;
  bool _saving = false;
  bool _created = false;
  bool _creationAttempted = false;
  SpaceActorIdentity? _createdIdentity;
  String? _error;

  @override
  void initState() {
    super.initState();
    _name.addListener(_scheduleDraft);
    _runtime.actorContext?.addListener(_actorChanged);
    unawaited(_restoreDraft());
  }

  void _actorChanged() => _actorRevision++;

  Future<bool> _currentSession() async {
    final session = _runtime.session;
    if (!mounted ||
        _runtime.isClosed ||
        session == null ||
        session.profileId == null) {
      return false;
    }
    try {
      return session.sameLineage(await _runtime.tokens.readSession()) &&
          mounted &&
          !_runtime.isClosed;
    } on Object {
      return false;
    }
  }

  Future<void> _restoreDraft() async {
    try {
      final draft = await _runtime.drafts?.read(
        owner: _draftOwner,
        resourceKind: _draftKind,
        resourceId: _draftResourceId,
      );
      if (!await _currentSession()) {
        if (mounted) {
          setState(() {
            _restoring = false;
            _contextInvalid = true;
            _error = 'Le compte a changé. Rouvrez ce formulaire.';
          });
        }
        return;
      }
      final payload = draft?.payload;
      final state = payload?['submission_state'];
      final savedName = payload?['name'];
      final savedPublic = payload?['public_profile'];
      final spaceId = payload?['created_space_id'];
      final spaceSlug = payload?['created_space_slug'];
      final identity =
          spaceId is String &&
              spaceId.isNotEmpty &&
              spaceSlug is String &&
              spaceSlug.isNotEmpty
          ? SpaceActorIdentity(id: spaceId, slug: spaceSlug)
          : null;
      setState(() {
        if (savedName is String) _name.text = savedName;
        if (savedPublic is bool) _publicProfile = savedPublic;
        _creationAttempted =
            state == 'verification_required' || state == 'created_unverified';
        _created = state == 'created_unverified' && identity != null;
        _createdIdentity = identity;
        if (_creationAttempted) {
          _error = _created
              ? 'La création précédente a répondu. Vérifiez votre accès '
                    'avant de continuer.'
              : 'Une demande précédente est incertaine. Vérifiez vos '
                    'Espaces avant toute nouvelle création.';
        }
        _restoring = false;
      });
    } on Object {
      if (mounted) {
        setState(() {
          _restoring = false;
          _error = 'Brouillon local indisponible : réessayez avant de créer.';
        });
      }
    }
  }

  void _scheduleDraft() {
    if (_restoring || _contextInvalid || _creationAttempted || _saving) return;
    _dirty = true;
    _autosave?.cancel();
    _autosave = Timer(const Duration(milliseconds: 350), () {
      _dirty = false;
      unawaited(
        _saveDraft(state: 'editing').catchError((Object _) {
          if (mounted) _dirty = true;
        }),
      );
    });
  }

  /// Serializes local writes so an older autosave cannot overwrite the
  /// durable "request may already have reached the owner" state.
  Future<void> _saveDraft({
    required String state,
    SpaceActorIdentity? created,
    String? formName,
    bool? formPublic,
  }) {
    final repository = _runtime.drafts;
    if (repository == null) {
      return Future<void>.error(
        StateError('Personal local draft store is unavailable'),
      );
    }
    final name = formName ?? _name.text.trim();
    final publicProfile = formPublic ?? _publicProfile;
    final update = _draftTail.then(
      (_) => repository.saveLocal(
        draftId: _draftId,
        owner: _draftOwner,
        resourceKind: _draftKind,
        resourceId: _draftResourceId,
        payload: <String, dynamic>{
          'name': name,
          'public_profile': publicProfile,
          'submission_state': state,
          if (created != null) 'created_space_id': created.id,
          if (created != null) 'created_space_slug': created.slug,
        },
      ),
    );
    _draftTail = update.then<void>(
      (_) {},
      onError: (Object _, StackTrace _) {},
    );
    return update;
  }

  Future<void> _deleteDraft() async {
    _autosave?.cancel();
    await _draftTail;
    if (!await _currentSession()) return;
    await _runtime.drafts?.delete(
      owner: _draftOwner,
      resourceKind: _draftKind,
      resourceId: _draftResourceId,
    );
  }

  @override
  void dispose() {
    _autosave?.cancel();
    if (_dirty &&
        !_creationAttempted &&
        !_created &&
        !_restoring &&
        !_contextInvalid) {
      unawaited(_saveDraft(state: 'editing').catchError((Object _) {}));
    }
    _runtime.actorContext?.removeListener(_actorChanged);
    _name.removeListener(_scheduleDraft);
    _name.dispose();
    super.dispose();
  }

  Future<void> _create() async {
    if (_saving ||
        _contextInvalid ||
        _restoring ||
        _creationAttempted ||
        !_form.currentState!.validate()) {
      return;
    }
    final repository = _runtime.space;
    final actor = _runtime.actorContext;
    final session = _runtime.session;
    if (repository?.sync == null || actor == null || session == null) {
      try {
        await _saveDraft(state: 'editing');
      } on Object {
        // A missing local store is reported separately from connectivity.
      }
      if (mounted) {
        setState(
          () => _error =
              'Brouillon conservé sur cet appareil lorsque le '
              'stockage est disponible. La création nécessite le réseau.',
        );
      }
      return;
    }
    final formName = _name.text.trim();
    final formPublic = _publicProfile;
    final actorRevision = _actorRevision;
    _autosave?.cancel();
    setState(() {
      _saving = true;
      _creationAttempted = true;
      _error = null;
    });
    var requestStarted = false;
    try {
      // Persist BEFORE the first POST: after an ambiguous response, never
      // silently send another Space creation on a cold restart.
      await _saveDraft(
        state: 'verification_required',
        formName: formName,
        formPublic: formPublic,
      );
      if (!await _currentSession()) {
        if (mounted) {
          setState(() {
            _contextInvalid = true;
            _error = 'Le compte a changé. Rouvrez ce formulaire.';
          });
        }
        return; // Preserve the durable pending state.
      }
      if (actorRevision != _actorRevision) {
        await _saveDraft(
          state: 'editing',
          formName: formName,
          formPublic: formPublic,
        );
        if (mounted) {
          setState(() {
            _creationAttempted = false;
            _error = 'Le contexte a changé. La demande n’a pas été envoyée.';
          });
        }
        return;
      }
      requestStarted = true;
      final identity = await repository!.createSpace(
        name: formName,
        publicProfile: formPublic,
        expectedSession: session,
      );
      // A discarded form must not overwrite a subsequently reopened draft.
      // Its durable pending marker remains available to the original owner.
      if (!await _currentSession() || actorRevision != _actorRevision) {
        if (mounted) {
          setState(
            () => _error =
                'Contexte modifié. Vérifiez vos Espaces avant de reprendre.',
          );
        }
        return;
      }
      _createdIdentity = identity;
      if (mounted) setState(() => _created = true);
      await _saveDraft(
        state: 'created_unverified',
        created: identity,
        formName: formName,
        formPublic: formPublic,
      );
      // A POST response is not authority. Only the owner inventory and
      // workspace can confirm access to the newly created Space.
      await _verifyCreatedSpace(identity, actorRevision);
      try {
        await _deleteDraft();
      } on Object {
        // Verified authority is not undone by local draft cleanup failure.
      }
      if (await _currentSession() &&
          mounted &&
          actor.value == SpaceActorContext(space: identity)) {
        context.go('/space/now');
      }
    } on MakoloApiError catch (error) {
      final denied =
          !_created &&
          const {400, 401, 403, 404, 422}.contains(error.statusCode);
      if (denied &&
          await _currentSession() &&
          actorRevision == _actorRevision) {
        _creationAttempted = false;
        try {
          await _saveDraft(
            state: 'editing',
            formName: formName,
            formPublic: formPublic,
          );
        } on Object {
          // Preserve the error state and never claim the draft was saved.
        }
      }
      if (await _currentSession() && mounted) {
        setState(() {
          _error = _created
              ? 'Espace créé, accès à vérifier. Utilisez « Vérifier mon accès ».'
              : _creationAttempted
              ? 'Réponse incertaine : vérifiez vos Espaces avant toute '
                    'nouvelle demande de création.'
              : 'La création a été refusée. Vérifiez les informations saisies.';
        });
      }
    } on Object {
      if (!requestStarted) _creationAttempted = false;
      if (mounted) {
        setState(() {
          _error = !requestStarted
              ? 'Impossible d’enregistrer le brouillon local. '
                    'La demande de création n’a pas été envoyée.'
              : _created
              ? 'Espace créé, accès à vérifier. Utilisez « Vérifier mon accès ».'
              : 'Réponse incertaine : vérifiez vos Espaces avant '
                    'de créer à nouveau.';
        });
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _unlockAfterManualVerification() async {
    if (_saving || _contextInvalid || !_creationAttempted || _created) return;
    final actorRevision = _actorRevision;
    final proceed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Reprendre le brouillon ?'),
        content: const Text(
          'Consultez d’abord vos Espaces. Une demande précédente a pu '
          'aboutir malgré l’absence de réponse. En réessayant, vous '
          'pourriez créer un doublon. Confirmez seulement après avoir '
          'effectué cette vérification.',
        ),
        actions: [
          MakoloActionButton(
            label: 'Annuler',
            onPressed: () => Navigator.of(context).pop(false),
            appearance: MakoloActionAppearance.quiet,
          ),
          MakoloActionButton(
            label: 'J’ai vérifié mes Espaces',
            onPressed: () => Navigator.of(context).pop(true),
            appearance: MakoloActionAppearance.primary,
          ),
        ],
      ),
    );
    if (proceed != true ||
        !await _currentSession() ||
        !mounted ||
        actorRevision != _actorRevision) {
      return;
    }
    try {
      await _saveDraft(state: 'editing');
      if (await _currentSession() &&
          mounted &&
          actorRevision == _actorRevision) {
        setState(() {
          _creationAttempted = false;
          _error = null;
        });
      }
    } on Object {
      if (mounted) {
        setState(
          () => _error = 'La préparation locale n’a pas pu être réouverte.',
        );
      }
    }
  }

  Future<void> _verifyCreatedSpace(
    SpaceActorIdentity identity,
    int actorRevision,
  ) async {
    final repository = _runtime.space!;
    final actor = _runtime.actorContext!;
    Future<void> check() async {
      if (!await _currentSession() ||
          actorRevision != _actorRevision ||
          repository.sync?.isActive != true ||
          repository.profileId != _runtime.session?.profileId) {
        throw StateError('Contexte de création modifié.');
      }
    }

    await check();
    await repository.refreshInventory();
    await check();
    final state = await repository.readSource(repository.inventorySource());
    if (state.lastSuccessAt == null ||
        state.invalidated ||
        state.lastErrorCode != null) {
      throw StateError('Inventaire non vérifié.');
    }
    final authorized = (await repository.readInventory()).any(
      (space) =>
          space.identity.id == identity.id &&
          space.identity.slug == identity.slug,
    );
    if (!authorized) {
      throw StateError('L’accès à cet Espace doit être vérifié.');
    }
    await check();
    await repository.refreshWorkspace(identity);
    await check();
    final verified = await repository.readSource(
      repository.workspaceSource(identity),
    );
    if (verified.lastSuccessAt == null ||
        verified.invalidated ||
        verified.lastErrorCode != null) {
      throw StateError('Autorité non vérifiée.');
    }
    await check();
    await actor.selectSpace(identity);
    if (!await _currentSession() ||
        actor.value != SpaceActorContext(space: identity)) {
      throw StateError('Le contexte a changé pendant la sélection.');
    }
  }

  Future<void> _retryVerification() async {
    if (_saving) return;
    final identity = _createdIdentity;
    if (identity == null || !await _currentSession() || !mounted || _saving) {
      return;
    }
    final revision = _actorRevision;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await _verifyCreatedSpace(identity, revision);
      try {
        await _deleteDraft();
      } on Object {
        // Access was already verified by the canonical owner.
      }
      if (await _currentSession() &&
          mounted &&
          _runtime.actorContext?.value == SpaceActorContext(space: identity)) {
        context.go('/space/now');
      }
    } on Object {
      if (mounted) {
        setState(
          () => _error = 'La vérification reste indisponible. Aucun accès n’a été accordé.',
        );
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final primary = MakoloActionButton(
      label: _saving ? 'Création…' : 'Créer cet Espace',
      onPressed: _contextInvalid || _saving || _restoring || _creationAttempted
          ? null
          : _create,
      appearance: MakoloActionAppearance.primary,
    );
    return Scaffold(
      appBar: AppBar(title: const Text('Créer un Espace')),
      body: SafeArea(
        child: Form(
          key: _form,
          child: LayoutBuilder(
            builder: (context, constraints) {
              final fixedAction =
                  constraints.maxHeight >=
                      MediaQuery.textScalerOf(context).scale(125) + 48 &&
                  !_creationAttempted &&
                  !_created;
              final fields = ListView(
                padding: const EdgeInsets.all(MakoloSpacing.inner),
                children: [
                  Text(
                    'Créez l’Espace de votre entreprise, association, école ou collectif.',
                    style: Theme.of(context).textTheme.bodyMedium,
                  ),
                  const SizedBox(height: MakoloSpacing.lg),
                  TextFormField(
                    enabled:
                        !_contextInvalid &&
                        !_restoring &&
                        !_saving &&
                        !_creationAttempted,
                    controller: _name,
                    maxLength: 180,
                    textCapitalization: TextCapitalization.words,
                    decoration: const InputDecoration(
                      labelText: 'Nom de l’Espace',
                    ),
                    validator: (value) => value == null || value.trim().isEmpty
                        ? 'Indiquez un nom.'
                        : null,
                  ),
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    value: _publicProfile,
                    onChanged:
                        _contextInvalid ||
                            _restoring ||
                            _saving ||
                            _created ||
                            _creationAttempted
                        ? null
                        : (value) {
                            setState(() => _publicProfile = value);
                            _scheduleDraft();
                          },
                    title: const Text('Présentation publique'),
                    subtitle: Text(
                      _publicProfile
                          ? 'La présentation de cet Espace est visible par tous. '
                                'Les informations privées des membres ne sont pas '
                                'publiées.'
                          : 'La présentation de cet Espace n’est pas publique.',
                    ),
                  ),
                  if (!_restoring)
                    const Padding(
                      padding: EdgeInsets.only(top: MakoloSpacing.sm),
                      child: Text(
                        'Votre préparation reste sur cet appareil. '
                        'La création effective exige une réponse du propriétaire.',
                      ),
                    ),
                  if (_error != null)
                    Padding(
                      padding: const EdgeInsets.symmetric(
                        vertical: MakoloSpacing.md,
                      ),
                      child: Text(
                        _error!,
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.error,
                        ),
                      ),
                    ),
                  const SizedBox(height: MakoloSpacing.lg),
                  if (!fixedAction) primary,
                  if (_creationAttempted && !_created) ...[
                    MakoloActionButton(
                      label: 'Consulter mes Espaces depuis Moi',
                      onPressed: () => context.go('/me'),
                      appearance: MakoloActionAppearance.quiet,
                    ),
                    MakoloActionButton(
                      label: 'Après vérification, reprendre le brouillon',
                      onPressed: _saving
                          ? null
                          : _unlockAfterManualVerification,
                      appearance: MakoloActionAppearance.secondary,
                    ),
                  ],
                  if (_created) ...[
                    MakoloActionButton(
                      label: 'Vérifier mon accès',
                      onPressed: _saving ? null : _retryVerification,
                      appearance: MakoloActionAppearance.secondary,
                    ),
                    MakoloActionButton(
                      label: 'Revenir à Moi',
                      onPressed: () => context.go('/me'),
                      appearance: MakoloActionAppearance.quiet,
                    ),
                  ],
                ],
              );
              if (!fixedAction) return fields;
              return Column(
                children: [
                  Expanded(child: fields),
                  Padding(
                    padding: const EdgeInsets.fromLTRB(
                      MakoloSpacing.inner,
                      0,
                      MakoloSpacing.inner,
                      MakoloSpacing.inner,
                    ),
                    child: SizedBox(width: double.infinity, child: primary),
                  ),
                ],
              );
            },
          ),
        ),
      ),
    );
  }
}
