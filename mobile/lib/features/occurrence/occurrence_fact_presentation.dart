import 'package:flutter/material.dart';

/// Labels for owner-established facts. No state or authority is derived.
abstract final class OccurrenceFactPresentation {
  static String queueEntry(Object? state) => switch (state) {
    'waiting' => 'En attente',
    'called' => 'Votre tour',
    'served' => 'Service terminé',
    'expired' => 'Entrée expirée',
    'cancelled' => 'Entrée annulée',
    _ => 'Situation à vérifier',
  };

  static String checkpoint(Object? state) => switch (state) {
    'open' => 'Ouverte',
    'planned' => 'À venir',
    'paused' => 'En pause',
    'closed' => 'Fermée',
    _ => 'Situation à vérifier',
  };

  static String readiness(Object? state) => switch (state) {
    'ready' => 'Prêt',
    'complete' => 'Terminé',
    'satisfied' => 'Condition remplie',
    'not_applicable' => 'Non applicable',
    'waiting' => 'En attente',
    'action_required' => 'Action nécessaire',
    'blocked' || 'blocking' => 'Bloqué',
    _ => 'Situation à vérifier',
  };

  static String? text(Object? value) =>
      value is String && value.trim().isNotEmpty ? value.trim() : null;

  /// Observations use local time, explicitly labelled. A date without a time
  /// remains a date, not a fabricated midnight event.
  static String? time(BuildContext context, Object? value) {
    if (value is! String) return null;
    final date = DateTime.tryParse(value);
    if (date == null) return null;
    final localizations = MaterialLocalizations.of(context);
    if (RegExp(r'^\d{4}-\d{2}-\d{2}$').hasMatch(value)) {
      return localizations.formatMediumDate(date);
    }
    if (!date.isUtc) return null;
    final local = date.toLocal();
    return '${localizations.formatMediumDate(local)} · '
        '${localizations.formatTimeOfDay(TimeOfDay.fromDateTime(local))} '
        '(heure locale)';
  }
}
