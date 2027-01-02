import 'dart:async';

import 'package:flutter/material.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../design/action_controls.dart';
import '../../design/makolo_components.dart';
import '../../design/makolo_theme.dart';
import '../../network/api_error.dart';

/// Operator claims are fetched from Trust, never inferred from the public
/// badge. The private response is not persisted in the Nous projection.
class SpaceUsTrustFacts extends StatefulWidget {
  const SpaceUsTrustFacts({
    super.key,
    required this.runtime,
    required this.space,
    required this.ownerPath,
    required this.publicClaims,
  });

  final AppRuntime runtime;
  final SpaceActorIdentity space;
  final String? ownerPath;
  final Object? publicClaims;

  @override
  State<SpaceUsTrustFacts> createState() => _SpaceUsTrustFactsState();
}

class _SpaceUsTrustFactsState extends State<SpaceUsTrustFacts> {
  List<Map<String, dynamic>>? _claims;
  bool _loading = false;
  bool _denied = false;
  bool? _hasMore;
  int _version = 0;

  String get _expectedPath =>
      '/api/v1/trust/spaces/${widget.space.id}/operator/';

  @override
  void initState() {
    super.initState();
    widget.runtime.actorContext?.addListener(_actorChanged);
    unawaited(_load());
  }

  @override
  void didUpdateWidget(covariant SpaceUsTrustFacts oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.runtime.actorContext != widget.runtime.actorContext) {
      oldWidget.runtime.actorContext?.removeListener(_actorChanged);
      widget.runtime.actorContext?.addListener(_actorChanged);
    }
    if (oldWidget.runtime != widget.runtime ||
        oldWidget.space != widget.space ||
        oldWidget.ownerPath != widget.ownerPath) {
      _version++;
      _claims = null;
      _hasMore = null;
      _denied = false;
      _loading = false;
      unawaited(_load());
    }
  }

  @override
  void dispose() {
    _version++;
    widget.runtime.actorContext?.removeListener(_actorChanged);
    super.dispose();
  }

  void _actorChanged() {
    if (!mounted) return;
    _version++;
    setState(() {
      _claims = null;
      _hasMore = null;
      _denied = false;
      _loading = false;
    });
    unawaited(_load());
  }

  bool _scopeMatches(AppRuntime runtime, ActorContext? actor, int version) =>
      mounted &&
      version == _version &&
      identical(runtime, widget.runtime) &&
      !runtime.isClosed &&
      actor is SpaceActorContext &&
      actor.space == widget.space &&
      actor == runtime.actorContext?.value &&
      widget.ownerPath == _expectedPath;

  Future<void> _load() async {
    final runtime = widget.runtime;
    final session = runtime.session;
    final actor = runtime.actorContext?.value;
    final api = runtime.api;
    final version = ++_version;
    if (session == null ||
        api == null ||
        !_scopeMatches(runtime, actor, version)) {
      return;
    }
    setState(() {
      _claims = null;
      _hasMore = null;
      _denied = false;
      _loading = true;
    });
    try {
      final response = await api.getForSession(
        _expectedPath.substring(1),
        expectedSession: session,
      );
      final data = response.jsonObject();
      final subject = _map(data['subject']);
      final links = _map(data['links']);
      if (subject?['type'] != 'space' ||
          subject?['id'] != widget.space.id ||
          links?['self'] != _expectedPath ||
          data['claims'] is! List ||
          (data['claims'] as List).length > 50) {
        throw const FormatException('Invalid owner Trust summary');
      }
      final rows = <Map<String, dynamic>>[];
      for (final raw in data['claims'] as List) {
        final row = _map(raw);
        if (row == null || row['id'] is! String || row['status'] is! String) {
          throw const FormatException('Invalid owner Trust claim');
        }
        // Retain only the fields rendered in this surface.
        rows.add({
          'id': row['id'],
          'claim_type': row['claim_type'],
          'claim_label': row['claim_label'],
          'status': row['status'],
          'status_label': row['status_label'],
          'currently_verified': row['currently_verified'],
          'valid_until': row['valid_until'],
          'requested_at': row['requested_at'],
        });
      }
      if (!_scopeMatches(runtime, actor, version)) return;
      final sameSession = session.sameLineage(
        await runtime.tokens.readSession(),
      );
      if (!_scopeMatches(runtime, actor, version)) return;
      if (!sameSession) {
        setState(() => _loading = false);
        return;
      }
      final coverage = _map(data['claims_coverage']);
      setState(() {
        _claims = rows;
        _hasMore = coverage?['has_more'] is bool
            ? coverage!['has_more'] as bool
            : null;
        _loading = false;
      });
    } on Object catch (error) {
      if (!_scopeMatches(runtime, actor, version)) return;
      setState(() {
        _claims = null;
        _hasMore = null;
        _loading = false;
        _denied =
            error is MakoloApiError &&
            const {401, 403, 404}.contains(error.statusCode);
      });
    }
  }

  static Map<String, dynamic>? _map(Object? value) =>
      value is Map ? Map<String, dynamic>.from(value) : null;

  String _label(Map<String, dynamic> claim) =>
      claim['claim_label']?.toString() ??
      switch (claim['claim_type']) {
        'organization_identity' => 'Identité de l’Espace',
        'profile_identity' => 'Identité du Profil',
        'contact' => 'Coordonnées',
        _ => 'Vérification',
      };

  String _status(Map<String, dynamic> claim) =>
      claim['status_label']?.toString() ??
      switch (claim['status']) {
        'requested' => 'Demandée',
        'under_review' => 'En revue',
        'verified' => 'Vérifiée',
        'rejected' => 'Rejetée',
        'expired' => 'Expirée',
        'revoked' => 'Révoquée',
        _ => 'État non renseigné',
      };

  Widget _card(
    Map<String, dynamic> claim, {
    required bool operatorFact,
  }) => Padding(
    padding: const EdgeInsets.only(bottom: MakoloSpacing.sm),
    child: MakoloCard(
      padding: const EdgeInsets.all(MakoloSpacing.md),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(_label(claim), style: Theme.of(context).textTheme.titleSmall),
          Text(operatorFact ? 'Décision : ${_status(claim)}' : _status(claim)),
          if (operatorFact &&
              claim['status'] == 'verified' &&
              claim['currently_verified'] == false)
            const Text('Vérification non active à la consultation.'),
          if (claim['valid_until'] != null)
            Text('Fin de validité annoncée : ${claim['valid_until']}'),
        ],
      ),
    ),
  );

  @override
  Widget build(BuildContext context) {
    final rows = _claims;
    final publicRows = widget.publicClaims;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'Vérifications publiques',
          style: Theme.of(context).textTheme.titleMedium,
        ),
        if (publicRows is List && publicRows.isEmpty)
          const Text(
            'Aucune vérification publique active dans les informations reçues.',
          )
        else if (publicRows is List)
          for (final item in publicRows)
            if (_map(item) case final row?)
              _card(row, operatorFact: false)
            else
              const Text('Vérifications publiques indisponibles.'),
        const SizedBox(height: MakoloSpacing.lg),
        Text(
          'Suivi des vérifications',
          style: Theme.of(context).textTheme.titleMedium,
        ),
        if (_loading)
          const LinearProgressIndicator()
        else if (_denied)
          const Text(
            'Le suivi des vérifications n’est pas accessible avec vos droits actuels.',
          )
        else if (rows == null)
          const Text(
            'Le suivi des vérifications est indisponible pour le moment.',
          )
        else ...[
          if (rows.isEmpty && _hasMore == false)
            const Text('Aucune demande de vérification enregistrée.')
          else if (rows.isEmpty)
            const Text('Aucune demande dans les informations reçues.'),
          for (final row in rows) _card(row, operatorFact: true),
          if (_hasMore != false)
            const Text(
              'Le suivi affiché ne couvre pas nécessairement toutes les demandes.',
            ),
        ],
        if (!_loading &&
            widget.ownerPath == _expectedPath &&
            widget.runtime.api != null)
          MakoloActionButton(
            label: rows == null ? 'Réessayer' : 'Actualiser le suivi',
            onPressed: _load,
            appearance: MakoloActionAppearance.quiet,
          ),
      ],
    );
  }
}
