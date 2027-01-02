import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/continuity/conversation_media_sheet_layout.dart';

void main() {
  testWidgets(
    'Media send remains visible above a keyboard with preview, caption and audience',
    (tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      final caption = TextEditingController(text: 'Brouillon');
      addTearDown(caption.dispose);
      int sent = 0;
      const sendKey = Key('conversation-media-send');
      Widget harness(double inset, double scale) => MaterialApp(
        home: MediaQuery(
          data: MediaQueryData(
            size: const Size(360, 800),
            viewInsets: EdgeInsets.only(bottom: inset),
            textScaler: TextScaler.linear(scale),
          ),
          child: Scaffold(
            resizeToAvoidBottomInset: false,
            body: Align(
              alignment: Alignment.bottomCenter,
              child: ConversationMediaSheetLayout(
                body: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Text('Photo'),
                    const SizedBox(height: 380, child: Placeholder()),
                    TextField(
                      controller: caption,
                      decoration: const InputDecoration(
                        labelText: 'Légende facultative',
                      ),
                    ),
                    const SizedBox(height: 20),
                    const Text('Destinataires'),
                    const SizedBox(height: 180),
                  ],
                ),
                footer: Wrap(
                  alignment: WrapAlignment.end,
                  children: [
                    TextButton(onPressed: () {}, child: const Text('Annuler')),
                    FilledButton(
                      key: sendKey,
                      onPressed: () => sent++,
                      child: const Text('Envoyer'),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      );
      await tester.pumpWidget(harness(300, 1.5));
      await tester.pumpAndSettle();
      final send = find.byKey(sendKey);
      expect(send.hitTestable(), findsOneWidget);
      expect(tester.getBottomRight(send).dy, lessThanOrEqualTo(500));
      expect(caption.text, 'Brouillon');
      await tester.tap(send);
      expect(sent, 1);
      await tester.scrollUntilVisible(
        find.byType(TextField),
        120,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.enterText(find.byType(TextField), 'Légende modifiée');
      await tester.pump();
      await tester.scrollUntilVisible(
        find.text('Destinataires'),
        120,
        scrollable: find.byType(Scrollable).first,
      );
      expect(find.text('Destinataires').hitTestable(), findsOneWidget);
      expect(send.hitTestable(), findsOneWidget);
      await tester.pumpWidget(harness(0, 1.5));
      await tester.pumpAndSettle();
      expect(caption.text, 'Légende modifiée');
      expect(send.hitTestable(), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'Very short landscape viewport keeps all controls reachable by scrolling',
    (tester) async {
      tester.view.physicalSize = const Size(640, 360);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      var pressed = false;
      await tester.pumpWidget(
        MaterialApp(
          home: MediaQuery(
            data: const MediaQueryData(
              size: Size(640, 360),
              viewInsets: EdgeInsets.only(bottom: 240),
              textScaler: TextScaler.linear(2),
            ),
            child: Scaffold(
              resizeToAvoidBottomInset: false,
              body: Align(
                alignment: Alignment.bottomCenter,
                child: ConversationMediaSheetLayout(
                  body: const Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text('Document'),
                      SizedBox(height: 280, child: Placeholder()),
                      Text('Légende et choix'),
                    ],
                  ),
                  footer: Wrap(
                    alignment: WrapAlignment.end,
                    children: [
                      TextButton(
                        onPressed: () {},
                        child: const Text('Annuler'),
                      ),
                      FilledButton(
                        onPressed: () => pressed = true,
                        child: const Text('Envoyer'),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      final send = find.text('Envoyer');
      await tester.scrollUntilVisible(
        send,
        80,
        scrollable: find.byType(Scrollable).first,
      );
      expect(send.hitTestable(), findsOneWidget);
      await tester.tap(send);
      expect(pressed, isTrue);
      expect(tester.takeException(), isNull);
    },
  );
}
