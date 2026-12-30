import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/continuity/conversation_attachment_viewer.dart';

Future<void> expectPrivateFileDeleted(File file) async {
  for (var attempt = 0; attempt < 30; attempt++) {
    if (!await file.exists()) return;
    await Future<void>.delayed(const Duration(milliseconds: 15));
  }
  expect(await file.exists(), isFalse);
}

void main() {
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
