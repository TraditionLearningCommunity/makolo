import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/resources/resource_detail_screen.dart';
import 'package:makolo_mobile/features/resources/resource_repository.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/platform/sharing/share_gateway.dart';
import 'package:makolo_mobile/repositories/personal_repository.dart';
import 'package:makolo_mobile/sync/sync_engine.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

const _asset = 'asset-share';
const _download =
    '/api/v1/me/resources/versions/00000000-0000-0000-0000-000000000003/download/';
const _bytes = 'private-owner-backed-content';

class _RecordingShareGateway implements ShareGateway {
  final List<List<String>> sharedFiles = [];
  bool existedDuringShare = false;
  String? sharedContent;

  @override
  Future<void> shareText(String text) async {}

  @override
  Future<void> shareFiles({required List<String> paths, String? text}) async {
    sharedFiles.add(List<String>.from(paths));
    existedDuringShare = paths.length == 1 && await File(paths.single).exists();
    sharedContent = await File(paths.single).readAsString();
  }

  @override
  Future<bool> openExternal(Uri uri) async => true;
}

Future<void> _pumpUntil(WidgetTester tester, bool Function() condition) async {
  for (var i = 0; i < 100 && !condition(); i++) {
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 20)),
    );
    await tester.pump(const Duration(milliseconds: 20));
  }
  expect(condition(), isTrue, reason: 'bounded widget/real-IO completion');
}

Map<String, dynamic> _detail() {
  final version = {
    'id': 'version-share',
    'version': 3,
    'current': true,
    'mime_type': 'application/pdf',
    'validity': {'state': 'current'},
    'provenance': {'kind': 'unknown'},
    'links': {'download': _download},
  };
  return {
    'meta': {
      'projection': ResourceRepository.detailProjectionKind,
      'schema_version': 1,
      'generated_at': DateTime.now().toUtc().toIso8601String(),
    },
    'data': {
      'id': _asset,
      'title': 'Pièce sensible',
      'asset_kind_label': 'Document d’identité',
      'sensitivity': 'sensitive',
      'sensitivity_label': 'Sensible',
      'status': 'active',
      'current_version': version,
      'versions': {
        'items': [version],
      },
      'links': {},
    },
  };
}

void main() {
  PresentationHarness.testWithLocalStorage(
    'Document share uses an explicit temporary owner export and cleans staging',
    (tester) async {
      final root = Directory.systemTemp.createTempSync('makolo-share-');
      final support = Directory('${root.path}/support')..createSync();
      final documents = Directory('${root.path}/documents')..createSync();
      final staging = Directory('${support.path}/profiles/profile-a/staging');
      final messenger =
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      const paths = MethodChannel('plugins.flutter.io/path_provider');
      messenger.setMockMethodCallHandler(paths, (call) async {
        switch (call.method) {
          case 'getApplicationSupportDirectory':
            return support.path;
          case 'getApplicationDocumentsDirectory':
            return documents.path;
          case 'getTemporaryDirectory':
            return root.path;
          default:
            throw StateError('Unexpected native path: ${call.method}');
        }
      });
      addTearDown(() {
        messenger.setMockMethodCallHandler(paths, null);
        root.deleteSync(recursive: true);
      });
      final database = MakoloDatabase.memory();
      addTearDown(database.close);
      final store = ProfileStore(database, 'profile-a');
      var downloads = 0;
      var detailReads = 0;
      var allowDownload = true;
      var allowDetail = true;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: MemoryTokenStore(
          session: const AuthSession(
            accessToken: 'access-a',
            refreshToken: 'refresh-a',
            profileId: 'profile-a',
          ),
        ),
        dio: MockClient((request) async {
          expect(request.method, 'GET');
          expect(request.headers['Authorization'], 'Bearer access-a');
          if (request.url.path == '/api/v1/me/resources/$_asset/') {
            detailReads++;
            return allowDetail
                ? MockResponse(jsonEncode(_detail()), 200)
                : const MockResponse('{"error":{"code":"denied"}}', 403);
          }
          expect(request.url.path, _download);
          downloads++;
          return allowDownload
              ? const MockResponse(
                  _bytes,
                  200,
                  headers: {'content-type': 'application/pdf'},
                )
              : const MockResponse('{"error":{"code":"denied"}}', 403);
        }).dio,
      );
      addTearDown(api.close);
      final repository = ResourceRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
        api: api,
        sync: SyncEngine(
          api: api,
          database: database,
          store: store,
          profileId: 'profile-a',
        ),
      );
      final sharing = _RecordingShareGateway();

      await tester.runAsync(() => repository.refreshDetail(_asset));
      expect(detailReads, 1);
      expect(await repository.readDetail(_asset), isNotNull);

      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloTheme(),
          home: ResourceDetailScreen(
            assetId: _asset,
            repository: repository,
            personal: PersonalRepository(store),
            sharing: sharing,
            onOpenJourney: (_) {},
            onAddVersion: () {},
            onArchived: () {},
          ),
        ),
      );
      await _pumpUntil(
        tester,
        () => find.byTooltip('Partager').evaluate().isNotEmpty,
      );
      expect(downloads, 0, reason: 'metadata rendering must not fetch bytes');
      expect(find.byTooltip('Partager'), findsOneWidget);
      await tester.tap(find.byTooltip('Partager'));
      await _pumpUntil(
        tester,
        () =>
            sharing.sharedFiles.length == 1 &&
            staging.existsSync() &&
            staging.listSync().isEmpty,
      );
      expect(sharing.sharedFiles, hasLength(1));
      expect(sharing.existedDuringShare, isTrue);
      expect(sharing.sharedContent, _bytes);
      expect(downloads, 1);
      final exported = File(sharing.sharedFiles.single.single);
      expect(exported.uri.pathSegments.last, 'Pièce sensible-v3.pdf');
      expect(exported.path.startsWith('${staging.path}/'), isTrue);
      expect(exported.existsSync(), isFalse);
      expect(documents.listSync(), isEmpty, reason: 'no durable offline copy');

      // A fresh owner download refusal must not share error bytes or leave
      // a partial file. The retained detail is not a grant to export.
      allowDownload = false;
      await _pumpUntil(
        tester,
        () => find
            .byWidgetPredicate(
              (widget) =>
                  widget is IconButton &&
                  widget.tooltip == 'Partager' &&
                  widget.onPressed != null,
            )
            .evaluate()
            .isNotEmpty,
      );
      await tester.tap(find.byTooltip('Partager'));
      await _pumpUntil(
        tester,
        () =>
            downloads == 2 &&
            find.text('Partage impossible.').evaluate().isNotEmpty &&
            staging.listSync().isEmpty,
      );
      expect(downloads, 2);
      expect(sharing.sharedFiles, hasLength(1));
      expect(documents.listSync(), isEmpty);

      // Explicit owner detail refusal withdraws the retained representation.
      // An additional export is rejected before a new byte request.
      allowDetail = false;
      await tester.runAsync(() => repository.refreshDetail(_asset));
      expect((await repository.readDetailSource(_asset)).ownerDenied, isTrue);
      expect(await repository.readDetail(_asset), isNull);
      await expectLater(
        repository.downloadVersionForExplicitExport(
          path: _download,
          assetId: _asset,
          title: 'Pièce sensible',
          versionNumber: 3,
          retainOfflineCopy: false,
          fileExtension: 'pdf',
        ),
        throwsStateError,
      );
      expect(downloads, 2);
      expect(sharing.sharedFiles, hasLength(1));
      expect(staging.listSync(), isEmpty);
      expect(documents.listSync(), isEmpty);
    },
  );
}
