import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/environment.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/auth/account_actions.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

const accountA = AuthSession(
  accessToken: 'synthetic-access-a',
  refreshToken: 'synthetic-refresh-a',
  profileId: 'profile-a',
);
const accountB = AuthSession(
  accessToken: 'synthetic-access-b',
  refreshToken: 'synthetic-refresh-b',
  profileId: 'profile-b',
);

class _DelayedDeviceStore extends MemoryTokenStore {
  _DelayedDeviceStore() : super(session: accountA);

  final entered = Completer<void>();
  final release = Completer<void>();

  @override
  Future<String> deviceInstanceId() async {
    entered.complete();
    await release.future;
    return super.deviceInstanceId();
  }
}

class _ChangedBeforeClearStore extends MemoryTokenStore {
  _ChangedBeforeClearStore() : super(session: accountA);

  @override
  Future<bool> replaceSessionIfCurrent(
    AuthSession expected,
    AuthSession? replacement,
  ) async {
    await writeSession(accountB);
    return super.replaceSessionIfCurrent(expected, replacement);
  }
}

class _SwitchAfterClearStore extends MemoryTokenStore {
  _SwitchAfterClearStore() : super(session: accountA);

  @override
  Future<bool> replaceSessionIfCurrent(
    AuthSession expected,
    AuthSession? replacement,
  ) async {
    final cleared = await super.replaceSessionIfCurrent(expected, replacement);
    if (cleared) await writeSession(accountB);
    return cleared;
  }
}

class _LogoutFixture {
  _LogoutFixture({
    MemoryTokenStore? tokenStore,
    bool firebase = true,
    this.pushStatus = 200,
    this.withApi = true,
  }) : tokens = tokenStore ?? MemoryTokenStore(session: accountA) {
    final configuration = MakoloRuntimeConfig.fromValues({
      'MAKOLO_API_BASE_URL': 'https://makolo.invalid/',
      'MAKOLO_FIREBASE_ENABLED': firebase.toString(),
    });
    api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        if (request.url.path.endsWith('/notifications/push/endpoints/')) {
          expect(request.method, 'DELETE');
          pushRequests.add(request.headers['Authorization']);
          pushStarted.complete();
          await releasePush.future;
          return MockResponse(jsonEncode({'revoked': true}), pushStatus);
        }
        if (request.url.path.endsWith('/auth/logout/')) {
          logoutRequests.add((request.headers['Authorization'], request.body));
          return MockResponse(jsonEncode({'message': 'ok'}), 200);
        }
        unexpectedRequests += 1;
        throw StateError('Unexpected auth request');
      }).dio,
    );
    runtime = AppRuntime(
      tokens: tokens,
      session: accountA,
      api: withApi ? api : null,
      recovery: recovery,
      config: configuration,
    );
  }

  final MemoryTokenStore tokens;
  final int pushStatus;
  final bool withApi;
  final recovery = SessionRecoveryController();
  final pushStarted = Completer<void>();
  final releasePush = Completer<void>();
  final pushRequests = <Object?>[];
  final logoutRequests = <(Object?, String)>[];
  late final MakoloApiClient api;
  late final AppRuntime runtime;
  int callbacks = 0;
  int unexpectedRequests = 0;

  Future<void> rememberAccounts() async {
    for (final session in [accountA, accountB]) {
      await tokens.saveAccount(
        DeviceAccount(
          profileId: session.profileId!,
          username: session.profileId!,
          displayName: session.profileId!,
          hasQuickAccess: true,
          lastUsedAt: DateTime.utc(2026, 12, 30),
        ),
        quickAccessSession: session,
      );
    }
  }

  Future<void> logout() => endMakoloAccountSession(
    runtime: runtime,
    onAuthenticationChanged: () => callbacks += 1,
  );

  Future<void> expectBPreserved() async {
    expect(accountB.sameCredentials(await tokens.readSession()), isTrue);
    expect(
      accountB.sameCredentials(await tokens.readAccountSession('profile-b')),
      isTrue,
    );
    expect(logoutRequests, isEmpty);
    expect(callbacks, 0);
    expect(unexpectedRequests, 0);
  }
}

void main() {
  test('late logout completion preserves the newly active Profile', () async {
    final c = _LogoutFixture();
    await c.rememberAccounts();
    final pending = c.logout();
    await c.pushStarted.future.timeout(const Duration(seconds: 3));
    expect(c.pushRequests, ['Bearer synthetic-access-a']);
    await c.tokens.writeSession(accountB);
    c.recovery.markAccountSwitch();
    c.releasePush.complete();
    await pending;
    await c.expectBPreserved();
    expect(c.recovery.entryReason, EntryReason.accountSwitch);
  });

  test('old runtime logout cannot operate on the new Profile', () async {
    final c = _LogoutFixture();
    await c.rememberAccounts();
    await c.tokens.writeSession(accountB);
    c.recovery.markAccountSwitch();
    c.releasePush.complete();
    await c.logout();
    expect(c.pushRequests, isEmpty);
    await c.expectBPreserved();
    expect(c.recovery.entryReason, EntryReason.accountSwitch);
    expect(
      accountA.sameCredentials(await c.tokens.readAccountSession('profile-a')),
      isTrue,
    );
  });

  test(
    'switch before push dispatch refuses the foreign scoped request',
    () async {
      final delayed = _DelayedDeviceStore();
      final c = _LogoutFixture(tokenStore: delayed);
      await c.rememberAccounts();
      final pending = c.logout();
      await delayed.entered.future.timeout(const Duration(seconds: 3));
      await delayed.writeSession(accountB);
      delayed.release.complete();
      c.releasePush.complete();
      await pending;
      expect(c.pushRequests, isEmpty);
      await c.expectBPreserved();
    },
  );

  test(
    'late unauthorized push response cannot refresh the new Profile',
    () async {
      final c = _LogoutFixture(pushStatus: 401);
      await c.rememberAccounts();
      final pending = c.logout();
      await c.pushStarted.future.timeout(const Duration(seconds: 3));
      await c.tokens.writeSession(accountB);
      c.releasePush.complete();
      await pending;
      expect(c.pushRequests, ['Bearer synthetic-access-a']);
      await c.expectBPreserved();
    },
  );

  for (final withApi in [true, false]) {
    test(
      'atomic local closure preserves new credentials (API=$withApi)',
      () async {
        final c = _LogoutFixture(
          tokenStore: _ChangedBeforeClearStore(),
          firebase: false,
          withApi: withApi,
        );
        await c.rememberAccounts();
        await c.logout();
        expect(c.pushRequests, isEmpty);
        await c.expectBPreserved();
      },
    );
  }

  for (final withApi in [true, false]) {
    test(
      'new login after local closure is not invalidated (API=$withApi)',
      () async {
        final c = _LogoutFixture(
          tokenStore: _SwitchAfterClearStore(),
          firebase: false,
          withApi: withApi,
        );
        await c.rememberAccounts();
        c.recovery.markAccountSwitch();
        await c.logout();
        expect(accountB.sameCredentials(await c.tokens.readSession()), isTrue);
        expect(
          accountB.sameCredentials(
            await c.tokens.readAccountSession('profile-b'),
          ),
          isTrue,
        );
        expect(c.callbacks, 0);
        expect(c.recovery.entryReason, EntryReason.accountSwitch);
        expect(c.pushRequests, isEmpty);
        expect(c.unexpectedRequests, 0);
        expect(
          c.logoutRequests,
          withApi
              ? [
                  (
                    'Bearer synthetic-access-a',
                    jsonEncode({'refresh': 'synthetic-refresh-a'}),
                  ),
                ]
              : isEmpty,
        );
      },
    );
  }

  test(
    'ordinary logout clears only A and revokes its own remote session',
    () async {
      final c = _LogoutFixture();
      await c.rememberAccounts();
      c.releasePush.complete();
      await c.logout();
      expect(await c.tokens.readSession(), isNull);
      expect(await c.tokens.readAccountSession('profile-a'), isNull);
      expect(
        accountB.sameCredentials(
          await c.tokens.readAccountSession('profile-b'),
        ),
        isTrue,
      );
      expect(c.pushRequests, ['Bearer synthetic-access-a']);
      expect(c.logoutRequests, [
        (
          'Bearer synthetic-access-a',
          jsonEncode({'refresh': 'synthetic-refresh-a'}),
        ),
      ]);
      expect(c.callbacks, 1);
      expect(c.unexpectedRequests, 0);
    },
  );

  test(
    'optional push failure cannot prevent local logout after its response',
    () async {
      final c = _LogoutFixture(pushStatus: 503);
      await c.rememberAccounts();
      c.releasePush.complete();
      await c.logout();
      expect(await c.tokens.readSession(), isNull);
      expect(await c.tokens.readAccountSession('profile-a'), isNull);
      expect(
        accountB.sameCredentials(
          await c.tokens.readAccountSession('profile-b'),
        ),
        isTrue,
      );
      expect(c.callbacks, 1);
      expect(c.logoutRequests.single.$1, 'Bearer synthetic-access-a');
    },
  );
}
