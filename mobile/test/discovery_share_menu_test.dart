import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/discovery/discovery_selector.dart';
import 'package:makolo_mobile/features/discovery/discovery_share_sheet.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

DiscoveryItemPresentation _item(String id) => DiscoveryItemPresentation(
  family: 'activity',
  id: id,
  candidateKey: 'activity:$id',
  title: 'Atelier $id',
  summary: 'Une opportunité de recette.',
  savedState: 'not_saved',
  capabilities: const {'view'},
  links: {
    'web': '/discover/items/activity/$id/',
    'web_share': '/discovery/share/activity/$id/',
  },
);

MakoloApiClient _api(List<MockRequest> requests) => MakoloApiClient(
  baseUri: Uri.parse('https://makolo.invalid/'),
  tokenStore: MemoryTokenStore(
    session: const AuthSession(
      accessToken: 'test',
      refreshToken: 'test',
      profileId: 'profile-a',
    ),
  ),
  dio: MockClient((request) async {
    requests.add(request);
    return const MockResponse(
      '{"state":"link","url":"https://makolo.invalid/share/test/"}',
      200,
    );
  }).dio,
);

Future<void> _pump(
  WidgetTester tester,
  Widget control, {
  Size viewport = const Size(360, 800),
  double scale = 1,
  Brightness brightness = Brightness.light,
}) async {
  tester.view.physicalSize = viewport;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  addTearDown(tester.view.resetViewInsets);
  await tester.pumpWidget(
    MaterialApp(
      theme: buildMakoloLightTheme(),
      darkTheme: buildMakoloDarkTheme(),
      themeMode: brightness == Brightness.dark
          ? ThemeMode.dark
          : ThemeMode.light,
      builder: (context, child) => MediaQuery(
        data: MediaQuery.of(context)
            .copyWith(textScaler: TextScaler.linear(scale)),
        child: child!,
      ),
      home: Scaffold(body: Center(child: control)),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'N1/ongoing icon opens the existing shared accessible sheet; closing does not share',
    (tester) async {
      final requests = <MockRequest>[];
      final api = _api(requests);
      addTearDown(api.close);
      await _pump(
        tester,
        DiscoveryShareControl(
          item: _item('ordinary'),
          api: api,
          authenticated: true,
          iconOnly: true,
          baseUri: api.baseUri,
        ),
      );
      await tester.tap(find.byTooltip('Partager l’opportunité'));
      await tester.pumpAndSettle();
      expect(find.byType(BottomSheet), findsOneWidget);
      expect(find.byType(PopupMenuItem<String>), findsNothing);
      for (final (label, icon) in const [
        ('Dans Makolo', Icons.people_outline_rounded),
        ('Partager avec…', Icons.ios_share_rounded),
        ('Copier le lien', Icons.link_rounded),
        ('Afficher le QR', Icons.qr_code_rounded),
      ]) {
        final tile = find.widgetWithText(ListTile, label);
        expect(tile, findsOneWidget);
        expect(
          find.descendant(of: tile, matching: find.byIcon(icon)),
          findsOneWidget,
        );
      }
      expect(requests, isEmpty);
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      expect(find.byType(BottomSheet), findsNothing);
      expect(requests, isEmpty);

      // Existing owner-generated link and clipboard effect are still explicit.
      String? copied;
      final messenger =
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(SystemChannels.platform, (call) async {
        if (call.method == 'Clipboard.setData') {
          copied = (call.arguments as Map)['text'] as String?;
        }
        return null;
      });
      addTearDown(
        () => messenger.setMockMethodCallHandler(SystemChannels.platform, null),
      );
      await tester.tap(find.byTooltip('Partager l’opportunité'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Copier le lien'));
      await tester.pumpAndSettle();
      expect(requests, hasLength(1));
      expect(
        requests.single.url.path,
        '/api/v1/sharing/possibilities/activity/ordinary/',
      );
      expect(requests.single.data, {'intent': 'view'});
      expect(copied, 'https://makolo.invalid/share/test/');
      expect(find.text('Lien copié.'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'guest sheet keeps all choices reachable on short dark screen with 2x text',
    (tester) async {
      var signIns = 0;
      await _pump(
        tester,
        DiscoveryShareControl(
          item: _item('public'),
          api: null,
          authenticated: false,
          baseUri: Uri.parse('https://makolo.invalid/'),
          onSignIn: () => signIns++,
        ),
        viewport: const Size(320, 480),
        scale: 2,
        brightness: Brightness.dark,
      );
      await tester.tap(find.byTooltip('Partager l’opportunité'));
      await tester.pumpAndSettle();
      expect(find.byType(BottomSheet), findsOneWidget);
      expect(tester.takeException(), isNull);
      expect(signIns, 0);
      // Simulate the remaining visible window when launched from a search
      // with an onscreen keyboard. All four options still have one scroll owner.
      tester.view.viewInsets = const FakeViewPadding(bottom: 150);
      await tester.pumpAndSettle();
      final scroll = find.byKey(const Key('discovery-share-options-scroll'));
      expect(
        tester
            .state<ScrollableState>(
              find.descendant(of: scroll, matching: find.byType(Scrollable)),
            )
            .position
            .maxScrollExtent,
        greaterThan(0),
      );
      expect(tester.getRect(scroll).bottom, lessThanOrEqualTo(331));
      expect(tester.takeException(), isNull);
      for (final label in [
        'Afficher le QR',
        'Copier le lien',
        'Partager avec…',
        'Dans Makolo · connexion requise',
      ]) {
        final tile = find.widgetWithText(ListTile, label);
        await tester.ensureVisible(tile);
        await tester.pumpAndSettle();
        expect(tile.hitTestable(), findsOneWidget);
        expect(
          tester.getCenter(tile).dy,
          lessThanOrEqualTo(331),
          reason: label,
        );
        expect(tester.takeException(), isNull);
      }
      await tester.tap(find.text('Dans Makolo · connexion requise'));
      await tester.pumpAndSettle();
      expect(signIns, 1);
      expect(find.byType(BottomSheet), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('an open share menu is not retargeted by a changed item', (
    tester,
  ) async {
    final requests = <MockRequest>[];
    final api = _api(requests);
    addTearDown(api.close);
    final messenger =
        TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(
      SystemChannels.platform,
      (_) async => null,
    );
    addTearDown(
      () => messenger.setMockMethodCallHandler(SystemChannels.platform, null),
    );
    var item = _item('first');
    late StateSetter update;
    await _pump(
      tester,
      StatefulBuilder(
        builder: (context, setState) {
          update = setState;
          return DiscoveryShareControl(
            item: item,
            api: api,
            authenticated: true,
            iconOnly: true,
            showAsSheet: true,
            baseUri: api.baseUri,
          );
        },
      ),
    );
    await tester.tap(find.byTooltip('Partager l’opportunité'));
    await tester.pumpAndSettle();
    update(() => item = _item('second'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Copier le lien'));
    await tester.pumpAndSettle();
    expect(requests, isEmpty);
    expect(find.text('Lien copié.'), findsNothing);
    expect(find.byType(BottomSheet), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    'disabled owner action still opens no menu and issues no request',
    (tester) async {
      final requests = <MockRequest>[];
      final api = _api(requests);
      addTearDown(api.close);
      await _pump(
        tester,
        DiscoveryShareControl(
          item: _item('unverified'),
          api: api,
          authenticated: true,
          iconOnly: true,
          enabled: false,
        ),
      );
      expect(
        tester.widget<IconButton>(find.byType(IconButton)).onPressed,
        isNull,
      );
      expect(find.byType(BottomSheet), findsNothing);
      expect(requests, isEmpty);
    },
  );
}
