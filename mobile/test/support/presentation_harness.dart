import 'package:flutter/material.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';

abstract final class PresentationHarness {
  /// Explicitly dispose local-first subscribers before Flutter verifies
  /// fake-clock invariants and the test closes its real Drift database.
  static void testWithLocalStorage(
    String description,
    Future<void> Function(WidgetTester tester) exercise,
  ) {
    testWidgets(description, (tester) async {
      try {
        await exercise(tester);
      } finally {
        await tester.pumpWidget(const SizedBox.shrink());
        // Drift uses a zero-duration timer, not just a microtask.
        // A null pump duration does not advance Flutter's fake clock.
        await tester.pump(Duration.zero);
      }
    });
  }

  static Future<void> pump(
    WidgetTester tester, {
    required Widget child,
    Size viewport = const Size(360, 800),
    Brightness brightness = Brightness.light,
    double textScale = 1,
    bool reduceMotion = false,
  }) async {
    await initializeDateFormatting('fr');
    tester.view.physicalSize = viewport;
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(
      MaterialApp(
        debugShowCheckedModeBanner: false,
        theme: buildMakoloLightTheme(),
        darkTheme: buildMakoloDarkTheme(),
        themeMode: brightness == Brightness.dark
            ? ThemeMode.dark
            : ThemeMode.light,
        home: MediaQuery(
          data: MediaQueryData(
            size: viewport,
            textScaler: TextScaler.linear(textScale),
            disableAnimations: reduceMotion,
          ),
          child: Scaffold(body: child),
        ),
      ),
    );
    await tester.pump();
  }
}
