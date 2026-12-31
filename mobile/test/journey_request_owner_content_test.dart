import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/journey/journey_request_owner_content.dart';

void main() {
  testWidgets(
    'common journey request content presents scoped read-only facts',
    (tester) async {
      final decisions = <String>[];
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SingleChildScrollView(
              child: JourneyRequestOwnerContent(
                title: 'Activité synthétique',
                scopeLabel: 'Espace synthétique',
                statusLabel: 'En attente',
                canDecide: false,
                onDecision: decisions.add,
                purposeLabel: 'Demande synthétique',
                message: 'Message autorisé',
              ),
            ),
          ),
        ),
      );
      expect(find.text('Espace synthétique'), findsOneWidget);
      expect(find.text('Activité synthétique'), findsOneWidget);
      expect(find.text('Approuver'), findsNothing);
      expect(find.text('Refuser'), findsNothing);
      expect(find.textContaining('Bénéficiaire :'), findsNothing);
      expect(decisions, isEmpty);
    },
  );

  testWidgets('common content emits intent without inventing an owner result', (
    tester,
  ) async {
    final decisions = <String>[];
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SingleChildScrollView(
            child: JourneyRequestOwnerContent(
              title: 'Activité synthétique',
              statusLabel: 'En attente',
              canDecide: true,
              onDecision: decisions.add,
              requesterName: 'Profil synthétique',
            ),
          ),
        ),
      ),
    );
    expect(find.text('Demandeur : Profil synthétique'), findsOneWidget);
    await tester.ensureVisible(find.text('Approuver'));
    await tester.tap(find.text('Approuver'));
    expect(decisions, ['approve']);
    expect(find.text('Décision confirmée.'), findsNothing);
  });
}
