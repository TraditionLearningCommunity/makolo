import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/navigation/profile_portrait_store.dart';

void main() {
  test('profile photo accepts only authenticated same-origin media paths', () {
    final base = Uri.parse('https://makolo.example/');
    expect(
      ProfilePortraitStore.authorizedPath('/private_media/avatar.jpg', base),
      '/private_media/avatar.jpg',
    );
    expect(
      ProfilePortraitStore.authorizedPath(
        'https://makolo.example/private_media/avatar.png',
        base,
      ),
      '/private_media/avatar.png',
    );
    expect(
      ProfilePortraitStore.authorizedPath(
        'https://makolo.example:444/private_media/avatar.png',
        base,
      ),
      isNull,
    );
    expect(
      ProfilePortraitStore.authorizedPath(
        'https://other.example/private_media/avatar.png',
        base,
      ),
      isNull,
    );
    expect(
      ProfilePortraitStore.authorizedPath('//other.example/avatar.png', base),
      isNull,
    );
    expect(
      ProfilePortraitStore.authorizedPath('javascript:alert(1)', base),
      isNull,
    );
  });
  testWidgets(
    'Portrait storage uses the same injective Profile path as removal',
    (tester) async {
      final root = Directory.systemTemp.createTempSync('portrait-paths-');
      const paths = MethodChannel('plugins.flutter.io/path_provider');
      final messenger = tester.binding.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(paths, (_) async => root.path);
      addTearDown(() {
        messenger.setMockMethodCallHandler(paths, null);
        if (root.existsSync()) root.deleteSync(recursive: true);
      });
      await tester.runAsync(() async {
        final a = ProfilePortraitStore('owner:a');
        final b = ProfilePortraitStore('owner_a');
        await a.save(Uint8List.fromList([1]));
        await b.save(Uint8List.fromList([2]));
        expect(await a.read(), [1]);
        expect(await b.read(), [2]);
        await a.clear();
        expect(await a.read(), isNull);
        expect(await b.read(), [2]);
      });
    },
  );
}
