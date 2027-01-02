import 'package:flutter/material.dart';

import '../app/runtime/actor_context.dart';
import '../design/behavior_primitives.dart';
import '../design/makolo_mark.dart';
import '../design/makolo_theme.dart';
import 'destination.dart';

/// Reuses the same navigation as Now, Discover, Ongoing and Me/Us.
/// Mark is selected without introducing a competing five-branch router.
class MakoloMarkPrimaryNavigation extends StatelessWidget {
  const MakoloMarkPrimaryNavigation({
    super.key,
    required this.actor,
    required this.onDestination,
    this.asRail = false,
  });

  final ActorContext actor;
  final ValueChanged<MakoloDestination> onDestination;
  final bool asRail;

  @override
  Widget build(BuildContext context) {
    final destinations = MakoloDestination.primaryForActor(actor);
    return asRail
        ? MakoloNavigationRail(
            destinations: destinations,
            selectedDoor: null,
            onDestination: onDestination,
            onMark: () {},
            markSelected: true,
          )
        : MakoloBottomNavigation(
            destinations: destinations,
            selectedDoor: null,
            onDestination: onDestination,
            onMark: () {},
            markSelected: true,
          );
  }
}

class MakoloBottomNavigation extends StatelessWidget {
  const MakoloBottomNavigation({
    super.key,
    required this.destinations,
    required this.selectedDoor,
    required this.onDestination,
    required this.onMark,
    this.markSelected = false,
  });

  final bool markSelected;
  final List<MakoloDestination> destinations;
  final MakoloPrimaryDoor? selectedDoor;
  final ValueChanged<MakoloDestination> onDestination;
  final VoidCallback onMark;

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      top: false,
      child: Material(
        key: const Key('makolo-bottom-navigation'),
        color: context.makoloSurfaces.surface,
        elevation: MakoloElevation.level1,
        child: SizedBox(
          height: 72,
          child: Row(
            children: [
              _NavButton(
                destination: destinations[0],
                selected: selectedDoor == destinations[0].door,
                onTap: () => onDestination(destinations[0]),
              ),
              _NavButton(
                destination: destinations[1],
                selected: selectedDoor == destinations[1].door,
                onTap: () => onDestination(destinations[1]),
              ),
              Expanded(
                child: _MarkButton(onTap: onMark, selected: markSelected),
              ),
              _NavButton(
                destination: destinations[2],
                selected: selectedDoor == destinations[2].door,
                onTap: () => onDestination(destinations[2]),
              ),
              _NavButton(
                destination: destinations[3],
                selected: selectedDoor == destinations[3].door,
                onTap: () => onDestination(destinations[3]),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class MakoloNavigationRail extends StatelessWidget {
  const MakoloNavigationRail({
    super.key,
    required this.destinations,
    required this.selectedDoor,
    required this.onDestination,
    required this.onMark,
    this.markSelected = false,
  });

  final bool markSelected;
  final List<MakoloDestination> destinations;
  final MakoloPrimaryDoor? selectedDoor;
  final ValueChanged<MakoloDestination> onDestination;
  final VoidCallback onMark;

  @override
  Widget build(BuildContext context) {
    return Material(
      key: const Key('makolo-navigation-rail'),
      color: context.makoloSurfaces.surface,
      elevation: MakoloElevation.level1,
      child: SafeArea(
        right: false,
        child: SizedBox(
          width: MakoloLayout.navigationRailWidth,
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              _RailButton(
                destination: destinations[0],
                selected: selectedDoor == destinations[0].door,
                onTap: () => onDestination(destinations[0]),
              ),
              _RailButton(
                destination: destinations[1],
                selected: selectedDoor == destinations[1].door,
                onTap: () => onDestination(destinations[1]),
              ),
              Padding(
                padding: const EdgeInsets.symmetric(vertical: MakoloSpacing.sm),
                child: _MarkButton(onTap: onMark, selected: markSelected),
              ),
              _RailButton(
                destination: destinations[2],
                selected: selectedDoor == destinations[2].door,
                onTap: () => onDestination(destinations[2]),
              ),
              _RailButton(
                destination: destinations[3],
                selected: selectedDoor == destinations[3].door,
                onTap: () => onDestination(destinations[3]),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _MarkButton extends StatelessWidget {
  const _MarkButton({required this.onTap, this.selected = false});

  final VoidCallback onTap;
  final bool selected;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      selected: selected,
      label: 'Makolo Mark',
      child: Tooltip(
        message: 'Makolo Mark',
        child: Material(
          color: selected
              ? Theme.of(context).colorScheme.primary
              : Theme.of(context).colorScheme.primary.withValues(alpha: 0.06),
          shape: CircleBorder(
            side: BorderSide(
              color: Theme.of(context).colorScheme.primary,
              width: 1.5,
            ),
          ),
          child: InkWell(
            customBorder: const CircleBorder(),
            onTap: () {
              MakoloHaptics.selection();
              onTap();
            },
            child: SizedBox(
              width: 56,
              height: 56,
              child: Center(
                child: MakoloMark(
                  size: 32,
                  white: selected,
                  semantics: MakoloMarkSemantics.decorative,
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _NavButton extends StatelessWidget {
  const _NavButton({
    required this.destination,
    required this.selected,
    required this.onTap,
  });

  final MakoloDestination destination;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final color = selected
        ? Theme.of(context).colorScheme.primary
        : Theme.of(context).colorScheme.onSurfaceVariant;
    return Expanded(
      child: Semantics(
        button: true,
        selected: selected,
        label: destination.label,
        child: InkWell(
          onTap: onTap,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 48),
            child: SizedBox(
              height: 64,
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Icon(_destinationIcon(destination), color: color),
                  const SizedBox(height: 3),
                  Text(
                    destination.label,
                    maxLines: 1,
                    overflow: TextOverflow.fade,
                    softWrap: false,
                    style: Theme.of(context).textTheme.labelMedium?.copyWith(
                      color: color,
                      fontWeight: selected ? FontWeight.w700 : FontWeight.w600,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _RailButton extends StatelessWidget {
  const _RailButton({
    required this.destination,
    required this.selected,
    required this.onTap,
  });

  final MakoloDestination destination;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final color = selected
        ? Theme.of(context).colorScheme.primary
        : Theme.of(context).colorScheme.onSurfaceVariant;
    return Semantics(
      button: true,
      selected: selected,
      label: destination.label,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(MakoloRadii.control),
        child: ConstrainedBox(
          constraints: const BoxConstraints(minWidth: 72, minHeight: 56),
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: MakoloSpacing.sm),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(_destinationIcon(destination), color: color),
                const SizedBox(height: MakoloSpacing.xs),
                Text(
                  destination.label,
                  maxLines: 1,
                  overflow: TextOverflow.fade,
                  style: Theme.of(context).textTheme.labelMedium?.copyWith(
                    color: color,
                    fontWeight: selected ? FontWeight.w700 : FontWeight.w600,
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

IconData _destinationIcon(MakoloDestination destination) =>
    switch (destination) {
      MakoloDestination.personalNow ||
      MakoloDestination.spaceNow => Icons.adjust,
      MakoloDestination.personalDiscover ||
      MakoloDestination.spaceDiscover => Icons.explore_outlined,
      MakoloDestination.personalContinuity => Icons.route_outlined,
      MakoloDestination.personalIdentity => Icons.person_outline,
      MakoloDestination.spaceContinuity => Icons.business_center_outlined,
      MakoloDestination.spaceIdentity => Icons.groups_outlined,
    };
