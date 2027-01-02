import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/mark/mark_receipt_panel.dart';

void main() {
  testWidgets(
    'an exact Journey reference can open or link explicitly to a dossier',
    (tester) async {
      bool linked = false;
      int calls = 0;
      String? opened;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: MarkReceiptPanel(
              inspect: () async => {
                'items': [
                  {
                    'capture_id': 'capture-1',
                    'kind': 'url',
                    'url': 'https://makolo.example/journeys/journey-1/',
                    'owner_reference': {
                      'kind': 'journey',
                      'id': 'journey-1',
                      'label': 'Démarche authentique',
                    },
                    'dossier_continuations': {
                      'choices': linked
                          ? []
                          : [
                              {'id': 'dossier-1', 'label': 'Mon dossier'},
                            ],
                      'linked': linked
                          ? [
                              {'id': 'dossier-1', 'label': 'Mon dossier'},
                            ]
                          : [],
                    },
                  },
                ],
                'journeys': [],
              },
              onAttach: (_, _) async => fail('Must never copy a Journey'),
              onOpenJourney: (_) => fail('Use exact owner reference'),
              onOpenOwnerReference: (kind, id) => opened = '$kind/$id',
              onLinkDossier: (capture, journey, dossier) async {
                expect(
                  [capture, journey, dossier],
                  ['capture-1', 'journey-1', 'dossier-1'],
                );
                calls++;
                linked = true;
              },
              onOpenDiscovery: (_, _) {},
              onOpenFile: (_) async {},
              onReuseText: (_) {},
              onDismiss: () {},
            ),
          ),
        ),
      );
      expect(calls, 0);
      await tester.tap(find.text('Consulter et continuer'));
      await tester.pumpAndSettle();
      expect(calls, 0);
      await tester.tap(find.text('Démarche authentique'));
      expect(opened, 'journey/journey-1');
      expect(find.text('Dossier lié : Mon dossier'), findsNothing);
      await tester.tap(find.byType(DropdownButton<String>));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Mon dossier').last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Relier cette démarche au dossier'));
      await tester.pumpAndSettle();
      expect(calls, 1);
      expect(find.text('Relier cette démarche au dossier'), findsNothing);
      await tester.tap(find.text('Dossier lié : Mon dossier'));
      expect(opened, 'dossier/dossier-1');
    },
  );
}
