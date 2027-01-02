import 'dart:async';

import 'package:flutter/material.dart';

import '../../design/action_controls.dart';

import 'package:go_router/go_router.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../design/makolo_theme.dart';
import '../../presentation/contracts/space_presentation.dart';

/// G1 creation uses Activity's server owner, not an offline/local new model.
/// Once sent, an ambiguous network result must not silently issue a duplicate.
class SpaceWorkCreateActivityScreen extends StatefulWidget {
  const SpaceWorkCreateActivityScreen({
    super.key,
    required this.runtime,
    required this.actor,
    required this.isCommunity,
    this.archetype,
    this.activityId,
  });

  final AppRuntime runtime;
  final SpaceActorContext actor;
  final bool isCommunity;
  final String? activityId;

  /// Only affects the visible grammar; the server rechecks the Space owner.
  final String? archetype;

  @override
  State<SpaceWorkCreateActivityScreen> createState() =>
      _SpaceWorkCreateActivityScreenState();
}

class _SpaceWorkCreateActivityScreenState
    extends State<SpaceWorkCreateActivityScreen> {
  final _form = GlobalKey<FormState>();
  final _title = TextEditingController();
  final _shortDescription = TextEditingController();
  final _description = TextEditingController();
  String _visibility = 'private';
  String? _serviceKind;
  bool _sending = false;
  bool _attempted = false;
  bool _confirmed = false;
  String? _error;
  String? _revision;
  String? _ownerStatus;
  String? _ownerArchetype;
  Map<String, String>? _savedDraft;
  bool _ownerLoaded = false;
  bool _ownerEditable = false;
  bool _unconfirmedOwnerAction = false;
  bool _invalidated = false;
  int _epoch = 0;
  String? _profileId;
  bool get _editing => widget.activityId != null;
  bool get _actorValid =>
      !_invalidated &&
      widget.runtime.actorContext?.value == widget.actor &&
      (!_editing || widget.runtime.session?.profileId == _profileId);
  bool get _dirty =>
      _savedDraft != null &&
      _draftFields.entries.any(
        (entry) => _savedDraft![entry.key] != entry.value,
      );
  bool get _canEdit =>
      _ownerLoaded &&
      _ownerEditable &&
      _ownerStatus == 'draft' &&
      !_unconfirmedOwnerAction;
  Map<String, String> get _draftFields => {
    'title': _title.text.trim(),
    'short_description': _shortDescription.text.trim(),
    'description': _description.text.trim(),
    'visibility': _visibility,
  };
  String _draftPath({bool publish = false}) => Uri(
    path:
        'api/v1/organizations/workspaces/${Uri.encodeComponent(widget.actor.space.slug)}'
        '/work/activities/${Uri.encodeComponent(widget.activityId!)}/draft/${publish ? 'publish/' : ''}',
    queryParameters: {'responsibility': widget.actor.perspective.id ?? 'all'},
  ).toString();

  @override
  void initState() {
    super.initState();
    if (_editing) {
      _profileId = widget.runtime.session?.profileId;
      widget.runtime.actorContext?.addListener(_onActorChange);
      unawaited(_readDraft());
    }
  }

  void _onActorChange() {
    if (!_editing || _actorValid || !mounted) return;
    _invalidateDraft();
  }

  void _invalidateDraft() {
    if (!mounted || _invalidated) return;
    ++_epoch;
    setState(() {
      _invalidated = true;
      _savedDraft = null;
      _ownerLoaded = false;
      _ownerEditable = false;
      _revision = null;
      _title.clear();
      _shortDescription.clear();
      _description.clear();
      _visibility = 'private';
      _ownerStatus = null;
      _ownerArchetype = null;
      _sending = false;
      _error = null;
    });
  }

  Future<bool> _sameSession() async {
    final session = widget.runtime.session;
    final valid =
        session != null &&
        session.sameLineage(await widget.runtime.tokens.readSession()) &&
        _actorValid;
    if (!valid) _invalidateDraft();
    return valid;
  }

  void _acceptDraft(Map<String, dynamic> data) {
    final space = spaceMap(data['space']);
    final activity = spaceMap(data['activity']);
    final status = spaceText(activity?['status']);
    final revision = spaceText(activity?['revision']);
    final archetype = spaceText(data['archetype']);
    if (space?['id'] != widget.actor.space.id ||
        space?['slug'] != widget.actor.space.slug ||
        activity?['id'] != widget.activityId ||
        !const [
          'generic',
          'community',
          'creative',
          'media',
          'commerce',
          'education',
        ].contains(archetype) ||
        revision == null ||
        (status != 'draft' && status != 'published')) {
      throw const FormatException('Propriétaire indisponible');
    }
    final visibility = spaceText(activity?['visibility']);
    if (!const ['private', 'unlisted', 'public'].contains(visibility)) {
      throw const FormatException('Visibilité indisponible');
    }
    _title.text = spaceText(activity?['title']) ?? '';
    _shortDescription.text = spaceText(activity?['short_description']) ?? '';
    _description.text = spaceText(activity?['description']) ?? '';
    _visibility = visibility!;
    _ownerStatus = status;
    _ownerEditable = activity?['editable'] == true;
    _ownerArchetype = archetype;
    _revision = revision;
    _savedDraft = Map.of(_draftFields);
    _ownerLoaded = true;
    _unconfirmedOwnerAction = false;
  }

  Future<void> _readDraft() async {
    if (!_actorValid || _sending) return;
    final epoch = ++_epoch;
    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      final api = widget.runtime.api;
      if (api == null || !await _sameSession()) {
        throw StateError('Connexion absente');
      }
      final response = await api.get(
        _draftPath(),
        expectedProfileId: _profileId,
      );
      if (!mounted ||
          !_actorValid ||
          epoch != _epoch ||
          !await _sameSession()) {
        return;
      }
      if (response.statusCode != 200) {
        throw StateError('Brouillon indisponible');
      }
      setState(() => _acceptDraft(response.jsonObject()));
    } catch (_) {
      if (mounted && _actorValid && epoch == _epoch) {
        setState(() {
          _ownerLoaded = false;
          _ownerEditable = false;
          _savedDraft = null;
          _revision = null;
          _title.clear();
          _shortDescription.clear();
          _description.clear();
          _error = 'Impossible de vérifier cette activité.';
        });
      }
    } finally {
      if (mounted && epoch == _epoch) setState(() => _sending = false);
    }
  }

  Future<void> _saveDraft() async {
    if (!_canEdit ||
        _sending ||
        !_actorValid ||
        !_form.currentState!.validate()) {
      return;
    }
    await _mutateDraft(publish: false);
  }

  Future<void> _confirmPublish() async {
    if (!_canEdit || _sending || _dirty || !_actorValid) return;
    final revision = _revision;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Publier cette activité ?'),
        content: Text(
          'Visibilité : ${_visibility == 'public'
              ? 'publique'
              : _visibility == 'unlisted'
              ? 'non répertoriée'
              : 'privée'}. '
          'Les dates et les offres ne seront pas automatiquement disponibles.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Revenir'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, true),
            child: const Text('Publier'),
          ),
        ],
      ),
    );
    if (confirmed == true &&
        mounted &&
        _actorValid &&
        _revision == revision &&
        !_dirty) {
      await _mutateDraft(publish: true);
    }
  }

  Future<void> _mutateDraft({required bool publish}) async {
    if (!_canEdit || !_actorValid || _sending || _revision == null) return;
    final epoch = ++_epoch;
    final revision = _revision!;
    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      final api = widget.runtime.api;
      final session = widget.runtime.session;
      if (api == null || session == null || !await _sameSession()) {
        throw StateError('Connexion absente');
      }
      final response = publish
          ? await api.postForSession(
              _draftPath(publish: true),
              expectedSession: session,
              body: {'revision': revision, 'confirm': true},
            )
          : await api.patch(
              _draftPath(),
              expectedProfileId: _profileId,
              expectedSession: session,
              body: {..._draftFields, 'revision': revision},
            );
      if (!mounted ||
          !_actorValid ||
          epoch != _epoch ||
          !await _sameSession()) {
        return;
      }
      if (response.statusCode != 200) throw StateError('Résultat incertain');
      final data = response.jsonObject();
      final returned = spaceMap(data['activity']);
      if (returned?['status'] != (publish ? 'published' : 'draft')) {
        throw StateError('Résultat incertain');
      }
      setState(() => _acceptDraft(data));
      final repo = widget.runtime.space;
      if (repo != null) {
        try {
          await repo.refreshWork(widget.actor.space, widget.actor.perspective);
        } catch (_) {
          if (mounted && _actorValid && epoch == _epoch) {
            setState(
              () => _error =
                  'Activité enregistrée. Actualisation de Métier indisponible.',
            );
          }
        }
      }
    } catch (_) {
      if (mounted && _actorValid && epoch == _epoch) {
        setState(() {
          _unconfirmedOwnerAction = true;
          _error = 'Résultat non confirmé. Relisez la version enregistrée avant toute nouvelle action.';
        });
      }
    } finally {
      if (mounted && epoch == _epoch) setState(() => _sending = false);
    }
  }

  String get _archetype =>
      _ownerArchetype ??
      widget.archetype ??
      (widget.isCommunity ? 'community' : 'generic');

  bool get _isService => _archetype == 'service_provider';
  bool get _isG2 => _archetype == 'education' || _isService;

  String get _subject => switch (_archetype) {
    'community' => 'initiative',
    'education' => 'programme',
    'service_provider' => 'prestation',
    'creative' => 'création',
    'media' => 'production',
    'commerce' => 'activité commerciale',
    _ => 'activité',
  };

  void _returnToOwner() {
    if (context.canPop()) {
      context.pop();
      return;
    }
    final route = spaceWorkOwnerRoute(
      slug: widget.actor.space.slug,
      kind: 'activity',
      id: widget.activityId!,
      section: 'activities',
    );
    context.go(route ?? '/space/work');
  }

  @override
  void dispose() {
    ++_epoch;
    if (_editing) widget.runtime.actorContext?.removeListener(_onActorChange);
    _title.dispose();
    _shortDescription.dispose();
    _description.dispose();
    super.dispose();
  }

  Future<void> _create() async {
    if (_sending ||
        _attempted ||
        !_actorValid ||
        !_form.currentState!.validate()) {
      return;
    }
    setState(() {
      _sending = true;
      _attempted = true;
      _error = null;
    });
    try {
      final api = widget.runtime.api;
      if (api == null) throw StateError('Connexion absente');
      final slug = Uri.encodeComponent(widget.actor.space.slug);
      final response = await api.post(
        _isG2
            ? 'api/v1/organizations/workspaces/$slug/work/g2/create/'
            : 'api/v1/organizations/workspaces/$slug/work/activities/',
        body: {
          'title': _title.text.trim(),
          'short_description': _shortDescription.text.trim(),
          'description': _description.text.trim(),
          'visibility': _visibility,
          if (_isService) 'service_kind': _serviceKind,
        },
      );
      if (response.statusCode != 201) {
        throw StateError('Création non confirmée');
      }
      final data = response.jsonObject();
      final space = data['space'];
      final activity = data['activity'];
      if (space is! Map ||
          activity is! Map ||
          space['id'] != widget.actor.space.id ||
          space['slug'] != widget.actor.space.slug ||
          activity['id'] is! String ||
          activity['status'] != 'draft' ||
          (_isService && data['service'] is! Map) ||
          (_archetype == 'education' && data['service'] != null)) {
        throw const FormatException('Réponse propriétaire incohérente');
      }
      if (!mounted || !_actorValid) return;
      setState(() => _confirmed = true);
      await _refreshOwnerWork();
      if (mounted && _actorValid) {
        final commerceRoute = data['archetype'] == 'commerce'
            ? spaceWorkOwnerRoute(
                slug: widget.actor.space.slug,
                kind: 'activity',
                id: activity['id'] as String,
                section: 'preparation',
              )
            : null;
        context.go(commerceRoute ?? '/space/work');
      }
    } on Object {
      if (mounted && _actorValid) {
        setState(() {
          _error = _confirmed
              ? 'Brouillon créé. Impossible d’actualiser Métier. '
                    'Vérifiez la liste avant de créer à nouveau.'
              : 'La création n’a pas été confirmée. Vérifiez le travail '
                    'de cet Espace avant toute nouvelle tentative, '
                    'pour éviter un doublon.';
        });
      }
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _refreshOwnerWork() async {
    if (!_actorValid) return;
    final repository = widget.runtime.space;
    if (repository == null) throw StateError('Dépôt local absent');
    await repository.refreshWork(widget.actor.space, widget.actor.perspective);
  }

  Future<void> _verifyWithoutCreating() async {
    if (_sending || !_actorValid) return;
    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      await _refreshOwnerWork();
      if (mounted && _actorValid) context.go('/space/work');
    } on Object {
      if (mounted && _actorValid) {
        setState(() {
          _error =
              'Impossible d’actualiser Métier. '
              'Aucun nouveau brouillon n’a été créé.';
        });
      }
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final label = _editing
        ? (_subject == 'création' || _subject == 'production'
              ? 'Préparer la $_subject'
              : 'Préparer l’$_subject')
        : _archetype == 'commerce'
        ? 'Préparer une activité commerciale'
        : 'Nouveau${_subject == 'programme' ? '' : 'lle'} $_subject';
    return Scaffold(
      appBar: AppBar(title: Text(label)),
      body: !_actorValid
          ? const Center(child: Text('Sélectionnez votre Espace autorisé.'))
          : _editing && (!_ownerLoaded || _ownerStatus == 'published')
          ? Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  if (_sending) const CircularProgressIndicator(),
                  if (_ownerLoaded && _ownerStatus == 'published')
                    const Text('Activité publiée.'),
                  if (_error != null) Text(_error!),
                  if (!_sending && !_ownerLoaded)
                    TextButton(
                      onPressed: _readDraft,
                      child: const Text('Relire l’activité'),
                    ),
                  TextButton(
                    onPressed: _sending ? null : _returnToOwner,
                    child: const Text('Retour à l’activité'),
                  ),
                ],
              ),
            )
          : SafeArea(
              child: Form(
                key: _form,
                onChanged: _editing ? () => setState(() {}) : null,
                child: ListView(
                  padding: const EdgeInsets.all(MakoloSpacing.lg),
                  children: [
                    Text(
                      label,
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                    const SizedBox(height: MakoloSpacing.sm),
                    Text(
                      _editing
                          ? 'Modifiez le brouillon et enregistrez les changements avant de publier.'
                          : _archetype == 'commerce'
                          ? 'Préparez ce que vous souhaitez proposer. Les offres et leurs conditions seront ajoutées par les responsables autorisés.'
                          : 'Un brouillon sera créé pour cet Espace uniquement '
                                'si vos droits et ses capacités le permettent encore.',
                    ),
                    const SizedBox(height: MakoloSpacing.lg),
                    TextFormField(
                      controller: _title,
                      enabled: _editing ? _canEdit && !_sending : !_attempted,
                      maxLength: 220,
                      textCapitalization: TextCapitalization.sentences,
                      decoration: InputDecoration(
                        labelText: 'Nom de l’$_subject',
                      ),
                      validator: (value) => (value?.trim().isEmpty ?? true)
                          ? 'Indiquez un nom.'
                          : null,
                    ),
                    const SizedBox(height: MakoloSpacing.md),
                    TextFormField(
                      controller: _shortDescription,
                      enabled: _editing ? _canEdit && !_sending : !_attempted,
                      maxLength: 320,
                      maxLines: 2,
                      decoration: const InputDecoration(
                        labelText: 'En quelques mots',
                      ),
                    ),
                    const SizedBox(height: MakoloSpacing.md),
                    TextFormField(
                      controller: _description,
                      enabled: _editing ? _canEdit && !_sending : !_attempted,
                      minLines: 3,
                      maxLines: 6,
                      decoration: const InputDecoration(
                        labelText: 'Description (facultative)',
                      ),
                    ),
                    if (_isService) ...[
                      const SizedBox(height: MakoloSpacing.md),
                      DropdownButtonFormField<String>(
                        initialValue: _serviceKind,
                        decoration: const InputDecoration(
                          labelText: 'Type de prestation',
                        ),
                        items: const [
                          DropdownMenuItem(
                            value: 'application_support',
                            child: Text('Accompagnement de candidature'),
                          ),
                          DropdownMenuItem(
                            value: 'career_support',
                            child: Text('Accompagnement carrière'),
                          ),
                          DropdownMenuItem(
                            value: 'education_guidance',
                            child: Text('Orientation éducative'),
                          ),
                          DropdownMenuItem(
                            value: 'document_support',
                            child: Text('Accompagnement documentaire'),
                          ),
                          DropdownMenuItem(
                            value: 'administrative_support',
                            child: Text('Accompagnement administratif'),
                          ),
                          DropdownMenuItem(
                            value: 'interview_preparation',
                            child: Text('Préparation d’entretien'),
                          ),
                          DropdownMenuItem(
                            value: 'orientation',
                            child: Text('Orientation'),
                          ),
                          DropdownMenuItem(
                            value: 'other',
                            child: Text('Autre'),
                          ),
                        ],
                        validator: (v) => v == null
                            ? 'Choisissez le type de prestation.'
                            : null,
                        onChanged: _attempted
                            ? null
                            : (v) => setState(() => _serviceKind = v),
                      ),
                    ],
                    const SizedBox(height: MakoloSpacing.md),
                    DropdownButtonFormField<String>(
                      key: _editing ? ValueKey(_revision) : null,
                      initialValue: _visibility,
                      decoration: const InputDecoration(
                        labelText: 'Visibilité',
                      ),
                      items: const [
                        DropdownMenuItem(
                          value: 'private',
                          child: Text('Privée'),
                        ),
                        DropdownMenuItem(
                          value: 'unlisted',
                          child: Text('Non répertoriée'),
                        ),
                        DropdownMenuItem(
                          value: 'public',
                          child: Text('Publique'),
                        ),
                      ],
                      onChanged: (_editing ? !_canEdit || _sending : _attempted)
                          ? null
                          : (value) {
                              if (value != null) {
                                setState(() => _visibility = value);
                              }
                            },
                    ),
                    if (_error != null) ...[
                      const SizedBox(height: MakoloSpacing.lg),
                      Text(
                        _error!,
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.error,
                        ),
                      ),
                    ],
                    const SizedBox(height: MakoloSpacing.lg),
                    if (_editing) ...[
                      if (_unconfirmedOwnerAction)
                        MakoloActionButton(
                          label: 'Relire la version enregistrée',
                          appearance: MakoloActionAppearance.primary,
                          busy: _sending,
                          onPressed: _sending ? null : _readDraft,
                        ),
                      if (!_unconfirmedOwnerAction) ...[
                        MakoloActionButton(
                          label: 'Enregistrer le brouillon',
                          appearance: MakoloActionAppearance.primary,
                          busy: _sending,
                          onPressed: _sending || !_canEdit || !_dirty
                              ? null
                              : _saveDraft,
                        ),
                        MakoloActionButton(
                          label: 'Publier l’activité',
                          appearance: MakoloActionAppearance.secondary,
                          onPressed: _sending || !_canEdit || _dirty
                              ? null
                              : _confirmPublish,
                        ),
                      ],
                    ],
                    if (!_editing && !_attempted)
                      MakoloActionButton(
                        label: _sending
                            ? 'Envoi en cours…'
                            : 'Créer en brouillon',
                        appearance: MakoloActionAppearance.primary,
                        busy: _sending,
                        onPressed: _sending ? null : _create,
                      ),
                    if (!_editing && _attempted)
                      MakoloActionButton(
                        label: _sending
                            ? 'Vérification…'
                            : 'Vérifier dans Métier',
                        appearance: MakoloActionAppearance.primary,
                        busy: _sending,
                        onPressed: _sending ? null : _verifyWithoutCreating,
                      ),
                    const SizedBox(height: MakoloSpacing.sm),
                    MakoloActionButton(
                      label: _editing
                          ? 'Retour à l’activité'
                          : 'Retour à Métier',
                      appearance: MakoloActionAppearance.secondary,
                      onPressed: _sending
                          ? null
                          : () => _editing
                                ? _returnToOwner()
                                : context.go('/space/work'),
                    ),
                  ],
                ),
              ),
            ),
    );
  }
}
