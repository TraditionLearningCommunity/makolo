import 'dart:convert';
import 'dart:io';

import 'package:dio/dio.dart';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/providers.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/auth_repository.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/auth/account_actions.dart';
import 'package:makolo_mobile/network/api_error.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

void main() {
  test(
    'login retries only the read-only profile lookup after a transient failure',
    () async {
      final tokens = MemoryTokenStore();
      var loginCalls = 0;
      var profileCalls = 0;
      final client = MockClient((request) async {
        if (request.url.path.endsWith('/auth/login/')) {
          loginCalls += 1;
          return MockResponse(
            jsonEncode({'access': 'access-a', 'refresh': 'refresh-a'}),
            200,
          );
        }
        if (request.url.path.endsWith('/auth/me/')) {
          profileCalls += 1;
          expect(request.headers['Authorization'], 'Bearer access-a');
          if (profileCalls == 1) {
            throw DioException(
              requestOptions: RequestOptions(path: request.url.path),
              type: DioExceptionType.connectionError,
            );
          }
          return MockResponse(
            jsonEncode({
              'id': 'profile-a',
              'username': 'amina',
              'full_name': 'Amina',
            }),
            200,
          );
        }
        throw StateError('Unexpected auth request');
      });
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: client.dio,
      );

      final session = await AuthRepository(
        api,
        tokens,
      ).login(identifier: 'amina', password: 'secret', rememberOnDevice: true);

      expect(loginCalls, 1);
      expect(profileCalls, 2);
      expect(session.profileId, 'profile-a');
      expect((await tokens.readSession())?.profileId, 'profile-a');
      expect((await tokens.listAccounts()).single.hasQuickAccess, isTrue);
    },
  );

  test('failed profile confirmation never leaves a partial session', () async {
    final tokens = MemoryTokenStore();
    var loginCalls = 0;
    var profileCalls = 0;
    final client = MockClient((request) async {
      if (request.url.path.endsWith('/auth/login/')) {
        loginCalls += 1;
        return MockResponse(
          jsonEncode({'access': 'access-a', 'refresh': 'refresh-a'}),
          200,
        );
      }
      if (request.url.path.endsWith('/auth/me/')) {
        profileCalls += 1;
        throw DioException(
          requestOptions: RequestOptions(path: request.url.path),
          type: DioExceptionType.connectionError,
        );
      }
      throw StateError('Unexpected auth request');
    });
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: client.dio,
    );

    await expectLater(
      AuthRepository(
        api,
        tokens,
      ).login(identifier: 'amina', password: 'secret'),
      throwsA(isA<MakoloTransportError>()),
    );
    expect(loginCalls, 1);
    expect(profileCalls, 2);
    expect(await tokens.readSession(), isNull);
    expect(await tokens.listAccounts(), isEmpty);
  });

  test('a failed credential POST is never automatically replayed', () async {
    final tokens = MemoryTokenStore();
    var loginCalls = 0;
    final client = MockClient((request) async {
      loginCalls += 1;
      throw DioException(
        requestOptions: RequestOptions(path: request.url.path),
        type: DioExceptionType.connectionError,
      );
    });
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: client.dio,
    );

    await expectLater(
      AuthRepository(
        api,
        tokens,
      ).login(identifier: 'amina', password: 'secret'),
      throwsA(isA<MakoloTransportError>()),
    );
    expect(loginCalls, 1);
    expect(await tokens.readSession(), isNull);
  });

  test('TLS errors are not presented as an unreachable server', () async {
    final dio = Dio();
    dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) => handler.reject(
          DioException(
            requestOptions: options,
            type: DioExceptionType.connectionError,
            error: HandshakeException('test-only'),
          ),
        ),
      ),
    );
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: MemoryTokenStore(),
      dio: dio,
    );

    await expectLater(
      api.publicGet('api/v1/accounts/auth/google/challenge/'),
      throwsA(
        isA<MakoloTransportError>().having(
          (error) => error.code,
          'category',
          'secure_connection_failed',
        ),
      ),
    );
    expect(
      classifyMakoloFailure(
        const MakoloTransportError('transport_error', 'test-only'),
      ),
      MakoloFailureKind.other,
    );
  });

  test(
    'logout removes credentials even when the server is unavailable',
    () async {
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'access-a',
          refreshToken: 'refresh-a',
          profileId: 'profile-a',
        ),
      );
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        dio: MockClient((request) async {
          throw Exception('offline');
        }).dio,
        tokenStore: tokens,
      );

      await AuthRepository(api, tokens).logout();

      expect(await tokens.readSession(), isNull);
    },
  );

  test(
    'account switch preserves Profile data and keeps Profiles isolated',
    () async {
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final profileA = ProfileStore(database, 'profile-a');
      final profileB = ProfileStore(database, 'profile-b');
      await profileA.putProjection(
        kind: 'personal.me',
        schemaVersion: 1,
        payload: {
          'items': ['kept'],
        },
      );

      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'access-a',
          refreshToken: 'refresh-a',
          profileId: 'profile-a',
        ),
      );
      final recovery = SessionRecoveryController()
        ..rememberLocation('/ongoing')
        ..markAccountSwitch();
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        dio: MockClient((request) async {
          throw Exception('offline');
        }).dio,
        tokenStore: tokens,
      );

      await AuthRepository(api, tokens).logout();

      expect(await tokens.readSession(), isNull);
      expect((await profileA.readProjection('personal.me'))?.payload['items'], [
        'kept',
      ]);
      expect(await profileB.readProjection('personal.me'), isNull);
      expect(recovery.entryReason, EntryReason.accountSwitch);
      expect(recovery.lastUsefulLocation, isNull);
    },
  );

  testWidgets(
    'account action opens chooser without destroying current session',
    (tester) async {
      final tokens = MemoryTokenStore(
        session: const AuthSession(
          accessToken: 'access-a',
          refreshToken: 'refresh-a',
          profileId: 'profile-a',
        ),
      );
      final recovery = SessionRecoveryController();
      final client = MockClient((request) async {
        if (request.url.path.endsWith('/auth/logout/')) {
          return MockResponse(jsonEncode({'message': 'ok'}), 200);
        }
        throw StateError('unexpected request');
      });
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        dio: client.dio,
        tokenStore: tokens,
      );
      var authenticationChanges = 0;
      final runtime = AppRuntime(
        tokens: tokens,
        session: tokens.session,
        recovery: recovery,
        api: api,
      );

      final router = GoRouter(
        initialLocation: '/',
        routes: [
          GoRoute(
            path: '/',
            builder: (context, state) => Scaffold(
              body: AccountActionsButton(
                runtime: runtime,
                onAuthenticationChanged: () => authenticationChanges += 1,
              ),
            ),
          ),
          GoRoute(
            path: '/accounts',
            builder: (context, state) =>
                const Scaffold(body: Text('Choisir un compte')),
          ),
        ],
      );

      await tester.pumpWidget(MaterialApp.router(routerConfig: router));

      await tester.tap(find.byKey(const Key('account-actions')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Changer de compte'));
      await tester.pumpAndSettle();

      expect(find.text('Choisir un compte'), findsOneWidget);
      expect((await tokens.readSession())?.profileId, 'profile-a');
      expect(authenticationChanges, 0);
      expect(recovery.entryReason, EntryReason.accountSwitch);
    },
  );
}
