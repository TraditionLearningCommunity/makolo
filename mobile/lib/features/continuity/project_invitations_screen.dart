import 'dart:async';

import 'package:flutter/material.dart';

import '../../app/runtime/app_runtime.dart';
import '../../network/api_error.dart';

/// Personal inbox for Project invitations. An invitation does not grant any
/// Project, Dossier or Conversation access until explicitly accepted.
class ProjectInvitationsScreen extends StatefulWidget {
  const ProjectInvitationsScreen({
    super.key,
    required this.runtime,
    required this.onOpenProject,
  });

  final AppRuntime runtime;
  final ValueChanged<String> onOpenProject;

  @override
  State<ProjectInvitationsScreen> createState() =>
      _ProjectInvitationsScreenState();
}

class _ProjectInvitationsScreenState extends State<ProjectInvitationsScreen> {
  List<Map<String, dynamic>>? _invitations;
  bool _loading = false;
  bool _verified = false;
  bool _partial = false;
  String? _error;
  String? _responding;
  int _scopeEpoch = 0;
  int _readVersion = 0;

  @override
  void initState() {
    super.initState();
    unawaited(_load());
  }

  @override
  void didUpdateWidget(covariant ProjectInvitationsScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!identical(oldWidget.runtime, widget.runtime)) {
      _scopeEpoch++;
      _readVersion++;
      _invitations = null;
      _loading = false;
      _verified = false;
      _partial = false;
      _error = null;
      _responding = null;
      unawaited(_load());
    }
  }

  bool _current(AppRuntime runtime, int epoch) =>
      mounted && identical(runtime, widget.runtime) && epoch == _scopeEpoch;

  Future<bool> _sessionIsCurrent(AppRuntime runtime, int epoch) async {
    try {
      final current = await runtime.tokens.readSession();
      return _current(runtime, epoch) &&
          runtime.session?.profileId != null &&
          runtime.session!.sameLineage(current);
    } on Object {
      return false;
    }
  }

  void _forgetOldSession(AppRuntime runtime, int epoch) {
    if (!_current(runtime, epoch)) return;
    setState(() {
      _invitations = null;
      _verified = false;
      _partial = false;
      _error = 'Reconnectez-vous pour consulter vos invitations.';
    });
  }

  static List<Map<String, dynamic>> _parseRows(Map<String, dynamic> payload) {
    final list = payload['results'];
    if (list is! List) throw const FormatException('Missing invitations');
    final seen = <String>{};
    final rows = <Map<String, dynamic>>[];
    for (final entry in list) {
      if (entry is! Map) throw const FormatException('Invalid invitation');
      final row = Map<String, dynamic>.from(entry);
      final id = row['id'];
      final projectId = row['project_id'];
      if (id is! String ||
          id.isEmpty ||
          !seen.add(id) ||
          projectId is! String ||
          projectId.isEmpty) {
        throw const FormatException('Invalid invitation identity');
      }
      rows.add(row);
    }
    return rows;
  }

  Future<void> _load() async {
    if (_loading || _responding != null) return;
    final runtime = widget.runtime;
    final api = runtime.api;
    final profileId = runtime.session?.profileId;
    if (api == null || profileId == null) return;
    final epoch = _scopeEpoch;
    final version = ++_readVersion;
    bool current() => _current(runtime, epoch) && version == _readVersion;
    setState(() {
      _loading = true;
      _verified = false;
      _error = null;
    });
    try {
      if (!await _sessionIsCurrent(runtime, epoch)) {
        if (current()) _forgetOldSession(runtime, epoch);
        return;
      }
      if (!current()) return;
      final payload = (await api.get(
        'api/v1/objectives/projects/invitations/',
        expectedProfileId: profileId,
      )).jsonObject();
      if (!current()) return;
      if (!await _sessionIsCurrent(runtime, epoch)) {
        if (current()) _forgetOldSession(runtime, epoch);
        return;
      }
      if (!current()) return;
      final rows = _parseRows(payload);
      setState(() {
        _invitations = rows;
        _verified = true;
        _partial = rows.length >= 100;
      });
    } on MakoloRequestCancelled {
      if (current()) _forgetOldSession(runtime, epoch);
    } on MakoloApiError catch (error) {
      if (current() && const {401, 403, 404}.contains(error.statusCode)) {
        setState(() {
          _invitations = null;
          _partial = false;
          _error = 'Invitations indisponibles.';
        });
      } else if (current()) {
        if (!await _sessionIsCurrent(runtime, epoch)) {
          if (current()) _forgetOldSession(runtime, epoch);
        } else if (current()) {
          setState(() => _error = 'Invitations indisponibles.');
        }
      }
    } on Object {
      if (current()) {
        // A failed local or remote read cannot certify a current empty inbox.
        if (!await _sessionIsCurrent(runtime, epoch)) {
          if (current()) _forgetOldSession(runtime, epoch);
        } else if (current()) {
          setState(() => _error = 'Invitations indisponibles.');
        }
      }
    } finally {
      if (current()) setState(() => _loading = false);
    }
  }

  Future<void> _respond(Map<String, dynamic> row, bool accept) async {
    final id = row['id'];
    final projectId = row['project_id'];
    final runtime = widget.runtime;
    final api = runtime.api;
    final session = runtime.session;
    final epoch = _scopeEpoch;
    if (id is! String ||
        projectId is! String ||
        api == null ||
        session?.profileId == null ||
        !_verified ||
        _responding != null ||
        _loading ||
        !(_invitations?.any(
              (candidate) =>
                  candidate['id'] == id && candidate['project_id'] == projectId,
            ) ??
            false)) {
      return;
    }
    setState(() {
      _responding = id;
      _verified = false;
      _readVersion++;
    });
    var confirmed = false;
    var dispatchAttempted = false;
    try {
      if (!await _sessionIsCurrent(runtime, epoch)) {
        _forgetOldSession(runtime, epoch);
        return;
      }
      if (!_current(runtime, epoch)) return;
      dispatchAttempted = true;
      final response = (await api.postForSession(
        'api/v1/objectives/projects/invitations/${Uri.encodeComponent(id)}/respond/',
        expectedSession: session!,
        body: {'action': accept ? 'accept' : 'decline'},
      )).jsonObject();
      if (!await _sessionIsCurrent(runtime, epoch)) {
        _forgetOldSession(runtime, epoch);
        return;
      }
      if (!_current(runtime, epoch)) return;
      if (response['id'] != id ||
          response['status'] != (accept ? 'accepted' : 'declined') ||
          !response.containsKey('project_id') ||
          response['project_id'] != (accept ? projectId : null)) {
        throw const FormatException('Invitation response not confirmed');
      }
      confirmed = true;
      setState(() {
        _invitations?.removeWhere((invitation) => invitation['id'] == id);
      });
    } on MakoloRequestCancelled {
      _forgetOldSession(runtime, epoch);
    } on Object {
      if (_current(runtime, epoch)) {
        if (!await _sessionIsCurrent(runtime, epoch)) {
          _forgetOldSession(runtime, epoch);
        } else if (mounted && _current(runtime, epoch)) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(
                dispatchAttempted
                    ? 'Réponse non confirmée. Vérifiez vos invitations avant de réessayer.'
                    : 'Réponse non envoyée.',
              ),
            ),
          );
        }
      }
    } finally {
      if (_current(runtime, epoch)) {
        setState(() => _responding = null);
        // Re-read authority after a confirmed or uncertain dispatch. Never
        // automatically replay a response that may already be committed.
        if (await _sessionIsCurrent(runtime, epoch)) {
          if (_current(runtime, epoch)) unawaited(_load());
        } else {
          _forgetOldSession(runtime, epoch);
        }
      }
    }
    if (confirmed &&
        accept &&
        await _sessionIsCurrent(runtime, epoch) &&
        _current(runtime, epoch)) {
      widget.onOpenProject(projectId);
    }
  }

  @override
  Widget build(BuildContext context) {
    final rows = _invitations;
    final canRespond = _verified && !_loading && _responding == null;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Invitations'),
        actions: [
          if (rows != null)
            IconButton(
              tooltip: 'Actualiser les invitations',
              onPressed: _loading || _responding != null ? null : _load,
              icon: const Icon(Icons.refresh_rounded),
            ),
        ],
      ),
      body: rows == null
          ? Center(
              child: _loading
                  ? const CircularProgressIndicator.adaptive()
                  : Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(_error ?? 'Invitations indisponibles.'),
                        TextButton.icon(
                          onPressed: _load,
                          icon: const Icon(Icons.refresh_rounded),
                          label: const Text('Réessayer'),
                        ),
                      ],
                    ),
            )
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.symmetric(
                  vertical: 8,
                  horizontal: 16,
                ),
                children: [
                  if (rows.isEmpty)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 24),
                      child: Center(
                        child: Text(
                          _verified
                              ? 'Aucune invitation en attente.'
                              : _loading
                              ? 'Vérification des invitations…'
                              : 'Les invitations ne sont pas actualisées.',
                        ),
                      ),
                    ),
                  if (rows.isNotEmpty &&
                      !_verified &&
                      !_loading &&
                      _responding == null)
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: 8),
                      child: Text(
                        'Dernières invitations connues. Actualisez avant de répondre.',
                      ),
                    ),
                  // The existing owner API returns at most 100 pending rows.
                  // Do not claim an exhaustive collection at that boundary.
                  if (_partial)
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: 8),
                      child: Text(
                        'Premières invitations reçues. D’autres peuvent rester à consulter.',
                      ),
                    ),
                  for (final row in rows) ...[
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 8),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            row['project_title']?.toString() ?? 'Projet',
                            style: Theme.of(context).textTheme.titleMedium
                                ?.copyWith(fontWeight: FontWeight.w700),
                          ),
                          const SizedBox(height: 3),
                          Text(
                            '${row['invited_by'] ?? ''} · ${row['role'] ?? ''}',
                            style: Theme.of(context).textTheme.bodySmall,
                          ),
                          const SizedBox(height: 7),
                          Align(
                            alignment: Alignment.centerRight,
                            child: Wrap(
                              spacing: 7,
                              runSpacing: 7,
                              children: [
                                TextButton(
                                  onPressed: canRespond
                                      ? () => _respond(row, false)
                                      : null,
                                  child: const Text('Décliner'),
                                ),
                                FilledButton(
                                  onPressed: canRespond
                                      ? () => _respond(row, true)
                                      : null,
                                  child: const Text('Accepter'),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),
                    const Divider(height: 1),
                  ],
                ],
              ),
            ),
    );
  }
}
