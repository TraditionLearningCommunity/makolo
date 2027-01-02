import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/continuity/conversation_point_presentation.dart';

void main() {
  testWidgets('represented Point names the person and shows Space separately', (
    tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: ConversationPointShell(
            kind: 'information',
            isMine: false,
            authorLabel: 'Patrick',
            representedSpace: true,
            representedSpaceLabel: 'Atelier collectif',
            child: Text('Point validé'),
          ),
        ),
      ),
    );
    expect(find.text('Patrick'), findsOneWidget);
    expect(find.text('Dans le cadre de Atelier collectif'), findsOneWidget);
    expect(find.text('Point validé'), findsOneWidget);
  });

  testWidgets('own represented Point remains attributed to a person', (
    tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: ConversationPointShell(
            kind: 'information',
            isMine: true,
            authorLabel: 'Amina',
            representedSpace: true,
            representedSpaceLabel: 'Atelier collectif',
            child: Text('Ma contribution'),
          ),
        ),
      ),
    );
    expect(find.text('Vous'), findsOneWidget);
    expect(find.text('Dans le cadre de Atelier collectif'), findsOneWidget);
    expect(find.text('Vous · Atelier collectif'), findsNothing);
  });

  testWidgets('personal Point keeps the visible author without a Space', (
    tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: ConversationPointShell(
            kind: 'information',
            isMine: false,
            authorLabel: 'Patrick',
            child: Text('Point personnel'),
          ),
        ),
      ),
    );
    expect(find.text('Patrick'), findsOneWidget);
    expect(find.textContaining('Dans le cadre de'), findsNothing);
    expect(find.text('Point personnel'), findsOneWidget);
  });

  testWidgets(
    'author, Space and secondary action remain legible at scale 1.6',
    (tester) async {
      tester.view.physicalSize = const Size(320, 800);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      var openedAuthor = false;
      var openedMenu = false;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: MediaQuery(
              data: const MediaQueryData(textScaler: TextScaler.linear(1.6)),
              child: ConversationPointShell(
                kind: 'information',
                isMine: false,
                authorLabel: 'Patrick de la Coordination',
                representedSpace: true,
                representedSpaceLabel: 'Atelier collectif de préparation',
                onOpenAuthor: () => openedAuthor = true,
                headerActions: IconButton(
                  tooltip: 'Options du Point',
                  onPressed: () => openedMenu = true,
                  icon: const Icon(Icons.more_vert_rounded),
                ),
                child: const Text('Point validé'),
              ),
            ),
          ),
        ),
      );
      expect(find.text('Patrick de la Coordination'), findsOneWidget);
      expect(
        find.text('Dans le cadre de Atelier collectif de préparation'),
        findsOneWidget,
      );
      expect(find.text('Point validé'), findsOneWidget);
      expect(tester.takeException(), isNull);
      await tester.tap(find.byTooltip('Patrick de la Coordination'));
      await tester.tap(find.byTooltip('Options du Point'));
      expect(openedAuthor, isTrue);
      expect(openedMenu, isTrue);
    },
  );
}
