import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/runtime/app_runtime.dart';
import '../../design/action_controls.dart';
import '../../design/makolo_theme.dart';
import '../../navigation/shell_header.dart';
import '../../network/api_error.dart';
import 'personal_access_grant_owner.dart';
import 'personal_access_owner.dart';
import 'personal_activity_owner.dart';

class PersonalAccessGrantScreen extends StatefulWidget {
  const PersonalAccessGrantScreen({
    super.key,
    required this.runtime,
    required this.activityId,
  });
  final AppRuntime runtime;
  final String activityId;

  @override
  State<PersonalAccessGrantScreen> createState() =>
      _PersonalAccessGrantScreenState();
}

class _PersonalAccessGrantScreenState extends State<PersonalAccessGrantScreen>
    with WidgetsBindingObserver {
  late final _sessionOwner = PersonalActivityOwner(widget.runtime);
  late final _grant = PersonalAccessGrantOwner(
    _sessionOwner,
    widget.activityId,
  );
  final _query = TextEditingController(), _reason = TextEditingController();

  PersonalGrantOptions? _options;
  PersonalGrantRecipient? _recipient;
  PersonalAccessOccurrence? _occurrence;
  PersonalGrantPreparation? _preview;
  PersonalManagedAccess? _receipt;
  String? _receiptHandle, _notice;
  bool _scopeChosen = false,
      _foreground = true,
      _busy = false,
      _sending = false,
      _uncertain = false;
  int _epoch = 0;

  bool get _available => _foreground && _sessionOwner.available;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    widget.runtime.actorContext?.addListener(_actorChanged);
    _load();
  }

  void _invalidate() {
    _epoch++;
    setState(() {
      if (_sending) {
        _uncertain = true;
        _notice = 'La délivrance n’a pas été confirmée. Consultez les accès.';
      } else if (!_uncertain) {
        _notice = null;
      }
      _options = null;
      _recipient = null;
      _occurrence = null;
      _scopeChosen = false;
      _preview = null;
      _receipt = null;
      _receiptHandle = null;
      _query.clear();
      _reason.clear();
      _busy = false;
      _sending = false;
    });
  }

  void _actorChanged() {
    _invalidate();
    if (_available && !_uncertain) _load();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _foreground = true;
      _invalidate();
      if (!_uncertain) _load();
    } else if (state == AppLifecycleState.inactive ||
        state == AppLifecycleState.hidden ||
        state == AppLifecycleState.paused ||
        state == AppLifecycleState.detached) {
      _foreground = false;
      _invalidate();
    }
  }

  @override
  void dispose() {
    _epoch++;
    WidgetsBinding.instance.removeObserver(this);
    widget.runtime.actorContext?.removeListener(_actorChanged);
    _query.dispose();
    _reason.dispose();
    super.dispose();
  }

  Future<void> _load({int page = 1, bool keepChoice = false}) async {
    if (!_available || _busy || _sending || _uncertain) return;
    final epoch = ++_epoch;
    final query = _query.text.trim();
    final previousRecipient = keepChoice && _options?.query == query
        ? _recipient?.identifier
        : null;
    final previousOccurrence = keepChoice ? _occurrence?.id : null;
    final wholeActivity = keepChoice && _scopeChosen && _occurrence == null;
    setState(() {
      _busy = true;
      _notice = null;
      _options = null;
      _recipient = null;
      _scopeChosen = false;
      _occurrence = null;
      _preview = null;
      _receipt = null;
      _receiptHandle = null;
    });
    try {
      final options = await _grant.options(query, page);
      if (!mounted || epoch != _epoch || !_available) return;
      setState(() {
        _options = options;
        for (final candidate in options.candidates) {
          if (candidate.identifier == previousRecipient) _recipient = candidate;
        }
        for (final date in options.occurrences) {
          if (date.id == previousOccurrence) _occurrence = date;
        }
        _scopeChosen = wholeActivity || _occurrence != null;
      });
    } on Object {
      if (!mounted || epoch != _epoch) return;
      setState(() {
        _notice = 'Les options de délivrance ne sont pas disponibles.';
      });
    } finally {
      if (mounted && epoch == _epoch) setState(() => _busy = false);
    }
  }

  bool get _canPrepare =>
      !_busy &&
      !_sending &&
      !_uncertain &&
      _available &&
      _scopeChosen &&
      _recipient != null &&
      _options?.query == _query.text.trim() &&
      (_options?.candidates.contains(_recipient) ?? false) &&
      (_occurrence == null ||
          (_options?.occurrences.contains(_occurrence) ?? false));

  Future<void> _prepare() async {
    if (!_canPrepare) return;
    final recipient = _recipient!;
    final occurrence = _occurrence;
    final reason = _reason.text;
    final epoch = _epoch;
    bool current() =>
        mounted &&
        epoch == _epoch &&
        _available &&
        identical(_recipient, recipient) &&
        identical(_occurrence, occurrence) &&
        _scopeChosen;
    setState(() {
      _busy = true;
      _notice = null;
    });
    try {
      final preview = await _grant.prepare(
        recipient: recipient,
        occurrence: occurrence,
        reason: reason,
        stillCurrent: current,
      );
      if (!current()) return;
      setState(() => _preview = preview);
    } on Object catch (error) {
      if (!mounted || epoch != _epoch) return;
      setState(() {
        if (error is MakoloApiError && error.statusCode == 409) {
          _notice = error.message;
        } else {
          _options = null;
          _recipient = null;
          _scopeChosen = false;
          _occurrence = null;
          _notice =
              'La préparation n’a pas été obtenue. Reprenez la sélection.';
        }
      });
    } finally {
      if (mounted && epoch == _epoch) setState(() => _busy = false);
    }
  }

  Future<void> _confirm() async {
    final observed = _preview;
    if (observed == null || _busy || _sending || !_available || _uncertain) {
      return;
    }
    final epoch = _epoch;
    bool current() =>
        mounted &&
        epoch == _epoch &&
        _available &&
        identical(_preview, observed);
    setState(() {
      _sending = true;
      _notice = null;
    });
    try {
      final receipt = await _grant.confirm(observed, stillCurrent: current);
      if (!current()) return;
      setState(() {
        _receipt = receipt;
        _receiptHandle = observed.recipient.identifier;
        _preview = null;
        _options = null;
        _recipient = null;
        _scopeChosen = false;
        _occurrence = null;
        _reason.clear();
        _query.clear();
        _notice = 'Accès accordé.';
      });
    } on Object catch (error) {
      if (!mounted || epoch != _epoch) return;
      setState(() {
        _preview = null;
        _options = null;
        _recipient = null;
        _scopeChosen = false;
        _occurrence = null;
        final refused =
            error is PersonalAccessUnavailable ||
            (error is MakoloApiError &&
                const {
                  400,
                  401,
                  403,
                  404,
                  409,
                  429,
                }.contains(error.statusCode));
        _uncertain = !refused;
        _notice = refused
            ? error is MakoloApiError && error.statusCode == 409
                  ? error.message
                  : 'La délivrance n’est plus disponible. Reprenez la préparation.'
            : 'La délivrance n’a pas été confirmée. Consultez les accès.';
      });
    } finally {
      if (mounted && epoch == _epoch) setState(() => _sending = false);
    }
  }

  Future<void> _openAccesses() async {
    final epoch = _epoch;
    try {
      await _sessionOwner.check();
    } on Object {
      if (mounted) _invalidate();
      return;
    }
    if (!mounted || epoch != _epoch || !_available) return;
    await context.push('/me/activities/managed-accesses');
    if (!mounted || epoch != _epoch || !_available) return;
    if (_uncertain) {
      setState(() => _uncertain = false);
      _load();
    }
  }

  Widget _selection(BuildContext context) {
    final options = _options;
    final queryMatches = options?.query == _query.text.trim();
    return ListView(
      padding: const EdgeInsets.all(MakoloSpacing.lg),
      children: [
        if (options != null)
          Text(
            options.activityTitle,
            style: Theme.of(context).textTheme.titleLarge,
          ),
        if (_notice != null) Text(_notice!),
        if (_busy) const LinearProgressIndicator(),
        if (_uncertain) ...[
          MakoloActionButton(
            label: 'Consulter les accès',
            onPressed: _openAccesses,
          ),
        ] else ...[
          TextField(
            controller: _query,
            enabled: !_busy,
            maxLength: 80,
            decoration: InputDecoration(
              labelText: 'Destinataire Makolo',
              hintText: 'Identifiant ou nom visible',
              suffixIcon: IconButton(
                tooltip: 'Rechercher',
                onPressed: _busy ? null : () => _load(),
                icon: const Icon(Icons.search),
              ),
            ),
            onChanged: (_) => setState(() => _recipient = null),
            onSubmitted: (_) => _load(),
          ),
          if (options != null && queryMatches) ...[
            if (options.query.isNotEmpty && options.candidates.isEmpty)
              const Text('Aucun destinataire accessible dans cette recherche.'),
            for (final candidate in options.candidates)
              ListTile(
                title: Text(candidate.label),
                subtitle: Text(candidate.description),
                selected: identical(_recipient, candidate),
                leading: Icon(
                  identical(_recipient, candidate)
                      ? Icons.radio_button_checked
                      : Icons.radio_button_unchecked,
                ),
                onTap: _busy
                    ? null
                    : () => setState(() => _recipient = candidate),
              ),
            const SizedBox(height: MakoloSpacing.md),
            Text(
              'Portée du droit',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            ListTile(
              title: const Text('Toute l’activité'),
              selected: _scopeChosen && _occurrence == null,
              leading: Icon(
                _scopeChosen && _occurrence == null
                    ? Icons.radio_button_checked
                    : Icons.radio_button_unchecked,
              ),
              onTap: _busy
                  ? null
                  : () => setState(() {
                      _scopeChosen = true;
                      _occurrence = null;
                    }),
            ),
            for (final date in options.occurrences)
              ListTile(
                title: Text(date.display),
                selected: identical(_occurrence, date),
                leading: Icon(
                  identical(_occurrence, date)
                      ? Icons.radio_button_checked
                      : Icons.radio_button_unchecked,
                ),
                onTap: _busy
                    ? null
                    : () => setState(() {
                        _scopeChosen = true;
                        _occurrence = date;
                      }),
              ),
            if (options.pages > 1) ...[
              Text('Dates ${options.page} / ${options.pages}'),
              if (options.page > 1)
                MakoloActionButton(
                  label: 'Dates précédentes',
                  onPressed: _busy
                      ? null
                      : () => _load(page: options.page - 1, keepChoice: true),
                ),
              if (options.page < options.pages)
                MakoloActionButton(
                  label: 'Dates suivantes',
                  onPressed: _busy
                      ? null
                      : () => _load(page: options.page + 1, keepChoice: true),
                ),
            ],
            TextField(
              controller: _reason,
              enabled: !_busy,
              maxLength: 240,
              maxLines: 3,
              decoration: const InputDecoration(
                labelText: 'Motif interne (facultatif)',
              ),
            ),
            MakoloActionButton(
              label: 'Préparer la délivrance',
              appearance: MakoloActionAppearance.primary,
              onPressed: _canPrepare ? _prepare : null,
            ),
          ],
          if (options == null && !_busy)
            MakoloActionButton(label: 'Actualiser', onPressed: _load),
        ],
      ],
    );
  }

  Widget _confirmation(
    BuildContext context,
    PersonalGrantPreparation preview,
  ) => ListView(
    padding: const EdgeInsets.all(MakoloSpacing.lg),
    children: [
      Text(
        preview.activityTitle,
        style: Theme.of(context).textTheme.titleLarge,
      ),
      Text('${preview.recipient.label} · ${preview.recipient.description}'),
      Text(preview.scope),
      if (preview.reason.isNotEmpty) Text(preview.reason),
      const SizedBox(height: MakoloSpacing.lg),
      const Text(
        'Vous accordez un droit à ce Profil. Aucun achat ni paiement ne sera créé. Les conditions de capacité restent applicables.',
      ),
      MakoloActionButton(
        label: 'Confirmer la délivrance',
        appearance: MakoloActionAppearance.primary,
        busy: _sending,
        onPressed: _sending ? null : _confirm,
      ),
      MakoloActionButton(
        label: 'Reprendre la sélection',
        onPressed: _sending
            ? null
            : () {
                setState(() => _preview = null);
                _load(keepChoice: true);
              },
      ),
    ],
  );

  Widget _confirmed(BuildContext context, PersonalManagedAccess receipt) =>
      ListView(
        padding: const EdgeInsets.all(MakoloSpacing.lg),
        children: [
          const Text('Accès accordé.'),
          Text(
            receipt.activityTitle,
            style: Theme.of(context).textTheme.titleLarge,
          ),
          Text('@${_receiptHandle!} · ${receipt.statusLabel}'),
          Text(receipt.scope),
          MakoloActionButton(
            label: 'Consulter les accès',
            onPressed: _openAccesses,
          ),
          MakoloActionButton(
            label: 'Accorder un autre accès',
            onPressed: _load,
          ),
        ],
      );

  @override
  Widget build(BuildContext context) {
    final preview = _preview;
    final receipt = _receipt;
    return Scaffold(
      appBar: const MakoloSecondaryHeader(title: 'Accorder un accès'),
      body: SafeArea(
        top: false,
        child: !_available
            ? const Center(child: Text('Revenez à votre profil personnel.'))
            : preview != null
            ? _confirmation(context, preview)
            : receipt != null
            ? _confirmed(context, receipt)
            : _selection(context),
      ),
    );
  }
}
