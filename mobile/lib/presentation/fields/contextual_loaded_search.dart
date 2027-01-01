import 'package:flutter/material.dart';

import 'search_filter_bar.dart';

/// Filters the calling surface's existing, authorized presentation only.
/// No source acquisition, cross-context search, ranking or admission logic.
class LoadedContextSearch extends ChangeNotifier {
  LoadedContextSearch() {
    input.addListener(notifyListeners);
  }

  final TextEditingController input = TextEditingController();
  bool _titleOnly = false;
  bool _disposed = false;
  bool get titleOnly => _titleOnly;
  bool get active => input.text.trim().isNotEmpty;

  void setTitleOnly(bool value) {
    if (_disposed || _titleOnly == value) return;
    _titleOnly = value;
    notifyListeners();
  }

  void clear() {
    if (_disposed) return;
    final changed = _titleOnly;
    _titleOnly = false;
    if (input.text.isNotEmpty) {
      input.clear();
    } else if (changed) {
      notifyListeners();
    }
  }

  bool matches(String title, Iterable<String?> supporting) {
    final terms = _normalize(input.text)
        .split(' ')
        .where((term) => term.isNotEmpty);
    if (terms.isEmpty) return true;
    final text = _normalize(
      [title, if (!_titleOnly) ...supporting.whereType<String>()].join(' '),
    );
    return terms.every(text.contains);
  }

  static String _normalize(String value) {
    var normalized = value.toLowerCase();
    const replacements = {
      'à': 'a',
      'â': 'a',
      'ä': 'a',
      'ç': 'c',
      'é': 'e',
      'è': 'e',
      'ê': 'e',
      'ë': 'e',
      'î': 'i',
      'ï': 'i',
      'ô': 'o',
      'ö': 'o',
      'ù': 'u',
      'û': 'u',
      'ü': 'u',
      'ÿ': 'y',
      'œ': 'oe',
    };
    for (final entry in replacements.entries) {
      normalized = normalized.replaceAll(entry.key, entry.value);
    }
    return normalized.trim().replaceAll(RegExp(r'\s+'), ' ');
  }

  @override
  void dispose() {
    _disposed = true;
    input.dispose();
    super.dispose();
  }
}

/// A common interaction for Profile or Space, without knowledge of their
/// identities, routes, stores, APIs or differing owner projections.
class LoadedContextSearchBar extends StatelessWidget {
  const LoadedContextSearchBar({
    super.key,
    required this.criteria,
    required this.surfaceKey,
    this.compactFilters = false,
    this.additionalChoices = const {},
    this.selectedChoice,
    this.onChoice,
    this.allChoicesLabel = 'Toutes les réponses',
  });

  final LoadedContextSearch criteria;
  final String surfaceKey;

  /// The small popup is appropriate for a limited, local filter vocabulary.
  /// Other surfaces retain the full modal for richer search criteria.
  final bool compactFilters;
  final Map<String, String> additionalChoices;
  final String? selectedChoice;
  final ValueChanged<String?>? onChoice;
  final String allChoicesLabel;

  Widget _searchInput() => TextField(
    key: ValueKey('$surfaceKey-search-input'),
    controller: criteria.input,
    maxLines: 1,
    decoration: InputDecoration(
      labelText: 'Rechercher ici',
      hintText: compactFilters ? null : 'Dans les éléments chargés',
      prefixIcon: const Icon(Icons.search),
      suffixIcon: criteria.active
          ? IconButton(
              tooltip: 'Effacer la recherche',
              icon: const Icon(Icons.clear),
              onPressed: criteria.input.clear,
            )
          : null,
    ),
  );

  Widget _compact(BuildContext context) => Row(
    children: [
      Expanded(child: _searchInput()),
      const SizedBox(width: 8),
      PopupMenuButton<String>(
        key: ValueKey('$surfaceKey-filter-button'),
        tooltip: 'Afficher les filtres',
        icon: Icon(
          Icons.tune_rounded,
          color: criteria.titleOnly || selectedChoice != null
              ? Theme.of(context).colorScheme.primary
              : null,
        ),
        onSelected: (value) {
          if (value == '__title__') {
            criteria.setTitleOnly(!criteria.titleOnly);
          } else {
            onChoice?.call(value == '__all__' ? null : value);
          }
        },
        itemBuilder: (context) => [
          CheckedPopupMenuItem(
            key: ValueKey('$surfaceKey-filter-panel'),
            value: '__title__',
            checked: criteria.titleOnly,
            child: const Text('Uniquement dans les intitulés'),
          ),
          if (additionalChoices.isNotEmpty) ...[
            const PopupMenuDivider(),
            CheckedPopupMenuItem(
              value: '__all__',
              checked: selectedChoice == null,
              child: Text(allChoicesLabel),
            ),
            for (final choice in additionalChoices.entries)
              CheckedPopupMenuItem(
                value: choice.key,
                checked: selectedChoice == choice.key,
                child: Text(choice.value),
              ),
          ],
        ],
      ),
    ],
  );

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: criteria,
    builder: (context, _) => compactFilters
        ? _compact(context)
        : SearchFilterBar(
            searchField: _searchInput(),
            filters: const SizedBox.shrink(),
            filtersRefresh: criteria,
            filtersBuilder: (context) => CheckboxListTile(
              title: const Text('Uniquement dans les intitulés'),
              value: criteria.titleOnly,
              onChanged: (value) => criteria.setTitleOnly(value ?? false),
            ),
            filterButtonKey: ValueKey('$surfaceKey-filter-button'),
            filterPanelKey: ValueKey('$surfaceKey-filter-panel'),
            hasActiveFilters: criteria.titleOnly,
            onClearFilters: () => criteria.setTitleOnly(false),
            showResultsAction: true,
          ),
  );
}

/// An empty result is never an assertion about business state or all pages.
String loadedContextSearchSummary(int resultCount, {required bool complete}) {
  final text = resultCount == 0
      ? 'Aucun résultat dans les éléments chargés.'
      : '$resultCount résultat${resultCount == 1 ? '' : 's'} dans les éléments chargés.';
  return complete ? text : '$text La sélection peut être incomplète.';
}
