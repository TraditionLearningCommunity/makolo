import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/auth/google_sign_in_button.dart';

void main() {
  for (final brightness in Brightness.values) {
    testWidgets('Google button is accessible in ${brightness.name}', (
      tester,
    ) async {
      var calls = 0;
      await tester.pumpWidget(
        MaterialApp(
          theme: ThemeData(brightness: brightness),
          home: Scaffold(
            body: Center(
              child: SizedBox(
                width: 300,
                child: MakoloGoogleSignInButton(onPressed: () => calls++),
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      final button = find.widgetWithText(
        OutlinedButton,
        'Continuer avec Google',
      );
      expect(button, findsOneWidget);
      expect(tester.getSize(button).height, greaterThanOrEqualTo(48));
      expect(tester.getSize(button).width, 300);
      expect(find.byType(Image), findsOneWidget);
      await tester.tap(button);
      expect(calls, 1);
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('Google button does not dispatch when disabled', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(body: MakoloGoogleSignInButton(onPressed: null)),
      ),
    );
    final button = tester.widget<OutlinedButton>(find.byType(OutlinedButton));
    expect(button.onPressed, isNull);
  });
}
