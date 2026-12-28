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
}
