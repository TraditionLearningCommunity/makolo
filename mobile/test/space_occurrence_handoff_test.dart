import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:makolo_mobile/features/space/space_work_owner_actions.dart';

void main() {
  testWidgets('date preparation opens only an exact owner and Space handoff', (
    tester,
  ) async {
    Map<String, dynamic> handoff(String url, String id) => {
      'channel': 'api',
      'intent': 'prepare_occurrences',
      'url': url,
      'owner': {'kind': 'activity', 'id': id},
    };
    const path =
        '/api/v1/organizations/workspaces/atelier/work/activities/id/occurrences/';
    final router = GoRouter(
      routes: [
        GoRoute(
          path: '/',
          builder: (_, _) => Scaffold(
            body: SpaceWorkOwnerActions(
              slug: 'atelier',
              sourceKind: 'activity',
              sourceId: 'id',
              archetype: 'generic',
              handoffs: [
                handoff(path.replaceFirst('atelier', 'ailleurs'), 'id'),
                handoff(path.replaceFirst('/id/', '/foreign/'), 'foreign'),
                handoff('https://other.invalid$path', 'id'),
                handoff(path, 'id'),
                handoff(path, 'id'),
              ],
            ),
          ),
        ),
        GoRoute(
          path: '/space/atelier/work/activities/id/occurrences',
          builder: (_, _) => const Scaffold(body: Text('Dates owner')),
        ),
      ],
    );
    await tester.pumpWidget(MaterialApp.router(routerConfig: router));
    expect(find.text('Préparer les dates'), findsOneWidget);
    await tester.tap(find.text('Préparer les dates'));
    await tester.pumpAndSettle();
    expect(find.text('Dates owner'), findsOneWidget);
  });
}
