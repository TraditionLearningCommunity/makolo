import 'package:flutter/material.dart';

import '../../design/makolo_theme.dart';
import '../../features/discovery/discovery_selector.dart';
import 'discovery_n2_model.dart';

/// N2 shows only facts from the current admitted owner projection. N1 remains
/// intentionally compact; read-only owner depths still re-check permissions.
class DiscoveryN2DepthSection extends StatelessWidget {
  const DiscoveryN2DepthSection({
    super.key,
    required this.item,
    this.onOpenOccurrence,
    this.onStartAssistance,
    this.onOpenCondition,
  });

  final DiscoveryItemPresentation item;
  final ValueChanged<String>? onOpenOccurrence;
  final ValueChanged<String>? onStartAssistance;
  final ValueChanged<String>? onOpenCondition;

  static String? _assistancePath(Map service, DiscoveryItemPresentation item) {
    final identity = item.wire['identity'];
    final resource = identity is Map ? identity['resource'] : null;
    final opportunity = resource is Map && resource['kind'] == 'opportunity'
        ? resource['id']
        : null;
    final id = service['id'];
    final links = service['links'];
    if (opportunity is! String || id is! String || links is! Map) return null;
    final uri = Uri.tryParse(links['native']?.toString() ?? '');
    if (uri == null ||
        uri.hasScheme ||
        uri.hasAuthority ||
        uri.hasFragment ||
        uri.path != '/services/$id/start' ||
        uri.queryParameters.length != 1 ||
        uri.queryParameters['opportunity'] != opportunity) {
      return null;
    }
    return uri.toString();
  }

  static final _uuid = RegExp(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$',
  );

  static String? _conditionPath(
    Map condition,
    Map opportunity,
    DiscoveryItemPresentation item,
  ) {
    // A personal continuation is only valid for the admitted revision and
    // the same active Journey. A public Requirement id is not an Assessment.
    final continuation = condition['condition_continuation'];
    final identity = item.wire['identity'];
    final resource = identity is Map ? identity['resource'] : null;
    final revision = identity is Map ? identity['revision'] : null;
    final journey = item.wire['journey_continuation'];
    final journeyResource = journey is Map ? journey['resource'] : null;
    if (item.family != 'opportunity' ||
        resource is! Map ||
        resource['kind'] != 'opportunity' ||
        resource['id'] != item.id ||
        revision is! Map ||
        revision['kind'] != 'opportunity_revision' ||
        revision['id'] != opportunity['revision_id'] ||
        journey is! Map ||
        journey['state'] != 'active' ||
        journeyResource is! Map ||
        journeyResource['kind'] != 'journey' ||
        continuation is! Map ||
        !const {
          'unassessed',
          'pending',
          'unsatisfied',
        }.contains(condition['state'])) {
      return null;
    }
    final journeyId = continuation['journey_id'];
    final assessmentId = continuation['assessment_id'];
    final requirementId = continuation['requirement_id'];
    final revisionId = continuation['revision_id'];
    final links = continuation['links'];
    if (journeyId is! String ||
        assessmentId is! String ||
        requirementId is! String ||
        revisionId is! String ||
        ![
          journeyId,
          assessmentId,
          requirementId,
          revisionId,
        ].every(_uuid.hasMatch) ||
        journeyId != journeyResource['id'] ||
        requirementId != condition['id'] ||
        revisionId != revision['id'] ||
        links is! Map) {
      return null;
    }
    final path = '/journeys/$journeyId/requirements/$assessmentId';
    if (links['native'] != path || links['detail'] != '/api/v1/me$path/') {
      return null;
    }
    return path;
  }

  @override
  Widget build(BuildContext context) {
    final depth = DiscoveryN2Depth(item);
    final rawOpportunity = item.wire['opportunity_context'];
    final opportunity = rawOpportunity is Map ? rawOpportunity : null;
    final rawFunding = item.wire['funding_context'];
    final financing =
        item.family == 'funding_activity' &&
            rawFunding is Map &&
            rawFunding['activity_id'] == item.id &&
            rawFunding['currency'] is String
        ? rawFunding
        : null;
    final rawObtention = item.wire['obtention_context'];
    final obtaining =
        item.family == 'activity' &&
            rawObtention is Map &&
            rawObtention['activity_id'] == item.id &&
            rawObtention['configuration_version'] is int
        ? rawObtention
        : null;
    if (opportunity == null &&
        financing == null &&
        obtaining == null &&
        depth.assessments.isEmpty &&
        depth.variants.isEmpty &&
        depth.relations.isEmpty &&
        depth.freshness == null) {
      return const SizedBox.shrink();
    }
    final theme = Theme.of(context);
    final comparison = depth.comparisonRows;

    return Padding(
      key: const Key('discover-n2-depth'),
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (financing != null) ...[
            Text(
              'Conditions de contribution',
              style: theme.textTheme.titleMedium,
            ),
            Text('Devise : ${financing['currency']}'),
            if (financing['minimum_contribution'] != null)
              Text(
                'Minimum : ${financing['minimum_contribution']} ${financing['currency']}',
              ),
            if (financing['maximum_contribution'] != null)
              Text(
                'Maximum : ${financing['maximum_contribution']} ${financing['currency']}',
              ),
            if (financing['opens_at_label'] is String)
              Text('Ouverture : ${financing['opens_at_label']}'),
            if (financing['closes_at_label'] is String)
              Text('Clôture : ${financing['closes_at_label']}'),
            if (financing['accepts_contributions'] == false)
              const Text('Contributions fermées.'),
            const SizedBox(height: MakoloSpacing.sm),
          ],
          if (obtaining != null) ...[
            if ((obtaining['result_label']?.toString() ?? '').isNotEmpty) ...[
              Text('Résultat attendu', style: theme.textTheme.titleMedium),
              Text(obtaining['result_label'].toString()),
              const SizedBox(height: MakoloSpacing.sm),
            ],
            if (obtaining['requirements'] is List &&
                (obtaining['requirements'] as List).isNotEmpty) ...[
              Text('Conditions publiées', style: theme.textTheme.titleMedium),
              for (final condition
                  in (obtaining['requirements'] as List).whereType<Map>())
                Padding(
                  padding: const EdgeInsets.only(bottom: MakoloSpacing.sm),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        condition['title']?.toString() ?? '',
                        style: theme.textTheme.titleSmall,
                      ),
                      Text(
                        '${condition['is_mandatory'] == true ? 'Obligatoire' : 'Facultative'} · À confirmer dans la démarche',
                      ),
                      if ((condition['description']?.toString() ?? '')
                          .isNotEmpty)
                        Text(condition['description'].toString()),
                    ],
                  ),
                ),
            ],
          ],
          if (opportunity != null) ...[
            Text('Conditions publiées', style: theme.textTheme.titleMedium),
            const SizedBox(height: MakoloSpacing.sm),
            if (opportunity['requirements'] is List &&
                (opportunity['requirements'] as List).isNotEmpty)
              for (final condition
                  in (opportunity['requirements'] as List).whereType<Map>())
                Padding(
                  padding: const EdgeInsets.only(bottom: MakoloSpacing.sm),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        condition['title']?.toString() ?? '',
                        style: theme.textTheme.titleSmall,
                      ),
                      Text(
                        '${condition['mandatory'] == true ? 'Obligatoire' : 'Facultative'} · '
                        '${condition['assessment_label'] is String && (condition['assessment_label'] as String).isNotEmpty ? 'Dans ma démarche : ${condition['assessment_label']}' : 'À confirmer pour vous'}',
                      ),
                      if ((condition['description']?.toString() ?? '')
                          .isNotEmpty)
                        Text(condition['description'].toString()),
                      if (onOpenCondition != null)
                        if (_conditionPath(condition, opportunity, item)
                            case final path?)
                          OutlinedButton(
                            key: ValueKey(
                              'discover-condition-${condition['id']}',
                            ),
                            onPressed: () => onOpenCondition!(path),
                            child: const Text(
                              'Voir cette condition dans ma démarche',
                            ),
                          ),
                    ],
                  ),
                )
            else
              const Text('Aucune condition détaillée n’a été publiée.'),
            if ((opportunity['application_instructions']?.toString() ?? '')
                .isNotEmpty) ...[
              const SizedBox(height: MakoloSpacing.md),
              Text('Comment candidater', style: theme.textTheme.titleMedium),
              Text(opportunity['application_instructions'].toString()),
            ],
            if (opportunity['zones'] is List)
              for (final zone
                  in (opportunity['zones'] as List).whereType<Map>())
                Text('${zone['label']} : ${zone['name']}'),
            if (opportunity['remote_allowed'] is bool)
              Text(
                opportunity['remote_allowed'] == true
                    ? 'À distance : Oui'
                    : 'À distance : Non',
              ),
            if (onStartAssistance != null &&
                opportunity['assistance_services'] is List &&
                (opportunity['assistance_services'] as List).isNotEmpty) ...[
              const SizedBox(height: MakoloSpacing.md),
              Text(
                'Accompagnement disponible',
                style: theme.textTheme.titleMedium,
              ),
              const Text(
                'Ces services acceptent les demandes liées à une opportunité. Vérifiez leurs modalités avant de commencer.',
              ),
              for (final service
                  in (opportunity['assistance_services'] as List)
                      .whereType<Map>())
                if (_assistancePath(service, item) case final path?)
                  Padding(
                    padding: const EdgeInsets.symmetric(
                      vertical: MakoloSpacing.xs,
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(service['title']?.toString() ?? ''),
                        if ((service['operator']?.toString() ?? '').isNotEmpty)
                          Text(service['operator'].toString()),
                        OutlinedButton(
                          onPressed: () => onStartAssistance!(path),
                          child: const Text('Préparer ma démarche'),
                        ),
                      ],
                    ),
                  ),
              if (opportunity['assistance_services_has_more'] == true)
                const Text(
                  'Premiers accompagnements disponibles. Vous pouvez aussi rechercher les autres services dans Découvrir.',
                ),
            ],
          ],
          if (depth.assessments.isNotEmpty) ...[
            Text('Ce qui est établi', style: theme.textTheme.titleMedium),
            const SizedBox(height: MakoloSpacing.sm),
            for (final group in const [
              ('favorable', 'Points favorables', Icons.check_circle_outline),
              ('limiting', 'Points à considérer', Icons.info_outline),
              ('unknown', 'Informations non établies', Icons.help_outline),
            ])
              if (depth.assessments.any((a) => a.state == group.$1))
                Padding(
                  key: ValueKey('discover-n2-assessment-${group.$1}'),
                  padding: const EdgeInsets.only(bottom: MakoloSpacing.sm),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(group.$2, style: theme.textTheme.titleSmall),
                      const SizedBox(height: MakoloSpacing.xs),
                      for (final fact in depth.assessments.where(
                        (a) => a.state == group.$1,
                      ))
                        Padding(
                          padding: const EdgeInsets.symmetric(
                            vertical: MakoloSpacing.micro,
                          ),
                          child: Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Icon(
                                group.$3,
                                size: 18,
                                color: theme.colorScheme.onSurfaceVariant,
                              ),
                              const SizedBox(width: MakoloSpacing.sm),
                              Expanded(child: Text(fact.label)),
                            ],
                          ),
                        ),
                    ],
                  ),
                ),
          ],
          if (depth.variants.isNotEmpty) ...[
            const SizedBox(height: MakoloSpacing.sm),
            Text(
              item.routeLabel == null
                  ? 'Sessions et réalisations proposées'
                  : 'Départs et réalisations proposés',
              style: theme.textTheme.titleMedium,
            ),
            const SizedBox(height: MakoloSpacing.xs),
            for (var index = 0; index < depth.variants.length; index++)
              Card(
                key: ValueKey(
                  'discover-n2-variant-${depth.variants[index].id}',
                ),
                child: Padding(
                  padding: const EdgeInsets.all(MakoloSpacing.md),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Variante ${index + 1}',
                        style: theme.textTheme.titleSmall,
                      ),
                      if (depth.variants[index].start != null)
                        Text('Début : ${depth.variants[index].start}'),
                      if (depth.variants[index].end != null)
                        Text('Fin : ${depth.variants[index].end}'),
                      for (final place in depth.variants[index].places)
                        Text('Lieu : $place'),
                      if (depth.variants[index].start == null &&
                          depth.variants[index].end == null &&
                          depth.variants[index].places.isEmpty)
                        Text(
                          'Date et lieu non renseignés dans cette variante.',
                          style: theme.textTheme.bodySmall,
                        ),
                      if (onOpenOccurrence != null) ...[
                        const SizedBox(height: MakoloSpacing.xs),
                        TextButton.icon(
                          key: ValueKey(
                            'discover-n2-owner-occurrence-${depth.variants[index].id}',
                          ),
                          onPressed: () =>
                              onOpenOccurrence!(depth.variants[index].id),
                          icon: const Icon(Icons.open_in_new_rounded),
                          label: const Text('Consulter cette réalisation'),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
          ],
          if (comparison.isNotEmpty) ...[
            const SizedBox(height: MakoloSpacing.md),
            Text(
              'Comparer les variantes connues',
              style: theme.textTheme.titleMedium,
            ),
            const SizedBox(height: MakoloSpacing.xs),
            Text(
              'Seules les dimensions renseignées pour toutes les variantes '
              'sont affichées. Aucune option n’est classée.',
              style: theme.textTheme.bodySmall,
            ),
            SingleChildScrollView(
              key: const Key('discover-n2-conditional-comparison'),
              scrollDirection: Axis.horizontal,
              child: DataTable(
                columns: [
                  const DataColumn(label: Text('Fait')),
                  for (var i = 0; i < depth.variants.length; i++)
                    DataColumn(label: Text('Variante ${i + 1}')),
                ],
                rows: [
                  for (final row in comparison)
                    DataRow(
                      cells: [
                        DataCell(Text(row.label)),
                        for (final value in row.values) DataCell(Text(value)),
                      ],
                    ),
                ],
              ),
            ),
          ],
          if (depth.relations.isNotEmpty) ...[
            const SizedBox(height: MakoloSpacing.md),
            Text('Relations indiquées', style: theme.textTheme.titleMedium),
            for (final relation in depth.relations)
              Padding(
                padding: const EdgeInsets.only(top: MakoloSpacing.xs),
                child: Text(relation),
              ),
            Text(
              'Une relation ne signifie pas nécessairement une alternative.',
              style: theme.textTheme.bodySmall,
            ),
          ],
          if (depth.freshness != null) ...[
            const SizedBox(height: MakoloSpacing.md),
            Text(
              'Vérification : ${depth.freshness}',
              style: theme.textTheme.bodySmall,
            ),
          ],
        ],
      ),
    );
  }
}
