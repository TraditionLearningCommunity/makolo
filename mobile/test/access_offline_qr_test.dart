import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/actor_context_controller.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/access/access_routes.dart';
import 'package:makolo_mobile/features/occurrence/occurrence_experience_content.dart';
import 'package:makolo_mobile/platform/scanner/qr_renderer.dart';

import 'fakes.dart';

import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/access/access_credential_screen.dart';
import 'package:makolo_mobile/features/access/access_credential_vault.dart';
import 'package:makolo_mobile/features/access/access_repository.dart';
import 'package:makolo_mobile/network/api_error.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

const credentialPath = '/api/v1/me/accesses/access-1/credential/';

class _Vault implements AccessCredentialVault {
  final values = <String, RetainedAccessQr>{};
  String key(String profile, String access) => '$profile:$access';

  @override
  Future<RetainedAccessQr?> read(String profileId, String accessId) async {
    final value = values[key(profileId, accessId)];
    if (value == null || !value.displayableAt(DateTime.now())) return null;
    return value;
  }

  @override
  Future<void> save(String profileId, RetainedAccessQr value) async {
    values[key(profileId, value.accessId)] = value;
  }

  @override
  Future<void> delete(String profileId, String accessId) async {
    values.remove(key(profileId, accessId));
  }

  @override
  Future<void> clearProfile(String profileId) async {
    values.removeWhere((key, value) => key.startsWith('$profileId:'));
  }
}

class _DelayedVault extends _Vault {
  final began = Completer<void>();
  final release = Completer<void>();

  @override
  Future<RetainedAccessQr?> read(String profileId, String accessId) async {
    final observed = await super.read(profileId, accessId);
    if (!began.isCompleted) began.complete();
    await release.future;
    return observed;
  }
}

class _OwnerApi implements MakoloApiClient {
  bool offline = false;
  bool deny = false;
  bool approve = true;
  String relationship = 'beneficiary';
  int requests = 0;
  Completer<ApiResponse>? deferredResponse;
  Completer<void>? deferredStarted;
  @override
  Uri get baseUri => Uri.parse('https://makolo.test/');

  @override
  Future<ApiResponse> get(
    String path, {
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
  }) async {
    requests++;
    final deferred = deferredResponse;
    if (deferred != null) {
      deferredResponse = null;
      final started = deferredStarted;
      if (started != null && !started.isCompleted) started.complete();
      return deferred.future;
    }
    if (offline) throw StateError('offline');
    if (deny) {
      throw const MakoloApiError(
        statusCode: 403,
        code: 'permission_denied',
        message: 'Accès refusé.',
      );
    }
    final now = DateTime.now().toUtc();
    final expiry = now.add(const Duration(hours: 6));
    return ApiResponse(
      200,
      jsonEncode({
        'meta': {
          'projection': AccessRepository.credentialProjectionKind,
          'schema_version': 1,
          'generated_at': now.toIso8601String(),
        },
        'data': {
          'access': {'kind': 'access', 'id': 'access-1'},
          'relationship': relationship,
          'representation': {
            'credential_type': 'qr',
            'payload': 'signed-secret-only-in-vault',
            'issued_at': now.toIso8601String(),
          },
          'offline_presentation': {
            'allowed': approve,
            'scope': 'display_only',
            'observed_at': now.toIso8601String(),
            'expires_at': approve ? expiry.toIso8601String() : null,
          },
        },
      }),
      const {'cache-control': 'private, no-store'},
    );
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _ActorStore implements ActorContextStore {
  ActorContext _value = const PersonalActorContext();
  @override
  Future<ActorContext> readActorContext(String profileId) async => _value;
  @override
  Future<void> writeActorContext(String profileId, ActorContext context) async {
    _value = context;
  }

  @override
  Future<void> removeActorContext(String profileId) async {
    _value = const PersonalActorContext();
  }
}

void main() {
  testWidgets(
    'actor switch withdraws QR even within the same authenticated Profile',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final owner = _OwnerApi();
      final repo = AccessRepository(
        database: db,
        store: ProfileStore(db, 'profile-a'),
        profileId: 'profile-a',
        api: owner,
        credentialVault: _Vault(),
      );
      final actor = await ActorContextController.restore(
        profileId: 'profile-a',
        store: _ActorStore(),
      );
      addTearDown(actor.dispose);
      await repo.fetchCredential(accessId: 'access-1', path: credentialPath);
      owner.offline = true;
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: AccessCredentialScreen(
            accessId: 'access-1',
            credentialPath: credentialPath,
            repository: repo,
            actorContext: actor,
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byType(MakoloQrView), findsOneWidget);
      await actor.selectSpace(
        SpaceActorIdentity(id: 'space-fixture', slug: 'space-fixture'),
      );
      await tester.pumpAndSettle();
      expect(find.byType(MakoloQrView), findsNothing);
      expect(find.text('QR non disponible'), findsOneWidget);
      await actor.selectPersonal();
      await tester.pumpAndSettle();
      expect(find.byType(MakoloQrView), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    },
  );

  testWidgets(
    'visible retained QR is cleared on active Profile repository change',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final owner = _OwnerApi();
      final vault = _Vault();
      final first = AccessRepository(
        database: db,
        store: ProfileStore(db, 'profile-a'),
        profileId: 'profile-a',
        api: owner,
        credentialVault: vault,
      );
      final second = AccessRepository(
        database: db,
        store: ProfileStore(db, 'profile-b'),
        profileId: 'profile-b',
        api: owner,
        credentialVault: vault,
      );
      await first.fetchCredential(accessId: 'access-1', path: credentialPath);
      owner.offline = true;
      Widget app(AccessRepository repository) => MaterialApp(
        theme: buildMakoloTheme(),
        home: AccessCredentialScreen(
          accessId: 'access-1',
          credentialPath: credentialPath,
          repository: repository,
        ),
      );
      await tester.pumpWidget(app(first));
      await tester.pumpAndSettle();
      expect(find.byType(MakoloQrView), findsOneWidget);
      await tester.pumpWidget(app(second));
      await tester.pumpAndSettle();
      expect(find.byType(MakoloQrView), findsNothing);
      expect(find.textContaining('Copie protégée reçue'), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    },
  );

  for (final scenario in [
    'known-collection',
    'sparse',
    'missing',
    'expired',
    'other-profile',
    'revoked',
  ]) {
    testWidgets('Jour J to canonical Access QR offline: $scenario', (
      tester,
    ) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final vault = _Vault();
      final owner = _OwnerApi();
      final firstStore = ProfileStore(db, 'profile-a');
      final first = AccessRepository(
        database: db,
        store: firstStore,
        profileId: 'profile-a',
        api: owner,
        credentialVault: vault,
      );
      if (scenario != 'missing' && scenario != 'expired') {
        await first.fetchCredential(accessId: 'access-1', path: credentialPath);
      }
      if (scenario == 'expired') {
        final now = DateTime.now().toUtc();
        await vault.save(
          'profile-a',
          RetainedAccessQr(
            accessId: 'access-1',
            path: credentialPath,
            payload: 'expired-synthetic',
            checkedAt: now.subtract(const Duration(hours: 2)),
            expiresAt: now.subtract(const Duration(hours: 1)),
          ),
        );
      }
      if (scenario == 'revoked') {
        owner.deny = true;
        await expectLater(
          first.fetchCredential(accessId: 'access-1', path: credentialPath),
          throwsA(isA<MakoloApiError>()),
        );
      }
      if (scenario == 'known-collection') {
        await firstStore.putProjection(
          kind: AccessRepository.collectionProjectionKind,
          resourceKey: first.collectionResourceKey(
            relationship: 'beneficiary',
            offset: 0,
          ),
          schemaVersion: 1,
          payload: {
            'relationship': 'beneficiary',
            'items': [
              {
                'identity': {'kind': 'access', 'id': 'access-1'},
                'relationship': 'beneficiary',
                'activity': {'id': 'activity-1', 'title': 'Formation'},
                'state': {'code': 'valid', 'label': 'Valide'},
                'capabilities': ['present_credential'],
                'links': {'credential': credentialPath},
              },
            ],
            'page': {'offset': 0, 'limit': 24, 'has_more': false},
          },
        );
      }
      owner.offline = true;
      final profile = scenario == 'other-profile' ? 'profile-b' : 'profile-a';
      final repo = profile == 'profile-a'
          ? first
          : AccessRepository(
              database: db,
              store: ProfileStore(db, profile),
              profileId: profile,
              api: owner,
              credentialVault: vault,
            );
      final session = AuthSession(
        accessToken: 'a',
        refreshToken: 'b',
        profileId: profile,
      );
      final runtime = AppRuntime(
        tokens: MemoryTokenStore(session: session),
        session: session,
        recovery: SessionRecoveryController(),
        api: owner,
        accesses: repo,
      );
      final router = GoRouter(
        initialLocation: '/jour-j',
        routes: [
          GoRoute(
            path: '/jour-j',
            builder: (context, state) => Scaffold(
              body: OccurrenceExperienceContent(
                payload: const {
                  'surface': 'day_of',
                  'phase': 'arrival',
                  'context': {
                    'activity': {'title': 'Formation'},
                    'occurrence': {'label': 'Session'},
                  },
                  'live': {'available': false},
                  'sections': {
                    'participant': {
                      'access': [
                        {
                          'identity': {'id': 'access-1'},
                          'state': 'valid',
                          'usable': true,
                          'credential': {'presentable': true},
                          'links': {
                            'credential': credentialPath,
                            'detail': '/api/v1/me/accesses/access-1/',
                          },
                        },
                      ],
                      'queue': [],
                      'placement': [],
                    },
                  },
                  'actions': [],
                  'capabilities': {},
                },
                live: false,
                remoteActionsAvailable: false,
                readOnlyReason: 'Dernière observation',
                onOpenAccess: (id, path) => context.push('/accesses/$id'),
                onPresentCredential: (id, path) =>
                    context.push('/accesses/$id/credential', extra: path),
              ),
            ),
          ),
          ...accessRoutes(runtime),
        ],
      );
      addTearDown(router.dispose);
      await tester.pumpWidget(
        MaterialApp.router(theme: buildMakoloTheme(), routerConfig: router),
      );
      await tester.pumpAndSettle();
      if (scenario == 'known-collection') {
        await tester.ensureVisible(find.text('Détail du droit'));
        await tester.tap(find.text('Détail du droit'));
        await tester.pumpAndSettle();
        await tester.ensureVisible(find.text('Préparer ou afficher mon QR'));
        await tester.tap(find.text('Préparer ou afficher mon QR'));
      } else {
        await tester.ensureVisible(find.text('Présenter mon accès'));
        await tester.tap(find.text('Présenter mon accès'));
      }
      await tester.pumpAndSettle();
      final expected = scenario == 'known-collection' || scenario == 'sparse';
      expect(
        find.byType(MakoloQrView),
        expected ? findsOneWidget : findsNothing,
      );
      expect(
        find.textContaining('Copie protégée reçue'),
        expected ? findsOneWidget : findsNothing,
      );
      expect(find.text('Accès accepté.'), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump(const Duration(milliseconds: 1));
    });
  }

  test('QR display refuses future, reversed and expired owner windows', () {
    final now = DateTime.now().toUtc();
    RetainedAccessQr qr(DateTime checked, DateTime expiry) => RetainedAccessQr(
      accessId: 'access-1',
      path: credentialPath,
      payload: 'opaque-secret',
      checkedAt: checked,
      expiresAt: expiry,
    );
    expect(
      qr(
        now.add(const Duration(minutes: 1)),
        now.add(const Duration(hours: 2)),
      ).displayableAt(now),
      isFalse,
    );
    expect(
      qr(
        now.subtract(const Duration(hours: 1)),
        now.subtract(const Duration(seconds: 1)),
      ).displayableAt(now),
      isFalse,
    );
    expect(
      qr(
        now.subtract(const Duration(minutes: 1)),
        now.subtract(const Duration(minutes: 2)),
      ).displayableAt(now),
      isFalse,
    );
    expect(
      qr(
        now.subtract(const Duration(minutes: 1)),
        now.add(const Duration(minutes: 1)),
      ).displayableAt(now),
      isTrue,
    );
  });

  test(
    'only the owner-approved QR persists, isolated and expiry bounded',
    () async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final vault = _Vault();
      final api = _OwnerApi();
      final repo = AccessRepository(
        database: db,
        store: ProfileStore(db, 'profile-a'),
        profileId: 'profile-a',
        api: api,
        credentialVault: vault,
      );
      final shown = await repo.fetchCredential(
        accessId: 'access-1',
        path: credentialPath,
      );
      expect(shown.locallyRetained, isFalse);
      expect(shown.payload, 'signed-secret-only-in-vault');
      final restored = await repo.readRetainedCredential('access-1');
      expect(restored?.locallyRetained, isTrue);
      expect(restored?.offlineUntil, isNotNull);
      expect(
        await ProfileStore(db, 'profile-a').readProjection(
          AccessRepository.credentialProjectionKind,
          resourceKey: 'access-1',
        ),
        isNull,
      );

      final other = AccessRepository(
        database: db,
        store: ProfileStore(db, 'profile-b'),
        profileId: 'profile-b',
        credentialVault: vault,
      );
      expect(await other.readRetainedCredential('access-1'), isNull);

      api.approve = false;
      await repo.fetchCredential(accessId: 'access-1', path: credentialPath);
      expect(await repo.readRetainedCredential('access-1'), isNull);
      api.approve = true;
      await repo.fetchCredential(accessId: 'access-1', path: credentialPath);
      api.deny = true;
      await expectLater(
        repo.fetchCredential(accessId: 'access-1', path: credentialPath),
        throwsA(isA<MakoloApiError>()),
      );
      expect(await repo.readRetainedCredential('access-1'), isNull);

      await expectLater(
        repo.fetchCredential(
          accessId: 'access-1',
          path: 'https://external.example/accesses/access-1/credential/',
        ),
        throwsFormatException,
      );
    },
  );

  test(
    'late QR response cannot resurrect a 403 from another repository',
    () async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final vault = _Vault();
      final owner = _OwnerApi();
      final first = AccessRepository(
        database: db,
        store: ProfileStore(db, 'profile-a'),
        profileId: 'profile-a',
        api: owner,
        credentialVault: vault,
      );
      final second = AccessRepository(
        database: db,
        store: ProfileStore(db, 'profile-a'),
        profileId: 'profile-a',
        api: owner,
        credentialVault: vault,
      );

      // Capture an older success before an owner denial is observed.
      final earlierResponse = await owner.get(credentialPath);
      final delayed = Completer<ApiResponse>();
      owner.deferredResponse = delayed;
      owner.deferredStarted = Completer<void>();
      final inFlight = first.fetchCredential(
        accessId: 'access-1',
        path: credentialPath,
      );
      await owner.deferredStarted!.future;
      owner.deny = true;
      await expectLater(
        second.fetchCredential(accessId: 'access-1', path: credentialPath),
        throwsA(isA<MakoloApiError>()),
      );
      delayed.complete(earlierResponse);
      await expectLater(inFlight, throwsA(isA<StateError>()));
      expect(await first.readRetainedCredential('access-1'), isNull);

      owner.deny = false;
      final reacquired = await first.fetchCredential(
        accessId: 'access-1',
        path: credentialPath,
      );
      expect(reacquired.payload, 'signed-secret-only-in-vault');
      expect(await first.readRetainedCredential('access-1'), isNotNull);
    },
  );

  test(
    'QR vault read cannot disclose a secret after concurrent Access 403',
    () async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final vault = _DelayedVault();
      final owner = _OwnerApi();
      final engine = SyncEngine(
        api: owner,
        database: db,
        store: ProfileStore(db, 'profile-a'),
        profileId: 'profile-a',
      );
      final repo = AccessRepository(
        database: db,
        store: ProfileStore(db, 'profile-a'),
        profileId: 'profile-a',
        api: owner,
        sync: engine,
        credentialVault: vault,
      );
      await repo.fetchCredential(accessId: 'access-1', path: credentialPath);

      final pending = repo.readRetainedCredential('access-1');
      await vault.began.future;
      await engine.revoke(repo.sourceFor('access-1'));
      vault.release.complete();
      expect(await pending, isNull);
    },
  );

  test(
    'Access repository rejects cross-Profile secure credential bindings',
    () async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      expect(
        () => AccessRepository(
          database: db,
          store: ProfileStore(db, 'profile-b'),
          profileId: 'profile-a',
          credentialVault: _Vault(),
        ),
        throwsArgumentError,
      );
    },
  );

  testWidgets('cold offline QR display never claims an accepted AccessUse', (
    tester,
  ) async {
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final vault = _Vault();
    final api = _OwnerApi();
    final repo = AccessRepository(
      database: db,
      store: ProfileStore(db, 'profile-a'),
      profileId: 'profile-a',
      api: api,
      credentialVault: vault,
    );
    await repo.fetchCredential(accessId: 'access-1', path: credentialPath);
    api.offline = true;
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: AccessCredentialScreen(
          accessId: 'access-1',
          credentialPath: null,
          repository: repo,
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.textContaining('Copie protégée reçue'), findsOneWidget);
    expect(find.textContaining('ne prouve pas la validité'), findsOneWidget);
    expect(find.text('signed-secret-only-in-vault'), findsNothing);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(milliseconds: 1));
  });
  testWidgets('owner denial while QR is visible withdraws it immediately', (
    tester,
  ) async {
    FlutterSecureStorage.setMockInitialValues({});
    final db = MakoloDatabase.memory();
    addTearDown(db.close);
    final store = ProfileStore(db, 'profile-a');
    final vault = _Vault();
    final owner = _OwnerApi();
    final engine = SyncEngine(
      api: owner,
      database: db,
      store: store,
      profileId: 'profile-a',
    );
    final repo = AccessRepository(
      database: db,
      store: store,
      profileId: 'profile-a',
      api: owner,
      sync: engine,
      credentialVault: vault,
    );
    await repo.fetchCredential(accessId: 'access-1', path: credentialPath);
    owner.offline = true;
    await tester.pumpWidget(
      MaterialApp(
        theme: buildMakoloTheme(),
        home: AccessCredentialScreen(
          accessId: 'access-1',
          credentialPath: null,
          repository: repo,
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.textContaining('Copie protégée reçue'), findsOneWidget);
    await tester.runAsync(
      () => engine.revoke(
        repo.collectionSourceFor(
          relationship: 'purchased_for_other',
          offset: 0,
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.textContaining('Copie protégée reçue'), findsOneWidget);
    await tester.runAsync(() => engine.revoke(repo.sourceFor('access-1')));
    await tester.pumpAndSettle();
    expect(find.textContaining('Copie protégée reçue'), findsNothing);
    expect(find.text('QR non disponible'), findsOneWidget);
    expect(find.text('signed-secret-only-in-vault'), findsNothing);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(milliseconds: 1));
  });
}
