import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/platform/location/geo_search_gateway.dart';
import 'package:makolo_mobile/presentation/fields/discovery_filter_fields.dart';
import 'package:makolo_mobile/presentation/fields/search_filter_bar.dart';

class _Suggestions implements GeoSearchGateway {
  @override
  Future<List<GeoSuggestion>> suggest(
    String query, {
    String language = 'fr',
    int limit = 5,
    GeoSearchCancellation? cancelToken,
  }) async {
    return const [
      GeoSuggestion(
        id: 'provider-kinshasa',
        label: 'Kinshasa, République démocratique du Congo',
        longitude: 15.31,
        latitude: -4.32,
        source: 'test-provider',
      ),
    ];
  }
}

void main() {
  testWidgets(
    'keyboard-sized Discovery filters scroll and reveal geo matches',
    (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      final place = TextEditingController();
      addTearDown(place.dispose);
      GeoSuggestion? selected;

      await tester.pumpWidget(
        MaterialApp(
          home: MediaQuery(
            data: const MediaQueryData(
              size: Size(360, 640),
              viewInsets: EdgeInsets.only(bottom: 260),
            ),
            child: Scaffold(
              body: Column(
                children: [
                  Flexible(
                    fit: FlexFit.loose,
                    child: SingleChildScrollView(
                      child: Column(
                        children: [
                          SearchFilterBar(
                            filterButtonKey: const Key('keyboard-toggle'),
                            filterPanelKey: const Key('keyboard-filters'),
                            searchField: const TextField(),
                            filters: DiscoveryFilterFields(
                              keyPrefix: 'keyboard',
                              placeController: place,
                              geoSearch: _Suggestions(),
                              when: '',
                              date: '',
                              price: '',
                              onPlaceSelected: (value) => selected = value,
                              onPlaceEdited: () {},
                              onPlaceSubmitted: () {},
                              onWhenChanged: (_) {},
                              onChooseDate: () {},
                              onPriceChanged: (_) {},
                            ),
                            showResultsAction: true,
                            onClearFilters: () {},
                          ),
                          DiscoveryCategoryChips(
                            selected: '',
                            onSelected: (_) {},
                            listKey: const Key('keyboard-categories'),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const Expanded(child: Center(child: Text('Résultats'))),
                ],
              ),
            ),
          ),
        ),
      );
      await tester.tap(find.byKey(const Key('keyboard-toggle')));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);

      await tester.ensureVisible(find.byKey(const Key('keyboard-place')));
      await tester.enterText(
        find.byKey(const Key('keyboard-place')),
        'kinchassa',
      );
      await tester.pump(const Duration(milliseconds: 360));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('geo-suggestions')), findsOneWidget);
      await tester.ensureVisible(
        find.text('Kinshasa, République démocratique du Congo'),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.text('Kinshasa, République démocratique du Congo'));
      await tester.pumpAndSettle();
      expect(selected?.id, 'provider-kinshasa');
      expect(place.text, 'Kinshasa, République démocratique du Congo');
      expect(tester.takeException(), isNull);

      await tester.ensureVisible(
        find.byKey(const Key('discovery-show-results')),
      );
      await tester.tap(find.byKey(const Key('discovery-show-results')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('keyboard-filters')), findsNothing);
      expect(find.text('Résultats'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  for (final scenario in const [
    (Size(320, 568), 2.0, 320.0),
    (Size(360, 640), 1.0, 260.0),
    (Size(412, 915), 1.0, 300.0),
  ]) {
    testWidgets(
      '${scenario.$1.width}dp text x${scenario.$2} Discovery filters keep focus under global keyboard insets',
      (tester) async {
        tester.view.physicalSize = scenario.$1;
        tester.view.devicePixelRatio = 1;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);
        addTearDown(tester.view.resetViewInsets);
        final place = TextEditingController();
        addTearDown(place.dispose);
        var selected = false;
        var cleared = false;
        final expansions = <bool>[];
        await tester.pumpWidget(
          MaterialApp(
            builder: (context, child) => MediaQuery(
              data: MediaQuery.of(context)
                  .copyWith(textScaler: TextScaler.linear(scenario.$2)),
              child: child!,
            ),
            home: Scaffold(
              body: Align(
                alignment: Alignment.topCenter,
                child: SearchFilterBar(
                  filterButtonKey: const Key('large-text-toggle'),
                  filterPanelKey: const Key('large-text-panel'),
                  searchField: const TextField(),
                  filters: DiscoveryFilterFields(
                    keyPrefix: 'large-text',
                    placeController: place,
                    geoSearch: _Suggestions(),
                    when: '',
                    date: '',
                    price: '',
                    onPlaceSelected: (_) => selected = true,
                    onPlaceEdited: () {},
                    onPlaceSubmitted: () {},
                    onWhenChanged: (_) {},
                    onChooseDate: () {},
                    onPriceChanged: (_) {},
                  ),
                  showResultsAction: true,
                  onClearFilters: () => cleared = true,
                  onExpansionChanged: expansions.add,
                ),
              ),
            ),
          ),
        );
        await tester.tap(find.byKey(const Key('large-text-toggle')));
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
        final field = find.byKey(const Key('large-text-place'));
        await tester.ensureVisible(field);
        await tester.tap(field);
        tester.view.viewInsets = FakeViewPadding(bottom: scenario.$3);
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
        expect(
          MediaQuery.viewInsetsOf(tester.element(field)).bottom,
          scenario.$3,
        );
        expect(
          MediaQuery.textScalerOf(tester.element(field)).scale(16),
          16 * scenario.$2,
        );
        final editor = tester.widget<EditableText>(
          find.descendant(of: field, matching: find.byType(EditableText)),
        );
        expect(
          editor.focusNode.hasFocus,
          isTrue,
          reason: 'keyboard inset must not remount the focused field',
        );
        await tester.enterText(field, 'kinchassa');
        await tester.pump(const Duration(milliseconds: 360));
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
        final suggestion = find.text(
          'Kinshasa, République démocratique du Congo',
        );
        expect(suggestion, findsOneWidget);
        await tester.ensureVisible(suggestion);
        await tester.pumpAndSettle();
        await tester.tap(suggestion);
        await tester.pumpAndSettle();
        expect(selected, isTrue);
        expect(place.text, 'Kinshasa, République démocratique du Congo');
        final results = find.byKey(const Key('discovery-show-results'));
        await tester.ensureVisible(results);
        await tester.pumpAndSettle();
        expect(results.hitTestable(), findsOneWidget);
        expect(
          tester.getRect(results).bottom,
          lessThanOrEqualTo(scenario.$1.height - scenario.$3 + 1),
        );
        await tester.tap(results);
        await tester.pumpAndSettle();
        expect(find.byKey(const Key('large-text-panel')), findsNothing);
        expect(expansions, [true, false]);
        expect(cleared, isFalse);
        tester.view.resetViewInsets();
        await tester.pumpAndSettle();
        await tester.tap(find.byKey(const Key('large-text-toggle')));
        await tester.pumpAndSettle();
        final clear = find.byKey(const Key('discovery-clear-filters'));
        await tester.ensureVisible(clear);
        await tester.pumpAndSettle();
        expect(clear.hitTestable(), findsOneWidget);
        await tester.tap(clear);
        await tester.pumpAndSettle();
        expect(cleared, isTrue);
        expect(expansions, [true, false, true, false]);
        expect(tester.takeException(), isNull);
      },
    );
  }
}
