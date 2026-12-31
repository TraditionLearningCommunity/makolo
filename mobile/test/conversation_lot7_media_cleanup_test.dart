import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/platform/sharing/share_gateway.dart';
import 'package:makolo_mobile/features/continuity/conversation_attachment_viewer.dart';

Future<void> expectPrivateFileDeleted(File file) async {
  for (var attempt = 0; attempt < 30; attempt++) {
    if (!await file.exists()) return;
    await Future<void>.delayed(const Duration(milliseconds: 15));
  }
  expect(await file.exists(), isFalse);
}

class _RecordingShare implements ShareGateway {
  final paths = <String>[];
  final bytes = <List<int>>[];

  @override
  Future<void> shareFiles({required List<String> paths, String? text}) async {
    this.paths.addAll(paths);
    bytes.addAll(paths.map((path) => File(path).readAsBytesSync()));
  }

  @override
  Future<void> shareText(String text) async {}

  @override
  Future<bool> openExternal(Uri uri) async => false;
}

void main() {
  testWidgets('CONV-37: explicit share preserves functional document name', (
    tester,
  ) async {
    final directory = Directory.systemTemp.createTempSync('makolo-conv37-');
    addTearDown(() => directory.delete(recursive: true));
    final file = File('${directory.path}/opaque-private-123.pdf')
      ..writeAsBytesSync([5, 6, 7]);
    final sharing = _RecordingShare();
    await tester.pumpWidget(
      MaterialApp(
        home: ConversationAttachmentViewer(
          attachment: const {
            'id': 'private',
            'name': 'Rapport réunion.pdf',
            'kind': 'file',
            'mime_type': 'application/octet-stream',
          },
          download: ({
            required String attachmentId,
            required String filename,
          }) async => file,
          sharing: sharing,
        ),
      ),
    );
    await tester.pump();
    await tester.runAsync(() async {
      await tester.tap(find.byTooltip('Partager le fichier'));
      for (var attempt = 0; attempt < 30 && sharing.paths.isEmpty; attempt++) {
        await Future<void>.delayed(const Duration(milliseconds: 15));
      }
    });
    await tester.pump();
    expect(
      sharing.paths.single.split(Platform.pathSeparator).last,
      'Rapport réunion.pdf',
    );
    expect(sharing.bytes.single, [5, 6, 7]);
    await tester.runAsync(
      () => expectPrivateFileDeleted(File(sharing.paths.single)),
    );
    expect(File(sharing.paths.single).parent.existsSync(), isFalse);
    expect(file.existsSync(), isTrue);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.runAsync(() => expectPrivateFileDeleted(file));
  });

  testWidgets('CONV-37: export refusal does not stage or share any file', (
    tester,
  ) async {
    final directory = Directory.systemTemp.createTempSync(
      'makolo-conv37-refused-',
    );
    addTearDown(() => directory.delete(recursive: true));
    final file = File('${directory.path}/preview.pdf')
      ..writeAsBytesSync([5, 6]);
    final sharing = _RecordingShare();
    var requested = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: ConversationAttachmentViewer(
          attachment: const {
            'id': 'private',
            'name': 'Document.pdf',
            'kind': 'file',
          },
          download: ({
            required String attachmentId,
            required String filename,
          }) async => file,
          sharing: sharing,
          authorizeExport: (share) async {
            requested++;
            expect(share, isTrue);
            throw StateError('Export non autorisé');
          },
        ),
      ),
    );
    await tester.pump();
    await tester.tap(find.byTooltip('Partager le fichier'));
    await tester.pump();
    expect(requested, 1);
    expect(sharing.paths, isEmpty);
    expect(directory.listSync().map((entry) => entry.path), [file.path]);
    expect(find.text('Partage indisponible.'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.runAsync(() => expectPrivateFileDeleted(file));
  });

  testWidgets('CONV-38: reader has one return action to its actual origin', (
    tester,
  ) async {
    final directory = Directory.systemTemp.createTempSync('makolo-conv38-');
    addTearDown(() => directory.delete(recursive: true));
    final file = File('${directory.path}/preview.bin')
      ..writeAsBytesSync([5, 6]);
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Builder(
            builder: (context) => TextButton(
              onPressed: () => showModalBottomSheet<void>(
                context: context,
                isScrollControlled: true,
                builder: (_) => FractionallySizedBox(
                  heightFactor: .92,
                  child: ConversationAttachmentViewer(
                    attachment: const {
                      'id': 'private',
                      'name': 'Document.pdf',
                      'kind': 'file',
                    },
                    download: ({
                      required String attachmentId,
                      required String filename,
                    }) async => file,
                    allowShare: false,
                    allowDownload: false,
                  ),
                ),
              ),
              child: const Text('Origine'),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('Origine'));
    await tester.pumpAndSettle();
    expect(find.byTooltip('Retour'), findsOneWidget);
    expect(find.byIcon(Icons.close_rounded), findsNothing);
    expect(find.byTooltip('Partager le fichier'), findsNothing);
    expect(find.byTooltip('Télécharger'), findsNothing);
    await tester.tap(find.byTooltip('Retour'));
    await tester.pumpAndSettle();
    expect(find.text('Origine'), findsOneWidget);
    expect(find.byType(ConversationAttachmentViewer), findsNothing);
    await tester.runAsync(() => expectPrivateFileDeleted(file));
  });

  testWidgets('Lot 7: gallery navigation discards stale private downloads', (
    tester,
  ) async {
    // Fixture setup is synchronous: real filesystem Futures cannot complete
    // while testWidgets awaits them in its fake-clock zone.
    final directory = Directory.systemTemp.createTempSync('makolo-lot7-');
    addTearDown(() => directory.delete(recursive: true));
    final firstFile = File('${directory.path}/first.bin')
      ..writeAsBytesSync([1, 2]);
    final nextFile = File('${directory.path}/next.bin')
      ..writeAsBytesSync([3, 4]);
    expect(firstFile.readAsBytesSync(), [1, 2]);
    expect(nextFile.readAsBytesSync(), [3, 4]);
    final requested = <String>[];
    final first = Completer<File>();
    final next = Completer<File>();

    await tester.pumpWidget(
      MaterialApp(
        home: ConversationAttachmentViewer(
          attachment: const {
            'id': 'first',
            'name': 'first.bin',
            'kind': 'file',
          },
          gallery: const [
            {'id': 'first', 'name': 'first.bin', 'kind': 'file'},
            {'id': 'next', 'name': 'next.bin', 'kind': 'file'},
          ],
          download: ({required String attachmentId, required String filename}) {
            requested.add(attachmentId);
            return attachmentId == 'first' ? first.future : next.future;
          },
        ),
      ),
    );

    expect(requested, ['first']);
    await tester.tap(find.byTooltip('Média suivant'));
    await tester.pump();
    expect(requested, ['first', 'next']);
    expect(find.text('next.bin · 2/2'), findsOneWidget);
    expect(firstFile.existsSync(), isTrue);
    first.complete(firstFile);
    await tester.pump();

    await tester.runAsync(() => expectPrivateFileDeleted(firstFile));
    expect(find.text('next.bin · 2/2'), findsOneWidget);
    expect(find.text('Ouvrir ce document'), findsNothing);
    expect(nextFile.existsSync(), isTrue);
    // The second download is still loading when the gallery disappears.
    await tester.pumpWidget(const SizedBox.shrink());
    next.complete(nextFile);
    await tester.pump();
    await tester.runAsync(() => expectPrivateFileDeleted(nextFile));
  });

  testWidgets('Lot 7: closing the private document reader deletes its file', (
    tester,
  ) async {
    final directory = Directory.systemTemp.createTempSync(
      'makolo-lot7-reader-',
    );
    addTearDown(() => directory.delete(recursive: true));
    final file = File('${directory.path}/private.bin')
      ..writeAsBytesSync([5, 6]);
    expect(file.readAsBytesSync(), [5, 6]);

    await tester.pumpWidget(
      MaterialApp(
        home: ConversationAttachmentViewer(
          attachment: const {
            'id': 'private',
            'name': 'private.bin',
            'kind': 'file',
            'mime_type': 'application/octet-stream',
          },
          download: ({
            required String attachmentId,
            required String filename,
          }) async => file,
        ),
      ),
    );
    await tester.pump();
    expect(find.text('Ouvrir ce document'), findsOneWidget);
    expect(file.existsSync(), isTrue);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.runAsync(() => expectPrivateFileDeleted(file));
  });
}
