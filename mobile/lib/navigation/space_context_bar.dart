import 'package:flutter/material.dart';

import '../app/providers.dart';
import '../app/runtime/actor_context.dart';
import '../app/runtime/actor_context_controller.dart';
import '../data/local/profile_store.dart';
import '../design/behavior_primitives.dart';
import '../design/makolo_theme.dart';
import '../features/space/space_repository.dart';
import 'actor_selector.dart';

class MakoloSpaceContextBar extends StatelessWidget {
  const MakoloSpaceContextBar({
    super.key,
    required this.runtime,
    required this.actor,
  });

  final AppRuntime runtime;
  final SpaceActorContext actor;

  @override
  Widget build(BuildContext context) {
    final repository = runtime.space;
    if (repository == null) return const SizedBox.shrink();

    return StreamBuilder<List<SpaceSummary>>(
      key: ValueKey(runtime),
      stream: repository.watchInventory(),
      builder: (context, inventorySnapshot) => StreamBuilder<StoredProjection?>(
        key: ValueKey(actor.space.id),
        stream: repository.watchWorkspace(actor.space),
        builder: (context, workspaceSnapshot) {
          final spaces = inventorySnapshot.data ?? const <SpaceSummary>[];
          final bootstrap = _bootstrapForSpace(
            workspaceSnapshot.data,
            actor.space,
          );
          final spaceName = _spaceName(spaces, bootstrap);

          return Material(
            color: Theme.of(context).colorScheme.surface,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(
                MakoloSpacing.md,
                MakoloSpacing.xs,
                MakoloSpacing.md,
                MakoloSpacing.sm,
              ),
              child: LayoutBuilder(
                builder: (context, constraints) {
                  // Give the actor and perspective full readable labels on
                  // compact phones instead of truncating the authority scope.
                  final width = constraints.maxWidth < 520
                      ? constraints.maxWidth
                      : (constraints.maxWidth - MakoloSpacing.sm) / 2;
                  return Wrap(
                    spacing: MakoloSpacing.sm,
                    runSpacing: MakoloSpacing.xs,
                    children: [
                      SizedBox(
                        width: width,
                        child: Semantics(
                          button: true,
                          label: 'Changer d’Espace. Acteur actuel : $spaceName',
                          child: _ContextButton(
                            icon: Icons.groups_outlined,
                            label: spaceName,
                            onPressed: () => showMakoloActorPicker(
                              context,
                              runtime: runtime,
                            ),
                          ),
                        ),
                      ),
                      SizedBox(
                        width: width,
                        child: Semantics(
                          button: true,
                          label:
                              'Consulter mes responsabilités dans $spaceName',
                          child: _ContextButton(
                            icon: Icons.badge_outlined,
                            label: 'Mes responsabilités',
                            onPressed: () => _showResponsibilities(
                              context,
                              repository: repository,
                            ),
                          ),
                        ),
                      ),
                    ],
                  );
                },
              ),
            ),
          );
        },
      ),
    );
  }

  String _spaceName(List<SpaceSummary> spaces, SpaceBootstrap? bootstrap) {
    for (final item in spaces) {
      if (item.identity.id == actor.space.id) return item.name;
    }
    final payloadSpace = bootstrap?.payload['space'];
    if (payloadSpace is Map && payloadSpace['name'] is String) {
      final name = (payloadSpace['name'] as String).trim();
      if (name.isNotEmpty) return name;
    }
    return actor.space.slug;
  }

  Future<void> _showResponsibilities(
    BuildContext context, {
    required WorkspaceContextRepository repository,
  }) async {
    final controller = runtime.actorContext;
    final current = controller?.value;
    if (controller == null ||
        runtime.isClosed ||
        current is! SpaceActorContext ||
        current.space.id != actor.space.id) {
      return;
    }
    await showMakoloBottomSheet<void>(
      context,
      builder: (_) => _ResponsibilitiesSheet(
        runtime: runtime,
        controller: controller,
        repository: repository,
        space: actor.space,
      ),
    );
  }
}

SpaceBootstrap? _bootstrapForSpace(
  StoredProjection? projection,
  SpaceActorIdentity space,
) {
  if (projection == null) return null;
  try {
    final result = SpaceBootstrap.fromPayload(projection.payload);
    return result.identity.id == space.id ? result : null;
  } on FormatException {
    return null;
  }
}

class _ResponsibilitiesSheet extends StatefulWidget {
  const _ResponsibilitiesSheet({
    required this.runtime,
    required this.controller,
    required this.repository,
    required this.space,
  });

  final AppRuntime runtime;
  final ActorContextController controller;
  final WorkspaceContextRepository repository;
  final SpaceActorIdentity space;

  @override
  State<_ResponsibilitiesSheet> createState() => _ResponsibilitiesSheetState();
}

class _ResponsibilitiesSheetState extends State<_ResponsibilitiesSheet> {
  late final Stream<StoredProjection?> _workspace = widget.repository
      .watchWorkspace(widget.space);
  String _query = '';

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: widget.controller,
    builder: (context, _) {
      final current = widget.controller.value;
      if (widget.runtime.isClosed ||
          current is! SpaceActorContext ||
          current.space.id != widget.space.id) {
        return const SafeArea(
          child: Padding(
            padding: EdgeInsets.all(MakoloSpacing.lg),
            child: Text('Le contexte a changé.'),
          ),
        );
      }

      return StreamBuilder<StoredProjection?>(
        stream: _workspace,
        builder: (context, snapshot) {
          final bootstrap = widget.runtime.isClosed
              ? null
              : _bootstrapForSpace(snapshot.data, widget.space);
          final options = bootstrap?.responsibilities
              .where((item) => !item.combined)
              .toList(growable: false);
          final query = _query.trim().toLowerCase();
          final matches = options
              ?.where(
                (item) =>
                    query.isEmpty ||
                    item.displayLabel.toLowerCase().contains(query),
              )
              .toList(growable: false);

          return SafeArea(
            top: false,
            child: SingleChildScrollView(
              padding: EdgeInsets.fromLTRB(
                MakoloSpacing.lg,
                MakoloSpacing.sm,
                MakoloSpacing.lg,
                MakoloSpacing.lg + MediaQuery.viewInsetsOf(context).bottom,
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    'Mes responsabilités',
                    style: Theme.of(context).textTheme.titleLarge,
                  ),
                  const SizedBox(height: MakoloSpacing.sm),
                  const Text(
                    'Les responsabilités de cet Espace restent actives ensemble.',
                  ),
                  const SizedBox(height: MakoloSpacing.md),
                  TextField(
                    key: const ValueKey('space-responsibility-search'),
                    decoration: const InputDecoration(
                      prefixIcon: Icon(Icons.search),
                      labelText: 'Rechercher une responsabilité',
                    ),
                    onChanged: (value) => setState(() => _query = value),
                  ),
                  const SizedBox(height: MakoloSpacing.md),
                  if (matches == null)
                    const Text('Responsabilités pas encore disponibles.')
                  else if (options!.isEmpty)
                    const Text('Aucune responsabilité individuelle affichée.')
                  else if (matches.isEmpty)
                    const Text('Aucun résultat')
                  else
                    for (final item in matches)
                      ListTile(
                        key: ValueKey(item.key),
                        contentPadding: EdgeInsets.zero,
                        minVerticalPadding: MakoloSpacing.sm,
                        title: Text(item.label),
                        subtitle: Text(
                          item.activityTitle?.trim().isNotEmpty == true
                              ? item.activityTitle!.trim()
                              : item.scope == 'space'
                              ? 'Espace'
                              : 'Activité',
                        ),
                      ),
                ],
              ),
            ),
          );
        },
      );
    },
  );
}

class _ContextButton extends StatelessWidget {
  const _ContextButton({
    required this.icon,
    required this.label,
    required this.onPressed,
  });

  final IconData icon;
  final String label;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return OutlinedButton.icon(
      onPressed: onPressed,
      icon: Icon(icon, size: 18),
      label: Align(
        alignment: Alignment.centerLeft,
        child: Text(label, maxLines: 2, overflow: TextOverflow.ellipsis),
      ),
      style: OutlinedButton.styleFrom(
        minimumSize: const Size.fromHeight(48),
        padding: const EdgeInsets.symmetric(
          horizontal: MakoloSpacing.sm,
          vertical: MakoloSpacing.xs,
        ),
      ),
    );
  }
}
