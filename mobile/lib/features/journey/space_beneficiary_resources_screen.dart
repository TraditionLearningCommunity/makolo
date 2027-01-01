import 'dart:async';

import 'package:flutter/material.dart';

import '../../app/runtime/actor_context.dart';
import '../../app/runtime/app_runtime.dart';
import '../../data/local/profile_store.dart';
import '../../network/api_error.dart';
import '../../sync/owner_source_state.dart';
import '../preparation/preparation_resource.dart';
import 'journey_artifact_repository.dart';
import 'journey_artifact_screen.dart';

/// Published owner Preparation, not a synthetic Space document library.
class SpaceBeneficiaryResourcesScreen extends StatefulWidget {
  const SpaceBeneficiaryResourcesScreen({
    super.key,
    required this.runtime,
    required this.space,
    required this.journeyId,
  });

  final AppRuntime runtime;
  final SpaceActorIdentity space;
  final String journeyId;

  @override
  State<SpaceBeneficiaryResourcesScreen> createState() =>
      _SpaceBeneficiaryResourcesScreenState();
}

class _SpaceBeneficiaryResourcesScreenState
    extends State<SpaceBeneficiaryResourcesScreen> {
  late SpaceBeneficiaryResourcesRepository _repository;
  bool _loading = false;
  bool _denied = false;
  String? _error;
  int _epoch = 0;

  bool get _actorValid {
    final actor = widget.runtime.actorContext?.value;
    return actor is SpaceActorContext &&
        actor.space == widget.space &&
        widget.runtime.session?.profileId == _repository.profileId;
  }

  @override
  void initState() {
    super.initState();
    _bind();
    widget.runtime.actorContext?.addListener(_actorChanged);
    unawaited(_refresh(onlyIfNeeded: true));
  }

  void _bind() {
    _repository = SpaceBeneficiaryResourcesRepository(
      database: widget.runtime.database!,
      store: widget.runtime.store!,
      profileId: widget.runtime.session!.profileId!,
      sync: widget.runtime.sync,
    );
  }

  @override
  void didUpdateWidget(covariant SpaceBeneficiaryResourcesScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.runtime != widget.runtime ||
        oldWidget.space != widget.space ||
        oldWidget.journeyId != widget.journeyId) {
      oldWidget.runtime.actorContext?.removeListener(_actorChanged);
      _epoch++;
      _loading = false;
      _denied = false;
      _error = null;
      _bind();
      widget.runtime.actorContext?.addListener(_actorChanged);
      unawaited(_refresh(onlyIfNeeded: true));
    }
  }

  void _actorChanged() {
    if (!mounted) return;
    _epoch++;
    setState(() {
      _denied = !_actorValid;
      _loading = false;
      _error = null;
    });
    if (_actorValid) unawaited(_refresh(onlyIfNeeded: true));
  }

  @override
  void dispose() {
    _epoch++;
    widget.runtime.actorContext?.removeListener(_actorChanged);
    super.dispose();
  }

  Future<void> _refresh({bool onlyIfNeeded = false}) async {
    if (_loading || !_actorValid) return;
    final revision = ++_epoch;
    final repository = _repository;
    final space = widget.space;
    final journeyId = widget.journeyId;
    bool current() =>
        mounted &&
        revision == _epoch &&
        _actorValid &&
        identical(repository, _repository) &&
        space == widget.space &&
        journeyId == widget.journeyId;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      if (onlyIfNeeded) {
        await repository.acquireIfNeeded(space, journeyId);
      } else {
        await repository.refresh(space, journeyId);
      }
      final source = await repository.readSource(space, journeyId);
      if (current()) {
        setState(
          () => _denied = PreparationResourceProjection.ownerDenied(source),
        );
      }
    } on MakoloApiError catch (error) {
      if (!current()) return;
      if (error.statusCode == 403 || error.statusCode == 404) {
        await repository.store.deleteProjection(
          SpaceBeneficiaryResourcesRepository.projectionKind,
          resourceKey: SpaceBeneficiaryResourcesRepository.resourceKey(
            space,
            journeyId,
          ),
        );
        if (current()) setState(() => _denied = true);
      } else {
        setState(
          () => _error = 'Impossible de récupérer les ressources récentes.',
        );
      }
    } on Object {
      if (current()) {
        setState(
          () => _error = 'Les ressources ne sont pas encore disponibles.',
        );
      }
    } finally {
      if (current()) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: const Text('Ressources de préparation'),
      actions: [
        IconButton(
          icon: const Icon(Icons.refresh_rounded),
          tooltip: 'Actualiser',
          onPressed: _loading || !_actorValid ? null : _refresh,
        ),
      ],
    ),
    body: !_actorValid || _denied
        ? const Center(
            child: Text('Ressources non accessibles pour cet Espace.'),
          )
        : StreamBuilder<OwnerSourceState>(
            key: ValueKey((_repository, widget.space.id, widget.journeyId)),
            stream: _repository.watchSource(widget.space, widget.journeyId),
            builder: (context, source) {
              if (source.hasData &&
                  PreparationResourceProjection.ownerDenied(source.data!)) {
                return const Center(
                  child: Text('Ressources non accessibles pour cet Espace.'),
                );
              }
              return StreamBuilder<StoredProjection?>(
                stream: _repository.watch(widget.space, widget.journeyId),
                builder: (context, snapshot) {
                  final decoded = PreparationResourceProjection.decode(
                    source.hasData ? snapshot.data : null,
                    itemsKey: 'resources',
                  );
                  final resources = decoded.items;
                  final usable = decoded.complete || resources.isNotEmpty;
                  return ListView(
                    padding: const EdgeInsets.all(20),
                    children: [
                      if (_loading && !usable) const LinearProgressIndicator(),
                      if (!usable && !_loading)
                        Text(
                          _error ??
                              'Les ressources ne sont pas encore disponibles.',
                        ),
                      if (decoded.complete && resources.isEmpty)
                        const Text(
                          'Aucune ressource publiée pour cette démarche.',
                        ),
                      for (final resource in resources)
                        Card(
                          child: ListTile(
                            title: Text(resource.title),
                            subtitle: Text(resource.description ?? ''),
                            trailing: resource.kind == 'file'
                                ? const Icon(Icons.insert_drive_file_outlined)
                                : null,
                            onTap: () {
                              if (!_actorValid || _denied) return;
                              final path = resource.downloadUrl;
                              if (resource.kind == 'text') {
                                _showText(resource.title, resource.text ?? '');
                              } else if (resource.kind == 'file' &&
                                  path != null &&
                                  widget.runtime.api != null) {
                                Navigator.of(context).push(
                                  MaterialPageRoute<void>(
                                    builder: (_) => JourneyOwnerFileReader(
                                      api: widget.runtime.api!,
                                      profileId: _repository.profileId,
                                      actorContext: widget.runtime.actorContext,
                                      space: widget.space,
                                      path: path,
                                      title: resource.title,
                                      mime: resource.mimeType ?? '',
                                    ),
                                  ),
                                );
                              } else if (resource.kind == 'url') {
                                _showText(
                                  'Source externe',
                                  resource.externalUrl ?? '',
                                );
                              }
                            },
                          ),
                        ),
                    ],
                  );
                },
              );
            },
          ),
  );

  void _showText(String title, String text) {
    showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(title),
        content: SingleChildScrollView(child: SelectableText(text)),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(),
            child: const Text('Fermer'),
          ),
        ],
      ),
    );
  }
}
