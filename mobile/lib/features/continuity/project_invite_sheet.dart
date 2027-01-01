import 'dart:async';

import 'package:flutter/material.dart';

import '../../auth/token_store.dart';
import '../../network/makolo_api_client.dart';
import 'conversation_media_sheet_layout.dart';

/// Project invitation composition. An invitation is never an active Mandate.
class ProjectInviteSheet extends StatefulWidget {
  const ProjectInviteSheet({
    super.key,
    required this.api,
    required this.projectId,
    required this.spaceSlug,
    required this.roles,
    required this.candidates,
    required this.session,
    required this.tokens,
    required this.contextRevision,
    required this.isContextCurrent,
  });

  final MakoloApiClient api;
  final String projectId;
  final String? spaceSlug;
  final List<Map<String, dynamic>> roles;
  final List<Map<String, dynamic>> candidates;
  final AuthSession session;
  final TokenStore tokens;
  final Listenable contextRevision;
  final bool Function() isContextCurrent;

  @override
  State<ProjectInviteSheet> createState() => _ProjectInviteSheetState();
}

class _ProjectInviteSheetState extends State<ProjectInviteSheet> {
  final _query = TextEditingController();
  Timer? _debounce;
  int _revision = 0;
  String? _selectedId;
  String? _role;
  bool _invalid = false;
  bool _localReady = false;
  bool _uncertain = false;
  List<Map<String, dynamic>> _results = [];
  bool _searching = false;
  bool _sending = false;
  String? _error;

  String get _scope => widget.spaceSlug == null
      ? ''
      : '?context=space&space=${Uri.encodeQueryComponent(widget.spaceSlug!)}';

  List<String> get _offered {
    final codes = widget.roles.map((r) => r['code']?.toString()).toSet();
    return ['project-viewer', 'project-manager', 'project-admin']
        .where(codes.contains)
        .toList();
  }

  @override
  void initState() {
    super.initState();
    _role = _offered.isEmpty ? null : _offered.first;
    widget.contextRevision.addListener(_contextChanged);
  }

  void _contextChanged() {
    if (!widget.isContextCurrent()) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _invalidate());
    }
  }

  void _invalidate() {
    if (!mounted || _invalid) return;
    _debounce?.cancel();
    _revision++;
    _query.clear();
    setState(() {
      _invalid = true;
      _selectedId = null;
      _results = [];
      _searching = false;
      _sending = false;
      _error = 'Le contexte a changé. Fermez puis reprenez cette action.';
    });
  }

  Future<bool> _current() async {
    if (!mounted || _invalid || !widget.isContextCurrent()) {
      _invalidate();
      return false;
    }
    try {
      if (widget.session.sameLineage(await widget.tokens.readSession()) &&
          mounted && !_invalid && widget.isContextCurrent()) {
        return true;
      }
    } on Object {
      // An unavailable session cannot authorize dispatch.
    }
    _invalidate();
    return false;
  }

  @override
  void dispose() {
    widget.contextRevision.removeListener(_contextChanged);
    _debounce?.cancel();
    _query.dispose();
    super.dispose();
  }

  static String _label(String role) => switch (role) {
    'project-viewer' => 'Lecteur',
    'project-manager' => 'Éditeur',
    'project-admin' => 'Administrateur',
    _ => 'Accès',
  };

  static String _explain(String role) => switch (role) {
    'project-viewer' => 'Consulter ce Projet',
    'project-manager' => 'Modifier et organiser le Projet',
    'project-admin' => 'Gérer le Projet et ses accès',
    _ => '',
  };

  static IconData _icon(String role) => switch (role) {
    'project-viewer' => Icons.visibility_outlined,
    'project-manager' => Icons.edit_outlined,
    'project-admin' => Icons.admin_panel_settings_outlined,
    _ => Icons.person_outline,
  };

  void _onQuery(String input) {
    if (_invalid || _sending || _uncertain) return;
    final revision = ++_revision;
    _debounce?.cancel();
    setState(() {
      _selectedId = null;
      _localReady = false;
      _searching = false;
      _error = null;
      _results = [];
    });
    final query = input.trim();
    if (query.length < 2) return;
    _debounce = Timer(const Duration(milliseconds: 320), () async {
      if (!await _current() || revision != _revision) return;
      if (_sending) return;
      setState(() { _searching = true; _localReady = true; });
      try {
        final path =
            'api/v1/objectives/projects/${widget.projectId}/people/search/'
            '?q=${Uri.encodeQueryComponent(query)}'
            '${_scope.isEmpty ? '' : '&${_scope.substring(1)}'}';
        final result = (await widget.api.getForSession(
          path, expectedSession: widget.session,
        )).jsonObject();
        final rows = result['results'];
        if (!await _current() || revision != _revision) return;
        setState(() {
          _results = rows is List
              ? rows
                    .whereType<Map>()
                    .map((m) => m.map((k, v) => MapEntry(k.toString(), v)))
                    .toList()
              : [];
        });
      } on MakoloApiError catch (error) {
        if (error.statusCode == 403 || error.statusCode == 404) {
          if (mounted && revision == _revision) {
            setState(() {
              _localReady = false;
              _results = [];
              _uncertain = true;
              _error = 'Les invitations ne sont plus disponibles dans ce contexte.';
            });
          }
        }
      } on Object {
        // A failed automatic lookup does not block exact-identifier entry.
        // Do not show a network-error cascade while typing.
        await _current();
      } finally {
        if (mounted && revision == _revision) {
          setState(() => _searching = false);
        }
      }
    });
  }

  Future<void> _submit() async {
    final value = _query.text.trim();
    final selected = _selectedId;
    final role = _role;
    if (_sending || _uncertain || _invalid || role == null || !_offered.contains(role) ||
        (selected == null && value.isEmpty)) return;
    _debounce?.cancel();
    _revision++;
    setState(() {
      _sending = true;
      _searching = false;
      _localReady = false;
      _results = [];
      _error = null;
    });
    try {
      if (!await _current()) return;
      final input = selected != null
          ? <String, dynamic>{'profile_id': selected}
          : <String, dynamic>{
              'identity': value.startsWith('@') ? value.substring(1) : value,
            };
      final response = await widget.api.postForSession(
        'api/v1/objectives/projects/${widget.projectId}/invitations/$_scope',
        expectedSession: widget.session,
        body: {...input, 'role_code': role},
      );
      if (!await _current()) return;
      final receipt = response.jsonObject();
      if (receipt['id'] is! String || (receipt['id'] as String).isEmpty ||
          receipt['status'] != 'pending' || receipt['role'] != _label(role)) {
        throw const FormatException('Unconfirmed invitation receipt');
      }
      if (mounted) Navigator.of(context).pop(true);
    } on Object {
      if (await _current() && mounted) {
        setState(() {
          _uncertain = true;
          _error = 'Invitation non confirmée. Fermez et vérifiez les invitations avant de réessayer.';
        });
      }
    } finally {
      if (mounted && !_invalid) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final offered = _offered;
    final local = widget.candidates
        .where((row) {
          final q = _query.text.trim().toLowerCase();
          return q.length >= 2 &&
              (row['label']?.toString().toLowerCase().contains(q) ?? false);
        })
        .take(5);
    final suggestions = _invalid ? const <Map<String, dynamic>>[] :
        [..._results, if (_results.isEmpty && _localReady) ...local];
    return ConversationMediaSheetLayout(
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
              Text(
                'Inviter à collaborer',
                style: Theme.of(context).textTheme.titleLarge,
              ),
              const SizedBox(height: 12),
              TextField(
                controller: _query,
                autofocus: true,
                enabled: !_invalid && !_sending && !_uncertain,
                onChanged: _onQuery,
                decoration: InputDecoration(
                  prefixIcon: const Icon(Icons.search_rounded),
                  hintText: 'Nom, @identifiant ou e-mail',
                  filled: true,
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(14),
                  ),
                  suffixIcon: _searching
                      ? const Padding(
                          padding: EdgeInsets.all(12),
                          child: SizedBox(
                            width: 18,
                            height: 18,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          ),
                        )
                      : null,
                ),
                textInputAction: TextInputAction.search,
              ),
              if (suggestions.isNotEmpty) ...[
                const SizedBox(height: 5),
                for (final person in suggestions.take(6))
                  ListTile(
                    dense: true,
                    contentPadding: const EdgeInsets.symmetric(horizontal: 5),
                    leading: CircleAvatar(
                      child: const Icon(Icons.person_outline_rounded),
                    ),
                    title: Text(
                      person['name']?.toString() ??
                          person['label']?.toString() ??
                          '',
                    ),
                    subtitle: Text(
                      [
                        if (person['username'] != null)
                          '@${person['username']}',
                        if (person['email'] != null) person['email'].toString(),
                      ].join(' · '),
                    ),
                    trailing: _selectedId == (person['id']?.toString())
                        ? Icon(Icons.check_circle, color: scheme.primary)
                        : null,
                    onTap: _sending || _invalid || _uncertain ? null : () => setState(() {
                      _selectedId = person['id']?.toString();
                      _query.text =
                          person['name']?.toString() ??
                          person['label']?.toString() ??
                          '';
                      _query.selection = TextSelection.collapsed(
                        offset: _query.text.length,
                      );
                      _results = [];
                      _localReady = false;
                      _debounce?.cancel();
                      _revision++;
                      _searching = false;
                    }),
                  ),
              ],
              const SizedBox(height: 12),
              Text(
                'Accès proposé',
                style: Theme.of(context).textTheme.titleSmall,
              ),
              const SizedBox(height: 7),
              for (final code in offered)
                Padding(
                  padding: const EdgeInsets.only(bottom: 5),
                  child: Material(
                    borderRadius: BorderRadius.circular(13),
                    color: code == _role
                        ? scheme.primaryContainer.withValues(alpha: .45)
                        : scheme.surfaceContainerLow,
                    child: InkWell(
                      borderRadius: BorderRadius.circular(13),
                      onTap: _sending || _invalid || _uncertain ? null : () => setState(() => _role = code),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 12,
                          vertical: 11,
                        ),
                        child: Row(
                          children: [
                            Icon(
                              _icon(code),
                              size: 21,
                              color: code == _role
                                  ? scheme.primary
                                  : scheme.onSurfaceVariant,
                            ),
                            const SizedBox(width: 11),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    _label(code),
                                    style: const TextStyle(
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                  Text(
                                    _explain(code),
                                    style: Theme.of(context)
                                        .textTheme
                                        .bodySmall,
                                  ),
                                ],
                              ),
                            ),
                            if (code == _role)
                              Icon(
                                Icons.check_circle_rounded,
                                color: scheme.primary,
                                size: 20,
                              ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              if (_error != null)
                Padding(
                  padding: const EdgeInsets.only(top: 5),
                  child: Text(_error!, style: TextStyle(color: scheme.error)),
                ),
        ],
      ),
      footer: Wrap(
        alignment: WrapAlignment.end,
        spacing: 7,
        runSpacing: 6,
        children: [
          TextButton(
            onPressed: _sending ? null : () => Navigator.pop(context),
            child: const Text('Annuler'),
          ),
          FilledButton.icon(
            onPressed: _sending || _uncertain || _invalid || _role == null ||
                (_selectedId == null && _query.text.trim().isEmpty) ? null : _submit,
            icon: const Icon(Icons.send_outlined, size: 19),
            label: Text(_sending ? 'Envoi…' : 'Inviter'),
          ),
        ],
      ),
    );
  }
}
