import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/me/me_passport_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

class _PassportApi implements MakoloApiClient {
  _PassportApi({this.many = false});
  final bool many;
  int reads = 0;

  @override
  Uri get baseUri => Uri.parse('https://makolo.invalid/');

  @override
  Future<ApiResponse> get(
    String path, {
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
  }) async {
    reads++;
    return ApiResponse(
      200,
      jsonEncode({
        'meta': {
          'projection': 'personal.me.passport',
          'scope': 'personal',
          'schema_version': 1,
          'generated_at': '2026-11-03T09:00:00Z',
        },
        'data': {
          'variant': 'complete',
          'identity': {
            'name': 'Amina Exemple',
            'profession': 'Ingénieure',
            'headline': 'Ingénieure',
            'location': 'Kinshasa, CD',
            'avatar_url': '',
            'links': [],
          },
          'private_details': {
            'first_name': 'Amina',
            'country': 'CD',
            'city': 'Kinshasa',
          },
          'declared': {'interests': [], 'open_to': []},
          'activities': [
            if (many) ...[
              for (var i = 0; i < 8; i++)
                {'id': 'activity-$i', 'title': 'Activité $i'},
              {'id': 'same-1', 'title': 'Homonyme'},
              {'id': 'same-2', 'title': 'Homonyme'},
              {'id': 'private', 'title': 'Activité privée'},
            ],
          ],
          'experiences': [],
          'established': {'proofs': []},
          'issued': {'credentials': []},
          'collectives': {},
          'topic_options': [],
          'composition': {
            'schema_version': 1,
            'public_identity': {
              'name': 'Amina Exemple',
              'profession': 'Ingénieure',
              'headline': 'Ingénieure',
              'location': 'Kinshasa, CD',
              'avatar_url': '',
              'links': [],
              'presentation_details': {
                'username': 'amina',
                'first_name': 'Amina',
                'city': 'Kinshasa',
                'country': 'CD',
              },
            },
            'public_ids': {
              'interests': [],
              'open_to': [],
              'activities': [
                if (many) ...[
                  for (var i = 0; i < 8; i++) 'activity-$i',
                  'same-1',
                  'same-2',
                ],
              ],
              'experiences': [],
              'proofs': [],
              'credentials': [],
            },
          },
        },
      }),
      const {},
    );
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

void main() {
  testWidgets(
    'custom exclusions remove duplicated professional and location facts',
    (tester) async {
      final api = _PassportApi();
      await tester.pumpWidget(MaterialApp(home: MePassportScreen(api: api)));
      await tester.pumpAndSettle();
      expect(find.text('Ingénieure'), findsOneWidget);
      expect(api.reads, 1);

      await tester.tap(find.text('Personnalisé'));
      await tester.pumpAndSettle();
      expect(find.text('Ingénieure'), findsOneWidget);
      await tester.tap(find.text('Profession').first);
      await tester.pumpAndSettle();
      expect(find.text('Ingénieure'), findsNothing);

      await tester.tap(find.text('Localisation').first);
      await tester.pumpAndSettle();
      expect(find.text('Kinshasa, CD'), findsNothing);
      expect(find.text('Kinshasa'), findsNothing);
      expect(find.text('CD'), findsNothing);
      expect(find.text('Amina Exemple'), findsOneWidget);
      expect(api.reads, 1);
    },
  );
  testWidgets(
    'custom personal selection filters exact owner IDs without losing exclusions',
    (tester) async {
      final api = _PassportApi(many: true);
      await tester.pumpWidget(MaterialApp(home: MePassportScreen(api: api)));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Personnalisé'));
      await tester.pumpAndSettle();
      final group = find.byKey(const ValueKey('passport-selection-activities'));
      final heading = find.descendant(
        of: group,
        matching: find.text('Activités'),
      );
      await tester.ensureVisible(heading);
      expect(
        find.descendant(
          of: group,
          matching: find.text('10 sur 10 proposés inclus'),
        ),
        findsOneWidget,
      );
      expect(
        find.byKey(const ValueKey('passport-selection-query-activities')),
        findsNothing,
      );
      await tester.tap(heading);
      await tester.pumpAndSettle();
      final query = find.byKey(
        const ValueKey('passport-selection-query-activities'),
      );
      await tester.ensureVisible(query);
      await tester.enterText(query, 'Homonyme');
      await tester.pumpAndSettle();
      final first = find.byKey(
        const ValueKey('passport-choice-activities-same-1'),
      );
      final second = find.byKey(
        const ValueKey('passport-choice-activities-same-2'),
      );
      await tester.ensureVisible(first);
      expect(first, findsOneWidget);
      expect(second, findsOneWidget);
      await tester.tap(first);
      await tester.pumpAndSettle();
      expect(tester.widget<CheckboxListTile>(first).value, isFalse);
      expect(tester.widget<CheckboxListTile>(second).value, isTrue);
      FocusManager.instance.primaryFocus?.unfocus();
      await tester.pumpAndSettle();
      await tester.ensureVisible(heading);
      await tester.pumpAndSettle();
      expect(heading.hitTestable(), findsOneWidget);
      await tester.tap(heading);
      await tester.pumpAndSettle();
      expect(
        find.descendant(
          of: group,
          matching: find.text('9 sur 10 proposés inclus'),
        ),
        findsOneWidget,
      );
      await tester.ensureVisible(heading);
      await tester.pumpAndSettle();
      expect(heading.hitTestable(), findsOneWidget);
      await tester.tap(heading);
      await tester.pumpAndSettle();
      await tester.ensureVisible(first);
      expect(tester.widget<CheckboxListTile>(first).value, isFalse);
      await tester.ensureVisible(query);
      await tester.enterText(query, 'privée');
      await tester.pumpAndSettle();
      expect(
        find.byKey(const ValueKey('passport-choice-activities-private')),
        findsNothing,
      );
      expect(
        find.text('Aucun élément correspondant dans cette rubrique.'),
        findsOneWidget,
      );
      await tester.enterText(query, 'Activité 7');
      await tester.pumpAndSettle();
      expect(
        find.byKey(const ValueKey('passport-choice-activities-activity-7')),
        findsOneWidget,
      );
      expect(api.reads, 1);
    },
  );
}
