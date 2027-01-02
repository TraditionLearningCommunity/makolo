import 'package:flutter/material.dart';

/// One submitted composition, not an inbox or an inferred business result.
class MarkReceiptPanel extends StatefulWidget {
  const MarkReceiptPanel({
    super.key,
    required this.inspect,
    required this.onAttach,
    required this.onOpenJourney,
    this.onSaveSpaceDocument,
    this.onOpenSpaceDocument,
    this.onOpenOwnerReference,
    this.onLinkDossier,
    required this.onOpenDiscovery,
    required this.onOpenFile,
    this.onDownloadFile,
    required this.onReuseText,
    required this.onDismiss,
  });

  final Future<Map<String, dynamic>> Function() inspect;
  final Future<void> Function(String capture, String journey) onAttach;
  final ValueChanged<String> onOpenJourney;
  final Future<void> Function(String capture)? onSaveSpaceDocument;
  final ValueChanged<String>? onOpenSpaceDocument;
  final void Function(String kind, String id)? onOpenOwnerReference;
  final Future<void> Function(String capture, String journey, String dossier)?
  onLinkDossier;
  final void Function(String family, String id) onOpenDiscovery;
  final Future<void> Function(Map<String, dynamic> item) onOpenFile;
  final Future<void> Function(Map<String, dynamic> item)? onDownloadFile;
  final ValueChanged<String> onReuseText;
  final VoidCallback onDismiss;

  @override
  State<MarkReceiptPanel> createState() => _MarkReceiptPanelState();
}

class _MarkReceiptPanelState extends State<MarkReceiptPanel> {
  Map<String, dynamic>? _inspection;
  final _selected = <String, String>{};
  final _selectedDossier = <String, String>{};
  bool _busy = false;
  String? _error;

  Future<void> _run(Future<void> Function() operation) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await operation();
    } on Object {
      if (mounted) {
        setState(() => _error = 'Résultat non confirmé. Réessayez.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _load() async {
    try {
      final data = await widget.inspect();
      if (mounted) setState(() => _inspection = data);
    } on Object {
      if (mounted) setState(() => _inspection = null);
      rethrow;
    }
  }

  @override
  Widget build(BuildContext context) {
    final items = _inspection?['items'] as List? ?? const [];
    final journeys = _inspection?['journeys'] as List? ?? const [];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text('Demande reçue'),
        Wrap(
          spacing: 8,
          children: [
            TextButton(
              onPressed: _busy ? null : () => _run(_load),
              child: const Text('Consulter et continuer'),
            ),
            TextButton(
              onPressed: _busy ? null : widget.onDismiss,
              child: const Text('Fermer'),
            ),
          ],
        ),
        if (_busy) const LinearProgressIndicator(),
        if (_error != null) Text(_error!),
        for (final raw in items)
          if (raw is Map) _item(Map<String, dynamic>.from(raw), journeys),
      ],
    );
  }

  Widget _item(Map<String, dynamic> item, List journeys) {
    final id = item['capture_id']?.toString() ?? '';
    final filename = item['filename']?.toString() ?? '';
    final text = item['text'];
    final url = item['url'];
    final discovery = item['discovery'];
    final journey = item['journey_id'];
    final spaceJourney = item['space_journey_id'];
    final spaceJourneyLabel = item['space_journey_label'];
    final spaceDocument = item['space_document_id'];
    final reference = item['owner_reference'];
    final dossierContinuations = item['dossier_continuations'];
    final linkedDossiers = dossierContinuations is Map
        ? dossierContinuations['linked'] as List? ?? const []
        : const [];
    final dossierOptions = dossierContinuations is Map
        ? dossierContinuations['choices'] as List? ?? const []
        : const [];
    final dossierChoices = [
      for (final raw in dossierOptions)
        if (raw is Map && raw['id'] is String && raw['label'] is String)
          DropdownMenuItem<String>(
            value: raw['id'] as String,
            child: Text(
              raw['label'] as String,
              overflow: TextOverflow.ellipsis,
            ),
          ),
    ];

    final choices = [
      for (final raw in journeys)
        if (raw is Map && raw['id'] is String && raw['label'] is String)
          DropdownMenuItem<String>(
            value: raw['id'] as String,
            child: Text(
              raw['label'] as String,
              overflow: TextOverflow.ellipsis,
            ),
          ),
    ];
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            filename.isNotEmpty
                ? filename
                : item['kind'] == 'url'
                ? 'Lien'
                : 'Texte',
            style: Theme.of(context).textTheme.titleSmall,
          ),
          if (text is String)
            Text(text + (item['truncated'] == true ? '…' : '')),
          if (url is String) SelectableText(url),
          if (text is String)
            TextButton(
              onPressed: _busy ? null : () => widget.onReuseText(text),
              child: const Text('Utiliser ce texte'),
            ),
          if (item['can_download'] == true &&
              (item['mime_type'] == 'application/pdf' ||
                  item['mime_type'].toString().startsWith('audio/') ||
                  item['mime_type'].toString().startsWith('image/')))
            TextButton(
              onPressed: _busy
                  ? null
                  : () => _run(() => widget.onOpenFile(item)),
              child: const Text('Ouvrir cette pièce'),
            ),
          if (item['can_download'] == true && widget.onDownloadFile != null)
            TextButton(
              onPressed: _busy
                  ? null
                  : () => _run(() => widget.onDownloadFile!(item)),
              child: const Text('Télécharger'),
            ),
          if (discovery is Map &&
              discovery['family'] is String &&
              discovery['id'] is String)
            TextButton(
              onPressed: _busy
                  ? null
                  : () => widget.onOpenDiscovery(
                      discovery['family'] as String,
                      discovery['id'] as String,
                    ),
              child: const Text('Voir cette possibilité'),
            ),
          if (reference is Map &&
              reference['kind'] is String &&
              reference['id'] is String &&
              reference['label'] is String &&
              widget.onOpenOwnerReference != null)
            TextButton(
              onPressed: _busy
                  ? null
                  : () => widget.onOpenOwnerReference!(
                      reference['kind'] as String,
                      reference['id'] as String,
                    ),
              child: Text(reference['label'] as String),
            ),
          for (final dossier in linkedDossiers)
            if (dossier is Map &&
                dossier['id'] is String &&
                dossier['label'] is String &&
                widget.onOpenOwnerReference != null)
              TextButton(
                onPressed: _busy
                    ? null
                    : () => widget.onOpenOwnerReference!(
                        'dossier',
                        dossier['id'] as String,
                      ),
                child: Text('Dossier lié : ${dossier['label']}'),
              ),
          if (reference is Map &&
              reference['kind'] == 'journey' &&
              reference['id'] is String &&
              widget.onLinkDossier != null &&
              dossierChoices.isNotEmpty) ...[
            DropdownButton<String>(
              isExpanded: true,
              hint: const Text('Choisir un dossier'),
              value:
                  dossierChoices.any(
                    (choice) => choice.value == _selectedDossier[id],
                  )
                  ? _selectedDossier[id]
                  : null,
              items: dossierChoices,
              onChanged: _busy
                  ? null
                  : (value) {
                      if (value != null) {
                        setState(() => _selectedDossier[id] = value);
                      }
                    },
            ),
            const Text('La démarche reste autonome, avec ses autorisations.'),
            TextButton(
              onPressed:
                  _busy ||
                      !dossierChoices.any(
                        (choice) => choice.value == _selectedDossier[id],
                      )
                  ? null
                  : () => _run(() async {
                      await widget.onLinkDossier!(
                        id,
                        reference['id'] as String,
                        _selectedDossier[id]!,
                      );
                      await _load();
                    }),
              child: const Text('Relier cette démarche au dossier'),
            ),
          ],
          if (journey is String)
            TextButton(
              onPressed: _busy ? null : () => widget.onOpenJourney(journey),
              child: const Text('Voir la démarche'),
            ),
          if (spaceJourney is String && spaceJourneyLabel is String)
            TextButton(
              onPressed: _busy
                  ? null
                  : () => widget.onOpenJourney(spaceJourney),
              child: Text('Document ajouté : $spaceJourneyLabel'),
            ),
          if (spaceDocument is String && widget.onOpenSpaceDocument != null)
            TextButton(
              onPressed: _busy
                  ? null
                  : () => widget.onOpenSpaceDocument!(spaceDocument),
              child: const Text('Voir le document de cet Espace'),
            ),
          if (item['can_save_space_document'] == true &&
              widget.onSaveSpaceDocument != null)
            TextButton(
              onPressed: _busy
                  ? null
                  : () => _run(() async {
                      await widget.onSaveSpaceDocument!(id);
                      await _load();
                    }),
              child: const Text(
                'Conserver dans les documents confidentiels de cet Espace',
              ),
            ),
          if (item['can_attach'] == true && choices.isNotEmpty) ...[
            DropdownButton<String>(
              isExpanded: true,
              hint: const Text('Choisir une démarche'),
              value: choices.any((choice) => choice.value == _selected[id])
                  ? _selected[id]
                  : null,
              items: choices,
              onChanged: _busy
                  ? null
                  : (value) {
                      if (value != null) setState(() => _selected[id] = value);
                    },
            ),
            const Text(
              'L’élément sera visible selon les droits de la démarche.',
            ),
            TextButton(
              onPressed:
                  _busy ||
                      !choices.any((choice) => choice.value == _selected[id])
                  ? null
                  : () => _run(() async {
                      await widget.onAttach(id, _selected[id]!);
                      await _load();
                    }),
              child: const Text('Ajouter à cette démarche'),
            ),
          ],
        ],
      ),
    );
  }
}
