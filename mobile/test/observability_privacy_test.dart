import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/observability/observability.dart';
import 'package:sentry_flutter/sentry_flutter.dart';

class RecordingTransport implements Transport {
  final List<String> payloads = [];

  @override
  Future<SentryId?> send(SentryEnvelope envelope) async {
    final bytes = await envelope
        .envelopeStream(SentryOptions())
        .expand((b) => b)
        .toList();
    payloads.add(utf8.decode(bytes, allowMalformed: true));
    return envelope.header.eventId;
  }
}

void main() {
  test(
    'reporter exports only bounded diagnostic facts, not private envelope data',
    () async {
      final transport = RecordingTransport();
      await Sentry.init((options) {
        options
          ..dsn = 'https://public@example.invalid/1'
          ..transport = transport;
        configureDiagnosticSentry(
          options,
          environment: 'dev',
          release: '0.1.0+42',
        );
      });
      addTearDown(Sentry.close);
      await Sentry.configureScope((scope) async {
        await scope.setUser(
          SentryUser(
            id: 'M25-private-profile',
            email: 'm25-person@example.invalid',
          ),
        );
        await scope.setContexts('private', {'payload': 'M25-private-context'});
        await scope.addBreadcrumb(
          Breadcrumb(
            message: 'M25-private-conversation',
            data: {'url': 'https://example.invalid/private/M25-secret-url'},
          ),
        );
        scope.addAttachment(
          SentryAttachment.fromUint8List(
            Uint8List.fromList(utf8.encode('M25-private-attachment')),
            'M25-private-file.txt',
          ),
        );
      });
      await const SentryCrashReporter().report(
        StateError('M25-private-error token=M25-secret-token'),
        StackTrace.fromString(
          '#0      private (file:///M25-private-path.txt:1:1)',
        ),
        tags: {
          'feature': 'scanner',
          'state': 'offline',
          'service': 'workmanager',
          'phase': 'initialize',
          'note': 'M25-private-note',
          'authorization': 'M25-private-auth',
        },
      );
      expect(transport.payloads, isNotEmpty);
      final exported = transport.payloads.join('\n');
      for (final canary in [
        'M25-private-profile',
        'm25-person@example.invalid',
        'M25-private-conversation',
        'M25-secret-url',
        'M25-private-attachment',
        'M25-private-file.txt',
        'M25-private-error',
        'M25-secret-token',
        'M25-private-path.txt',
        'M25-private-note',
        'M25-private-auth',
        'M25-private-context',
      ]) {
        expect(exported, isNot(contains(canary)), reason: canary);
      }
      expect(exported, contains('scanner'));
      expect(exported, contains('offline'));
      expect(exported, contains('state_error'));
      expect(exported, contains('workmanager'));
      expect(exported, contains('initialize'));
      expect(exported, contains('0.1.0+42'));
      expect(exported, isNot(contains('event.attachment')));
      // Assert envelope structure, not just string canaries. The SDK header
      // may keep ephemeral event/trace identifiers and public DSN metadata.
      final lines = transport.payloads.single.split('\n');
      expect(lines, hasLength(3));
      final header = jsonDecode(lines[0]) as Map<String, dynamic>;
      final itemHeader = jsonDecode(lines[1]) as Map<String, dynamic>;
      final event = jsonDecode(lines[2]) as Map<String, dynamic>;
      expect(itemHeader['type'], 'event');
      expect(event.keys.toSet(), {
        'event_id',
        'timestamp',
        'platform',
        'logger',
        'release',
        'environment',
        'level',
        'tags',
        'fingerprint',
        'message',
      });
      expect(event['tags'], {
        'feature': 'scanner',
        'state': 'offline',
        'service': 'workmanager',
        'phase': 'initialize',
        'error_type': 'state_error',
      });
      final trace = header['trace'] as Map<String, dynamic>?;
      expect(trace?.containsKey('user_id') ?? false, isFalse);
      expect(trace?.containsKey('transaction') ?? false, isFalse);
      expect(trace?.containsKey('replay_id') ?? false, isFalse);

      final count = transport.payloads.length;
      await Sentry.captureEvent(
        SentryEvent(
          message: SentryMessage('M25-private-direct'),
          request: SentryRequest(
            url: 'https://example.invalid/M25-private-request',
            headers: {'Authorization': 'Bearer M25-private-header'},
            data: 'M25-private-body',
          ),
        ),
      );
      expect(transport.payloads.length, count);
      // A direct capture cannot accidentally opt in by copying visible
      // metadata. Only the reporter owns the ephemeral, private permit.
      await Sentry.captureEvent(
        SentryEvent(
          logger: 'makolo.runtime',
          message: SentryMessage('makolo.runtime_failure'),
        ),
        hint: Hint.withAttachment(
          SentryAttachment.fromUint8List(
            Uint8List.fromList(utf8.encode('M25-direct-attachment')),
            'M25-direct-file',
          ),
        ),
      );
      expect(transport.payloads.length, count);
    },
  );

  test('no-op reporter and diagnostics never send anything', () async {
    final transport = RecordingTransport();
    await Sentry.init((options) {
      options
        ..dsn = 'https://public@example.invalid/1'
        ..transport = transport;
      configureDiagnosticSentry(
        options,
        environment: 'dev',
        release: 'M25-private-release',
      );
      expect(options.release, isNull);
      expect(options.enableMetrics, isFalse);
      expect(options.enableLogs, isFalse);
      expect(options.sendDefaultPii, isFalse);
    });
    addTearDown(Sentry.close);
    await const NoopCrashReporter().report(
      StateError('M25-private'),
      StackTrace.current,
      tags: {'feature': 'M25-private'},
    );
    const NoopDiagnostics().event(
      'M25-private',
      tags: {'token': 'M25-private'},
    );
    expect(transport.payloads, isEmpty);
  });
}
