import 'dart:async';

import 'package:sentry_flutter/sentry_flutter.dart';

const _diagnosticMessage = 'makolo.runtime_failure';
const _diagnosticLogger = 'makolo.runtime';
const _ownerHintKey = 'makolo.owner_diagnostic';
final _ownerHintPermit = Object();

// Existing diagnostic tag dimensions and the two runtime initialization
// callers. Bound values as well as names; never stringify arbitrary objects.
const _featureValues = {
  'scanner',
  'sync',
  'runtime',
  'startup',
  'navigation',
  'background',
  'notifications',
  'storage',
  'network',
  'files',
  'authentication',
};
const _stateValues = {
  'offline',
  'online',
  'unknown',
  'loading',
  'ready',
  'failed',
  'pending',
};
const _serviceValues = {'local_notifications', 'workmanager'};
const _phaseValues = {'initialize'};
const _errorCategories = {
  'state_error',
  'argument_error',
  'format_error',
  'timeout',
  'unsupported',
  'type_error',
  'error',
  'exception',
  'other',
};
const _environments = {'dev', 'beta', 'prod'};
final _releasePattern = RegExp(
  r'^(?:(?:makolo@)?\d{1,6}\.\d{1,6}\.\d{1,6}(?:\+\d{1,12})?|[0-9a-f]{7,40})$',
);

Map<String, String> safeDiagnosticTags(Map<String, Object?> tags) {
  final safe = <String, String>{};
  final feature = tags['feature'];
  final state = tags['state'];
  final service = tags['service'];
  final phase = tags['phase'];
  if (feature is String && _featureValues.contains(feature)) {
    safe['feature'] = feature;
  }
  if (state is String && _stateValues.contains(state)) {
    safe['state'] = state;
  }
  if (service is String && _serviceValues.contains(service)) {
    safe['service'] = service;
  }
  if (phase is String && _phaseValues.contains(phase)) {
    safe['phase'] = phase;
  }
  return safe;
}

String _errorCategory(Object error) => switch (error) {
  StateError() => 'state_error',
  ArgumentError() => 'argument_error',
  FormatException() => 'format_error',
  TimeoutException() => 'timeout',
  UnsupportedError() => 'unsupported',
  TypeError() => 'type_error',
  Error() => 'error',
  Exception() => 'exception',
  _ => 'other',
};

/// Configure the existing optional Sentry boundary, never a data collector.
/// Only the explicit Makolo reporter may produce an envelope; unsolicited
/// SDK captures, logs, metrics, feedback, transactions and breadcrumbs are
/// not qualified for export. Native collection is not initialized here.
void configureDiagnosticSentry(
  SentryOptions options, {
  required String environment,
  String? release,
}) {
  if (!_environments.contains(environment)) {
    throw ArgumentError('Invalid diagnostic environment');
  }
  final safeRelease = release != null && _releasePattern.hasMatch(release)
      ? release
      : null;
  options
    ..environment = environment
    ..release = safeRelease
    ..sendDefaultPii = false
    ..debug = false
    ..enablePrintBreadcrumbs = false
    ..maxBreadcrumbs = 0
    ..attachStacktrace = false
    ..enableLogs = false
    ..enableMetrics = false
    ..sendClientReports = false;
  options.beforeBreadcrumb = (_, _) => null;
  options.beforeSendLog = (_) => null;
  options.beforeSendMetric = (_) => null;
  options.beforeSendFeedback = (_, _) => null;
  options.beforeSendTransaction = (_, _) => null;
  options.beforeSend = (event, hint) {
    // beforeSend is called before the SDK collects hint/scope attachments.
    // The reporter also clears its cloned scope before capture.
    hint.attachments.clear();
    hint.screenshot = null;
    hint.viewHierarchy = null;
    final ownerPrepared = identical(hint.get(_ownerHintKey), _ownerHintPermit);
    hint.remove(_ownerHintKey);
    if (!ownerPrepared ||
        event.logger != _diagnosticLogger ||
        event.message?.formatted != _diagnosticMessage) {
      return null;
    }
    final tags = safeDiagnosticTags(event.tags ?? const {});
    final category = event.tags?['error_type'];
    tags['error_type'] = _errorCategories.contains(category)
        ? category!
        : 'other';
    // Rebuild the event rather than editing only selected fields. Neither
    // raw exceptions/stacks nor inherited user/contexts/request survive.
    return SentryEvent(
      logger: _diagnosticLogger,
      message: SentryMessage(_diagnosticMessage),
      level: SentryLevel.error,
      platform: 'dart',
      environment: environment,
      release: safeRelease,
      tags: tags,
      fingerprint: [
        _diagnosticMessage,
        tags['error_type']!,
        tags['feature'] ?? 'other',
      ],
    );
  };
  options.tracePropagationTargets.clear();
}

abstract interface class CrashReporter {
  Future<void> report(
    Object error,
    StackTrace stackTrace, {
    Map<String, Object?> tags = const {},
  });
}

class NoopCrashReporter implements CrashReporter {
  const NoopCrashReporter();

  @override
  Future<void> report(
    Object error,
    StackTrace stackTrace, {
    Map<String, Object?> tags = const {},
  }) async {}
}

class SentryCrashReporter implements CrashReporter {
  const SentryCrashReporter();

  @override
  Future<void> report(
    Object error,
    StackTrace stackTrace, {
    Map<String, Object?> tags = const {},
  }) async {
    final safeTags = safeDiagnosticTags(tags)
      ..['error_type'] = _errorCategory(error);
    // The raw error and stack are never delivered to the SDK. A cloned scope
    // must be clean too, because attachments and trace headers are envelope
    // fields outside the event projected by beforeSend.
    await Sentry.captureEvent(
      SentryEvent(
        logger: _diagnosticLogger,
        message: SentryMessage(_diagnosticMessage),
        level: SentryLevel.error,
        tags: safeTags,
      ),
      hint: Hint.withMap({_ownerHintKey: _ownerHintPermit}),
      withScope: (scope) async {
        await scope.clear();
        for (final key in scope.contexts.keys.toList()) {
          await scope.removeContexts(key);
        }
      },
    );
  }
}

abstract interface class Diagnostics {
  void event(String name, {Map<String, Object?> tags = const {}});
}

class NoopDiagnostics implements Diagnostics {
  const NoopDiagnostics();

  @override
  void event(String name, {Map<String, Object?> tags = const {}}) {}
}
