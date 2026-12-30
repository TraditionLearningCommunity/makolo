import 'dart:async';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:package_info_plus/package_info_plus.dart';

import '../../auth/token_store.dart';
import '../../network/makolo_api_client.dart';
import '../../network/push_registration_receipt.dart';
import 'push_token_source.dart';

class PushEndpointRegistrar {
  PushEndpointRegistrar({
    required this.api,
    required this.tokens,
    required this.source,
    required this.session,
    required this.canRegister,
    required this.onRegistration,
  });

  final MakoloApiClient api;
  final TokenStore tokens;
  final PushTokenSource source;
  final AuthSession session;
  final bool Function() canRegister;
  final void Function(PushRegistrationReceipt) onRegistration;

  static const _deviceChannel = MethodChannel('makolo/device');
  StreamSubscription<String>? _subscription;

  Future<String> _readDeviceName() async {
    if (!Platform.isAndroid) return '';
    try {
      return (await _deviceChannel.invokeMethod<String>('name'))?.trim() ?? '';
    } on Object {
      // Missing platform support must not prevent registration.
      return '';
    }
  }

  bool _disposed = false;

  Future<bool> _register(String token, {bool reactivate = false}) async {
    final platform = _platform;
    if (_disposed ||
        !canRegister() ||
        platform == null ||
        token.trim().isEmpty) {
      return false;
    }
    final installationId = await tokens.deviceInstanceId();
    final info = await PackageInfo.fromPlatform();
    final deviceName = await _readDeviceName();
    final appVersion = info.buildNumber.isEmpty
        ? info.version
        : '${info.version}+${info.buildNumber}';
    if (_disposed ||
        !canRegister() ||
        !session.sameLineage(await tokens.readSession())) {
      return false;
    }
    final response = await api.postForSession(
      'api/v1/notifications/push/endpoints/',
      expectedSession: session,
      body: {
        'provider': 'fcm',
        'platform': platform,
        'installation_id': installationId,
        'token': token.trim(),
        'app_version': appVersion,
        'device_name': deviceName,
        'reactivate': reactivate,
      },
    );
    if (_disposed ||
        !canRegister() ||
        !session.sameLineage(await tokens.readSession())) {
      return false;
    }
    final payload = response.jsonObject();
    final receipt = PushRegistrationReceipt.fromResponse(payload);
    if (receipt != null) onRegistration(receipt);
    return payload['active'] == true;
  }

  /// Only an explicit user gesture may restore a revoked installation.
  Future<void> reactivateCurrent() async {
    final token = await source.currentToken();
    if (token == null || token.trim().isEmpty) {
      throw StateError('Aucun token push disponible sur cet appareil.');
    }
    if (!await _register(token, reactivate: true)) {
      throw StateError('Activation non confirmée pour cette session.');
    }
  }

  Future<void> _registerAutomatically(String token) async {
    try {
      await _register(token);
    } on Object {
      // Best effort only: a revoked endpoint or an installation belonging to
      // a previous Profile must not crash app startup or stop token listening.
      // Never retry with reactivate=true without a deliberate user gesture.
    }
  }

  Future<void> start() async {
    if (_platform == null) return;

    String? current;
    try {
      current = await source.currentToken();
    } on Object {
      // Continue to listen for later token refresh even if startup failed.
    }
    if (current != null && current.trim().isNotEmpty) {
      await _registerAutomatically(current);
    }

    if (_disposed) return;
    _subscription = source.tokenChanges.listen(
      (token) => unawaited(_registerAutomatically(token)),
      onError: (_) {
        // Best effort; user opt-in in Connexions remains available.
      },
    );
  }

  void dispose() {
    _disposed = true;
    unawaited(_subscription?.cancel());
  }

  String? get _platform {
    if (Platform.isAndroid) return 'android';
    if (Platform.isIOS) return 'ios';
    return null;
  }
}
