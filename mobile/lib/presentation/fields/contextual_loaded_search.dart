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
  });

  final LoadedContextSearch criteria;
  final String surfaceKey;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: criteria,
    builder: (context, _) => SearchFilterBar(
      searchField: TextField(
        key: ValueKey('$surfaceKey-search-input'),
        controller: criteria.input,
        maxLines: 1,
        decoration: InputDecoration(
          labelText: 'Rechercher ici',
          hintText: 'Dans les éléments chargés',
          prefixIcon: const Icon(Icons.search),
          suffixIcon: criteria.active
              ? IconButton(
                  tooltip: 'Effacer la recherche',
                  icon: const Icon(Icons.clear),
                  onPressed: criteria.input.clear,
                )
              : null,
        ),
      ),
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
