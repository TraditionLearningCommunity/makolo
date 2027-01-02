import 'package:flutter/material.dart';

import '../../design/action_controls.dart';
import '../../design/makolo_components.dart';
import '../../design/makolo_theme.dart';

/// Shared read/decision presentation. The caller supplies only the facts and
/// capabilities established by its owner endpoint. This widget never loads,
/// mutates, projects authority or correlates across actor contexts.
class JourneyRequestOwnerContent extends StatelessWidget {
  const JourneyRequestOwnerContent({
    super.key,
    required this.title,
    required this.statusLabel,
    required this.canDecide,
    required this.onDecision,
    this.scopeLabel,
    this.purposeLabel,
    this.requesterName,
    this.beneficiaryName,
    this.submittedAt,
    this.expiresAt,
    this.message,
    this.stateExplanation,
  });

  final String title;
  final String statusLabel;
  final String? scopeLabel, purposeLabel, requesterName, beneficiaryName;
  final DateTime? submittedAt, expiresAt;
  final String? message, stateExplanation;
  final bool canDecide;
  final ValueChanged<String> onDecision;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      if (scopeLabel != null) ...[
        Text(scopeLabel!, style: Theme.of(context).textTheme.labelLarge),
        const SizedBox(height: MakoloSpacing.sm),
      ],
      Semantics(
        header: true,
        child: Text(title, style: Theme.of(context).textTheme.headlineMedium),
      ),
      const SizedBox(height: MakoloSpacing.lg),
      MakoloSection(
        title: 'État établi',
        child: MakoloCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              MakoloStatus(label: statusLabel),
              if (purposeLabel != null) ...[
                const SizedBox(height: MakoloSpacing.md),
                Text(purposeLabel!),
              ],
              if (requesterName != null) Text('Demandeur : $requesterName'),
              if (beneficiaryName != null)
                Text('Bénéficiaire : $beneficiaryName'),
              if (submittedAt != null)
                Text(
                  'Reçue le ${MaterialLocalizations.of(context).formatMediumDate(submittedAt!.toLocal())}',
                ),
              if (expiresAt != null)
                Text(
                  'Échéance : ${MaterialLocalizations.of(context).formatMediumDate(expiresAt!.toLocal())}',
                ),
              if (stateExplanation != null) ...[
                const SizedBox(height: MakoloSpacing.md),
                Text(stateExplanation!),
              ],
            ],
          ),
        ),
      ),
      if (message?.trim().isNotEmpty == true) ...[
        const SizedBox(height: MakoloSpacing.lg),
        MakoloSection(
          title: 'Message',
          child: MakoloCard(child: Text(message!)),
        ),
      ],
      if (canDecide) ...[
        const SizedBox(height: MakoloSpacing.lg),
        MakoloActionButton(
          label: 'Approuver',
          appearance: MakoloActionAppearance.primary,
          onPressed: () => onDecision('approve'),
          icon: Icons.check_circle_outline_rounded,
        ),
        const SizedBox(height: MakoloSpacing.sm),
        MakoloActionButton(
          label: 'Refuser',
          appearance: MakoloActionAppearance.danger,
          onPressed: () => onDecision('reject'),
          icon: Icons.cancel_outlined,
        ),
      ],
    ],
  );
}

Future<bool?> confirmJourneyRequestDecision(
  BuildContext context, {
  required String decision,
  required String message,
}) => showDialog<bool>(
  context: context,
  builder: (dialog) => AlertDialog(
    title: const Text('Confirmer votre décision'),
    content: Text(message),
    actions: [
      MakoloActionButton(
        label: 'Annuler',
        appearance: MakoloActionAppearance.quiet,
        onPressed: () => Navigator.of(dialog).pop(false),
      ),
      MakoloActionButton(
        label: 'Confirmer',
        appearance: decision == 'approve'
            ? MakoloActionAppearance.primary
            : MakoloActionAppearance.danger,
        onPressed: () => Navigator.of(dialog).pop(true),
      ),
    ],
  ),
);
