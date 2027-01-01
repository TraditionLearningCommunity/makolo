import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/me/me_follows_screen.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/me/me_selector.dart';
import 'package:makolo_mobile/navigation/destination.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/repositories/personal_repository.dart';

import 'support/presentation_harness.dart';

class _FollowApi implements MakoloApiClient {
  Completer<ApiResponse>? pending;
  String? path;
  String? expectedProfile;
  bool fail = false;
  int deletes = 0;
  ApiResponse? page;
  String? expectedReadProfile;

  @override
  Future<ApiResponse> get(
    String path, {
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
  }) async {
    expectedReadProfile = expectedProfileId;
    return page ?? (throw StateError('No page fixture'));
  }

  @override
  Uri get baseUri => Uri.parse('https://makolo.test/');

  @override
  Future<ApiResponse> delete(
    String path, {
    Map<String, dynamic>? body,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
  }) async {
    deletes++;
    this.path = path;
    expectedProfile = expectedProfileId;
    if (fail) throw StateError('network failure');
    final wait = pending;
    if (wait != null) return await wait.future;
    return const ApiResponse(200, '{"followed":false}', {});
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

Map<String, dynamic> _collection(List<Map<String, dynamic>> rows) => {
  'count': rows.length,
  'items': rows,
  'has_more': false,
  'next_offset': rows.length,
};

Map<String, dynamic> _row(
  String kind,
  String relation, {
  bool? subjectPublic,
  required String title,
}) => {
  'id': relation,
  'subject_visible': ?subjectPublic,
  kind: {
    'id': 'subject-$relation',
    if (kind == 'profile') 'display_name': title,
    if (kind == 'space') 'name': title,
    if (kind == 'space') 'slug': 'slug-$relation',
  },
  'followed_at': '2026-12-31T12:00:00Z',
};

Map<String, dynamic> _root(
  String profile, {
  List<Map<String, dynamic>> people = const [],
  List<Map<String, dynamic>> spaces = const [],
}) => {
  'actor': {'type': 'profile', 'id': profile},
  'identity': {'kind': 'profile', 'id': profile, 'display_name': 'Viewer'},
  'considerations': {
    'followed_profiles': _collection(people),
    'followed_spaces': _collection(spaces),
  },
};

Future<PersonalRepository> _seed(
  MakoloDatabase db,
  String profile,
  Map<String, dynamic> root,
) async {
  final personal = PersonalRepository(ProfileStore(db, profile));
  await personal.store.putProjection(
    kind: 'personal.me',
    schemaVersion: 1,
    payload: root,
  );
  return personal;
}

Widget _screen(
  PersonalRepository personal,
  _FollowApi api,
  void Function(StructuredDestination) onOpen,
) => MaterialApp(
  theme: buildMakoloLightTheme(),
  home: MeFollowsScreen(
    personal: personal,
    api: api,
    onOpenDestination: (destination) {
      onOpen(destination);
      return true;
    },
  ),
);

void main() {
  test(
    'selector requires fresh disclosure marker and preserves relation id',
    () {
      final data = _root(
        'viewer',
        people: [
          _row('profile', 'legacy', title: 'Old private name'),
          _row(
            'profile',
            'hidden',
            title: 'Withdrawn name',
            subjectPublic: false,
          ),
        ],
        spaces: [
          _row('space', 'public', title: 'Public Space', subjectPublic: true),
        ],
      );
      final now = DateTime.utc(2027, 1, 1);
      final selection = const MeSelector().select(
        projection: StoredProjection(
          kind: 'personal.me',
          schemaVersion: 1,
          payload: data,
          receivedAt: now,
          sourceGeneratedAt: now,
        ),
        now: now,
      );
      final entries = selection.territories
          .firstWhere(
            (territory) => territory.presentation.key == 'considerations',
          )
          .items;
      final byRelation = {
        for (final item in entries) item.followRelationId: item,
      };
      for (final id in ['legacy', 'hidden']) {
        expect(byRelation[id]?.title, 'Personne suivie');
        expect(byRelation[id]?.canOpen, isFalse);
        expect(byRelation[id]?.destination.id, id);
        expect(byRelation[id]?.destination.link, isNull);
      }
      expect(byRelation['public']?.title, 'Public Space');
      expect(byRelation['public']?.canOpen, isTrue);
    },
  );

  test(
    'continuation duplicate uses fresh hidden subject and remains scoped',
    () async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final root = _root(
        'viewer',
        people: [
          _row(
            'profile',
            'relation',
            title: 'Previously visible',
            subjectPublic: true,
          ),
        ],
      );
      final first = (root['considerations'] as Map)['followed_profiles'] as Map;
      first['has_more'] = true;
      first['count'] = 2;
      final personal = await _seed(db, 'viewer', root);
      final current = (await personal.store.readProjection('personal.me'))!;
      final api = _FollowApi()
        ..page = ApiResponse(
          200,
          jsonEncode({
            'meta': {'projection': 'personal.me.preview', 'schema_version': 1},
            'data': {
              'actor': {'type': 'profile', 'id': 'viewer'},
              'territory': 'considerations',
              'family': 'followed_profiles',
              'offset': 1,
              'collection': {
                'count': 2,
                'has_more': false,
                'next_offset': 3,
                'items': [
                  {'id': 'relation', 'subject_visible': false, 'profile': null},
                  _row(
                    'profile',
                    'second',
                    title: 'Second public',
                    subjectPublic: true,
                  ),
                ],
              },
            },
          }),
          {},
        );
      await personal.loadMoreMe(
        api: api,
        current: current,
        territory: 'considerations',
        family: 'followed_profiles',
      );
      expect(api.expectedReadProfile, 'viewer');
      final updated = (await personal.store.readProjection('personal.me'))!
          .payload;
      final rows =
          ((updated['considerations'] as Map)['followed_profiles']
                  as Map)['items']
              as List;
      expect(rows.map((r) => r['id']), ['relation', 'second']);
      expect(rows.first['subject_visible'], isFalse);
      expect(rows.first['profile'], isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'legacy and private row can be withdrawn without opening subject',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final personal = await _seed(
        db,
        'viewer',
        _root(
          'viewer',
          people: [_row('profile', 'legacy', title: 'Old private name')],
          spaces: [
            _row(
              'space',
              'space-private',
              title: 'Old private Space',
              subjectPublic: false,
            ),
          ],
        ),
      );
      final api = _FollowApi();
      StructuredDestination? opened;
      await tester.pumpWidget(_screen(personal, api, (d) => opened = d));
      await tester.pumpAndSettle();
      expect(find.text('Old private name'), findsNothing);
      expect(find.text('Old private Space'), findsNothing);
      await tester.tap(find.text('Personne suivie'));
      expect(opened, isNull);
      final row = find.byKey(const ValueKey('follow-profile:legacy'));
      await tester.tap(
        find.descendant(of: row, matching: find.byTooltip('Ne plus suivre')),
      );
      await tester.pumpAndSettle();
      expect(api.path, 'api/v1/organizations/follows/owned/profile/legacy/');
      expect(api.expectedProfile, 'viewer');
      expect(find.text('Personne suivie'), findsNothing);
      expect(find.text('Espace suivi'), findsOneWidget);
      final payload = (await personal.store.readProjection('personal.me'))!
          .payload;
      final collection =
          (payload['considerations'] as Map)['followed_profiles'] as Map;
      expect(collection['items'], isEmpty);
      expect(collection['count'], 0);
      expect(collection['next_offset'], 0);
      await tester.tap(find.byTooltip('Ne plus suivre'));
      await tester.pumpAndSettle();
      expect(
        api.path,
        'api/v1/organizations/follows/owned/space/space-private/',
      );
      expect(api.deletes, 2);
      expect(find.text('Espace suivi'), findsNothing);
      final revised = (await personal.store.readProjection('personal.me'))!
          .payload;
      final spaces =
          (revised['considerations'] as Map)['followed_spaces'] as Map;
      expect(spaces['items'], isEmpty);
      expect(spaces['count'], 0);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'uncertain removal retains row and explicit retry',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final personal = await _seed(
        db,
        'viewer',
        _root(
          'viewer',
          people: [
            _row(
              'profile',
              'hidden',
              title: 'Old private name',
              subjectPublic: false,
            ),
          ],
        ),
      );
      final api = _FollowApi()..fail = true;
      await tester.pumpWidget(_screen(personal, api, (_) {}));
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('Ne plus suivre'));
      await tester.pumpAndSettle();
      expect(find.text('Personne suivie'), findsOneWidget);
      expect(api.deletes, 1);
      api.fail = false;
      await tester.tap(find.byTooltip('Ne plus suivre'));
      await tester.pumpAndSettle();
      expect(api.deletes, 2);
      expect(find.text('Personne suivie'), findsNothing);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'late confirmation from previous account cannot change new account',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final alice = await _seed(
        db,
        'alice',
        _root(
          'alice',
          people: [
            _row(
              'profile',
              'alice-relation',
              title: 'Alice public follow',
              subjectPublic: true,
            ),
          ],
        ),
      );
      final bob = await _seed(
        db,
        'bob',
        _root(
          'bob',
          people: [
            _row(
              'profile',
              'bob-relation',
              title: 'Bob public follow',
              subjectPublic: true,
            ),
          ],
        ),
      );
      final api = _FollowApi()..pending = Completer<ApiResponse>();
      await tester.pumpWidget(_screen(alice, api, (_) {}));
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('Ne plus suivre'));
      await tester.pump();
      expect(api.expectedProfile, 'alice');
      await tester.pumpWidget(_screen(bob, api, (_) {}));
      await tester.pump();
      api.pending!.complete(const ApiResponse(200, '{"followed":false}', {}));
      await tester.pumpAndSettle();
      expect(find.text('Alice public follow'), findsNothing);
      expect(find.text('Bob public follow'), findsOneWidget);
      final root = (await bob.store.readProjection('personal.me'))!.payload;
      expect(
        ((root['considerations'] as Map)['followed_profiles'] as Map)['count'],
        1,
      );
      expect(find.text('Suivi retiré.'), findsNothing);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'mismatched collective actor cache cannot show or withdraw personal relations',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final root = _root(
        'viewer',
        people: [
          _row(
            'profile',
            'foreign-relation',
            title: 'Foreign name',
            subjectPublic: true,
          ),
        ],
      );
      root['actor'] = {'type': 'space', 'id': 'foreign-space'};
      final personal = await _seed(db, 'viewer', root);
      final api = _FollowApi();
      await tester.pumpWidget(_screen(personal, api, (_) {}));
      await tester.pumpAndSettle();
      expect(find.text('Foreign name'), findsNothing);
      expect(find.byTooltip('Ne plus suivre'), findsNothing);
      expect(find.text('Ces suivis ne sont plus accessibles.'), findsOneWidget);
      expect(api.deletes, 0);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'fresh private projection removes former public identity and destination',
    (tester) async {
      final db = MakoloDatabase.memory();
      addTearDown(db.close);
      final personal = await _seed(
        db,
        'viewer',
        _root(
          'viewer',
          people: [
            _row(
              'profile',
              'relation',
              title: 'Public before withdrawal',
              subjectPublic: true,
            ),
          ],
        ),
      );
      final api = _FollowApi();
      StructuredDestination? opened;
      await tester.pumpWidget(_screen(personal, api, (d) => opened = d));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Public before withdrawal'));
      expect(opened?.id, 'subject-relation');
      opened = null;
      await personal.store.putProjection(
        kind: 'personal.me',
        schemaVersion: 1,
        payload: _root(
          'viewer',
          people: [
            {'id': 'relation', 'subject_visible': false, 'profile': null},
          ],
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Public before withdrawal'), findsNothing);
      await tester.tap(find.text('Personne suivie'));
      expect(opened, isNull);
      expect(find.byTooltip('Ne plus suivre'), findsOneWidget);
    },
  );
}
