import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:makolo_mobile/app/environment.dart';
import 'package:makolo_mobile/app/runtime/backend_storage_binding.dart';
import 'package:makolo_mobile/app/runtime/runtime_builder.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';

const vercel = 'https://makolo-seve.vercel.app/';
const pythonAnywhere = 'https://makolo.pythonanywhere.com/';

MakoloRuntimeConfig config(String uri, {String? legacy, String env = 'dev'}) =>
    MakoloRuntimeConfig.fromValues({
      'MAKOLO_API_BASE_URL': uri,
      'MAKOLO_ENVIRONMENT': env,
      'MAKOLO_LEGACY_STORAGE_BASE_URL': ?legacy,
    });

class _NeverReadTokens implements TokenStore {
  int reads = 0;

  @override
  Future<AuthSession?> readSession() async {
    reads++;
    throw StateError('Guard must precede token reads');
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  late Directory support;
  late File marker;
  late File outbox;
  late bool legacy;
  late BackendStorageBinding binding;
  final denied = isA<BackendStorageBindingRequired>();

  setUp(() async {
    support = await Directory.systemTemp.createTemp('makolo-binding-');
    marker = File('${support.path}/makolo-backend-binding-v1');
    outbox = File('${support.path}/profiles/same-id/makolo.encrypted.sqlite');
    legacy = false;
    binding = BackendStorageBinding(
      support: support,
      hasLegacyInstallation: () async => legacy,
    );
  });

  tearDown(() async => support.delete(recursive: true));

  test(
    'legacy detection uses real file presence and vault identity keys',
    () async {
      final documents = Directory('${support.path}/documents');
      final temporary = Directory('${support.path}/cache');
      await temporary.create();
      FlutterSecureStorage.setMockInitialValues({});
      Future<bool> detect() => BackendStorageBinding.detectLegacyData(
        support: support,
        documents: () async => documents,
        temporary: () async => temporary,
        hasIdentity: FlutterSecureTokenStore.hasInstallationIdentity,
      );
      expect(await detect(), isFalse);
      await outbox.parent.create(recursive: true);
      await outbox.writeAsString('synthetic private draft');
      expect(await detect(), isTrue);
      expect(await outbox.readAsString(), 'synthetic private draft');
      await outbox.parent.parent.delete(recursive: true);
      await Directory('${documents.path}/makolo/resources')
          .create(recursive: true);
      expect(await detect(), isTrue);
      await documents.delete(recursive: true);
      await Directory('${temporary.path}/questionnaire-test').create();
      expect(await detect(), isTrue);
      await temporary.delete(recursive: true);
      FlutterSecureStorage.setMockInitialValues({
        'makolo.device_accounts.v1': 'synthetic account record',
      });
      expect(await detect(), isTrue);
      expect(
        await const FlutterSecureStorage().read(
          key: 'makolo.device_accounts.v1',
        ),
        'synthetic account record',
      );
      FlutterSecureStorage.setMockInitialValues({});
    },
  );

  test(
    'fresh installation binds before storage, canonical URL repeats',
    () async {
      await binding.ensure(config(vercel));
      expect(await marker.readAsString(), 'dev\n$vercel');
      await binding.ensure(config('https://makolo-seve.vercel.app:443'));
      expect(await marker.readAsString(), 'dev\n$vercel');
    },
  );

  test('same Profile on a different backend never opens old outbox', () async {
    await binding.ensure(config(pythonAnywhere));
    await outbox.parent.create(recursive: true);
    await outbox.writeAsString('synthetic private outbox');
    final tokens = _NeverReadTokens();
    await expectLater(
      buildAppRuntime(
        tokens: tokens,
        recovery: SessionRecoveryController(),
        config: config(vercel),
        locationFactory: (_) => throw StateError('Runtime must not build'),
        originBinding: binding.ensure,
      ),
      throwsA(denied),
    );
    expect(tokens.reads, 0);
    expect(await outbox.readAsString(), 'synthetic private outbox');
    expect(await marker.readAsString(), 'dev\n$pythonAnywhere');
    // An explicit legacy indicator is not a bypass for a recorded binding.
    await expectLater(
      binding.ensure(config(vercel, legacy: vercel)),
      throwsA(denied),
    );
    await binding.ensure(config(pythonAnywhere));
    expect(await outbox.readAsString(), 'synthetic private outbox');
  });

  test(
    'legacy storage without positive provenance remains untouched',
    () async {
      legacy = true;
      await outbox.parent.create(recursive: true);
      await outbox.writeAsString('legacy draft');
      await expectLater(binding.ensure(config(vercel)), throwsA(denied));
      await expectLater(
        binding.ensure(config(vercel, legacy: pythonAnywhere)),
        throwsA(denied),
      );
      expect(await marker.exists(), isFalse);
      expect(await outbox.readAsString(), 'legacy draft');
      // The operator has established this installation's actual old origin.
      await binding.ensure(config(pythonAnywhere, legacy: pythonAnywhere));
      expect(await marker.readAsString(), 'dev\n$pythonAnywhere');
      expect(await outbox.readAsString(), 'legacy draft');
    },
  );

  test(
    'malformed or inaccessible binding fails closed without rewrite',
    () async {
      await marker.writeAsString('interrupted marker');
      await expectLater(binding.ensure(config(vercel)), throwsA(denied));
      expect(await marker.readAsString(), 'interrupted marker');
      final failing = BackendStorageBinding(
        support: Directory('${support.path}/new-install'),
        hasLegacyInstallation: () async =>
            throw StateError('key store unavailable'),
      );
      await expectLater(failing.ensure(config(vercel)), throwsA(denied));
    },
  );

  test('API mount and environment differences cannot reuse binding', () async {
    await binding.ensure(config('https://example.test/api'));
    await binding.ensure(config('https://example.test/api/'));
    await expectLater(
      binding.ensure(config('https://example.test/other/')),
      throwsA(denied),
    );
    await expectLater(
      binding.ensure(config('https://example.test/api/', env: 'beta')),
      throwsA(denied),
    );
    await expectLater(binding.ensure(config('')), throwsA(denied));
  });

  test('concurrent checks cannot bind two different origins', () async {
    final first = binding.ensure(config(vercel));
    final other = binding.ensure(config(pythonAnywhere));
    await expectLater(other, throwsA(denied));
    await first;
    expect(await marker.readAsString(), 'dev\n$vercel');
  });
}
