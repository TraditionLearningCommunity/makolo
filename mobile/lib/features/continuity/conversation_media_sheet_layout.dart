import 'dart:math' as math;

import 'package:flutter/material.dart';

/// Shared capture-sheet layout. Only the preview and fields scroll in an
/// ordinary viewport; the action stays above the keyboard. Extremely small
/// available heights keep every control reachable in one scrollable body.
class ConversationMediaSheetLayout extends StatelessWidget {
  const ConversationMediaSheetLayout({
    super.key,
    required this.body,
    this.footer,
  });

  final Widget body;
  final Widget? footer;

  @override
  Widget build(BuildContext context) => SafeArea(
    child: LayoutBuilder(
      builder: (context, outer) {
        final inset = MediaQuery.viewInsetsOf(context).bottom;
        final bounded = outer.hasBoundedHeight;
        final keyboard = bounded ? math.min(inset, outer.maxHeight) : inset;
        final available = bounded
            ? outer.maxHeight - keyboard
            : double.infinity;
        final padding = bounded ? math.min(12.0, available / 4) : 12.0;
        return Padding(
          padding: EdgeInsets.fromLTRB(20, padding, 20, keyboard + padding),
          child: LayoutBuilder(
            builder: (context, inner) {
              final actions = footer;
              if (actions == null) {
                return SingleChildScrollView(
                  key: const Key('conversation-media-scroll'),
                  child: body,
                );
              }
              // Reserve a reasonable amount of space for two large-text
              // action lines as well as the scrollable content. When that
              // cannot fit, the fallback has no fixed-height footer.
              final minimum = MediaQuery.textScalerOf(context).scale(110) + 48;
              if (!inner.hasBoundedHeight || inner.maxHeight < minimum) {
                return SingleChildScrollView(
                  key: const Key('conversation-media-scroll'),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [body, const SizedBox(height: 12), actions],
                  ),
                );
              }
              return Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Flexible(
                    child: SingleChildScrollView(
                      key: const Key('conversation-media-scroll'),
                      child: body,
                    ),
                  ),
                  const SizedBox(height: 8),
                  actions,
                ],
              );
            },
          ),
        );
      },
    ),
  );
}
