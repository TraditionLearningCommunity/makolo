import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../app/runtime/app_runtime.dart';
import '../../design/action_controls.dart';
import '../../design/makolo_theme.dart';
import '../../navigation/shell_header.dart';
import 'personal_activity_owner.dart';

/// The collection supplies only a handoff, never Activity-view or scan authority.
class PersonalScannerDate {
  PersonalScannerDate.fromJson(Map<String, dynamic> item)
    : id = (item['identity'] as Map)['id'] as String,
      title = (item['activity'] as Map)['title'] as String,
      label = (item['occurrence'] as Map)['label'] as String,
      date = (item['timing'] as Map)['start_date'] as String?,
      time = (item['timing'] as Map)['start_time'] as String?,
      timezone = (item['timing'] as Map)['timezone'] as String?,
      assignment = (item['assignment'] as Map?)?['label'] as String? {
    if (!RegExp(
          r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
        ).hasMatch(id) ||
        (item['identity'] as Map)['kind'] != 'occurrence' ||
        (item['occurrence'] as Map)['id'] != id ||
        (item['occurrence'] as Map)['status'] != 'scheduled' ||
        (item['activity'] as Map)['kind'] != 'activity' ||
        !(item['capabilities'] as List).contains('open_scanner') ||
        (item['links'] as Map)['context'] !=
            '/api/v1/scanner/occurrences/$id/context/') {
      throw const FormatException('Date de contrôle incohérente');
    }
  }
  final String id, title, label;
  final String? date, time, timezone, assignment;
}

class PersonalScannerDatesPage {
  const PersonalScannerDatesPage(this.items, this.hasMore);
  final List<PersonalScannerDate> items;
  final bool hasMore;
}

class PersonalScannerDatesOwner {
  const PersonalScannerDatesOwner(this.owner);
  final PersonalActivityOwner owner;
  Future<PersonalScannerDatesPage> list(int offset) async {
    await owner.check();
    final response = await owner.runtime.api!.get(
      '$personalScannerDatesPath?offset=$offset&limit=20',
      expectedProfileId: owner.profileId,
    );
    await owner.check();
    final json = response.jsonObject();
    final meta = json['meta'] as Map;
    final data = json['data'] as Map;
    final page = data['page'] as Map;
    if (meta['projection'] != 'personal.scanner.occurrences' ||
        meta['scope'] != 'authorized' ||
        meta['schema_version'] != 1 ||
        page['offset'] != offset ||
        page['limit'] != 20) {
      throw const FormatException('Collection Scanner inconnue');
    }
    return PersonalScannerDatesPage(
      (data['items'] as List)
          .map(
            (item) => PersonalScannerDate.fromJson(
              Map<String, dynamic>.from(item as Map),
            ),
          )
          .toList(),
      page['has_more'] as bool,
    );
  }
}

class PersonalScannerDatesScreen extends StatefulWidget {
  const PersonalScannerDatesScreen({super.key, required this.runtime});
  final AppRuntime runtime;
  @override
  State<PersonalScannerDatesScreen> createState() =>
      _PersonalScannerDatesScreenState();
}

class _PersonalScannerDatesScreenState extends State<PersonalScannerDatesScreen>
    with WidgetsBindingObserver {
  late final _owner = PersonalActivityOwner(widget.runtime);
  late final _dates = PersonalScannerDatesOwner(_owner);
  List<PersonalScannerDate>? _items;
  bool _busy = false, _failed = false, _more = false;
  int _epoch = 0, _offset = 0;
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    widget.runtime.actorContext?.addListener(_actorChanged);
    _load();
  }

  void _clear() {
    _epoch++;
    setState(() {
      _items = null;
      _busy = false;
      _failed = false;
      _more = false;
      _offset = 0;
    });
  }

  void _actorChanged() {
    _clear();
    if (_owner.available) _load();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _clear();
      _load();
    } else if (state == AppLifecycleState.paused ||
        state == AppLifecycleState.detached) {
      _clear();
    }
  }

  @override
  void dispose() {
    _epoch++;
    WidgetsBinding.instance.removeObserver(this);
    widget.runtime.actorContext?.removeListener(_actorChanged);
    super.dispose();
  }

  Future<void> _load({bool append = false}) async {
    if (_busy || !_owner.available) return;
    final epoch = ++_epoch;
    final offset = append ? _offset : 0;
    setState(() {
      _busy = true;
      _failed = false;
      if (!append) _items = null;
    });
    try {
      final page = await _dates.list(offset);
      if (!mounted || epoch != _epoch || !_owner.available) return;
      setState(() {
        final seen = <String>{};
        _items = [
          if (append) ...?_items,
          ...page.items,
        ].where((item) => seen.add(item.id)).toList();
        // The owner can omit a row if authority is revoked during projection.
        _offset = offset + 20;
        _more = page.hasMore;
      });
    } on Object {
      if (!mounted || epoch != _epoch) return;
      setState(() {
        _items = null;
        _more = false;
        _failed = true;
      });
    } finally {
      if (mounted && epoch == _epoch) setState(() => _busy = false);
    }
  }

  Future<void> _open(PersonalScannerDate date) async {
    final epoch = _epoch;
    try {
      await _owner.check();
    } on Object {
      if (mounted) _clear();
      return;
    }
    if (!mounted ||
        epoch != _epoch ||
        !_owner.available ||
        !(_items?.contains(date) ?? false)) {
      return;
    }
    _clear();
    // The existing Scanner makes a new canonical GET of the context and owns
    // all subsequent controls. No QR, credential or authority passes here.
    await context.push('/occurrences/${date.id}/scanner');
    if (mounted) _load();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: const MakoloSecondaryHeader(title: 'Dates à contrôler'),
    body: SafeArea(
      top: false,
      child: !_owner.available
          ? const Center(child: Text('Revenez à votre profil personnel.'))
          : ListView(
              padding: const EdgeInsets.all(MakoloSpacing.lg),
              children: [
                if (_busy) const LinearProgressIndicator(),
                if (_failed) ...[
                  const Text(
                    'Les dates à contrôler ne peuvent pas être consultées pour le moment.',
                  ),
                  MakoloActionButton(
                    label: 'Réessayer',
                    onPressed: _busy ? null : () => _load(),
                  ),
                ],
                if (_items != null && _items!.isEmpty && !_more)
                  const Text('Aucune date à contrôler.'),
                for (final date in _items ?? const <PersonalScannerDate>[])
                  ListTile(
                    title: Text(date.title),
                    subtitle: Text(
                      [
                        if (date.label.isNotEmpty) date.label,
                        if (date.date != null) date.date!,
                        if (date.time != null) date.time!,
                        if (date.time != null && date.timezone != null)
                          date.timezone!,
                        if (date.assignment != null) date.assignment!,
                      ].join(' · '),
                    ),
                    trailing: const Icon(Icons.qr_code_scanner),
                    onTap: _busy ? null : () => _open(date),
                  ),
                if (_more)
                  MakoloActionButton(
                    label: 'Afficher davantage',
                    onPressed: _busy ? null : () => _load(append: true),
                  ),
                if (_items != null && !_busy)
                  MakoloActionButton(
                    label: 'Actualiser',
                    onPressed: () => _load(),
                  ),
              ],
            ),
    ),
  );
}
