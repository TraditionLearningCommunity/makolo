import 'package:flutter/material.dart';

/// Keeps an unkeyed expansion's transient boolean state out of any ancestor
/// scroll position's PageStorage identifier. Existing explicitly keyed tiles
/// are not candidates for this wrapper. The surrounding scroll remains free
/// to restore its own offset; no owner context or business data lives here.
class MakoloExpansionStorageBoundary extends StatefulWidget {
  const MakoloExpansionStorageBoundary({super.key, required this.child});

  final ExpansionTile child;

  @override
  State<MakoloExpansionStorageBoundary> createState() =>
      _MakoloExpansionStorageBoundaryState();
}

class _MakoloExpansionStorageBoundaryState
    extends State<MakoloExpansionStorageBoundary> {
  final _bucket = PageStorageBucket();

  @override
  Widget build(BuildContext context) =>
      PageStorage(bucket: _bucket, child: widget.child);
}
