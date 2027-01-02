import 'package:flutter/material.dart';

import '../contracts/space_presentation.dart';

/// One owner-established lifecycle fact, not a new business status.
/// Missing or date-only data must not become a fictitious midnight.
String? spaceJourneyMilestoneLine(BuildContext context, Object? raw) {
  final value = spaceMap(raw);
  final label = spaceText(value?['label']);
  final wire = spaceText(value?['at']);
  if (label == null ||
      wire == null ||
      !RegExp(r'T\d{2}:\d{2}.*(?:Z|[+-]\d{2}:\d{2})$').hasMatch(wire)) {
    return null;
  }
  final instant = DateTime.tryParse(wire)?.toLocal();
  if (instant == null) return null;
  final local = MaterialLocalizations.of(context);
  final date = local.formatShortDate(instant);
  final time = local.formatTimeOfDay(TimeOfDay.fromDateTime(instant));
  return '$label $date · $time';
}
