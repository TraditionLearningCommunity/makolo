import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/discovery/discovery_repository.dart';
import 'package:makolo_mobile/features/discovery/discovery_watch_screens.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/sync/sync_source.dart';

import 'dio_testing.dart';
import 'fakes.dart';

typedef _Page = (String, int);

StoredProjection _snapshot(
  String watch,
  int page, {
  String? title,
  bool hasNext = false,
}) => StoredProjection(
  kind: DiscoveryRepository.watchResultsProjectionKind,
  resourceKey: '$watch:$page',
  schemaVersion: 1,
  receivedAt: DateTime.utc(2026, 12, 30, 12),
  payload: {
    'count': title == null ? 0 : 1,
    'page': page,
    'page_size': 24,
    'has_next': hasNext,
    'results': [
      if (title != null)
        {
          'identity': {
            'family': 'activity',
            'candidate_key': 'activity:$watch-$page',
            'resource': {'kind': 'activity', 'id': '$watch-$page'},
          },
          'representation': {'kind': 'event', 'title': title, 'summary': ''},
          'owner': {'display_name': 'Espace test'},
          'availability': {'state': 'available'},
          'price': {'state': 'unknown'},
          'saved': {'state': 'not_saved'},
          'capabilities': ['view'],
          'links': {'detail': '/api/v1/discovery/items/activity/$watch-$page/'},
        },
    ],
  },
);

/// Real renderer/selector, deterministic owner double. The controller
/// deliberately permits delayed responses and a source refusal before the
/// old projection stream emits, as the real acquisition can do.
class _Repository extends DiscoveryRepository {
  _Repository(MakoloDatabase db, String profile)
    : super(
        database: db,
        store: ProfileStore(db, profile),
        profileId: profile,
        api: MakoloApiClient(
          baseUri: Uri.parse('https://makolo.invalid/'),
          tokenStore: MemoryTokenStore(),
          dio: MockClient((_) async => throw StateError('Unexpected HTTP')).dio,
        ),
      );
  final rows = <_Page, StoredProjection?>{};
  final sources = <_Page, DiscoverySourceState>{};
  final calls = <_Page>[];
  final pending = <_Page, Completer<void>>{};
  final rowUpdates = <_Page, StreamController<StoredProjection?>>{};
  final sourceUpdates = <_Page, StreamController<DiscoverySourceState>>{};

  StreamController<StoredProjection?> _rows(_Page key) => rowUpdates
      .putIfAbsent(key, () => StreamController<StoredProjection?>.broadcast());
  StreamController<DiscoverySourceState> _states(_Page key) =>
      sourceUpdates.putIfAbsent(
        key,
        () => StreamController<DiscoverySourceState>.broadcast(),
      );

  @override
  Stream<StoredProjection?> watchWatchResults(
    String watchId, {
    int page = 1,
  }) async* {
    final key = (watchId, page);
    final changes = _rows(key);
    yield rows[key];
    yield* changes.stream;
  }

  @override
  Future<StoredProjection?> readWatchResults(
    String watchId, {
    int page = 1,
  }) async => rows[(watchId, page)];

  @override
  Stream<DiscoverySourceState> watchSource(SyncSourceDefinition source) async* {
    final parts = source.resourceKey.split(':');
    final key = (parts.first, int.parse(parts.last));
    final changes = _states(key);
    yield sources[key] ?? DiscoverySourceState.unknown;
    yield* changes.stream;
  }

  @override
  Future<void> refreshWatchResults(String watchId, {int page = 1}) {
    final key = (watchId, page);
    calls.add(key);
    final completer = Completer<void>();
    if (pending.containsKey(key)) {
      throw StateError('Duplicate acquisition of $key');
    }
    pending[key] = completer;
    return completer.future;
  }

  void seed(_Page key, StoredProjection? data) {
    rows[key] = data;
    sources[key] = DiscoverySourceState(
      lastSuccessAt: DateTime.utc(2026, 12, 30, 12),
    );
  }

  void finish(
    _Page key, {
    StoredProjection? data,
    bool replace = false,
    bool fail = false,
    bool ownerDenied = false,
  }) {
    if (replace) {
      rows[key] = data;
      rowUpdates[key]?.add(data);
    }
    final state = ownerDenied
        ? const DiscoverySourceState(
            invalidated: true,
            lastErrorCode: 'not_found',
          )
        : DiscoverySourceState(
            lastSuccessAt:
                sources[key]?.lastSuccessAt ??
                (fail ? null : DateTime.utc(2026, 12, 30, 12)),
            lastErrorCode: fail ? 'network_error' : null,
          );
    sources[key] = state;
    sourceUpdates[key]?.add(state);
    final operation = pending.remove(key)!;
    if (fail || ownerDenied) {
      operation.completeError(StateError('Not acquired'));
    } else {
      operation.complete();
    }
  }

  Future<void> close() async {
    for (final operation in pending.values) {
      operation.complete();
    }
    pending.clear();
    for (final c in [...rowUpdates.values, ...sourceUpdates.values]) {
      await c.close();
    }
  }
}

Future<void> _pump(
  WidgetTester tester,
  _Repository repo,
  String watch, {
  void Function(String, String)? open,
}) async {
  await tester.pumpWidget(
    MaterialApp(
      theme: buildMakoloTheme(),
      home: DiscoveryWatchResultsScreen(
        watchId: watch,
        repository: repo,
        onOpenActivity: (_) {},
        onOpenItem: open ?? (_, _) {},
      ),
    ),
  );
  await _frames(tester);
}

Future<void> _frames(WidgetTester tester) async {
  for (var frame = 0; frame < 8; frame++) {
    await tester.pump(const Duration(milliseconds: 25));
  }
}

void main() {
  late MakoloDatabase db;
  late _Repository repo;
  setUp(() {
    db = MakoloDatabase.memory();
    repo = _Repository(db, 'profile-a');
  });
  tearDown(() async {
    await repo.close();
    await db.close();
  });

  testWidgets(
    'page acquisition follows page scope and reuses pending requests',
    (tester) async {
      const first = ('watch-a', 1);
      const second = ('watch-a', 2);
      repo.seed(
        first,
        _snapshot('watch-a', 1, title: 'Première opportunité', hasNext: true),
      );
      String? selected;
      await _pump(
        tester,
        repo,
        'watch-a',
        open: (family, id) => selected = '$family/$id',
      );
      expect(find.text('Première opportunité'), findsOneWidget);
      await tester.tap(find.text('Première opportunité'));
      expect(selected, 'activity/watch-a-1');
      expect(repo.calls, [first]);
      await tester.tap(find.text('Suivant'));
      await _frames(tester);
      expect(repo.calls, [first, second]);
      expect(find.text('Première opportunité'), findsNothing);
      expect(find.text('Page 2'), findsOneWidget);
      await tester.tap(find.text('Précédent'));
      await _frames(tester);
      expect(find.text('Première opportunité'), findsOneWidget);
      expect(repo.calls, [first, second]);
      await tester.tap(find.text('Suivant'));
      await _frames(tester);
      expect(repo.calls, [first, second]);
      repo.finish(first);
      await _frames(tester);
      expect(find.text('Page 2'), findsOneWidget);
      expect(find.text('Réessayer'), findsNothing);
      expect(find.text('Première opportunité'), findsNothing);
      repo.finish(second, data: _snapshot('watch-a', 2), replace: true);
      await _frames(tester);
      expect(
        find.text('Aucune correspondance dans cette page.'),
        findsOneWidget,
      );
      expect(find.text('Précédent'), findsOneWidget);
      await tester.tap(find.text('Précédent'));
      await _frames(tester);
      expect(repo.calls, [first, second, first]);
      expect(find.text('Première opportunité'), findsOneWidget);
      repo.finish(first);
      await _frames(tester);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );

  testWidgets('owner refusal hides old page; previous remains usable', (
    tester,
  ) async {
    const first = ('watch-a', 1);
    const second = ('watch-a', 2);
    repo.seed(first, _snapshot('watch-a', 1, title: 'Première', hasNext: true));
    repo.seed(second, _snapshot('watch-a', 2, title: 'Ancien résultat 2'));
    await _pump(tester, repo, 'watch-a');
    repo.finish(first);
    await _frames(tester);
    await tester.tap(find.text('Suivant'));
    await _frames(tester);
    expect(find.text('Ancien résultat 2'), findsOneWidget);
    repo.finish(
      second,
      ownerDenied: true,
    ); // No projection deletion from the double.
    await _frames(tester);
    expect(find.text('Ancien résultat 2'), findsNothing);
    expect(
      find.text('Cette page de la veille n’est pas disponible.'),
      findsOneWidget,
    );
    expect(find.textContaining('Aucune correspondance'), findsNothing);
    expect(find.byTooltip('Actualiser'), findsNothing);
    await tester.tap(find.text('Précédent'));
    await _frames(tester);
    expect(find.text('Première'), findsOneWidget);
    repo.finish(first, fail: true);
    await _frames(tester);
    expect(find.text('Première'), findsOneWidget);
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox.shrink());
  });

  testWidgets('late Watch and Profile responses cannot replace current scope', (
    tester,
  ) async {
    const a = ('watch-a', 1);
    const b = ('watch-b', 1);
    final other = _Repository(db, 'profile-b');
    addTearDown(other.close);
    repo.seed(a, _snapshot('watch-a', 1, title: 'Ancienne veille'));
    await _pump(tester, repo, 'watch-a');
    await _pump(tester, repo, 'watch-b');
    expect(repo.calls, [a, b]);
    expect(find.text('Ancienne veille'), findsNothing);
    repo.finish(
      a,
      data: _snapshot('watch-a', 1, title: 'Réponse tardive A'),
      replace: true,
    );
    await _frames(tester);
    expect(find.text('Réponse tardive A'), findsNothing);
    expect(find.text('Réessayer'), findsNothing);
    await _pump(tester, other, 'watch-b');
    expect(other.calls, [b]);
    repo.finish(
      b,
      data: _snapshot('watch-b', 1, title: 'Profil A'),
      replace: true,
    );
    await _frames(tester);
    expect(find.text('Profil A'), findsNothing);
    expect(find.text('Réessayer'), findsNothing);
    other.finish(
      b,
      data: _snapshot('watch-b', 1, title: 'Profil B'),
      replace: true,
    );
    await _frames(tester);
    expect(find.text('Profil B'), findsOneWidget);
    expect(find.text('Profil A'), findsNothing);
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox.shrink());
  });

  testWidgets(
    'known cached empty and missing page are not confused when offline',
    (tester) async {
      const first = ('watch-a', 1);
      repo.seed(first, _snapshot('watch-a', 1));
      await _pump(tester, repo, 'watch-a');
      repo.finish(first, fail: true);
      await _frames(tester);
      expect(
        find.text('Aucune correspondance dans cette page conservée.'),
        findsOneWidget,
      );
      const secondWatch = ('watch-b', 1);
      await _pump(tester, repo, 'watch-b');
      repo.finish(secondWatch, fail: true);
      await _frames(tester);
      expect(
        find.text(
          'Les résultats de cette page ne sont pas encore disponibles.',
        ),
        findsOneWidget,
      );
      expect(find.text('Réessayer'), findsOneWidget);
      expect(find.textContaining('Aucune correspondance'), findsNothing);
      expect(find.byTooltip('Actualiser'), findsNothing);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );
}
