import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/me/space_loyalty_memberships_screen.dart';
import 'package:makolo_mobile/network/api_error.dart';

Map<String, dynamic> page(String id, String? next) => {
  'results': [
    {
      'id': id,
      'member_name': 'Membre $id',
      'plan_name': 'Formule',
      'status': 'pending',
      'requested_at': '2026-12-30T12:00:00Z',
    },
  ],
  'next_cursor': next,
};

Widget screen(
  Future<Map<String, dynamic>> Function(String?) read, {
  ValueNotifier<bool>? actor,
}) => MaterialApp(
  home: SpaceLoyaltyMembershipsScreen(
    onRead: read,
    actorChanges: actor,
    actorIsCurrent: actor == null ? null : () => actor.value,
  ),
);

void main() {
  testWidgets('reads only requested pages and preserves known rows', (
    tester,
  ) async {
    final calls = <String?>[];
    await tester.pumpWidget(
      screen((cursor) async {
        calls.add(cursor);
        return cursor == null ? page('A', 'next') : page('B', null);
      }),
    );
    await tester.pumpAndSettle();
    expect(calls, [null]);
    expect(find.text('Membre A'), findsOneWidget);
    expect(find.text('Membre B'), findsNothing);
    await tester.tap(find.text('Voir la suite'));
    await tester.pumpAndSettle();
    expect(calls, [null, 'next']);
    expect(find.text('Membre A'), findsOneWidget);
    expect(find.text('Membre B'), findsOneWidget);
    expect(find.text('Voir la suite'), findsNothing);
  });

  testWidgets('initial failure is not an empty list and can be retried', (
    tester,
  ) async {
    var calls = 0;
    await tester.pumpWidget(
      screen((cursor) async {
        if (calls++ == 0) {
          throw const MakoloApiError(
            statusCode: 503,
            code: 'unavailable',
            message: '',
          );
        }
        return {'results': [], 'next_cursor': null};
      }),
    );
    await tester.pumpAndSettle();
    expect(find.text('Aucune adhésion dans ce programme.'), findsNothing);
    await tester.tap(find.text('Reprendre'));
    await tester.pumpAndSettle();
    expect(find.text('Aucune adhésion dans ce programme.'), findsOneWidget);
  });

  testWidgets('owner denial clears known rows on next page', (tester) async {
    await tester.pumpWidget(
      screen((cursor) async {
        if (cursor != null) {
          throw const MakoloApiError(
            statusCode: 404,
            code: 'not_found',
            message: '',
          );
        }
        return page('A', 'next');
      }),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Voir la suite'));
    await tester.pumpAndSettle();
    expect(find.text('Membre A'), findsNothing);
    expect(
      find.text('Ces adhésions ne sont plus accessibles.'),
      findsOneWidget,
    );
  });

  testWidgets('actor change clears rows and rejects late owner page', (
    tester,
  ) async {
    final actor = ValueNotifier(true);
    final pending = Completer<Map<String, dynamic>>();
    await tester.pumpWidget(
      screen((cursor) async {
        return cursor == null ? page('A', 'next') : pending.future;
      }, actor: actor),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Voir la suite'));
    await tester.pump();
    actor.value = false;
    pending.complete(page('B', null));
    await tester.pumpAndSettle();
    expect(find.text('Membre A'), findsNothing);
    expect(find.text('Membre B'), findsNothing);
    expect(
      find.text('Ces adhésions ne sont plus accessibles.'),
      findsOneWidget,
    );
    await tester.pumpWidget(const SizedBox.shrink());
    actor.dispose();
  });
}
