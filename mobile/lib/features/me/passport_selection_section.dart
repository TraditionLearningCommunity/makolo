import 'package:flutter/material.dart';

/// One option already admitted by the owner for this Passport variant.
/// Its stable identity, not its visible label, is the selection key.
typedef PassportSelectionOption = ({String id, String title});

/// A presentation-only disclosure of available export options. Nothing here
/// decides who can publish or changes the owner's visibility rules.
class PassportSelectionSection extends StatefulWidget {
  const PassportSelectionSection({
    super.key,
    required this.section,
    required this.heading,
    required this.options,
    required this.excluded,
    required this.onChanged,
  });

  final String section;
  final String heading;
  final List<PassportSelectionOption> options;
  final Set<String> excluded;
  final void Function(String id, bool included) onChanged;

  @override
  State<PassportSelectionSection> createState() =>
      _PassportSelectionSectionState();
}

class _PassportSelectionSectionState extends State<PassportSelectionSection> {
  // This is a disclosure preference, not an acquisition or selection cap.
  static const _compactOptions = 6;
  final _query = TextEditingController();

  @override
  void dispose() {
    _query.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final seen = <String>{};
    final options = [
      for (final option in widget.options)
        if (option.id.isNotEmpty &&
            option.title.trim().isNotEmpty &&
            seen.add(option.id))
          option,
    ];
    if (options.isEmpty) return const SizedBox.shrink();
    final query = _query.text.trim().toLowerCase();
    final visible = options
        .where((option) => option.title.toLowerCase().contains(query))
        .toList(growable: false);
    final included = options
        .where((option) => !widget.excluded.contains(option.id))
        .length;

    return ExpansionTile(
      key: ValueKey('passport-selection-${widget.section}'),
      tilePadding: EdgeInsets.zero,
      childrenPadding: EdgeInsets.zero,
      initiallyExpanded: options.length <= _compactOptions,
      // Selected IDs and the controller outlive collapsed children.
      maintainState: false,
      title: Text(widget.heading),
      subtitle: Text('$included sur ${options.length} proposés inclus'),
      children: [
        if (options.length > _compactOptions || query.isNotEmpty)
          TextField(
            key: ValueKey('passport-selection-query-${widget.section}'),
            controller: _query,
            maxLength: 120,
            decoration: InputDecoration(
              counterText: '',
              labelText: 'Rechercher dans cette rubrique',
              prefixIcon: const Icon(Icons.search),
              suffixIcon: query.isEmpty
                  ? null
                  : IconButton(
                      tooltip: 'Effacer la recherche dans cette rubrique',
                      icon: const Icon(Icons.clear),
                      onPressed: () => setState(_query.clear),
                    ),
            ),
            onChanged: (_) => setState(() {}),
          ),
        if (visible.isEmpty)
          const Padding(
            padding: EdgeInsets.symmetric(vertical: 12),
            child: Text('Aucun élément correspondant dans cette rubrique.'),
          ),
        for (final option in visible)
          CheckboxListTile(
            key: ValueKey('passport-choice-${widget.section}-${option.id}'),
            dense: true,
            contentPadding: EdgeInsets.zero,
            title: Text(option.title),
            value: !widget.excluded.contains(option.id),
            onChanged: (enabled) {
              if (enabled != null) widget.onChanged(option.id, enabled);
            },
          ),
      ],
    );
  }
}
