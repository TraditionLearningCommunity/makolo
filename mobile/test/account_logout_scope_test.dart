import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:makolo_mobile/app/environment.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/auth/account_actions.dart';
import 'package:makolo_mobile/network/api_error.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/network/push_registration_receipt.dart';

import 'dio_testing.dart';
import 'fakes.dart';

const accountA = AuthSession(
  accessToken: 'synthetic-access-a',
  refreshToken: 'synthetic-refresh-a',
  profileId: 'profile-a',
  localSessionId: 'lineage-a',
);
const accountB = AuthSession(
  accessToken: 'synthetic-access-b',
  refreshToken: 'synthetic-refresh-b',
  profileId: 'profile-b',
  localSessionId: 'lineage-b',
);
const newerA = AuthSession(
  accessToken: 'synthetic-access-a2',
  refreshToken: 'synthetic-refresh-a2',
  profileId: 'profile-a',
  localSessionId: 'lineage-a2',
);
const receipt = PushRegistrationReceipt(
  endpointId: 'synthetic-endpoint',
  generation: 7,
);

class _NoDeviceReadStore extends MemoryTokenStore {
  _NoDeviceReadStore() : super(session: accountA);
  @override
  Future<String> deviceInstanceId() async =>
      throw StateError('Logout must not depend on device ID');
}

class _ChangedBeforeClearStore extends MemoryTokenStore {
  _ChangedBeforeClearStore() : super(session: accountA);
  @override
  Future<bool> replaceSessionIfCurrent(
    AuthSession expected,
    AuthSession? replacement, {
    bool clearRemembered = false,
  }) async {
    await writeSession(accountB);
    return super.replaceSessionIfCurrent(
      expected,
      replacement,
      clearRemembered: clearRemembered,
    );
  }
}

class _SwitchAfterClearStore extends MemoryTokenStore {
  _SwitchAfterClearStore() : super(session: accountA);
  @override
  Future<bool> replaceSessionIfCurrent(
    AuthSession expected,
    AuthSession? replacement, {
    bool clearRemembered = false,
  }) async {
    final cleared = await super.replaceSessionIfCurrent(
      expected,
      replacement,
      clearRemembered: clearRemembered,
    );
    if (cleared) await writeSession(accountB);
    return cleared;
  }
}

class _LogoutFixture {
  _LogoutFixture({
    MemoryTokenStore? tokenStore,
    bool firebase = true,
    bool withReceipt = true,
    this.logoutStatus = 200,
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
        if (request.url.path.endsWith('/auth/logout/')) {
          logoutRequests.add((request.headers['Authorization'], request.body));
          if (logoutRequests.length == 1) {
            logoutStarted.complete();
            await releaseLogout.future;
            if (logoutStatus != 401) remoteCompleted.complete();
            return MockResponse(jsonEncode({'message': 'ok'}), logoutStatus);
          }
          remoteCompleted.complete();
          return MockResponse(jsonEncode({'message': 'ok'}), 200);
        }
        if (request.url.path.endsWith('/auth/refresh/')) {
          refreshRequests.add(request.body);
          return MockResponse(
            jsonEncode({
              'access': 'synthetic-refreshed-a',
              'refresh': 'synthetic-rotated-a',
            }),
            200,
          );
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
    if (firebase && withReceipt) runtime.recordPushRegistration(receipt);
  }

  final MemoryTokenStore tokens;
  final int logoutStatus;
  final bool withApi;
  final recovery = SessionRecoveryController();
  final logoutStarted = Completer<void>();
  final releaseLogout = Completer<void>();
  final remoteCompleted = Completer<void>();
  final logoutRequests = <(Object?, String)>[];
  final refreshRequests = <String>[];
  late final MakoloApiClient api;
  late final AppRuntime runtime;
  int callbacks = 0;
  int unexpectedRequests = 0;

  Future<void> remember(AuthSession session) => tokens.saveAccount(
    DeviceAccount(
      profileId: session.profileId!,
      username: session.profileId!,
      displayName: session.profileId!,
      hasQuickAccess: true,
      lastUsedAt: DateTime.utc(2026, 12, 30),
    ),
    quickAccessSession: session,
  );
  Future<void> rememberAccounts() async {
    await remember(accountA);
    await remember(accountB);
  }

  Future<void> logout() => endMakoloAccountSession(
    runtime: runtime,
    onAuthenticationChanged: () => callbacks += 1,
  );
  Future<void> finishRemote() async {
    if (!releaseLogout.isCompleted) releaseLogout.complete();
    await remoteCompleted.future.timeout(const Duration(seconds: 3));
    await Future<void>.delayed(Duration.zero);
  }

  void expectReceiptFor(String bearer, String refresh, {int generation = 7}) {
    expect(logoutRequests.first.$1, bearer);
    final body = jsonDecode(logoutRequests.first.$2);
    expect(body, {
      'refresh': refresh,
      'push_registration': {
        'endpoint_id': 'synthetic-endpoint',
        'generation': generation,
      },
    });
    expect(unexpectedRequests, 0);
  }

  Future<void> expectBPreserved() async {
    expect(accountB.sameCredentials(await tokens.readSession()), isTrue);
    expect(
      accountB.sameCredentials(await tokens.readAccountSession('profile-b')),
      isTrue,
    );
    expect(unexpectedRequests, 0);
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('secure token store clears only matching remembered lineage', () async {
    FlutterSecureStorage.setMockInitialValues({});
    final tokens = FlutterSecureTokenStore();
    Future<void> remember(AuthSession session) => tokens.saveAccount(
      DeviceAccount(
        profileId: session.profileId!,
        displayName: 'Synthetic',
        hasQuickAccess: true,
        lastUsedAt: DateTime.utc(2026, 12, 30),
      ),
      quickAccessSession: session,
    );
    await remember(accountA);
    await remember(accountB);
    await tokens.writeSession(accountA);
    expect(
      await tokens.replaceSessionIfCurrent(
        accountA,
        null,
        clearRemembered: true,
      ),
      isTrue,
    );
    expect(await tokens.readSession(), isNull);
    expect(await tokens.readAccountSession('profile-a'), isNull);
    expect(
      accountB.sameCredentials(await tokens.readAccountSession('profile-b')),
      isTrue,
    );
    await remember(newerA);
    await tokens.writeSession(newerA);
    expect(
      await tokens.replaceSessionIfCurrent(
        accountA,
        null,
        clearRemembered: true,
      ),
      isFalse,
    );
    expect(newerA.sameCredentials(await tokens.readSession()), isTrue);
    expect(
      newerA.sameCredentials(await tokens.readAccountSession('profile-a')),
      isTrue,
    );
  });

  test(
    'local closure and remembered credential end before remote response',
    () async {
      final c = _LogoutFixture(tokenStore: _NoDeviceReadStore());
      await c.rememberAccounts();
      await c.logout().timeout(const Duration(seconds: 3));
      await c.logoutStarted.future.timeout(const Duration(seconds: 3));
      expect(c.releaseLogout.isCompleted, isFalse);
      expect(await c.tokens.readSession(), isNull);
      expect(await c.tokens.readAccountSession('profile-a'), isNull);
      expect(
        accountB.sameCredentials(
          await c.tokens.readAccountSession('profile-b'),
        ),
        isTrue,
      );
      expect(c.callbacks, 1);
      c.expectReceiptFor('Bearer synthetic-access-a', 'synthetic-refresh-a');
      await c.finishRemote();
    },
  );

  test('late cleanup cannot invalidate newly active Profile', () async {
    final c = _LogoutFixture();
    await c.rememberAccounts();
    await c.logout();
    await c.logoutStarted.future;
    await c.tokens.writeSession(accountB);
    c.recovery.markAccountSwitch();
    await c.finishRemote();
    await c.expectBPreserved();
    expect(c.callbacks, 1);
    expect(c.recovery.entryReason, EntryReason.accountSwitch);
  });

  test('old runtime logout cannot operate on new Profile', () async {
    final c = _LogoutFixture();
    await c.rememberAccounts();
    await c.tokens.writeSession(accountB);
    c.recovery.markAccountSwitch();
    await c.logout();
    await c.expectBPreserved();
    expect(c.logoutRequests, isEmpty);
    expect(c.callbacks, 0);
    expect(c.recovery.entryReason, EntryReason.accountSwitch);
    expect(
      accountA.sameCredentials(await c.tokens.readAccountSession('profile-a')),
      isTrue,
    );
  });

  test('old runtime cannot remove a newer same Profile login or remembered credential', () async {
    final c = _LogoutFixture();
    await c.rememberAccounts();
    await c.remember(newerA);
    await c.tokens.writeSession(newerA);
    await c.logout();
    expect(newerA.sameCredentials(await c.tokens.readSession()), isTrue);
    expect(
      newerA.sameCredentials(await c.tokens.readAccountSession('profile-a')),
      isTrue,
    );
    expect(c.logoutRequests, isEmpty);
    expect(c.callbacks, 0);
  });

  test('disposed runtime cannot clear a resumed same lineage', () async {
    final c = _LogoutFixture();
    await c.rememberAccounts();
    await c.runtime.close();
    await c.logout();
    expect(accountA.sameCredentials(await c.tokens.readSession()), isTrue);
    expect(
      accountA.sameCredentials(await c.tokens.readAccountSession('profile-a')),
      isTrue,
    );
    expect(c.callbacks, 0);
    expect(c.logoutRequests, isEmpty);
  });

  test('rotated credential in same lineage can still be closed', () async {
    final c = _LogoutFixture();
    await c.rememberAccounts();
    final rotated = accountA.copyWith(
      accessToken: 'rotated-access',
      refreshToken: 'rotated-refresh',
    );
    await c.tokens.writeSession(rotated);
    await c.logout();
    await c.logoutStarted.future;
    c.expectReceiptFor('Bearer rotated-access', 'rotated-refresh');
    expect(await c.tokens.readSession(), isNull);
    expect(await c.tokens.readAccountSession('profile-a'), isNull);
    expect(c.callbacks, 1);
    await c.finishRemote();
  });

  test(
    'late unauthorized remote cleanup refreshes only captured credentials',
    () async {
      final c = _LogoutFixture(logoutStatus: 401);
      await c.rememberAccounts();
      await c.logout();
      await c.logoutStarted.future;
      await c.tokens.writeSession(accountB);
      c.recovery.markAccountSwitch();
      await c.finishRemote();
      await c.expectBPreserved();
      expect(c.refreshRequests, [
        jsonEncode({'refresh': 'synthetic-refresh-a'}),
      ]);
      expect(c.logoutRequests.last.$1, 'Bearer synthetic-refreshed-a');
      expect(jsonDecode(c.logoutRequests.last.$2), {
        'refresh': 'synthetic-rotated-a',
        'push_registration': receipt.toJson(),
      });
      expect(c.callbacks, 1);
    },
  );

  for (final withApi in [true, false]) {
    test(
      'atomic local closure preserves different new credentials (API=$withApi)',
      () async {
        final c = _LogoutFixture(
          tokenStore: _ChangedBeforeClearStore(),
          firebase: false,
          withApi: withApi,
        );
        await c.rememberAccounts();
        await c.logout();
        await c.expectBPreserved();
        expect(c.logoutRequests, isEmpty);
        expect(
          accountA.sameCredentials(
            await c.tokens.readAccountSession('profile-a'),
          ),
          isTrue,
        );
        expect(c.callbacks, 0);
      },
    );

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
        if (withApi) {
          await c.logoutStarted.future;
          await c.finishRemote();
        }
        await c.expectBPreserved();
        expect(c.callbacks, 0);
        expect(c.recovery.entryReason, EntryReason.accountSwitch);
        expect(await c.tokens.readAccountSession('profile-a'), isNull);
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
    'no receipt from older server means no broad cleanup fallback',
    () async {
      final c = _LogoutFixture(withReceipt: false);
      await c.rememberAccounts();
      await c.logout();
      await c.logoutStarted.future;
      expect(await c.tokens.readSession(), isNull);
      expect(
        c.logoutRequests.single.$2,
        jsonEncode({'refresh': 'synthetic-refresh-a'}),
      );
      expect(c.callbacks, 1);
      expect(c.unexpectedRequests, 0);
      await c.finishRemote();
    },
  );

  test('remote failure does not restore local or remembered session', () async {
    final c = _LogoutFixture(logoutStatus: 503);
    await c.rememberAccounts();
    await c.logout();
    await c.logoutStarted.future;
    expect(await c.tokens.readSession(), isNull);
    expect(await c.tokens.readAccountSession('profile-a'), isNull);
    expect(c.callbacks, 1);
    await c.finishRemote();
    expect(await c.tokens.readSession(), isNull);
    expect(c.callbacks, 1);
  });

  test('runtime retains highest observed generation and seals late response at logout', () async {
    final c = _LogoutFixture();
    c.runtime.recordPushRegistration(
      const PushRegistrationReceipt(
        endpointId: 'synthetic-endpoint',
        generation: 8,
      ),
    );
    c.runtime.recordPushRegistration(receipt);
    await c.logout();
    await c.logoutStarted.future;
    expect(c.runtime.acceptsPushRegistration, isFalse);
    c.runtime.recordPushRegistration(
      const PushRegistrationReceipt(
        endpointId: 'synthetic-endpoint',
        generation: 9,
      ),
    );
    expect(c.runtime.sealPushRegistration()?.generation, 8);
    c.expectReceiptFor(
      'Bearer synthetic-access-a',
      'synthetic-refresh-a',
      generation: 8,
    );
    await c.finishRemote();
  });

  test(
    'registration receipt rejects legacy, inactive and malformed response',
    () {
      expect(
        PushRegistrationReceipt.fromResponse({'id': 'old', 'active': true}),
        isNull,
      );
      expect(
        PushRegistrationReceipt.fromResponse({
          'id': 'old',
          'active': false,
          'registration_generation': 1,
        }),
        isNull,
      );
      expect(
        PushRegistrationReceipt.fromResponse({
          'id': 'old',
          'active': true,
          'registration_generation': 0,
        }),
        isNull,
      );
      expect(
        PushRegistrationReceipt.fromResponse({
          'id': 'old',
          'active': true,
          'registration_generation': 1,
        })?.generation,
        1,
      );
    },
  );

  test('late unauthorized push registration never borrows newer same Profile login', () async {
    final tokens = MemoryTokenStore(session: accountA);
    final started = Completer<void>();
    final release = Completer<void>();
    final requests = <String?>[];
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        requests.add(request.headers['Authorization']);
        started.complete();
        await release.future;
        return MockResponse('{}', 401);
      }).dio,
    );
    final pending = api.postForSession(
      'api/v1/notifications/push/endpoints/',
      expectedSession: accountA,
      body: {'token': 'synthetic'},
    );
    final refusal = expectLater(
      pending,
      throwsA(isA<MakoloRequestCancelled>()),
    );
    await started.future;
    await tokens.writeSession(newerA);
    release.complete();
    await refusal;
    expect(requests, ['Bearer synthetic-access-a']);
    expect(newerA.sameCredentials(await tokens.readSession()), isTrue);
  });
}
