import 'package:flutter/material.dart';

import '../../design/behavior_states.dart';
import '../../design/makolo_components.dart';
import '../../design/makolo_patterns.dart';
import '../../design/makolo_theme.dart';
import '../../design/expansion_storage_boundary.dart';
import '../../presentation/contracts/space_presentation.dart';

class SpacePilotSurface extends StatelessWidget {
  const SpacePilotSurface({
    super.key,
    required this.payload,
    this.scrollScope,
    this.onInspectActivity,
  });
  final Map<String, dynamic> payload;
  final Object? scrollScope;
  final void Function(String activityId)? onInspectActivity;

  @override
  Widget build(BuildContext context) {
    final analytics = spaceMap(spaceMap(payload['sections'])?['analytics']);
    if (analytics == null) {
      return const MakoloEmptyState(
        title: 'Pilotage non autorisé ou indisponible.',
        icon: Icons.lock_outline,
      );
    }
    final signals = analytics['signals'] is List
        ? analytics['signals'] as List
        : const [];
    final metrics = analytics['metrics'] is List
        ? analytics['metrics'] as List
        : const [];
    final activityMetrics = analytics['activity_metrics'] is List
        ? analytics['activity_metrics'] as List
        : const [];
    final coverage = spaceMap(analytics['coverage']);
    final generated = DateTime.tryParse(
      spaceText(analytics['generated_at']) ?? '',
    )?.toLocal();
    final localization = MaterialLocalizations.of(context);
    final activityCoverage = spaceMap(analytics['activity_coverage']);
    final period = spaceText(analytics['period']);
    final money =
        spaceMap(payload['capabilities'])?['view_financials'] == true &&
            analytics['money'] is List
        ? analytics['money'] as List
        : const [];
    return ListView(
      key: PageStorageKey<Object>(('space-pilot-secondary', scrollScope)),
      padding: const EdgeInsets.all(MakoloSpacing.lg),
      children: [
        const MakoloDetailHeader(title: 'Que faut-il examiner ?'),
        Text(
          'Mesures de cet Espace',
          style: Theme.of(context).textTheme.labelLarge,
        ),
        if (generated != null)
          Text(
            'Observation du ${localization.formatMediumDate(generated)} à '
            '${localization.formatTimeOfDay(TimeOfDay.fromDateTime(generated), alwaysUse24HourFormat: true)}',
          ),
        Text(
          period == null
              ? 'Ces mesures ne comparent pas différentes périodes.'
              : 'Période : $period',
        ),
        const SizedBox(height: MakoloSpacing.md),
        if (analytics['state'] == 'insufficient_data')
          const MakoloEmptyState(
            title: 'Données insuffisantes',
            body: 'Les observations disponibles ne permettent pas encore d’interpréter le fonctionnement.',
          ),
        if (signals.isEmpty && analytics['state'] != 'insufficient_data')
          const Text(
            'Consultez les mesures ci-dessous. Elles ne suffisent pas à conclure sur une évolution.',
          ),
        for (final value in signals)
          if (spaceMap(value) case final Map<String, dynamic> signal)
            Padding(
              padding: const EdgeInsets.only(bottom: MakoloSpacing.md),
              child: MakoloCard(
                child: MakoloExpansionStorageBoundary(
                  child: ExpansionTile(
                    title: Text(spaceText(signal['title']) ?? 'Observation'),
                    subtitle: spaceText(signal['summary']) == null
                        ? null
                        : Text(spaceText(signal['summary'])!),
                    childrenPadding: const EdgeInsets.all(MakoloSpacing.md),
                    expandedCrossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (spaceText(signal['why']) case final String why)
                        Text(why),
                      const SizedBox(height: MakoloSpacing.sm),
                      if (spaceMap(signal['evidence'])
                          case final Map<String, dynamic> evidence)
                        Text(
                          '${spaceMetricLabels[evidence['metric_key']] ?? 'Mesure observée'} : ${evidence['value'] ?? 'Inconnu'}',
                        ),
                      if (spaceMap(signal['coverage'])
                          case final Map<String, dynamic> signalCoverage)
                        if (signalCoverage['kind'] == 'latest_visible_events' &&
                            signalCoverage['limit'] is num)
                          Text(
                            'Constat limité aux ${signalCoverage['limit']} derniers événements accessibles.',
                          ),
                      if (spaceMap(signal['contributors'])
                          case final Map<String, dynamic> contributors)
                        _WaitlistContributors(
                          contributors: contributors,
                          onInspectActivity: onInspectActivity,
                        ),
                      if (spaceText(signal['uncertainty'])
                          case final String uncertainty)
                        Padding(
                          padding: const EdgeInsets.only(top: MakoloSpacing.sm),
                          child: MakoloAttentionBlock(
                            title: 'Limites de cette observation',
                            body: uncertainty,
                            icon: Icons.info_outline,
                          ),
                        ),
                    ],
                  ),
                ),
              ),
            ),
        if (activityMetrics.isNotEmpty)
          MakoloExpansionStorageBoundary(
            child: ExpansionTile(
              title: const Text('Activités et démarches de cet Espace'),
              subtitle: activityCoverage?['kind'] == 'all_space_activities'
                  ? const Text('Ensemble des activités de cet Espace')
                  : null,
              children: [
                for (final value in activityMetrics)
                  if (spaceMap(value) case final Map<String, dynamic> metric)
                    _PilotMetricRow(metric: metric),
              ],
            ),
          ),
        MakoloExpansionStorageBoundary(
          child: ExpansionTile(
            title: const Text('Mesures des événements'),
            subtitle:
                coverage?['kind'] == 'latest_visible_events' &&
                    coverage?['limit'] is num
                ? Text(
                    'Jusqu’à ${coverage!['limit']} derniers événements accessibles',
                  )
                : null,
            children: [
              for (final value in metrics)
                if (spaceMap(value) case final Map<String, dynamic> metric)
                  _PilotMetricRow(metric: metric),
            ],
          ),
        ),
        if (money.isNotEmpty)
          MakoloExpansionStorageBoundary(
            child: ExpansionTile(
              title: const Text('Montants par devise'),
              children: [
                for (final value in money)
                  if (spaceMap(value) case final Map<String, dynamic> row)
                    ListTile(
                      title: Text(
                        spaceText(row['currency']) ?? 'Devise non précisée',
                      ),
                      subtitle: Text(
                        'Brut : ${row['gross'] ?? 'Inconnu'} · Remboursements : ${row['refunds'] ?? 'Inconnu'} · Net : ${row['net'] ?? 'Inconnu'}',
                      ),
                    ),
              ],
            ),
          ),
      ],
    );
  }
}

/// The analytics owner provides the rows and any separately authorized
/// Work references. Presentation never infers a right from a count.
class _WaitlistContributors extends StatelessWidget {
  const _WaitlistContributors({
    required this.contributors,
    this.onInspectActivity,
  });
  final Map<String, dynamic> contributors;
  final void Function(String activityId)? onInspectActivity;

  @override
  Widget build(BuildContext context) {
    final rows = contributors['items'];
    final established = contributors['state'] == 'known';
    if (rows is! List || rows.isEmpty) {
      return const Padding(
        padding: EdgeInsets.only(top: MakoloSpacing.sm),
        child: Text('Le détail des événements concernés n’est pas disponible.'),
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SizedBox(height: MakoloSpacing.md),
        Text(
          'Événements concernés',
          style: Theme.of(context).textTheme.titleSmall,
        ),
        for (final row in rows)
          if (spaceMap(row) case final Map<String, dynamic> item)
            if (spaceText(item['title']) case final String title)
              if (item['waiting_requests'] is int &&
                  (item['waiting_requests'] as int) > 0)
                Builder(
                  builder: (context) {
                    final ref = spaceMap(item['work_ref']);
                    final id = ref?['kind'] == 'activity'
                        ? spaceText(ref?['id'])
                        : null;
                    final inspect = id != null && onInspectActivity != null;
                    final waiting = item['waiting_requests'] as int;
                    return ListTile(
                      contentPadding: EdgeInsets.zero,
                      title: Text(title),
                      subtitle: Text(
                        waiting == 1
                            ? '1 demande en attente'
                            : '$waiting demandes en attente',
                      ),
                      trailing: inspect
                          ? const Icon(Icons.chevron_right_rounded)
                          : null,
                      onTap: id != null && onInspectActivity != null
                          ? () => onInspectActivity!(id)
                          : null,
                    );
                  },
                ),
        if (!established)
          const Text('Le détail de certaines demandes n’est pas établi.'),
      ],
    );
  }
}

/// Presents a supplied metric without converting an unknown fact to zero.
class _PilotMetricRow extends StatelessWidget {
  const _PilotMetricRow({required this.metric});

  final Map<String, dynamic> metric;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(
        horizontal: MakoloSpacing.md,
        vertical: MakoloSpacing.sm,
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            flex: 3,
            child: Text(spaceMetricLabels[metric['key']] ?? 'Mesure'),
          ),
          const SizedBox(width: MakoloSpacing.sm),
          Expanded(
            flex: 2,
            child: Text(
              spaceMetricValue(metric),
              textAlign: TextAlign.end,
              style: theme.textTheme.titleSmall,
            ),
          ),
        ],
      ),
    );
  }
}

class SpaceRelationshipCard extends StatelessWidget {
  const SpaceRelationshipCard({super.key, required this.row, this.onOpen});
  final Map<String, dynamic> row;
  final VoidCallback? onOpen;

  @override
  Widget build(BuildContext context) {
    final profile = spaceMap(row['profile']);
    final title =
        spaceText(row['identity']) ??
        spaceText(profile?['name']) ??
        spaceText(row['name']) ??
        spaceText(row['label']) ??
        'Relation';
    final relation = spaceText(row['relation_type']) ?? 'Relation';
    final owner = spaceText(row['owner_identity']);
    final state = spaceText(row['status']);
    final icon = switch (row['kind']) {
      'team_member' => Icons.badge_outlined,
      'group' || 'audience' => Icons.groups_outlined,
      'partner' => Icons.handshake_outlined,
      _ => Icons.person_outline,
    };
    return Padding(
      padding: const EdgeInsets.only(bottom: MakoloSpacing.sm),
      child: MakoloCard(
        onTap: onOpen,
        semanticLabel: '$title · $relation',
        child: Padding(
          padding: const EdgeInsets.all(MakoloSpacing.md),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(icon),
              const SizedBox(width: MakoloSpacing.md),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(title, style: Theme.of(context).textTheme.titleMedium),
                    Text(relation),
                    if (owner != null && owner != title) Text(owner),
                    if (state != null)
                      MakoloStatus(label: spaceStateLabel(state)),
                  ],
                ),
              ),
              if (onOpen != null) const Icon(Icons.chevron_right),
            ],
          ),
        ),
      ),
    );
  }
}

const spaceRelationshipSectionLabels = {
  'team': 'Équipe',
  'groups': 'Groupes',
  'crm_contacts': 'Contacts',
  'audiences': 'Audiences',
  'partners': 'Partenaires',
};
