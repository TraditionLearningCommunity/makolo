import 'dart:async';
import 'dart:math';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/runtime/app_runtime.dart';
import '../../network/api_error.dart';

/// Funding owns contribution validation and its PaymentObligation.
/// This native view never constructs a financial obligation locally.
class FundingContributionScreen extends StatefulWidget {
  const FundingContributionScreen({
    super.key,
    required this.runtime,
    required this.fundingId,
  });

  final AppRuntime runtime;
  final String fundingId;

  @override
  State<FundingContributionScreen> createState() =>
      _FundingContributionScreenState();
}

class _FundingContributionScreenState extends State<FundingContributionScreen> {
  final TextEditingController _amount = TextEditingController();
  String _reference = _newReference();

  Map<String, dynamic>? _funding;
  bool _loading = true;
  bool _submitting = false;
  String? _error;
  String? _obligationId;
  String? _attemptedAmount;
  String? _attemptedCurrency;

  static String _newReference() {
    final random = Random.secure();
    return List.generate(
      32,
      (_) => random.nextInt(16).toRadixString(16),
    ).join();
  }

  String get _interactionId =>
      'funding.contribution:${widget.runtime.session?.profileId ?? 'guest'}:${widget.fundingId}';

  Future<void> _initialize() async {
    final store = widget.runtime.interactions;
    if (widget.runtime.isAuthenticated && store != null) {
      try {
        final saved = await store.read(_interactionId);
        final reference = saved['client_reference'];
        final amount = saved['amount'];
        if (reference is String &&
            reference.isNotEmpty &&
            amount is String &&
            amount.isNotEmpty) {
          _reference = reference;
          _attemptedAmount = amount;
          _attemptedCurrency = saved['currency'] is String
              ? saved['currency'] as String
              : null;
          _amount.text = amount;
        }
      } on Object {
        // Server can still validate the current Funding contribution.
      }
    }
    if (mounted) await _load();
  }

  @override
  void initState() {
    super.initState();
    unawaited(_initialize());
  }

  @override
  void dispose() {
    _amount.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _funding = null;
      _error = null;
    });
    try {
      final api = widget.runtime.api;
      if (api == null) throw StateError('API unavailable');
      final id = Uri.encodeComponent(widget.fundingId);
      final response = widget.runtime.isAuthenticated
          ? await api.get('api/v1/funding/public/$id/')
          : await api.publicGet('api/v1/funding/public/$id/');
      final data = response.jsonObject();
      if (data['id'] != widget.fundingId ||
          data['currency'] is! String ||
          (data['currency'] as String).isEmpty) {
        throw const FormatException('Funding identity mismatch');
      }
      if (!mounted) return;
      setState(() {
        _funding = data;
        _loading = false;
      });
      // The contribution may already exist if the previous response was lost.
      if (widget.runtime.isAuthenticated && _attemptedAmount != null) {
        await _recoverContribution();
      }
    } on Object {
      if (!mounted) return;
      setState(() {
        _error = 'Ce financement n’est pas disponible.';
        _loading = false;
      });
      // A previously created personal obligation is independent of the
      // now-closed contribution window. Try only its recorded owner key.
      if (_attemptedAmount != null) await _recoverContribution();
    }
  }

  // true = exact existing owner contribution, false = explicit absence,
  // null = unverified; absence is never inferred from a transport error.
  Future<bool?> _recoverContribution() async {
    if (!widget.runtime.isAuthenticated) return null;
    final api = widget.runtime.api;
    if (api == null) return null;
    try {
      final id = Uri.encodeComponent(widget.fundingId);
      final key = Uri.encodeQueryComponent(_reference);
      final response = await api.get(
        'api/v1/funding/$id/contributions/?client_reference=$key',
      );
      final result = response.jsonObject();
      final contribution = result['contribution'];
      final attempted = num.tryParse(_attemptedAmount ?? '');
      if (result.containsKey('contribution') && contribution == null) {
        return false;
      }
      if (contribution is Map &&
          contribution['funding_id'] == widget.fundingId &&
          attempted != null &&
          num.tryParse(contribution['amount']?.toString() ?? '') == attempted &&
          (_attemptedCurrency == null ||
              contribution['currency'] == _attemptedCurrency)) {
        final obligation = contribution['payment_obligation_id'];
        if (obligation is String && obligation.isNotEmpty && mounted) {
          setState(() => _obligationId = obligation);
          final store = widget.runtime.interactions;
          if (store != null) {
            unawaited(store.clear(_interactionId).catchError((Object _) {}));
          }
          context.push(
            '/payments/obligations/${Uri.encodeComponent(obligation)}',
          );
          return true;
        }
      }
    } on Object {
      // Unknown state: future attempts reuse the same client reference.
    }
    return null;
  }

  Future<void> _contribute() async {
    if (_submitting || _funding?['accepts_contributions'] != true) return;
    if (!widget.runtime.isAuthenticated) {
      widget.runtime.recovery.requireAuthentication(
        '/funding/${widget.fundingId}/contribute',
      );
      context.push('/login');
      return;
    }
    final currency = _funding?['currency'];
    if (currency is! String || currency.isEmpty) return;
    final value = _amount.text.trim().replaceAll(',', '.');
    if (!RegExp(r'^\d+(\.\d{1,2})?$').hasMatch(value) ||
        (num.tryParse(value) ?? 0) <= 0) {
      setState(() => _error = 'Indiquez un montant valide.');
      return;
    }
    final minimum = num.tryParse(
      _funding?['minimum_contribution']?.toString() ?? '',
    );
    final maximum = num.tryParse(
      _funding?['maximum_contribution']?.toString() ?? '',
    );
    final amount = num.parse(value);
    if (_attemptedAmount == null &&
        ((minimum != null && amount < minimum) ||
            (maximum != null && amount > maximum))) {
      setState(() => _error = 'Montant hors des limites du financement.');
      return;
    }
    if (_attemptedCurrency != null && _attemptedCurrency != currency) {
      final recovery = await _recoverContribution();
      if (!mounted || recovery == true) return;
      if (recovery == false) {
        await _resetRejectedAttempt();
        if (mounted) {
          setState(
            () => _error =
                'La devise a changé. Vérifiez le montant avant de contribuer.',
          );
        }
      } else {
        setState(
          () => _error = 'La contribution précédente doit être vérifiée avant de continuer.',
        );
      }
      return;
    }
    if (_attemptedAmount != null && _attemptedAmount != value) {
      setState(() => _error = 'Réessayez avec le montant initial.');
      return;
    }
    setState(() {
      _attemptedAmount = value;
      _attemptedCurrency = currency;
      _submitting = true;
      _error = null;
    });
    final store = widget.runtime.interactions;
    if (store != null) {
      try {
        await store.save(_interactionId, {
          'client_reference': _reference,
          'amount': value,
          'currency': currency,
        });
      } on Object {
        // No financial success is inferred from a local write.
      }
    }
    try {
      final id = Uri.encodeComponent(widget.fundingId);
      final response = await widget.runtime.api!.post(
        'api/v1/funding/$id/contributions/',
        body: {
          'amount': value,
          'client_reference': _reference,
          'expected_currency': currency,
        },
      );
      final data = response.jsonObject();
      final obligation = data['payment_obligation_id'];
      if (obligation is! String ||
          obligation.isEmpty ||
          data['funding_id'] != widget.fundingId ||
          data['currency'] != currency ||
          num.tryParse(data['amount']?.toString() ?? '') != amount) {
        throw const FormatException('Obligation identity missing');
      }
      _obligationId = obligation;
      if (!mounted) return;
      if (store != null) {
        unawaited(store.clear(_interactionId).catchError((Object _) {}));
      }
      context.push('/payments/obligations/${Uri.encodeComponent(obligation)}');
    } on Object catch (error) {
      final recovery = await _recoverContribution();
      if (!mounted || _obligationId != null) return;
      if (error is MakoloApiError &&
          error.statusCode == 400 &&
          recovery == false) {
        await _resetRejectedAttempt();
        if (!mounted) return;
        await _load();
        if (mounted) {
          setState(
            () => _error =
                'Vérifiez les conditions et le montant avant de contribuer.',
          );
        }
      } else if (error is MakoloApiError &&
          const {401, 403, 404}.contains(error.statusCode)) {
        setState(() {
          _funding = null;
          _error = 'Ce financement n’est plus disponible dans ce contexte.';
        });
      } else {
        setState(() {
          _error =
              'Contribution à vérifier. Réessayez sans changer le montant.';
        });
      }
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  Future<void> _resetRejectedAttempt() async {
    final store = widget.runtime.interactions;
    if (store != null) {
      try {
        await store.clear(_interactionId);
      } on Object {
        /* no new success inferred */
      }
    }
    if (!mounted) return;
    setState(() {
      _reference = _newReference();
      _attemptedAmount = null;
      _attemptedCurrency = null;
    });
  }

  @override
  Widget build(BuildContext context) {
    final funding = _funding;
    return Scaffold(
      appBar: AppBar(title: const Text('Contribuer')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          if (_loading)
            const Center(child: CircularProgressIndicator())
          else if (funding == null)
            OutlinedButton(onPressed: _load, child: const Text('Réessayer'))
          else ...[
            Text(
              funding['title']?.toString() ?? 'Financement',
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            if ((funding['description'] ?? '').toString().isNotEmpty) ...[
              const SizedBox(height: 12),
              Text(funding['description'].toString()),
            ],
            if ((funding['operator_name']?.toString() ?? '').isNotEmpty)
              Text('Porté par ${funding['operator_name']}'),
            const SizedBox(height: 20),
            if (funding['raised_amount'] != null)
              Text(
                'Réuni : ${funding['raised_amount']} ${funding['currency']}',
              ),
            if (funding['target_amount'] != null)
              Text(
                'Objectif : ${funding['target_amount']} ${funding['currency']?.toString() ?? ''}',
              ),
            if (funding['exceeded_amount'] != null &&
                (num.tryParse(funding['exceeded_amount'].toString()) ?? 0) > 0)
              Text(
                'Objectif dépassé de ${funding['exceeded_amount']} ${funding['currency']}',
              )
            else if (funding['target_reached'] == true)
              const Text('Objectif atteint')
            else if (funding['remaining_amount'] != null)
              Text(
                'Reste à réunir : ${funding['remaining_amount']} ${funding['currency']}',
              ),
            const SizedBox(height: 20),
            Text(
              'Conditions de contribution',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            Text('Devise : ${funding['currency']}'),
            if (funding['opens_at_label'] is String)
              Text('Ouverture : ${funding['opens_at_label']}'),
            if (funding['closes_at_label'] is String)
              Text('Clôture : ${funding['closes_at_label']}'),
            const SizedBox(height: 12),
            if (funding['accepts_contributions'] == true) ...[
              TextField(
                controller: _amount,
                enabled:
                    !_submitting &&
                    _obligationId == null &&
                    _attemptedAmount == null,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                decoration: InputDecoration(
                  labelText:
                      'Montant (${funding['currency']?.toString() ?? ''})',
                  helperText: _limitLabel(funding),
                ),
              ),
              const SizedBox(height: 20),
              FilledButton.icon(
                onPressed: _submitting || _obligationId != null
                    ? null
                    : _contribute,
                icon: const Icon(Icons.volunteer_activism_outlined),
                label: Text(
                  _submitting
                      ? 'Contribution en cours…'
                      : widget.runtime.isAuthenticated
                      ? 'Continuer vers le paiement'
                      : 'Se connecter pour contribuer',
                ),
              ),
              if (_obligationId case final id?) ...[
                const SizedBox(height: 12),
                OutlinedButton(
                  onPressed: () => context.push(
                    '/payments/obligations/${Uri.encodeComponent(id)}',
                  ),
                  child: const Text('Voir mon paiement'),
                ),
              ],
            ] else
              const Text('Ce financement n’accepte plus de contributions.'),
          ],
          if (_error case final error?) ...[
            const SizedBox(height: 12),
            Text(
              error,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
          ],
        ],
      ),
    );
  }

  String? _limitLabel(Map<String, dynamic> data) {
    final minimum = data['minimum_contribution'];
    final maximum = data['maximum_contribution'];
    if (minimum == null && maximum == null) return null;
    if (minimum != null && maximum != null) {
      return 'De $minimum à $maximum';
    }
    return minimum != null ? 'Minimum : $minimum' : 'Maximum : $maximum';
  }
}
