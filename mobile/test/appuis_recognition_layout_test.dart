import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/me/appuis_credits_use_screen.dart';
import 'package:makolo_mobile/features/me/appuis_dashboard.dart';

void main() {
  for (final scenario in const [
    (
      space: true,
      brightness: Brightness.dark,
      size: Size(360, 800),
      textScale: 1.0,
      credits: 0,
      canSpend: false,
      openCredits: false,
    ),
    (
      space: true,
      brightness: Brightness.dark,
      size: Size(360, 800),
      textScale: 1.0,
      credits: 18,
      canSpend: true,
      openCredits: true,
    ),
    (
      space: false,
      brightness: Brightness.light,
      size: Size(360, 800),
      textScale: 2.0,
      credits: 18,
      canSpend: true,
      openCredits: false,
    ),
    (
      space: true,
      brightness: Brightness.light,
      size: Size(320, 640),
      textScale: 2.0,
      credits: 18,
      canSpend: false,
      openCredits: false,
    ),
  ]) {
    testWidgets(
      'real Appuis recognition layout ${scenario.space ? "Space" : "Profile"} ${scenario.brightness} ${scenario.size.width} text×${scenario.textScale} spend=${scenario.canSpend} balance=${scenario.credits}',
      (tester) async {
        tester.view.physicalSize = scenario.size;
        tester.view.devicePixelRatio = 1;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);
        final recognition = <String, dynamic>{
          'summary': {
            'available_credits': scenario.credits,
            'pending_credits': 4,
          },
          if (scenario.credits > 0) 'account': {'lifetime_earned': 25},
          'capabilities': [if (scenario.canSpend) 'spend'],
          'achievements': List.generate(
            4,
            (index) => {
              'id': 'achievement-$index',
              'name': 'Accomplissement $index',
            },
          ),
        };
        var reloads = 0;
        var mutations = 0;
        await tester.pumpWidget(
          MaterialApp(
            theme: buildMakoloLightTheme(),
            darkTheme: buildMakoloDarkTheme(),
            themeMode: scenario.brightness == Brightness.dark
                ? ThemeMode.dark
                : ThemeMode.light,
            builder: (context, child) => MediaQuery(
              data: MediaQuery.of(context)
                  .copyWith(textScaler: TextScaler.linear(scenario.textScale)),
              child: child!,
            ),
            home: Scaffold(
              body: SingleChildScrollView(
                child: AppuisDashboard(
                  snapshots: {'recognition': recognition},
                  actorKey: scenario.space
                      ? 'space:fixture'
                      : 'personal:fixture',
                  space: scenario.space,
                  busy: false,
                  onAction: (_, _, _) async {
                    mutations++;
                  },
                  onReadProgram: (_) async => null,
                  onCreateSpaceItem: (_, _, _) async {
                    mutations++;
                    return false;
                  },
                  canMutate: scenario.canSpend,
                  canSpendRecognition: () => scenario.canSpend,
                  onRedeemRecognition: (_) async {
                    mutations++;
                    return null;
                  },
                  onReloadRecognition: () async {
                    reloads++;
                    return recognition;
                  },
                  allowed: (_, _, _) => false,
                ),
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();
        final title = find.text(
          scenario.space ? 'Notre reconnaissance' : 'Ma reconnaissance',
        );
        expect(title, findsOneWidget);
        expect(tester.takeException(), isNull);
        final paragraph = tester.renderObject<RenderParagraph>(
          find.descendant(of: title, matching: find.byType(RichText)),
        );
        expect(paragraph.didExceedMaxLines, isFalse);
        final bounds = tester.getRect(title);
        expect(bounds.left, greaterThanOrEqualTo(0));
        expect(bounds.right, lessThanOrEqualTo(scenario.size.width));
        expect(find.text('4 crédits en attente'), findsOneWidget);
        if (scenario.credits > 0) {
          expect(find.text('${scenario.credits} crédits'), findsOneWidget);
        } else {
          expect(find.text('0 crédits'), findsNothing);
        }

        final details = find.text('Tout voir');
        expect(details, findsOneWidget);
        await tester.ensureVisible(details);
        await tester.pumpAndSettle();
        expect(details.hitTestable(), findsOneWidget);
        expect(tester.takeException(), isNull);

        final action = find.text(
          scenario.space ? 'Utiliser nos crédits' : 'Utiliser mes crédits',
        );
        final canOffer =
            scenario.credits > 0 && (!scenario.space || scenario.canSpend);
        if (canOffer) {
          expect(action, findsOneWidget);
          await tester.ensureVisible(action);
          await tester.pumpAndSettle();
          expect(action.hitTestable(), findsOneWidget);
          expect(tester.takeException(), isNull);
          if (scenario.openCredits) {
            await tester.tap(action);
            await tester.pumpAndSettle();
            expect(find.byType(AppuisCreditsUseScreen), findsOneWidget);
            expect(reloads, 1);
            expect(mutations, 0);
            await tester.binding.handlePopRoute();
            await tester.pumpAndSettle();
            expect(find.byType(AppuisDashboard), findsOneWidget);
            expect(find.text('${scenario.credits} crédits'), findsOneWidget);
            expect(tester.takeException(), isNull);
          }
        } else {
          expect(action, findsNothing);
          expect(reloads, 0);
        }
        expect(mutations, 0);
      },
    );
  }
}
