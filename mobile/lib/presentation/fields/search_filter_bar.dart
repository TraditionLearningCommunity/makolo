import 'package:flutter/material.dart';

import '../../design/makolo_theme.dart';

/// Shared Discovery search field and modal filter panel for guest and Profile.
/// Owners retain query state and own all data acquisition and permissions.
class SearchFilterBar extends StatelessWidget {
  const SearchFilterBar({
    super.key,
    required this.searchField,
    required this.filters,
    this.filtersBuilder,
    this.filtersRefresh,
    required this.filterButtonKey,
    required this.filterPanelKey,
    this.hasActiveFilters = false,
    this.onExpansionChanged,
    this.onClearFilters,
    this.showResultsAction = false,
  });

  final Widget searchField;
  final Widget filters;

  /// Rebuilds modal filters when the owner's criteria change while open.
  final WidgetBuilder? filtersBuilder;
  final Listenable? filtersRefresh;
  final Key filterButtonKey;
  final Key filterPanelKey;
  final bool hasActiveFilters;
  final ValueChanged<bool>? onExpansionChanged;
  final VoidCallback? onClearFilters;
  final bool showResultsAction;

  Future<void> _openFilters(BuildContext context) async {
    FocusManager.instance.primaryFocus?.unfocus();
    onExpansionChanged?.call(true);
    try {
      await showModalBottomSheet<void>(
        context: context,
        isScrollControlled: true,
        useSafeArea: true,
        showDragHandle: true,
        backgroundColor: Theme.of(context).colorScheme.surface,
        builder: (sheetContext) {
          final colors = Theme.of(sheetContext).colorScheme;
          final header = Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: MakoloSpacing.lg,
              vertical: MakoloSpacing.sm,
            ),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    'Affiner la recherche',
                    style: Theme.of(sheetContext).textTheme.titleLarge,
                  ),
                ),
                IconButton(
                  tooltip: 'Fermer les filtres',
                  onPressed: () => Navigator.of(sheetContext).pop(),
                  icon: const Icon(Icons.close_rounded),
                ),
              ],
            ),
          );
          final panel = Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: MakoloSpacing.lg,
              vertical: MakoloSpacing.sm,
            ),
            child: Card(
              key: filterPanelKey,
              margin: EdgeInsets.zero,
              elevation: 0,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(MakoloRadii.card),
                side: BorderSide(color: colors.outlineVariant),
              ),
              child: Padding(
                padding: const EdgeInsets.all(MakoloSpacing.md),
                child: filtersRefresh == null
                    ? (filtersBuilder?.call(sheetContext) ?? filters)
                    : ListenableBuilder(
                        listenable: filtersRefresh!,
                        builder: (context, _) =>
                            filtersBuilder?.call(context) ?? filters,
                      ),
              ),
            ),
          );
          Widget footer({required bool stacked}) {
            if (!showResultsAction && onClearFilters == null) {
              return const SizedBox.shrink();
            }
            final clear = TextButton(
              key: const Key('discovery-clear-filters'),
              onPressed: onClearFilters == null
                  ? null
                  : () {
                      onClearFilters!();
                      Navigator.of(sheetContext).pop();
                    },
              child: const Text('Effacer les filtres'),
            );
            final results = FilledButton(
              key: const Key('discovery-show-results'),
              onPressed: () {
                FocusManager.instance.primaryFocus?.unfocus();
                Navigator.of(sheetContext).pop();
              },
              child: const Text('Voir les résultats'),
            );
            final both = onClearFilters != null && showResultsAction;
            return SafeArea(
              top: false,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(
                  MakoloSpacing.lg,
                  MakoloSpacing.sm,
                  MakoloSpacing.lg,
                  MakoloSpacing.md,
                ),
                child: stacked
                    ? Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          if (onClearFilters != null) clear,
                          if (both) const SizedBox(height: MakoloSpacing.sm),
                          if (showResultsAction) results,
                        ],
                      )
                    : Row(
                        children: [
                          if (onClearFilters != null) Expanded(child: clear),
                          if (both) const SizedBox(width: MakoloSpacing.sm),
                          if (showResultsAction)
                            Expanded(flex: 2, child: results),
                        ],
                      ),
              ),
            );
          }

          return Padding(
            padding: EdgeInsets.only(
              bottom: MediaQuery.viewInsetsOf(sheetContext).bottom,
            ),
            child: FractionallySizedBox(
              heightFactor: 0.85,
              child: Builder(
                builder: (context) {
                  // The pinned header/footer must not consume the entire
                  // modal when the keyboard or enlarged text leaves little
                  // height. Keep the same order and actions, in a single
                  // scrollable sheet rather than clipping or shrinking text.
                  final largeText =
                      MediaQuery.textScalerOf(context).scale(16) >= 24;
                  // Choose from the full window, not the transient
                  // keyboard inset: switching parents on keyboard opening
                  // would dispose the focused filter field and its draft UI.
                  final compactWindow =
                      MediaQuery.sizeOf(context).height <= 640;
                  final scrollAll = largeText || compactWindow;
                  Widget scroll(Widget child) => SingleChildScrollView(
                    key: const Key('discovery-filter-sheet-scroll'),
                    keyboardDismissBehavior:
                        ScrollViewKeyboardDismissBehavior.onDrag,
                    child: child,
                  );
                  if (scrollAll) {
                    return scroll(
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          header,
                          panel,
                          footer(stacked: largeText),
                        ],
                      ),
                    );
                  }
                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      header,
                      Expanded(child: scroll(panel)),
                      footer(stacked: false),
                    ],
                  );
                },
              ),
            ),
          );
        },
      );
    } finally {
      onExpansionChanged?.call(false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Expanded(child: searchField),
        const SizedBox(width: MakoloSpacing.sm),
        SizedBox(
          width: 56,
          height: 56,
          child: IconButton(
            key: filterButtonKey,
            tooltip: 'Afficher les filtres',
            onPressed: () => _openFilters(context),
            icon: const Icon(Icons.tune_rounded),
            style: IconButton.styleFrom(
              backgroundColor: hasActiveFilters
                  ? colors.primaryContainer
                  : colors.surface,
              foregroundColor: hasActiveFilters
                  ? colors.onPrimaryContainer
                  : colors.onSurfaceVariant,
              side: BorderSide(color: colors.outlineVariant),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(MakoloRadii.card),
              ),
            ),
          ),
        ),
      ],
    );
  }
}
