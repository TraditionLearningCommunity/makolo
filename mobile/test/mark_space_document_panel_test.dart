import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/mark/mark_receipt_panel.dart';

void main() {
  testWidgets(
    'collective receipt requires explicit save and opens confirmed document',
    (tester) async {
      bool saved = false;
      int calls = 0;
      String? opened;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: MarkReceiptPanel(
              inspect: () async => {
                'items': [
                  {
                    'capture_id': 'file-1',
                    'kind': 'file',
                    'filename': 'institution.txt',
                    'can_save_space_document': !saved,
                    if (saved) 'space_document_id': 'owner-doc',
                  },
                ],
                'journeys': [],
              },
              onAttach: (_, _) async => fail('No personal destination'),
              onSaveSpaceDocument: (capture) async {
                expect(capture, 'file-1');
                calls++;
                saved = true;
              },
              onOpenSpaceDocument: (id) => opened = id,
              onOpenJourney: (_) => fail('No Journey'),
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
      expect(find.text('Voir le document de cet Espace'), findsNothing);
      await tester.tap(
        find.text('Conserver dans les documents confidentiels de cet Espace'),
      );
      await tester.pumpAndSettle();
      expect(calls, 1);
      expect(
        find.text('Conserver dans les documents confidentiels de cet Espace'),
        findsNothing,
      );
      await tester.tap(find.text('Voir le document de cet Espace'));
      expect(opened, 'owner-doc');
    },
  );
  testWidgets(
    'collective applicant file explicitly attached before owner navigation',
    (tester) async {
      bool saved = false;
      String? opened;
      int count = 0;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: MarkReceiptPanel(
              inspect: () async => {
                'items': [
                  {
                    'capture_id': 'file-1',
                    'kind': 'file',
                    'filename': 'institution.txt',
                    'can_attach': !saved,
                    if (saved) 'space_journey_id': 'journey-1',
                    if (saved) 'space_journey_label': 'Demande collective',
                  },
                ],
                'journeys': [
                  {'id': 'journey-1', 'label': 'Demande collective'},
                ],
              },
              onAttach: (capture, journey) async {
                expect(capture, 'file-1');
                expect(journey, 'journey-1');
                count++;
                saved = true;
              },
              onOpenJourney: (id) => opened = id,
              onOpenDiscovery: (_, _) {},
              onOpenFile: (_) async {},
              onReuseText: (_) {},
              onDismiss: () {},
            ),
          ),
        ),
      );
      await tester.tap(find.text('Consulter et continuer'));
      await tester.pumpAndSettle();
      expect(count, 0);
      expect(find.text('Document ajouté : Demande collective'), findsNothing);
      await tester.tap(find.byType(DropdownButton<String>));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Demande collective').last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Ajouter à cette démarche'));
      await tester.pumpAndSettle();
      expect(count, 1);
      await tester.tap(find.text('Document ajouté : Demande collective'));
      expect(opened, 'journey-1');
    },
  );
}
