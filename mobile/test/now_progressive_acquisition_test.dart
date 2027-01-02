import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/now/now_screen.dart';
import 'package:makolo_mobile/features/now/now_selector.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/network/api_error.dart';
import 'package:makolo_mobile/navigation/destination.dart';

import 'fakes.dart';
import 'support/presentation_harness.dart';

const _profile = 'profile-a';

class _MemoryOverlay implements ProfileStore {
  final entries = <String, StoredProjection>{};
  @override
  Future<StoredProjection?> readProjection(
    String kind, {
    String resourceKey = '',
  }) async => entries['$kind:$resourceKey'];

  @override
  Future<void> putProjection({
    required String kind,
    String resourceKey = '',
    required int schemaVersion,
    required Map<String, dynamic> payload,
    DateTime? receivedAt,
    DateTime? sourceGeneratedAt,
    DateTime? sourceUpdatedAt,
    DateTime? lastVerifiedOnlineAt,
    DateTime? freshUntil,
    DateTime? expiresAt,
    String? freshnessPolicyId,
  }) async {
    entries['$kind:$resourceKey'] = StoredProjection(
      kind: kind,
      schemaVersion: schemaVersion,
      resourceKey: resourceKey,
      payload: payload,
      receivedAt: DateTime.utc(2026, 12, 31),
    );
  }

  @override
  Future<int> deleteProjection(String kind, {String resourceKey = ''}) async =>
      entries.remove('$kind:$resourceKey') == null ? 0 : 1;

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _PageApi extends MakoloApiClient {
  _PageApi()
    : super(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: MemoryTokenStore(),
      );

  final paths = <Uri>[];
  final pages = <Completer<ApiResponse>>[];

  @override
  Future<ApiResponse> get(
    String path, {
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
  }) {
    expect(expectedProfileId, _profile);
    paths.add(Uri.parse(path));
    final page = Completer<ApiResponse>();
    pages.add(page);
    return page.future;
  }
}

Map<String, dynamic> _row(String id, String label) => {
  'id': id,
  'continuity_identity': id,
  'human_context': label,
  'state_meaning': 'Information utile',
  'response': {'type': 'understand'},
};

Map<String, dynamic> _payload({
  String? space,
  required List<Map<String, dynamic>> rows,
  required String coverage,
  String? next,
}) => {
  'surface': space == null ? 'now_me' : 'space_now',
  'actor': {
    'type': space == null ? 'profile' : 'space',
    'id': space ?? _profile,
  },
  'viewer': {'type': 'profile', 'id': _profile},
  if (space != null) 'responsibility': 'all',
  'items': rows,
  'selection': {'state': coverage == 'partial' ? 'partial' : 'ready'},
  'coverage_state': coverage,
  'coverage_scope': {
    'kind': 'owner_traversal',
    'started_at': '2026-12-31T00:00:00Z',
  },
  'continuation': {'state': next == null ? 'end' : 'more', 'token': next},
  'actor_attention_state': 'active',
  'terminal': {'state': 'ok'},
  'freshness': {'state': 'fresh'},
};

StoredProjection _root(String? space) => StoredProjection(
  kind: space == null ? 'personal.now' : 'space.now',
  resourceKey: space ?? '',
  schemaVersion: 1,
  payload: _payload(space: space, rows: [], coverage: 'partial', next: 'first'),
  receivedAt: DateTime.utc(2026, 12, 31),
);

ApiResponse _response(String? space, Map<String, dynamic> payload) =>
    ApiResponse(
      200,
      jsonEncode(
        space == null
            ? {
                'meta': {
                  'projection': 'personal.now',
                  'schema_version': 1,
                  'scope': 'personal',
                },
                'data': payload,
              }
            : payload,
      ),
      {},
    );

Widget _field({
  required StoredProjection root,
  required ProfileStore store,
  required _PageApi? api,
  String? space,
  VoidCallback? onRootRefresh,
}) => NowPagedProjection(
  root: root,
  store: store,
  profileId: _profile,
  api: api,
  spaceId: space,
  onRootRefresh: onRootRefresh,
  spacePath: space == null
      ? null
      : 'api/v1/organizations/workspaces/test/now/?responsibility=all',
  builder: (context, acquired, loading, failed, load, retry) => NowView(
    selection: const NowSelector().select(
      projection: acquired,
      now: DateTime.utc(2026, 12, 31),
    ),
    profileId: _profile,
    actorSpaceId: space,
    onLoadMore: load,
    onRetryMore: retry,
    loadingMore: loading,
    loadMoreFailed: failed,
  ),
);

void main() {
  for (final space in <String?>[null, 'space-a']) {
    testWidgets(
      'quick category complement is targeted and retains query $space',
      (tester) async {
        final api = _PageApi();
        addTearDown(api.close);
        final root = StoredProjection(
          kind: space == null ? 'personal.now' : 'space.now',
          schemaVersion: 1,
          payload: _payload(
            space: space,
            rows: [
              _row('local', 'Concert local')
                ..['handoffs'] = [
                  {
                    'type': 'owner',
                    'target': space == null
                        ? 'occurrence_day_of'
                        : 'space_occurrence_day_of',
                    'id': 'occ-local',
                  },
                ],
              _row('ordinary', 'Démarche ordinaire'),
            ],
            coverage: 'partial',
            next: 'ordinary',
          ),
          receivedAt: DateTime.utc(2026, 12, 31),
        );
        await PresentationHarness.pump(
          tester,
          child: NowView(
            selection: const NowSelector().select(
              projection: root,
              now: DateTime.utc(2026, 12, 31),
            ),
            profileId: _profile,
            actorSpaceId: space,
            api: api,
            searchRoot: root,
            searchPath: space == null ? 'api/v1/me/now/' : 'api/v1/organizations/workspaces/test/now/?responsibility=all',
            onLoadMore: () =>
                fail('Category must not crawl the ordinary field'),
          ),
        );
        await tester.tap(find.byKey(const ValueKey('now-category-day_of')));
        await tester.pump(const Duration(milliseconds: 351));
        expect(api.paths.single.queryParameters['category'], 'day_of');
        expect(api.paths.single.queryParameters['q'], '');
        expect(find.byKey(const ValueKey('now-unit-local')), findsOneWidget);
        expect(find.byKey(const ValueKey('now-unit-ordinary')), findsNothing);
        final day =
            _payload(
                space: space,
                rows: [
                  _row('remote', 'Concert distant')
                    ..['quick_filters'] = ['day_of', 'live'],
                ],
                coverage: 'partial',
              )
              ..['coverage_scope'] = {
                'kind': 'owner_category_search',
                'category': 'day_of',
                'query': '',
                'started_at': '2026-12-31T00:00:00Z',
              };
        api.pages.single.complete(_response(space, day));
        await tester.pumpAndSettle();
        expect(find.byKey(const ValueKey('now-unit-remote')), findsOneWidget);
        final input = find.byKey(const ValueKey('now-search-input'));
        await tester.enterText(input, 'Concert');
        await tester.pump(const Duration(milliseconds: 351));
        expect(api.paths[1].queryParameters['category'], 'day_of');
        expect(api.paths[1].queryParameters['q'], 'Concert');
        await tester.tap(find.byKey(const ValueKey('now-category-live')));
        await tester.pump(const Duration(milliseconds: 351));
        expect(api.paths[2].queryParameters['category'], 'live');
        expect(api.paths[2].queryParameters['q'], 'Concert');
        api.pages[1].complete(_response(space, day));
        final live =
            _payload(
                space: space,
                rows: [
                  _row('current', 'Concert actuel')
                    ..['quick_filters'] = ['day_of', 'live'],
                ],
                coverage: 'partial',
              )
              ..['coverage_scope'] = {
                'kind': 'owner_category_search',
                'category': 'live',
                'query': 'Concert',
                'started_at': '2026-12-31T00:00:01Z',
              };
        api.pages[2].complete(_response(space, live));
        await tester.pumpAndSettle();
        expect(find.byKey(const ValueKey('now-unit-remote')), findsNothing);
        expect(find.byKey(const ValueKey('now-unit-current')), findsOneWidget);
        await tester.enterText(input, '');
        await tester.pump(const Duration(milliseconds: 351));
        api.pages[3].complete(
          _response(
            space,
            _payload(space: space, rows: [], coverage: 'partial')
              ..['coverage_scope'] = {
                'kind': 'owner_category_search',
                'category': 'live',
                'query': '',
                'started_at': '2026-12-31T00:00:02Z',
              },
          ),
        );
        await tester.pumpAndSettle();
        expect(
          find.text(
            'Aucun résultat pour le moment. La sélection peut être incomplète.',
          ),
          findsOneWidget,
        );
        await tester.tap(find.byKey(const ValueKey('now-category-all')));
        await tester.pumpAndSettle();
        expect(find.byKey(const ValueKey('now-unit-ordinary')), findsOneWidget);
      },
    );

    testWidgets('targeted title complement even with local match $space', (
      tester,
    ) async {
      final api = _PageApi();
      addTearDown(api.close);
      final root = StoredProjection(
        kind: space == null ? 'personal.now' : 'space.now',
        schemaVersion: 1,
        payload: _payload(
          space: space,
          rows: [_row('local', 'Concert déjà acquis')],
          coverage: 'partial',
          next: 'ordinary',
        ),
        receivedAt: DateTime.utc(2026, 12, 31),
      );
      await PresentationHarness.pump(
        tester,
        child: NowView(
          selection: const NowSelector().select(
            projection: root,
            now: DateTime.utc(2026, 12, 31),
          ),
          profileId: _profile,
          actorSpaceId: space,
          api: api,
          searchRoot: root,
          searchPath: space == null
              ? 'api/v1/me/now/'
              : 'api/v1/organizations/workspaces/test/now/?responsibility=all',
          onLoadMore: () =>
              fail('Targeted search must not crawl the ordinary field'),
        ),
      );
      final input = find.byKey(const ValueKey('now-search-input'));
      await tester.enterText(input, 'Concert');
      await tester.pump(const Duration(milliseconds: 351));
      expect(api.paths.single.queryParameters['q'], 'Concert');
      expect(api.paths.single.queryParameters['continuation'], isNull);
      expect(find.byKey(const ValueKey('now-unit-local')), findsOneWidget);
      final found =
          _payload(
              space: space,
              rows: [
                _row('local', 'Concert déjà acquis'),
                _row('remote', 'Concert à retrouver'),
              ],
              coverage: 'partial',
            )
            ..['coverage_scope'] = {
              'kind': 'owner_title_search',
              'query': 'Concert',
              'started_at': '2026-12-31T00:00:00Z',
            };
      api.pages.single.complete(_response(space, found));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('now-unit-local')), findsOneWidget);
      expect(find.byKey(const ValueKey('now-unit-remote')), findsOneWidget);
      await tester.enterText(input, 'Rendez-vous');
      await tester.pump(const Duration(milliseconds: 351));
      expect(api.paths.length, 2);
      await tester.enterText(input, 'Réunion');
      await tester.pump(const Duration(milliseconds: 351));
      expect(api.paths.length, 3);
      final obsolete =
          _payload(
              space: space,
              rows: [_row('obsolete', 'Réunion tardive')],
              coverage: 'partial',
            )
            ..['coverage_scope'] = {
              'kind': 'owner_title_search',
              'query': 'Rendez-vous',
              'started_at': '2026-12-31T00:00:00Z',
            };
      api.pages[1].complete(_response(space, obsolete));
      final current =
          _payload(
              space: space,
              rows: [_row('fresh', 'Réunion actuelle')],
              coverage: 'partial',
            )
            ..['coverage_scope'] = {
              'kind': 'owner_title_search',
              'query': 'Réunion',
              'started_at': '2026-12-31T00:00:00Z',
            };
      api.pages[2].complete(_response(space, current));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('now-unit-obsolete')), findsNothing);
      expect(find.byKey(const ValueKey('now-unit-fresh')), findsOneWidget);
      await tester.enterText(input, '');
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('now-unit-local')), findsOneWidget);
      expect(find.byKey(const ValueKey('now-unit-fresh')), findsNothing);
    });
  }

  for (final space in <String?>[null, 'space-a']) {
    testWidgets(
      'targeted interruption retries the exact cursor without losing prior results $space',
      (tester) async {
        final api = _PageApi();
        addTearDown(api.close);
        final root = StoredProjection(
          kind: space == null ? 'personal.now' : 'space.now',
          schemaVersion: 1,
          payload: _payload(
            space: space,
            rows: [_row('local', 'Concert local')],
            coverage: 'partial',
            next: 'ordinary',
          ),
          receivedAt: DateTime.utc(2026, 12, 31),
        );
        Map<String, dynamic> target(
          List<Map<String, dynamic>> rows, {
          String? next,
        }) =>
            _payload(space: space, rows: rows, coverage: 'partial', next: next)
              ..['coverage_scope'] = {
                'kind': 'owner_title_search',
                'query': 'Concert',
                'started_at': '2026-12-31T00:00:00Z',
              };
        await PresentationHarness.pump(
          tester,
          child: NowView(
            selection: const NowSelector().select(
              projection: root,
              now: DateTime.utc(2026, 12, 31),
            ),
            profileId: _profile,
            actorSpaceId: space,
            api: api,
            searchRoot: root,
            searchPath: space == null ? 'api/v1/me/now/' : 'api/v1/organizations/workspaces/test/now/?responsibility=all',
            onLoadMore: () =>
                fail('Targeted retry must not crawl ordinary pages'),
          ),
        );
        await tester.enterText(
          find.byKey(const ValueKey('now-search-input')),
          'Concert',
        );
        await tester.pump(const Duration(milliseconds: 351));
        api.pages.single.complete(
          _response(
            space,
            target([
              _row('remote1', 'Concert distant premier'),
            ], next: 'target-second'),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.byKey(const ValueKey('now-unit-local')), findsOneWidget);
        expect(find.byKey(const ValueKey('now-unit-remote1')), findsOneWidget);
        expect(
          find.text('2 résultats dans les situations consultées.'),
          findsOneWidget,
        );
        await tester.ensureVisible(find.text('Afficher davantage'));
        await tester.tap(find.text('Afficher davantage'));
        await tester.pump();
        expect(api.paths.last.queryParameters['continuation'], 'target-second');
        api.pages.last.completeError(
          const MakoloTransportError('makolo_unreachable', 'Indisponible'),
        );
        await tester.pumpAndSettle();
        expect(find.byKey(const ValueKey('now-unit-remote1')), findsOneWidget);
        await tester.ensureVisible(find.text('Réessayer'));
        await tester.tap(find.text('Réessayer'));
        await tester.pump();
        expect(api.paths.last.queryParameters['continuation'], 'target-second');
        expect(api.paths.last.queryParameters['q'], 'Concert');
        if (space != null) {
          expect(api.paths.last.queryParameters['responsibility'], 'all');
        }
        api.pages.last.complete(
          _response(
            space,
            target([
              _row('remote1', 'Concert distant premier'),
              _row('remote2', 'Concert distant second'),
            ]),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.byKey(const ValueKey('now-unit-remote1')), findsOneWidget);
        await tester.ensureVisible(
          find.byKey(const ValueKey('now-unit-remote2')),
        );
        expect(find.byKey(const ValueKey('now-unit-remote2')), findsOneWidget);
        expect(find.text('Vous avez tout vu.'), findsNothing);
        expect(api.paths.length, 3);
      },
    );

    testWidgets(
      'criteria reappear on modest reverse scroll without remounting the editor $space',
      (tester) async {
        final root = StoredProjection(
          kind: space == null ? 'personal.now' : 'space.now',
          schemaVersion: 1,
          payload: _payload(
            space: space,
            rows: List.generate(28, (i) => _row('row-$i', 'Dossier $i')),
            coverage: 'complete',
          ),
          receivedAt: DateTime.utc(2026, 12, 31),
        );
        await PresentationHarness.pump(
          tester,
          viewport: const Size(320, 720),
          brightness: Brightness.dark,
          textScale: 1.5,
          child: NowView(
            selection: const NowSelector().select(
              projection: root,
              now: DateTime.utc(2026, 12, 31),
            ),
            profileId: _profile,
            actorSpaceId: space,
          ),
        );
        final input = find.byKey(const ValueKey('now-search-input'));
        final editable = find.descendant(
          of: input,
          matching: find.byType(EditableText),
        );
        final node = tester.widget<EditableText>(editable).focusNode;
        final scroll = find
            .descendant(
              of: find.byType(CustomScrollView),
              matching: find.byType(Scrollable),
            )
            .first;
        await tester.drag(scroll, const Offset(0, -1100));
        await tester.pumpAndSettle();
        final position = tester.state<ScrollableState>(scroll).position;
        expect(position.pixels, greaterThan(300));
        expect(input.hitTestable(), findsNothing);
        await tester.drag(scroll, const Offset(0, 160));
        await tester.pumpAndSettle();
        expect(position.pixels, greaterThan(100));
        expect(input.hitTestable(), findsOneWidget);
        expect(tester.widget<EditableText>(editable).focusNode, same(node));
        final offset = position.pixels;
        await tester.tap(input);
        await tester.enterText(input, 'Dossier 4');
        await tester.pumpAndSettle();
        expect(tester.widget<EditableText>(editable).focusNode, same(node));
        expect(node.hasFocus, isTrue);
        expect(find.byKey(const ValueKey('now-unit-row-4')), findsOneWidget);
        await tester.enterText(input, '');
        await tester.pumpAndSettle();
        expect(position.pixels, closeTo(offset, 2));
        expect(tester.takeException(), isNull);
      },
    );
  }

  for (final space in <String?>[null, 'space-a']) {
    testWidgets('targeted continuation rejection withdraws old field $space', (
      tester,
    ) async {
      final api = _PageApi();
      addTearDown(api.close);
      final root = StoredProjection(
        kind: space == null ? 'personal.now' : 'space.now',
        schemaVersion: 1,
        payload: _payload(
          space: space,
          rows: [_row('local', 'Concert précédemment acquis')],
          coverage: 'partial',
          next: 'ordinary',
        ),
        receivedAt: DateTime.utc(2026, 12, 31),
      );
      var invalidations = 0;
      await PresentationHarness.pump(
        tester,
        child: NowView(
          selection: const NowSelector().select(
            projection: root,
            now: DateTime.utc(2026, 12, 31),
          ),
          profileId: _profile,
          actorSpaceId: space,
          api: api,
          searchRoot: root,
          searchPath: space == null
              ? 'api/v1/me/now/'
              : 'api/v1/organizations/workspaces/test/now/?responsibility=all',
          onSearchInvalidated: () async {
            invalidations++;
          },
        ),
      );
      await tester.enterText(
        find.byKey(const ValueKey('now-search-input')),
        'Concert',
      );
      await tester.pump(const Duration(milliseconds: 351));
      final result =
          _payload(
              space: space,
              rows: [_row('remote', 'Concert annoncé')],
              coverage: 'partial',
              next: 'search-next',
            )
            ..['coverage_scope'] = {
              'kind': 'owner_title_search',
              'query': 'Concert',
              'started_at': '2026-12-31T00:00:00Z',
            };
      api.pages.single.complete(_response(space, result));
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.text('Afficher davantage'));
      await tester.tap(find.text('Afficher davantage'));
      await tester.pump();
      expect(api.paths.last.queryParameters['continuation'], 'search-next');
      api.pages.last.completeError(
        const MakoloApiError(
          statusCode: 400,
          code: 'invalid_cursor',
          message: 'Suite indisponible',
        ),
      );
      await tester.pumpAndSettle();
      expect(invalidations, 1);
      expect(find.byKey(const ValueKey('now-unit-local')), findsNothing);
      expect(find.byKey(const ValueKey('now-unit-remote')), findsNothing);
      expect(
        find.text('Actualisez pour retrouver vos situations.'),
        findsOneWidget,
      );
    });
  }

  for (final space in <String?>[null, 'space-a']) {
    testWidgets(
      'empty partial page, interruption, dedup and final coverage $space',
      (tester) async {
        final api = _PageApi();
        addTearDown(api.close);
        final store = _MemoryOverlay();
        final root = _root(space);
        await PresentationHarness.pump(
          tester,
          child: _field(root: root, store: store, api: api, space: space),
        );
        await tester.pumpAndSettle();
        expect(find.text('Vous avez tout vu.'), findsNothing);
        expect(find.text('Tout est en ordre. ✓'), findsNothing);
        expect(find.text('Afficher davantage'), findsOneWidget);
        await tester.tap(find.text('Afficher davantage'));
        await tester.pump();
        expect(api.paths.single.queryParameters['continuation'], 'first');
        if (space != null) {
          expect(api.paths.single.queryParameters['responsibility'], 'all');
        }
        api.pages[0].complete(
          _response(
            space,
            _payload(
              space: space,
              rows: [],
              coverage: 'partial',
              next: 'second',
            ),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('Afficher davantage'), findsOneWidget);
        await tester.tap(find.text('Afficher davantage'));
        await tester.pump();
        api.pages[1].completeError(
          const MakoloTransportError('makolo_unreachable', 'Indisponible'),
        );
        await tester.pumpAndSettle();
        expect(find.text('Vous avez tout vu.'), findsNothing);
        await tester.tap(find.text('Réessayer'));
        await tester.pump();
        expect(api.paths.last.queryParameters['continuation'], 'second');
        api.pages[2].complete(
          _response(
            space,
            _payload(
              space: space,
              rows: [
                _row('one', 'Dossier important'),
                _row('one', 'Dossier important'),
              ],
              coverage: 'complete',
            ),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('Dossier important'), findsOneWidget);
        expect(find.text('Vous avez tout vu.'), findsOneWidget);
        // A recreated surface can read the exact retained owner page.
        await tester.pumpWidget(const SizedBox.shrink());
        await PresentationHarness.pump(
          tester,
          child: _field(root: root, store: store, api: null, space: space),
        );
        await tester.pumpAndSettle();
        expect(find.text('Dossier important'), findsOneWidget);
        expect(find.text('Vous avez tout vu.'), findsOneWidget);
      },
    );
  }

  testWidgets('revocation while acquiring hides the retained field', (
    tester,
  ) async {
    final api = _PageApi();
    addTearDown(api.close);
    final store = _MemoryOverlay();
    final root = _root('space-a');
    store.entries['space.now:space-a'] = root;
    await PresentationHarness.pump(
      tester,
      child: _field(root: root, store: store, api: api, space: 'space-a'),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Afficher davantage'));
    await tester.pump();
    api.pages.single.completeError(
      const MakoloApiError(
        statusCode: 403,
        code: 'permission_denied',
        message: 'Refus',
      ),
    );
    await tester.pumpAndSettle();
    expect(
      find.text('Impossible de consulter cette situation actuellement.'),
      findsOneWidget,
    );
    expect(find.text('Vous avez tout vu.'), findsNothing);
    expect(store.entries.containsKey('space.now:space-a'), isFalse);
  });

  testWidgets(
    'changed authority invalidates prior rows, without cursor retry',
    (tester) async {
      final api = _PageApi();
      addTearDown(api.close);
      final store = _MemoryOverlay();
      const space = 'space-a';
      final root = StoredProjection(
        kind: 'space.now',
        resourceKey: space,
        schemaVersion: 1,
        payload: _payload(
          space: space,
          rows: [_row('old-root', 'Ancienne racine')],
          coverage: 'partial',
          next: 'first',
        ),
        receivedAt: DateTime.utc(2026, 12, 31),
      );
      store.entries['space.now:$space'] = root;
      var rootRefreshes = 0;
      await PresentationHarness.pump(
        tester,
        child: _field(
          root: root,
          store: store,
          api: api,
          space: space,
          onRootRefresh: () => rootRefreshes++,
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Ancienne racine'), findsOneWidget);
      await tester.tap(find.text('Afficher davantage'));
      await tester.pump();
      api.pages[0].complete(
        _response(
          space,
          _payload(
            space: space,
            rows: [_row('old-page', 'Ancienne page')],
            coverage: 'partial',
            next: 'second',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Ancienne page'), findsOneWidget);
      await tester.ensureVisible(find.text('Afficher davantage'));
      await tester.tap(find.text('Afficher davantage'));
      await tester.pump();
      api.pages[1].completeError(
        const MakoloApiError(
          statusCode: 400,
          code: 'invalid',
          message: 'Autorité modifiée',
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Ancienne racine'), findsNothing);
      expect(find.text('Ancienne page'), findsNothing);
      expect(find.text('Vous avez tout vu.'), findsNothing);
      expect(store.entries, isEmpty);
      expect(rootRefreshes, 0);
      expect(api.paths.length, 2);
      await tester.tap(find.text('Réessayer'));
      await tester.pumpAndSettle();
      expect(rootRefreshes, 1);
      expect(api.paths.length, 2);
    },
  );

  testWidgets('response for previous Space cannot enter current scope', (
    tester,
  ) async {
    final api = _PageApi();
    addTearDown(api.close);
    final store = _MemoryOverlay();
    var space = 'space-a';
    late StateSetter update;
    await PresentationHarness.pump(
      tester,
      child: StatefulBuilder(
        builder: (context, setter) {
          update = setter;
          return _field(
            root: _root(space),
            store: store,
            api: api,
            space: space,
          );
        },
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Afficher davantage'));
    await tester.pump();
    update(() => space = 'space-b');
    await tester.pumpAndSettle();
    api.pages.first.complete(
      _response(
        'space-a',
        _payload(
          space: 'space-a',
          rows: [_row('secret', 'Secret A')],
          coverage: 'complete',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Secret A'), findsNothing);
    expect(find.text('Vous avez tout vu.'), findsNothing);
    expect(find.text('Afficher davantage'), findsOneWidget);
    expect(store.entries, isEmpty);
  });

  testWidgets('a different traversal receipt cannot establish exhaustion', (
    tester,
  ) async {
    final api = _PageApi();
    addTearDown(api.close);
    await PresentationHarness.pump(
      tester,
      child: _field(root: _root(null), store: _MemoryOverlay(), api: api),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Afficher davantage'));
    await tester.pump();
    final other =
        _payload(rows: [_row('wrong', 'Autre parcours')], coverage: 'complete')
          ..['coverage_scope'] = {
            'kind': 'owner_traversal',
            'started_at': '2026-12-31T01:00:00Z',
          };
    api.pages.single.complete(_response(null, other));
    await tester.pumpAndSettle();
    expect(find.text('Autre parcours'), findsNothing);
    expect(find.text('Vous avez tout vu.'), findsNothing);
    expect(find.text('Réessayer'), findsOneWidget);
  });

  testWidgets('legacy completed selection cannot attest whole Now traversal', (
    tester,
  ) async {
    final data = _payload(
      rows: [_row('legacy', 'Situation acquise')],
      coverage: 'complete',
    )..remove('coverage_scope');
    final root = StoredProjection(
      kind: 'personal.now',
      schemaVersion: 1,
      payload: data,
      receivedAt: DateTime.utc(2026, 12, 31),
    );
    await PresentationHarness.pump(
      tester,
      child: _field(root: root, store: _MemoryOverlay(), api: null),
    );
    await tester.pumpAndSettle();
    expect(find.text('Situation acquise'), findsOneWidget);
    expect(find.text('Vous avez tout vu.'), findsNothing);
  });

  test('Recognition handoff is constrained to its exact active Space', () {
    const destination = StructuredDestination(
      kind: 'space_recognition',
      id: 'space-a',
      link: '/appuis',
    );
    expect(NowScreen.ownerPathFor(destination), isNull);
    expect(
      NowScreen.ownerPathFor(destination, actorSpaceId: 'space-b'),
      isNull,
    );
    expect(
      NowScreen.ownerPathFor(destination, actorSpaceId: 'space-a'),
      '/appuis',
    );
  });

  test('Payment obligation enters its existing owner destination', () {
    expect(
      NowScreen.ownerPathFor(
        const StructuredDestination(
          kind: 'payment_obligation',
          id: 'obligation:1',
        ),
      ),
      '/payments/obligations/obligation%3A1',
    );
  });
}
