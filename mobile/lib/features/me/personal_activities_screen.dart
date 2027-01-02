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
  PersonalActivityCreation? _creation;
  bool _retryCreation = false;
  PersonalActivityPending? _pendingCreation;
  bool _journalReadFailed = false;
  bool _receiptRetained = false;
  bool _busy = false, _attempted = false, _invalidated = false;
  String? _message;
  @override
  void initState() {
    super.initState();
    widget.runtime.actorContext?.addListener(_actorChanged);
    if (widget.id != null) {
      _load();
    } else if (_owner.hasCreationJournal) {
      _inspectCreation();
    }
  }

  void _actorChanged() {
    if (!_owner.available) {
      setState(() {
        _invalidated = true;
        _title.clear();
        _short.clear();
        _description.clear();
        _existing = null;
        _creation = null;
        _pendingCreation = null;
        _retryCreation = false;
      });
    }
  }

  @override
  void didUpdateWidget(covariant PersonalActivityEditorScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!identical(oldWidget.runtime, widget.runtime) ||
        oldWidget.id != widget.id) {
      _invalidated = true;
      _creation = null;
      _pendingCreation = null;
      _retryCreation = false;
      _existing = null;
      _title.clear();
      _short.clear();
      _description.clear();
    }
  }

  @override
  void dispose() {
    _owner.runtime.actorContext?.removeListener(_actorChanged);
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

  Future<void> _inspectCreation() async {
    if (_busy || _invalidated || !_owner.available) return;
    setState(() {
      _busy = true;
      _message = null;
      _journalReadFailed = false;
    });
    try {
      final pending = await _owner.pendingCreation();
      if (!mounted || _invalidated || !_owner.available) return;
      setState(() {
        _pendingCreation = pending;
        _creation = null;
        _retryCreation = false;
        _attempted = pending != null;
        if (pending == null) _receiptRetained = false;
        if (pending != null) {
          _title.clear();
          _short.clear();
          _description.clear();
          _visibility = 'private';
          _message = pending.canReview
              ? 'Une demande précédente reste à examiner. Elle n’est pas renvoyée automatiquement.'
              : 'Une référence locale ne peut pas être reprise dans cette session. Relisez Mes activités.';
        }
      });
    } on Object catch (error) {
      if (!mounted || _invalidated) return;
      setState(() {
        if (error is MakoloRequestCancelled) {
          _invalidated = true;
          _pendingCreation = null;
          _creation = null;
          _title.clear();
          _short.clear();
          _description.clear();
        }
        _journalReadFailed = true;
        _attempted = true;
        _creation = null;
        _retryCreation = false;
        _message = 'Impossible de vérifier la demande locale. Aucun nouveau brouillon n’est envoyé.';
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _reviewCreation() async {
    final pending = _pendingCreation;
    if (_busy || _invalidated || pending == null || !pending.canReview) return;
    setState(() => _busy = true);
    try {
      final creation = await _owner.reviewCreation(pending);
      if (!mounted ||
          _invalidated ||
          !_owner.available ||
          !identical(pending, _pendingCreation)) {
        return;
      }
      setState(() {
        _creation = creation;
        _title.text = creation.fields['title']!;
        _short.text = creation.fields['short_description']!;
        _description.text = creation.fields['description']!;
        _visibility = creation.fields['visibility']!;
        _retryCreation = pending.canRetry && !_receiptRetained;
        _message = _retryCreation
            ? 'L’enregistrement n’a pas été confirmé. Vous pouvez reprendre exactement cette demande, sans modifier ses champs.'
            : 'La création ne peut pas être confirmée avec cette référence. Relisez Mes activités.';
      });
    } on Object catch (error) {
      if (!mounted || _invalidated) return;
      setState(() {
        if (error is MakoloRequestCancelled) {
          _invalidated = true;
          _pendingCreation = null;
          _creation = null;
          _title.clear();
          _short.clear();
          _description.clear();
        }
        _journalReadFailed = true;
        _retryCreation = false;
        _message = 'La demande locale a changé ou n’est plus accessible. Relisez-la avant de continuer.';
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _withdrawCreation() async {
    final pending = _pendingCreation;
    if (_busy || _invalidated || !_owner.available || pending == null) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialog) => AlertDialog(
        title: const Text('Retirer la référence locale ?'),
        content: const Text(
          'Ce retrait ne supprime ni n’annule une activité déjà créée sur Makolo. Vérifiez Mes activités avant de commencer une autre demande.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialog, false),
            child: const Text('Conserver'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialog, true),
            child: const Text('Retirer'),
          ),
        ],
      ),
    );
    if (confirmed != true ||
        !mounted ||
        _invalidated ||
        !identical(pending, _pendingCreation) ||
        _busy) {
      return;
    }
    setState(() => _busy = true);
    try {
      await _owner.withdrawCreation(pending);
      if (!mounted || _invalidated || !_owner.available) return;
      setState(() {
        _pendingCreation = null;
        _creation = null;
        _attempted = false;
        _retryCreation = false;
        _journalReadFailed = false;
        _receiptRetained = false;
        _title.clear();
        _short.clear();
        _description.clear();
        _visibility = 'private';
        _message = 'Référence locale retirée. Vous pouvez commencer une demande distincte.';
      });
    } on Object catch (error) {
      if (!mounted || _invalidated) return;
      setState(() {
        if (error is MakoloRequestCancelled) {
          _invalidated = true;
          _pendingCreation = null;
          _creation = null;
          _title.clear();
          _short.clear();
          _description.clear();
        }
        _journalReadFailed = true;
        _retryCreation = false;
        _message = 'La référence locale n’a pas été retirée. Vérifiez à nouveau la demande.';
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _save({bool resume = false}) async {
    if (_busy ||
        _journalReadFailed ||
        (_attempted && !resume) ||
        (resume && (!_retryCreation || _creation == null)) ||
        !identical(_owner.runtime, widget.runtime) ||
        _invalidated ||
        !_owner.available ||
        !_form.currentState!.validate()) {
      return;
    }
    setState(() {
      _attempted = true;
      _retryCreation = false;
      _busy = true;
      _message = null;
    });
    try {
      if (widget.id == null && !resume) {
        _creation = _owner.prepareCreation(
          title: _title.text,
          shortDescription: _short.text,
          description: _description.text,
          visibility: _visibility,
        );
      }
      final item = widget.id == null
          ? await _owner.submitCreation(_creation!, resume: resume)
          : await _owner.save(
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
      PersonalActivityPending? pending;
      bool journalFailed = false;
      bool sessionCancelled = error is MakoloRequestCancelled;
      if (widget.id == null && _owner.hasCreationJournal) {
        try {
          pending = await _owner.pendingCreation();
        } on Object catch (journalError) {
          journalFailed = true;
          sessionCancelled =
              sessionCancelled || journalError is MakoloRequestCancelled;
        }
      }
      if (!mounted || _invalidated) return;
      setState(() {
        _pendingCreation = pending;
        _journalReadFailed = journalFailed;
        if (sessionCancelled ||
            (error is MakoloApiError &&
                const {401, 403, 404}.contains(error.statusCode))) {
          _invalidated = sessionCancelled;
          if (sessionCancelled) _pendingCreation = null;
          _existing = null;
          _creation = null;
          _title.clear();
          _short.clear();
          _description.clear();
          _message = 'Cette opération n’est plus autorisée.';
        } else if (error is PersonalActivityReceiptRetained) {
          _receiptRetained = true;
          _retryCreation = false;
          _creation = null;
          _title.clear();
          _short.clear();
          _description.clear();
          _message = 'Création confirmée par Makolo. La référence locale reste à examiner ; retrouvez le brouillon dans Mes activités.';
        } else if (error is PersonalActivityJournalUnavailable ||
            journalFailed) {
          _retryCreation = false;
          _creation = null;
          _journalReadFailed = true;
          _message = 'La demande locale ne peut pas être vérifiée. Relisez Mes activités et la demande avant toute nouvelle émission.';
        } else if (error is MakoloApiError &&
            error.statusCode == 400 &&
            !resume &&
            pending == null) {
          _creation = null;
          _attempted = false;
          _message = 'Les données ont été refusées. Vérifiez les champs.';
        } else if (widget.id == null &&
            error is MakoloApiError &&
            (error.statusCode == 409 || error.statusCode == 400)) {
          _message = 'La création ne peut pas être confirmée avec cette référence. Relisez Mes activités.';
        } else {
          _retryCreation =
              widget.id == null &&
              _creation != null &&
              (!_owner.hasCreationJournal || pending?.canRetry == true);
          _message = _retryCreation
              ? 'L’enregistrement n’a pas été confirmé. Vérifiez Mes activités ou reprenez explicitement la même demande, sans modifier ses champs.'
              : 'L’enregistrement n’a pas été confirmé. Vérifiez Mes activités avant toute nouvelle tentative.';
        }
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  bool get _hasUnsavedChanges {
    final item = _existing;
    return item == null ||
        _title.text.trim() != item.title ||
        _short.text.trim() != item.shortDescription ||
        _description.text.trim() != item.description ||
        _visibility != item.visibility;
  }

  bool _publicationCurrent(PersonalActivityItem item) =>
      mounted &&
      !_invalidated &&
      _owner.available &&
      identical(_owner.runtime, widget.runtime) &&
      widget.id == item.id &&
      identical(_existing, item) &&
      !_hasUnsavedChanges;

  String _visibilityLabel(String visibility) => switch (visibility) {
    'public' => 'Publique',
    'unlisted' => 'Non répertoriée',
    _ => 'Privée',
  };

  Future<void> _publish() async {
    final original = _existing;
    if (original == null ||
        original.publish == null ||
        !_publicationCurrent(original) ||
        _busy ||
        _attempted) {
      return;
    }
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      final fresh = await _owner.draft(original.id);
      if (!mounted || !_publicationCurrent(original)) return;
      if (fresh.publish == null ||
          fresh.revision != original.revision ||
          fresh.title != original.title ||
          fresh.shortDescription != original.shortDescription ||
          fresh.description != original.description ||
          fresh.visibility != original.visibility ||
          fresh.ownerProfileId != original.ownerProfileId ||
          fresh.relationship != original.relationship) {
        setState(() {
          _apply(fresh);
          _message = 'Le brouillon enregistré a changé. Relisez-le avant de confirmer.';
        });
        return;
      }
      final confirmed = await showDialog<bool>(
        context: context,
        builder: (dialog) => AlertDialog(
          title: const Text('Publier le brouillon enregistré ?'),
          content: Text(
            '${fresh.title}\nVisibilité : ${_visibilityLabel(fresh.visibility)}'
            '\nLa publication ne crée aucune date ni disponibilité.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialog, false),
              child: const Text('Annuler'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(dialog, true),
              child: const Text('Publier'),
            ),
          ],
        ),
      );
      if (confirmed != true || !_publicationCurrent(original)) return;
      await _owner.check();
      if (!_publicationCurrent(original)) return;
      final published = await _owner.publishDraft(fresh);
      if (!mounted || !_publicationCurrent(original)) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Activité publiée.')));
      if (Navigator.of(context).canPop()) {
        context.pop(published.id);
      } else {
        setState(() {
          _existing = null;
          _message = 'Activité publiée. Retrouvez-la dans Mes activités.';
          _attempted = true;
        });
      }
    } on Object catch (error) {
      if (!_publicationCurrent(original)) return;
      if (error is MakoloRequestCancelled ||
          (error is MakoloApiError &&
              const {401, 403, 404}.contains(error.statusCode))) {
        setState(() {
          _invalidated = true;
          _existing = null;
          _title.clear();
          _short.clear();
          _description.clear();
        });
      } else if (error is MakoloApiError && error.statusCode == 409) {
        // Never replay an uncertain or stale publication. Re-observe the
        // saved draft, then require a fresh, separate human confirmation.
        try {
          final current = await _owner.draft(original.id);
          if (!_publicationCurrent(original)) return;
          setState(() {
            _apply(current);
            _message =
                'Le brouillon a changé. Vérifiez-le et confirmez à nouveau.';
          });
        } on Object {
          if (!_publicationCurrent(original)) return;
          // A missing draft does not prove publication. The authorized
          // collection may expose the current state, but is bounded.
          PersonalActivityItem? observed;
          try {
            final page = await _owner.list(
              query: original.title,
              state: 'published',
              offset: 0,
            );
            if (!_publicationCurrent(original)) return;
            observed = page.items
                .where(
                  (row) =>
                      row.id == original.id &&
                      row.ownerProfileId == original.ownerProfileId &&
                      row.state == 'published',
                )
                .firstOrNull;
          } on Object {
            if (!_publicationCurrent(original)) return;
          }
          setState(() {
            _existing = null;
            _title.clear();
            _short.clear();
            _description.clear();
            _attempted = true;
            _message = observed != null
                ? 'L’état relu dans Mes activités est Publiée.'
                : 'Publication non confirmée. Vérifiez Mes activités.';
          });
        }
      } else {
        setState(() {
          _attempted = true;
          _message = 'Publication non confirmée. Vérifiez Mes activités avant toute nouvelle tentative.';
        });
      }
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
                  if (widget.id == null && !_busy && _journalReadFailed)
                    MakoloActionButton(
                      label: 'Vérifier la demande locale',
                      onPressed: _inspectCreation,
                    ),
                  if (widget.id == null &&
                      _pendingCreation != null &&
                      _creation == null &&
                      !_busy &&
                      !_journalReadFailed &&
                      _pendingCreation!.canReview)
                    MakoloActionButton(
                      label: 'Examiner la demande précédente',
                      onPressed: _reviewCreation,
                    ),
                  if ((widget.id == null &&
                          (_pendingCreation == null || _creation != null)) ||
                      _existing != null) ...[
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
                      onChanged: (_) => setState(() {}),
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
                      onChanged: (_) => setState(() {}),
                    ),
                    TextFormField(
                      controller: _description,
                      enabled: !_busy && !_attempted,
                      maxLines: 5,
                      decoration: const InputDecoration(
                        labelText: 'Description',
                      ),
                      onChanged: (_) => setState(() {}),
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
                    if (_existing?.publish != null) ...[
                      if (_hasUnsavedChanges)
                        const Text(
                          'Enregistrez vos modifications avant de publier.',
                        ),
                      MakoloActionButton(
                        label: 'Publier le brouillon enregistré',
                        onPressed: _busy || _attempted || _hasUnsavedChanges
                            ? null
                            : _publish,
                      ),
                    ],
                    if (widget.id == null &&
                        _attempted &&
                        !_busy &&
                        _retryCreation)
                      MakoloActionButton(
                        label: 'Reprendre la même demande',
                        onPressed: () => _save(resume: true),
                      ),
                    MakoloActionButton(
                      label: 'Enregistrer le brouillon',
                      appearance: MakoloActionAppearance.primary,
                      onPressed: _busy || _attempted ? null : _save,
                    ),
                  ],
                  if (widget.id == null && _attempted && !_busy)
                    MakoloActionButton(
                      label: 'Relire Mes activités',
                      onPressed: () {
                        if (Navigator.of(context).canPop()) {
                          context.pop();
                        } else {
                          context.go('/me/activities');
                        }
                      },
                    ),
                  if (widget.id == null && _pendingCreation != null && !_busy)
                    MakoloActionButton(
                      label: 'Retirer la référence locale',
                      onPressed: _withdrawCreation,
                    ),
                ],
              ),
            ),
    ),
  );
}
