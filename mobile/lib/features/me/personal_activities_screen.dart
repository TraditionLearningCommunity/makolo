import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/runtime/app_runtime.dart';
import '../../design/action_controls.dart';
import '../../design/makolo_theme.dart';
import '../../navigation/shell_header.dart';
import '../../network/api_error.dart';
import 'personal_activity_owner.dart';
import '../../platform/links/external_url_opener.dart';

class PersonalActivitiesScreen extends StatefulWidget {
  const PersonalActivitiesScreen({
    super.key,
    required this.runtime,
    this.webOpener = openExternalUrl,
  });
  final AppRuntime runtime;
  final Future<bool> Function(Uri) webOpener;
  @override
  State<PersonalActivitiesScreen> createState() =>
      _PersonalActivitiesScreenState();
}

class _PersonalActivitiesScreenState extends State<PersonalActivitiesScreen>
    with WidgetsBindingObserver {
  late final _owner = PersonalActivityOwner(widget.runtime);
  final _query = TextEditingController();
  List<PersonalActivityItem>? _items;
  bool _busy = false, _more = false, _failed = false, _invalidated = false;
  String _state = '', _appliedQuery = '';
  int _offset = 0;
  bool _hasScannerDates = false, _hasReceivedRequests = false;
  bool _hasManagedAccesses = false;
  bool _hasServiceCasesWeb = false, _serviceOpening = false;
  bool _foreground = true, _refreshWhenIdle = false;
  int _handoffGeneration = 0;
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    widget.runtime.actorContext?.addListener(_actorChanged);
    _load();
  }

  void _actorChanged() {
    if (!_owner.available) {
      setState(() {
        _invalidated = true;
        _items = null;
        _hasScannerDates = false;
        _hasReceivedRequests = false;
        _hasManagedAccesses = false;
        _hasServiceCasesWeb = false;
      });
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _foreground = true;
      _handoffGeneration++;
      setState(() {
        _hasScannerDates = false;
        _hasReceivedRequests = false;
        _hasManagedAccesses = false;
        _hasServiceCasesWeb = false;
      });
      if (_busy) {
        _refreshWhenIdle = true;
      } else {
        _load();
      }
    } else if (state == AppLifecycleState.paused ||
        state == AppLifecycleState.detached) {
      _foreground = false;
      _handoffGeneration++;
      setState(() {
        _hasScannerDates = false;
        _hasReceivedRequests = false;
        _hasManagedAccesses = false;
        _hasServiceCasesWeb = false;
      });
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    widget.runtime.actorContext?.removeListener(_actorChanged);
    _query.dispose();
    super.dispose();
  }

  Future<void> _load({bool append = false}) async {
    if (_busy || _invalidated || !_owner.available) return;
    setState(() {
      _busy = true;
      _failed = false;
      _hasScannerDates = false;
      _hasReceivedRequests = false;
      _hasManagedAccesses = false;
      _hasServiceCasesWeb = false;
      if (!append && _appliedQuery != _query.text.trim()) _items = null;
    });
    if (!append) _appliedQuery = _query.text.trim();
    final offset = append ? _offset : 0;
    final handoffGeneration = _handoffGeneration;
    try {
      final page = await _owner.list(
        query: _appliedQuery,
        state: _state,
        offset: offset,
      );
      if (!mounted || _invalidated || !_owner.available) return;
      setState(() {
        _items = [if (append) ...?_items, ...page.items];
        _offset = offset + page.items.length;
        _more = page.hasMore;
        _hasScannerDates =
            _foreground &&
            handoffGeneration == _handoffGeneration &&
            page.hasScannerDates;
        _hasReceivedRequests =
            _foreground &&
            handoffGeneration == _handoffGeneration &&
            page.hasReceivedRequests;
        _hasServiceCasesWeb =
            _foreground &&
            handoffGeneration == _handoffGeneration &&
            page.hasServiceCasesWeb;
        _hasManagedAccesses =
            _foreground &&
            handoffGeneration == _handoffGeneration &&
            page.hasManagedAccesses;
      });
    } on Object catch (error) {
      if (!mounted || _invalidated) return;
      setState(() {
        _failed = true;
        _more = false;
        // Retain already displayed, in-memory facts only on a genuine
        // transport interruption. A refusal or malformed contract clears them.
        if (error is! MakoloTransportError) {
          _items = null;
        }
      });
    } finally {
      if (mounted) {
        setState(() => _busy = false);
        if (_refreshWhenIdle && _foreground) {
          _refreshWhenIdle = false;
          _load();
        }
      }
    }
  }

  Future<void> _open(String path) async {
    if (_invalidated || !_owner.available) return;
    try {
      await _owner.check();
    } on Object {
      if (mounted) {
        setState(() {
          _invalidated = true;
          _items = null;
        });
      }
      return;
    }
    if (!mounted || _invalidated) return;
    await context.push(path);
    if (mounted) await _load();
  }

  Future<void> _openServiceCases() async {
    if (_serviceOpening ||
        !_hasServiceCasesWeb ||
        !_foreground ||
        !_owner.available) {
      return;
    }
    final generation = _handoffGeneration;
    setState(() => _serviceOpening = true);
    try {
      // Re-observe the exact owner handoff before the explicit user action.
      final page = await _owner.list(query: '', state: '', offset: 0);
      if (!mounted ||
          !_foreground ||
          !_owner.available ||
          generation != _handoffGeneration) {
        return;
      }
      if (!page.hasServiceCasesWeb) {
        setState(() => _hasServiceCasesWeb = false);
        return;
      }
      await _owner.check();
      if (!mounted ||
          !_foreground ||
          !_owner.available ||
          generation != _handoffGeneration) {
        return;
      }
      final base = widget.runtime.api!.baseUri;
      final opened = await widget.webOpener(
        Uri(
          scheme: base.scheme,
          host: base.host,
          port: base.hasPort ? base.port : null,
          path: '/services/operator/',
          queryParameters: const {'context': 'personal'},
        ),
      );
      if (!opened && mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Impossible d’ouvrir Makolo sur le Web.'),
          ),
        );
      }
    } on Object {
      if (mounted) setState(() => _hasServiceCasesWeb = false);
    } finally {
      if (mounted) setState(() => _serviceOpening = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: const MakoloSecondaryHeader(title: 'Mes activités'),
    body: SafeArea(
      top: false,
      child: _invalidated || !_owner.available
          ? const Center(child: Text('Revenez à votre profil personnel.'))
          : ListView(
              padding: const EdgeInsets.all(MakoloSpacing.lg),
              children: [
                MakoloActionButton(
                  label: 'Créer une activité',
                  icon: Icons.add,
                  onPressed: () => _open('/me/activities/new'),
                  appearance: MakoloActionAppearance.primary,
                ),
                if (_hasScannerDates)
                  MakoloActionButton(
                    label: 'Dates à contrôler',
                    icon: Icons.qr_code_scanner,
                    onPressed: () => _open('/me/activities/scanner-dates'),
                  ),
                if (_hasReceivedRequests)
                  MakoloActionButton(
                    label: 'Demandes reçues',
                    icon: Icons.inbox_outlined,
                    onPressed: () => _open('/me/activities/received-requests'),
                  ),
                if (_hasManagedAccesses)
                  MakoloActionButton(
                    label: 'Accès des activités',
                    icon: Icons.badge_outlined,
                    onPressed: () => _open('/me/activities/managed-accesses'),
                  ),
                if (_hasServiceCasesWeb)
                  MakoloActionButton(
                    label: 'Dossiers de prestation (Web)',
                    icon: Icons.open_in_new_rounded,
                    busy: _serviceOpening,
                    onPressed: _serviceOpening ? null : _openServiceCases,
                  ),
                TextField(
                  controller: _query,
                  maxLength: 120,
                  decoration: InputDecoration(
                    labelText: 'Rechercher par titre',
                    suffixIcon: IconButton(
                      tooltip: 'Rechercher',
                      onPressed: _busy ? null : () => _load(),
                      icon: const Icon(Icons.search),
                    ),
                  ),
                  onSubmitted: (_) => _load(),
                ),
                DropdownButtonFormField<String>(
                  initialValue: _state,
                  decoration: const InputDecoration(labelText: 'État'),
                  items: const [
                    DropdownMenuItem(value: '', child: Text('Tous les états')),
                    DropdownMenuItem(value: 'draft', child: Text('Brouillons')),
                    DropdownMenuItem(
                      value: 'published',
                      child: Text('Publiées'),
                    ),
                    DropdownMenuItem(
                      value: 'cancelled',
                      child: Text('Annulées'),
                    ),
                    DropdownMenuItem(
                      value: 'completed',
                      child: Text('Terminées'),
                    ),
                    DropdownMenuItem(
                      value: 'archived',
                      child: Text('Archivées'),
                    ),
                  ],
                  onChanged: _busy
                      ? null
                      : (value) {
                          setState(() {
                            _state = value!;
                            _items = null;
                          });
                          _load();
                        },
                ),
                if (_items == null && _busy) const LinearProgressIndicator(),
                if (_items == null && _failed)
                  const Text(
                    'Impossible de consulter vos activités pour le moment.',
                  ),
                if (_failed)
                  MakoloActionButton(
                    label: 'Actualiser',
                    onPressed: _busy ? null : () => _load(),
                  ),
                if (_items != null && _items!.isEmpty && !_failed)
                  const Text('Aucune activité dans cette sélection.'),
                for (final item in _items ?? const <PersonalActivityItem>[])
                  ListTile(
                    title: Text(item.title),
                    subtitle: Text(
                      '${item.stateLabel} · ${item.relationship == 'owner' ? 'Activité portée' : 'Mandat sur l’activité'}',
                    ),
                    onTap: () => _open('/activities/${item.id}'),
                    trailing:
                        item.draft == null &&
                            item.offers == null &&
                            item.grantAccess == null
                        ? null
                        : Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              if (item.offers != null &&
                                  !_failed &&
                                  _foreground &&
                                  !_busy)
                                IconButton(
                                  tooltip: 'Préparer les offres',
                                  icon: const Icon(Icons.price_change_outlined),
                                  onPressed: () =>
                                      _open('/me/activities/${item.id}/offers'),
                                ),
                              if (item.grantAccess != null &&
                                  !_failed &&
                                  _foreground &&
                                  !_busy)
                                IconButton(
                                  tooltip: 'Accorder un accès',
                                  icon: const Icon(
                                    Icons.person_add_alt_1_outlined,
                                  ),
                                  onPressed: () => _open(
                                    '/me/activities/${item.id}/grant-access',
                                  ),
                                ),
                              if (item.draft != null)
                                IconButton(
                                  tooltip: 'Modifier le brouillon',
                                  icon: const Icon(Icons.edit_outlined),
                                  onPressed: () =>
                                      _open('/me/activities/${item.id}/draft'),
                                ),
                            ],
                          ),
                  ),
                if (_more)
                  MakoloActionButton(
                    label: 'Afficher davantage',
                    onPressed: _busy ? null : () => _load(append: true),
                  ),
              ],
            ),
    ),
  );
}

class PersonalActivityEditorScreen extends StatefulWidget {
  const PersonalActivityEditorScreen({
    super.key,
    required this.runtime,
    this.id,
  });
  final AppRuntime runtime;
  final String? id;
  @override
  State<PersonalActivityEditorScreen> createState() =>
      _PersonalActivityEditorScreenState();
}

class _PersonalActivityEditorScreenState
    extends State<PersonalActivityEditorScreen> {
  late final _owner = PersonalActivityOwner(widget.runtime);
  final _form = GlobalKey<FormState>();
  final _title = TextEditingController(),
      _short = TextEditingController(),
      _description = TextEditingController();
  String _visibility = 'private';
  PersonalActivityItem? _existing;
  bool _busy = false, _attempted = false, _invalidated = false;
  String? _message;
  @override
  void initState() {
    super.initState();
    widget.runtime.actorContext?.addListener(_actorChanged);
    if (widget.id != null) _load();
  }

  void _actorChanged() {
    if (!_owner.available) {
      setState(() {
        _invalidated = true;
        _title.clear();
        _short.clear();
        _description.clear();
        _existing = null;
      });
    }
  }

  @override
  void dispose() {
    widget.runtime.actorContext?.removeListener(_actorChanged);
    _title.dispose();
    _short.dispose();
    _description.dispose();
    super.dispose();
  }

  void _apply(PersonalActivityItem item) {
    _existing = item;
    _title.text = item.title;
    _short.text = item.shortDescription;
    _description.text = item.description;
    _visibility = item.visibility;
  }

  Future<void> _load() async {
    if (_busy || _invalidated || !_owner.available) return;
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      final item = await _owner.draft(widget.id!);
      if (mounted && !_invalidated && _owner.available) {
        setState(() => _apply(item));
      }
    } on Object {
      if (mounted) {
        setState(() {
          _existing = null;
          _message =
              'Ce brouillon ne peut pas être consulté pour modification.';
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _save() async {
    if (_busy ||
        _attempted ||
        _invalidated ||
        !_owner.available ||
        !_form.currentState!.validate()) {
      return;
    }
    setState(() {
      _attempted = true;
      _busy = true;
      _message = null;
    });
    try {
      final item = await _owner.save(
        existing: _existing,
        title: _title.text,
        shortDescription: _short.text,
        description: _description.text,
        visibility: _visibility,
      );
      if (!mounted || _invalidated || !_owner.available) return;
      context.pop(item.id);
    } on Object catch (error) {
      if (!mounted || _invalidated) return;
      setState(() {
        if (error is MakoloApiError && error.statusCode == 400) {
          _attempted = false;
          _message = 'Les données ont été refusées. Vérifiez les champs.';
        } else if (error is MakoloRequestCancelled ||
            (error is MakoloApiError &&
                (error.statusCode == 401 ||
                    error.statusCode == 403 ||
                    error.statusCode == 404))) {
          if (_existing != null || error is MakoloRequestCancelled) {
            _existing = null;
            _title.clear();
            _short.clear();
            _description.clear();
          }
          _message = 'Cette opération n’est plus autorisée.';
        } else {
          _message = 'L’enregistrement n’a pas été confirmé. Vérifiez Mes activités avant toute nouvelle tentative.';
        }
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _openOffersFromDraft() async {
    final item = _existing;
    if (item?.offers == null || _invalidated || !_owner.available) return;
    try {
      await _owner.check();
    } on Object {
      if (mounted) {
        setState(() => _message = 'Les droits ne peuvent plus être vérifiés.');
      }
      return;
    }
    if (!mounted || !_owner.available || _invalidated || _existing != item) {
      return;
    }
    await context.push('/me/activities/${item!.id}/offers');
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: MakoloSecondaryHeader(
      title: widget.id == null ? 'Créer une activité' : 'Modifier le brouillon',
    ),
    body: SafeArea(
      top: false,
      child: _invalidated || !_owner.available
          ? const Center(child: Text('Revenez à votre profil personnel.'))
          : Form(
              key: _form,
              child: ListView(
                padding: const EdgeInsets.all(MakoloSpacing.lg),
                children: [
                  if (_busy) const LinearProgressIndicator(),
                  if (_message != null) Text(_message!),
                  if (widget.id != null && _existing == null && !_busy)
                    MakoloActionButton(
                      label: 'Réessayer la consultation',
                      onPressed: _load,
                    ),
                  if (widget.id == null || _existing != null) ...[
                    Text(
                      widget.id == null
                          ? 'En votre nom personnel. L’activité restera un brouillon.'
                          : 'Modifier uniquement les informations du brouillon.',
                    ),
                    TextFormField(
                      controller: _title,
                      enabled: !_busy && !_attempted,
                      maxLength: 220,
                      decoration: const InputDecoration(labelText: 'Titre'),
                      validator: (value) =>
                          value == null || value.trim().isEmpty
                          ? 'Indiquez un titre.'
                          : null,
                    ),
                    TextFormField(
                      controller: _short,
                      enabled: !_busy && !_attempted,
                      maxLength: 320,
                      decoration: const InputDecoration(labelText: 'Résumé'),
                    ),
                    TextFormField(
                      controller: _description,
                      enabled: !_busy && !_attempted,
                      maxLines: 5,
                      decoration: const InputDecoration(
                        labelText: 'Description',
                      ),
                    ),
                    DropdownButtonFormField<String>(
                      key: ValueKey(_existing?.id),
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
                          value: 'public',
                          child: Text('Publique'),
                        ),
                        DropdownMenuItem(
                          value: 'unlisted',
                          child: Text('Non répertoriée'),
                        ),
                      ],
                      onChanged: _busy || _attempted
                          ? null
                          : (value) => setState(() => _visibility = value!),
                    ),
                    if (_existing?.offers != null)
                      MakoloActionButton(
                        label: 'Préparer les offres',
                        onPressed: _busy || _attempted
                            ? null
                            : _openOffersFromDraft,
                      ),
                    MakoloActionButton(
                      label: 'Enregistrer le brouillon',
                      appearance: MakoloActionAppearance.primary,
                      onPressed: _busy || _attempted ? null : _save,
                    ),
                  ],
                ],
              ),
            ),
    ),
  );
}
