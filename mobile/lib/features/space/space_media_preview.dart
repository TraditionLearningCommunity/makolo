import 'dart:typed_data';

import 'package:flutter/material.dart';

import '../../network/makolo_api_client.dart';

class SpaceMediaPreview extends StatefulWidget {
  const SpaceMediaPreview({
    super.key,
    required this.api,
    required this.path,
    this.width,
    this.height,
    this.borderRadius = 16,
    this.fit = BoxFit.cover,
    this.showLoading = true,
  });

  final MakoloApiClient? api;
  final String path;
  final double? width;
  final double? height;
  final double borderRadius;
  final BoxFit fit;
  final bool showLoading;

  @override
  State<SpaceMediaPreview> createState() => _SpaceMediaPreviewState();
}

class _SpaceMediaPreviewState extends State<SpaceMediaPreview> {
  Future<Uint8List>? _future;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void didUpdateWidget(covariant SpaceMediaPreview oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.path != widget.path || oldWidget.api != widget.api) {
      _load();
    }
  }

  void _load() {
    final api = widget.api;
    _future = api == null ? null : api.getPresentationImage(widget.path);
  }

  @override
  Widget build(BuildContext context) {
    final future = _future;
    if (future == null) return const SizedBox.shrink();

    Widget frame(Widget child) => SizedBox(
      width: widget.width,
      height: widget.height,
      child: ClipRRect(
        borderRadius: BorderRadius.circular(widget.borderRadius),
        child: child,
      ),
    );

    return FutureBuilder<Uint8List>(
      future: future,
      builder: (context, snapshot) {
        final data = snapshot.data;
        if (data != null) {
          return frame(
            Image.memory(
              data,
              fit: widget.fit,
              errorBuilder: (_, __, ___) => const SizedBox.shrink(),
            ),
          );
        }
        if (snapshot.connectionState == ConnectionState.waiting &&
            widget.showLoading) {
          return frame(
            ColoredBox(
              color: Theme.of(context).colorScheme.surfaceContainerHighest,
              child: const Center(
                child: SizedBox.square(
                  dimension: 18,
                  child: CircularProgressIndicator.adaptive(strokeWidth: 2),
                ),
              ),
            ),
          );
        }
        return frame(
          ColoredBox(
            color: Theme.of(context).colorScheme.surfaceContainerHighest,
            child: Icon(
              Icons.image_outlined,
              color: Theme.of(context).colorScheme.onSurfaceVariant,
            ),
          ),
        );
      },
    );
  }
}
