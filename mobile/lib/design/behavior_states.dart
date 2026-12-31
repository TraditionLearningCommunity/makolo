import 'package:flutter/material.dart';

import 'makolo_theme.dart';

enum ContentVisualState { initial, loading, content, empty, success, error }

class MakoloLoadingState extends StatelessWidget {
  const MakoloLoadingState({super.key, this.label = 'Chargement…'});

  final String label;

  @override
  Widget build(BuildContext context) => Center(
    child: Semantics(
      liveRegion: true,
      label: label,
      child: const CircularProgressIndicator(),
    ),
  );
}

class MakoloEmptyState extends StatelessWidget {
  const MakoloEmptyState({
    super.key,
    required this.title,
    this.body,
    this.icon = Icons.info_outline_rounded,
  });

  final String title;
  final String? body;
  final IconData icon;

  @override
  Widget build(BuildContext context) => _CenteredStatus(
    child: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 36),
        const SizedBox(height: MakoloSpacing.md),
        Text(
          title,
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.titleLarge,
        ),
        if (body != null) ...[
          const SizedBox(height: MakoloSpacing.sm),
          Text(
            body!,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.bodyMedium,
          ),
        ],
      ],
    ),
  );
}

class MakoloErrorState extends StatelessWidget {
  const MakoloErrorState({
    super.key,
    required this.message,
    this.preservedMessage,
    this.onRetry,
  });

  final String message;
  final String? preservedMessage;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) => _CenteredStatus(
    child: Semantics(
      container: true,
      liveRegion: true,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.error_outline, size: 36),
          const SizedBox(height: MakoloSpacing.md),
          Text(message, textAlign: TextAlign.center),
          if (preservedMessage != null) ...[
            const SizedBox(height: MakoloSpacing.sm),
            Text(
              preservedMessage!,
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.bodyMedium,
            ),
          ],
          if (onRetry != null) ...[
            const SizedBox(height: MakoloSpacing.md),
            FilledButton(onPressed: onRetry, child: const Text('Réessayer')),
          ],
        ],
      ),
    ),
  );
}

/// Status content should remain readable and its recovery action reachable
/// even when the keyboard or larger text reduces the available height.
/// A status in a list already has a scroll owner; don't add a nested viewport.
class _CenteredStatus extends StatelessWidget {
  const _CenteredStatus({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, constraints) {
      const padding = EdgeInsets.all(MakoloSpacing.xl);
      return Center(
        child: constraints.hasBoundedHeight
            ? SingleChildScrollView(
                primary: false,
                padding: padding,
                child: child,
              )
            : Padding(padding: padding, child: child),
      );
    },
  );
}

class OfflineBanner extends StatelessWidget {
  const OfflineBanner({super.key, this.message = 'Hors connexion'});

  final String message;

  @override
  Widget build(BuildContext context) => Semantics(
    liveRegion: true,
    child: Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(
        horizontal: MakoloSpacing.md,
        vertical: MakoloSpacing.sm,
      ),
      color: context.makoloSurfaces.warning.withValues(alpha: 0.12),
      child: Text(message, textAlign: TextAlign.center),
    ),
  );
}

class InlineMessage extends StatelessWidget {
  const InlineMessage({super.key, required this.message});

  final String message;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(MakoloSpacing.md),
    decoration: BoxDecoration(
      color: context.makoloSurfaces.low,
      borderRadius: BorderRadius.circular(MakoloRadii.medium),
    ),
    child: Text(message),
  );
}

class PendingIndicator extends StatelessWidget {
  const PendingIndicator({super.key, this.label = 'Confirmation en attente'});

  final String label;

  @override
  Widget build(BuildContext context) => Semantics(
    liveRegion: true,
    label: label,
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        const Icon(Icons.schedule_outlined, size: 18),
        const SizedBox(width: MakoloSpacing.sm),
        Flexible(child: Text(label)),
      ],
    ),
  );
}
