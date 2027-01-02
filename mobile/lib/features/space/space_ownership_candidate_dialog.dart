import 'package:flutter/material.dart';

import '../../design/action_controls.dart';
import 'space_ownership_flow.dart';

/// An explicit choice from the owner-provided, mode-specific candidates.
/// Filtering is presentation only: never infer eligibility or select a result.
class SpaceOwnershipCandidateDialog extends StatefulWidget {
  const SpaceOwnershipCandidateDialog({
    super.key,
    required this.mode,
    required this.candidates,
  });

  final SpaceOwnershipMode mode;
  final List<SpaceOwnershipCandidate> candidates;

  @override
  State<SpaceOwnershipCandidateDialog> createState() =>
      _SpaceOwnershipCandidateDialogState();
}

class _SpaceOwnershipCandidateDialogState
    extends State<SpaceOwnershipCandidateDialog> {
  String _query = '';
  SpaceOwnershipCandidate? _selected;

  bool get _relinquish => widget.mode == SpaceOwnershipMode.transmit;

  String _normalize(String value) => value.trim().toLowerCase();

  bool _matches(SpaceOwnershipCandidate candidate) =>
      _normalize(candidate.name).contains(_query) ||
      _normalize(candidate.profileId).contains(_query);

  String _label(SpaceOwnershipCandidate candidate) => candidate.currentOwner
      ? '${candidate.name} (déjà propriétaire)'
      : candidate.name;

  void _search(String value) {
    setState(() {
      _query = _normalize(value);
      final selected = _selected;
      // A hidden result cannot be confirmed. Even a unique new match must
      // actually be selected by the user.
      if (selected != null && !_matches(selected)) _selected = null;
    });
  }

  @override
  Widget build(BuildContext context) {
    final matches = widget.candidates.where(_matches).toList(growable: false);
    final selected = _selected;
    final nameCounts = <String, int>{};
    for (final candidate in widget.candidates) {
      final name = _normalize(candidate.name);
      nameCounts.update(name, (count) => count + 1, ifAbsent: () => 1);
    }
    bool ambiguous(SpaceOwnershipCandidate candidate) =>
        nameCounts[_normalize(candidate.name)]! > 1;
    return AlertDialog(
      scrollable: true,
      title: Text(
        _relinquish
            ? 'Transmettre mon rôle de propriétaire'
            : 'Ajouter un copropriétaire',
      ),
      content: SizedBox(
        width: 440,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              _relinquish
                  ? 'Cette personne restera ou deviendra propriétaire. Vous renoncerez à votre rôle de propriétaire et resterez administrateur. Vos autres responsabilités seront conservées selon leurs propres règles.'
                  : 'Cette personne deviendra également propriétaire. Vous conservez votre rôle de propriétaire.',
            ),
            const SizedBox(height: 12),
            TextField(
              key: const ValueKey('ownership-candidate-search'),
              onChanged: _search,
              textInputAction: TextInputAction.search,
              decoration: const InputDecoration(
                labelText: 'Rechercher un collaborateur',
                prefixIcon: Icon(Icons.search),
              ),
            ),
            const SizedBox(height: 8),
            if (matches.isEmpty)
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 16),
                child: Text(
                  'Aucun collaborateur ne correspond à la recherche.',
                ),
              )
            else
              SizedBox(
                height: 210,
                child: ListView.builder(
                  primary: false,
                  key: ValueKey('ownership-candidates-$_query'),
                  itemCount: matches.length,
                  itemBuilder: (context, index) {
                    final candidate = matches[index];
                    final isSelected =
                        selected?.membershipId == candidate.membershipId;
                    return ListTile(
                      key: ValueKey(
                        'ownership-candidate-${candidate.membershipId}',
                      ),
                      contentPadding: EdgeInsets.zero,
                      selected: isSelected,
                      leading: Icon(
                        isSelected
                            ? Icons.radio_button_checked
                            : Icons.radio_button_off,
                      ),
                      title: Text(_label(candidate)),
                      subtitle: ambiguous(candidate)
                          ? Text('Référence du profil : ${candidate.profileId}')
                          : null,
                      onTap: () => setState(() => _selected = candidate),
                    );
                  },
                ),
              ),
            if (selected != null) ...[
              const Divider(),
              Text('Personne choisie : ${_label(selected)}'),
              if (ambiguous(selected))
                Text('Référence du profil : ${selected.profileId}'),
            ],
          ],
        ),
      ),
      actions: [
        MakoloActionButton(
          label: 'Annuler',
          onPressed: () => Navigator.pop(context),
          appearance: MakoloActionAppearance.quiet,
        ),
        MakoloActionButton(
          label: _relinquish
              ? 'Confirmer la transmission'
              : 'Confirmer l’ajout',
          onPressed: selected == null
              ? null
              : () => Navigator.pop(context, selected),
          appearance: MakoloActionAppearance.primary,
        ),
      ],
    );
  }
}
