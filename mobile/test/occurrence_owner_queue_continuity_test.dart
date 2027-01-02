import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/occurrence/occurrence_owner_depth_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'dio_testing.dart';
import 'fakes.dart';

const session = AuthSession(
  accessToken: 'access',
  refreshToken: 'refresh',
  profileId: 'profile',
);

MockResponse response(Object payload, [int status = 200]) =>
    MockResponse(jsonEncode(payload), status);

MockResponse envelope(
  String id, {
  bool manage = true,
  String profile = 'profile',
}) => response({
  'data': {
    'identity': {'kind': 'occurrence', 'id': id},
    'context': {
      'occurrence': {'id': id},
      'actor_space_id': null,
      'viewer_profile_id': profile,
    },
    'surface': 'day_of',
    'depths': [
      {
        'kind': 'operator_queue',
        'label': 'Gérer les files',
        'can_manage': manage,
        'read_path': '/api/v1/operations/occurrences/$id/queues/',
      },
    ],
  },
});

Map<String, dynamic> queue(String id) => {
  'id': 'queue-$id',
  'occurrence_id': id,
  'label': 'File $id',
  'status': 'open',
};
Map<String, dynamic> entry(String status) => {
  'id': 'entry-1',
  'queue_id': 'queue-old',
  'status': status,
  'sequence': 4,
};

AppRuntime runtimeFor(
  MemoryTokenStore tokens,
  MockClient transport,
  WidgetTester tester,
) {
  final api = MakoloApiClient(
    baseUri: Uri.parse('https://makolo.invalid/'),
    tokenStore: tokens,
    dio: transport.dio,
  );
  addTearDown(api.close);
  return AppRuntime(
    tokens: tokens,
    session: session,
    recovery: SessionRecoveryController(),
    api: api,
  );
}

Widget app(AppRuntime runtime, [String id = 'old']) => MaterialApp(
  home: OccurrenceOwnerDepthScreen(
    runtime: runtime,
    occurrenceId: id,
    kind: 'operator_queue',
  ),
);

Future<void> confirm(WidgetTester tester, String label) async {
  await tester.ensureVisible(find.text(label));
  await tester.tap(find.text(label));
  await tester.pumpAndSettle();
  await tester.tap(find.widgetWithText(FilledButton, 'Confirmer'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'Mes étapes displays owner-established steps instead of raw rows',
    (tester) async {
      final runtime = runtimeFor(
        MemoryTokenStore(session: session),
        MockClient((request) async {
          if (request.url.path.endsWith('/experience/day-of/')) {
            final data =
                jsonDecode(envelope('old').body) as Map<String, dynamic>;
            data['data']['depths'] = [
              {
                'kind': 'my_checkpoints',
                'label': 'Mes étapes',
                'read_path':
                    '/api/v1/operations/occurrences/old/checkpoints/me/',
                'can_manage': false,
              },
            ];
            return response(data);
          }
          if (request.url.path.endsWith('/checkpoints/me/')) {
            return response([
              {
                'checkpoint': {
                  'id': 'checkpoint-internal',
                  'key': 'internal-key',
                  'label': 'Accueil',
                  'description': 'Présentez votre accès',
                  'position': 1,
                  'required': true,
                  'status': 'open',
                  'active': true,
                },
                'completed': false,
                'next': true,
                'blocked_reason': '',
                'observed_at': null,
              },
            ]);
          }
          throw StateError('Unexpected path');
        }),
        tester,
      );
      await tester.pumpWidget(
        MaterialApp(
          home: OccurrenceOwnerDepthScreen(
            runtime: runtime,
            occurrenceId: 'old',
            kind: 'my_checkpoints',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Accueil'), findsOneWidget);
      expect(find.text('Prochaine étape'), findsOneWidget);
      expect(find.text('Obligatoire'), findsOneWidget);
      expect(find.text('Présentez votre accès'), findsOneWidget);
      expect(find.textContaining('internal-key'), findsNothing);
      expect(find.textContaining('checkpoint-internal'), findsNothing);
      expect(find.textContaining('completed'), findsNothing);
      expect(find.textContaining('blocked reason'), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );
  testWidgets('reçu 200 mal corrélé ne vaut pas confirmation', (tester) async {
    final tokens = MemoryTokenStore(session: session);
    final runtime = runtimeFor(
      tokens,
      MockClient((request) async {
        if (request.url.path.endsWith('/experience/day-of/')) {
          return envelope('old');
        }
        if (request.url.path.endsWith('/occurrences/old/queues/')) {
          return response([queue('old')]);
        }
        if (request.url.path.endsWith('/call/')) {
          return response({...entry('called'), 'queue_id': 'other'});
        }
        throw StateError('Unexpected path');
      }),
      tester,
    );
    await tester.pumpWidget(app(runtime));
    await tester.pumpAndSettle();
    await confirm(tester, 'Appeler la suite');
    expect(find.text('Personne appelée.'), findsNothing);
    expect(
      find.text('Action non confirmée. Actualisez avant de réessayer.'),
      findsOneWidget,
    );
  });

  testWidgets(
    'participant quitte son entrée exacte et retrouve la décision annulée',
    (tester) async {
      var state = 'waiting';
      var writes = 0;
      final runtime = runtimeFor(
        MemoryTokenStore(session: session),
        MockClient((request) async {
          if (request.url.path.endsWith('/experience/day-of/')) {
            final data =
                jsonDecode(envelope('old').body) as Map<String, dynamic>;
            data['data']['sections'] = {
              'participant': {
                'queue': [
                  {
                    'id': 'entry-1',
                    'queue_id': 'queue-old',
                    'label': 'Orientation',
                  },
                  {
                    'id': 'another-entry',
                    'queue_id': 'queue-old',
                    'label': 'Autre entrée',
                  },
                ],
              },
            };
            data['data']['depths'] = [
              {
                'kind': 'my_queue',
                'label': 'Ma file',
                'read_path': '/api/v1/operations/occurrences/old/queues/me/',
                'can_manage': false,
              },
            ];
            return response(data);
          }
          if (request.url.path.endsWith('/queues/me/')) {
            return response([
              {
                ...entry(state),
                'beneficiary': {'type': 'profile', 'id': 'profile'},
              },
            ]);
          }
          if (request.url.path.endsWith('/queue-entries/entry-1/me/cancel/')) {
            writes++;
            state = 'cancelled';
            return response({
              ...entry(state),
              'beneficiary': {'type': 'profile', 'id': 'profile'},
            });
          }
          throw StateError('Unexpected path');
        }),
        tester,
      );
      await tester.pumpWidget(
        MaterialApp(
          home: OccurrenceOwnerDepthScreen(
            runtime: runtime,
            occurrenceId: 'old',
            kind: 'my_queue',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Orientation'), findsOneWidget);
      expect(find.text('En attente'), findsOneWidget);
      expect(find.textContaining('entry-1'), findsNothing);
      expect(find.textContaining('queue-old'), findsNothing);
      expect(find.textContaining('beneficiary'), findsNothing);
      expect(find.text('Autre entrée'), findsNothing);
      await confirm(tester, 'Quitter la file');
      expect(writes, 1);
      expect(find.text('Vous avez quitté la file.'), findsOneWidget);
      expect(find.text('Quitter la file'), findsNothing);
    },
  );

  testWidgets(
    'opérateur appelle puis termine le service depuis la vraie profondeur de file',
    (tester) async {
      var state = 'waiting';
      final writes = <String>[];
      final tokens = MemoryTokenStore(session: session);
      final runtime = runtimeFor(
        tokens,
        MockClient((request) async {
          final path = request.url.path;
          if (path.endsWith('/experience/day-of/')) return envelope('old');
          if (path.endsWith('/occurrences/old/queues/')) {
            return response([queue('old')]);
          }
          if (path.endsWith('/queues/queue-old/entries/')) {
            return response(state == 'served' ? [] : [entry(state)]);
          }
          if (path.endsWith('/queues/queue-old/call/')) {
            writes.add(path);
            state = 'called';
            return response(entry(state));
          }
          if (path.endsWith('/queue-entries/entry-1/serve/')) {
            writes.add(path);
            state = 'served';
            return response(entry(state));
          }
          throw StateError('Unexpected path: $path');
        }),
        tester,
      );
      await tester.pumpWidget(app(runtime));
      await tester.pumpAndSettle();
      await tester.ensureVisible(
        find.text('Voir les personnes dans cette file'),
      );
      await tester.tap(find.text('Voir les personnes dans cette file'));
      await tester.pumpAndSettle();
      expect(find.text('N° 4 · En attente'), findsOneWidget);
      expect(find.text('Servi'), findsNothing);
      await confirm(tester, 'Appeler la suite');
      expect(find.text('N° 4 · Appelé'), findsOneWidget);
      expect(find.text('Personne appelée.'), findsOneWidget);
      await confirm(tester, 'Servi');
      expect(find.text('Aucune entrée active.'), findsOneWidget);
      expect(find.text('Service terminé.'), findsOneWidget);
      expect(writes, [
        '/api/v1/operations/queues/queue-old/call/',
        '/api/v1/operations/queue-entries/entry-1/serve/',
      ]);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('appel sans personne ne simule pas un appel réussi', (
    tester,
  ) async {
    final tokens = MemoryTokenStore(session: session);
    final runtime = runtimeFor(
      tokens,
      MockClient((request) async {
        if (request.url.path.endsWith('/experience/day-of/')) {
          return envelope('old');
        }
        if (request.url.path.endsWith('/occurrences/old/queues/')) {
          return response([queue('old')]);
        }
        if (request.url.path.endsWith('/call/')) {
          return const MockResponse('', 204);
        }
        throw StateError('Unexpected path');
      }),
      tester,
    );
    await tester.pumpWidget(app(runtime));
    await tester.pumpAndSettle();
    await confirm(tester, 'Appeler la suite');
    expect(find.text('Aucune personne à appeler.'), findsOneWidget);
    expect(find.text('Personne appelée.'), findsNothing);
  });

  testWidgets(
    'changement occurrence pendant la revalidation bloque une mutation obsolète',
    (tester) async {
      final delayed = Completer<MockResponse>();
      var reads = 0;
      var posts = 0;
      final runtime = runtimeFor(
        MemoryTokenStore(session: session),
        MockClient((request) async {
          final path = request.url.path;
          if (request.method == 'POST') {
            posts++;
            return response(entry('called'));
          }
          if (path.contains('/old/') && path.endsWith('/experience/day-of/')) {
            if (++reads == 2) return delayed.future;
            return envelope('old');
          }
          if (path.contains('/new/') && path.endsWith('/experience/day-of/')) {
            return envelope('new');
          }
          if (path.endsWith('/queues/')) {
            return response([queue(path.contains('/old/') ? 'old' : 'new')]);
          }
          throw StateError('Unexpected path');
        }),
        tester,
      );
      await tester.pumpWidget(app(runtime));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Appeler la suite'));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(FilledButton, 'Confirmer'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 200));
      expect(reads, 2);
      await tester.pumpWidget(app(runtime, 'new'));
      await tester.pump();
      delayed.complete(envelope('old'));
      await tester.pumpAndSettle();
      expect(posts, 0);
      expect(find.text('File new'), findsOneWidget);
      expect(find.text('Personne appelée.'), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'mandat retiré avant confirmation interdit le POST et ne révèle pas une nouvelle file',
    (tester) async {
      var reads = 0;
      var posts = 0;
      final runtime = runtimeFor(
        MemoryTokenStore(session: session),
        MockClient((request) async {
          if (request.method == 'POST') {
            posts++;
            return response(entry('called'));
          }
          if (request.url.path.endsWith('/experience/day-of/')) {
            return envelope('old', manage: ++reads == 1);
          }
          if (request.url.path.endsWith('/queues/')) {
            return response([queue('old')]);
          }
          throw StateError('Unexpected path');
        }),
        tester,
      );
      await tester.pumpWidget(app(runtime));
      await tester.pumpAndSettle();
      await confirm(tester, 'Appeler la suite');
      expect(posts, 0);
      expect(find.text('Appeler la suite'), findsNothing);
      expect(find.text('Personne appelée.'), findsNothing);
      expect(
        find.text('Action non confirmée. Actualisez avant de réessayer.'),
        findsOneWidget,
      );
    },
  );

  testWidgets(
    'nouveau Profile pendant la vérification ne reçoit pas l’action de l’ancien',
    (tester) async {
      final tokens = MemoryTokenStore(session: session);
      var reads = 0;
      var posts = 0;
      final runtime = runtimeFor(
        tokens,
        MockClient((request) async {
          if (request.method == 'POST') {
            posts++;
            return response(entry('called'));
          }
          if (request.url.path.endsWith('/experience/day-of/')) {
            if (++reads == 2) {
              await tokens.writeSession(
                const AuthSession(
                  accessToken: 'other',
                  refreshToken: 'other',
                  profileId: 'other-profile',
                ),
              );
            }
            return envelope('old');
          }
          if (request.url.path.endsWith('/queues/')) {
            return response([queue('old')]);
          }
          throw StateError('Unexpected path');
        }),
        tester,
      );
      await tester.pumpWidget(app(runtime));
      await tester.pumpAndSettle();
      await confirm(tester, 'Appeler la suite');
      expect(posts, 0);
      expect(find.text('Personne appelée.'), findsNothing);
      expect(find.text('File old'), findsNothing);
    },
  );
}
