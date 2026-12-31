import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/design/action_controls.dart';
import 'package:makolo_mobile/design/makolo_theme.dart';
import 'package:makolo_mobile/features/discovery/discovery_selector.dart';
import 'package:makolo_mobile/features/me/appuis_dashboard.dart';
import 'package:makolo_mobile/features/space/space_work_offer_editor_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/presentation/possibilities/discovery_possibility_unit.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

Color _renderedLabel(WidgetTester tester, String label) {
  final text = find.descendant(
    of: find.text(label),
    matching: find.byType(RichText),
  );
  return tester.widget<RichText>(text).text.style!.color!;
}

double _contrast(Color foreground, Color background) {
  final neutral = Color.alphaBlend(foreground, background);
  final a = neutral.computeLuminance();
  final b = background.computeLuminance();
  final lighter = a > b ? a : b;
  final darker = a < b ? a : b;
  return (lighter + 0.05) / (darker + 0.05);
}

void _expectReadable(WidgetTester tester, String label, Color background) {
  final foreground = _renderedLabel(tester, label);
  final ratio = _contrast(foreground, background);
  expect(
    ratio,
    greaterThanOrEqualTo(4.5),
    reason: '$label contrast ${ratio.toStringAsFixed(2)}:1',
  );
}

void main() {
  for (final brightness in Brightness.values) {
    testWidgets(
      'shared rendered text and outline action labels remain readable on $brightness surfaces',
      (tester) async {
        final theme = brightness == Brightness.dark
            ? buildMakoloDarkTheme()
            : buildMakoloLightTheme();
        final surfaces = theme.extension<MakoloSurfaces>()!;
        var activations = 0;
        for (final background in [
          surfaces.canvas,
          surfaces.low,
          surfaces.surface,
          surfaces.raised,
        ]) {
          await tester.pumpWidget(
            MaterialApp(
              theme: theme,
              home: Scaffold(
                backgroundColor: background,
                body: Column(
                  children: [
                    MakoloActionButton(
                      label: 'Voir plus',
                      appearance: MakoloActionAppearance.quiet,
                      onPressed: () => activations++,
                    ),
                    MakoloActionButton(
                      label: 'Retour aux offres',
                      appearance: MakoloActionAppearance.secondary,
                      icon: Icons.arrow_back,
                      onPressed: () => activations++,
                    ),
                    const MakoloActionButton(
                      label: 'Non disponible',
                      appearance: MakoloActionAppearance.secondary,
                      onPressed: null,
                    ),
                    MakoloActionButton(
                      label: 'Créer en brouillon',
                      appearance: MakoloActionAppearance.primary,
                      onPressed: () => activations++,
                    ),
                  ],
                ),
              ),
            ),
          );
          await tester.pumpAndSettle();
          _expectReadable(tester, 'Voir plus', background);
          _expectReadable(tester, 'Retour aux offres', background);
          final disabled = tester.widget<OutlinedButton>(
            find.ancestor(
              of: find.text('Non disponible'),
              matching: find.byType(OutlinedButton),
            ),
          );
          expect(disabled.onPressed, isNull);
          expect(
            _renderedLabel(tester, 'Non disponible'),
            isNot(_renderedLabel(tester, 'Retour aux offres')),
          );
          final filled = find.descendant(
            of: find.byType(FilledButton),
            matching: find.byType(Material),
          );
          final filledBackground = tester.widget<Material>(filled).color!;
          expect(filledBackground, MakoloColors.indigo);
          _expectReadable(tester, 'Créer en brouillon', filledBackground);
          await tester.tap(find.text('Voir plus'));
          await tester.tap(find.text('Retour aux offres'));
          await tester.tap(find.text('Créer en brouillon'));
          await tester.pumpAndSettle();
          expect(tester.takeException(), isNull);
        }
        expect(activations, 12);
        expect(theme.colorScheme.primary, MakoloColors.indigo);
      },
    );
  }

  testWidgets(
    'actual Discovery N1 description expansion is a readable collective action',
    (tester) async {
      await PresentationHarness.pump(
        tester,
        brightness: Brightness.dark,
        child: SingleChildScrollView(
          child: DiscoveryPossibilityUnit(
            item: DiscoveryItemPresentation(
              family: 'activity',
              id: 'test',
              candidateKey: 'activity:test',
              title: 'Opportunité de recette',
              summary: List.filled(
                8,
                'Description publique synthétique de cette opportunité.',
              ).join(' '),
              savedState: 'not_saved',
              capabilities: const {'view'},
              links: const {},
            ),
            collectiveReadOnly: true,
            onOpen: () {},
          ),
        ),
      );
      final expand = find.byKey(const Key('discover-description-expand'));
      expect(expand, findsOneWidget);
      await tester.ensureVisible(expand);
      await tester.pumpAndSettle();
      _expectReadable(tester, 'Voir plus', MakoloSurfaces.dark.canvas);
      await tester.tap(expand);
      await tester.pumpAndSettle();
      _expectReadable(tester, 'Voir moins', MakoloSurfaces.dark.canvas);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'actual collective Appuis secondary and family commands meet contrast',
    (tester) async {
      var create = 0;
      await PresentationHarness.pump(
        tester,
        brightness: Brightness.dark,
        child: SingleChildScrollView(
          child: AppuisDashboard(
            snapshots: {
              // Exercise the partners header, independently of the
              // pre-existing compact recognition header layout defect.
              'partners': {
                'relationships': List.generate(
                  4,
                  (index) => {
                    'id': 'partner-$index',
                    'name': 'Partenaire $index',
                    'status': 'active',
                  },
                ),
              },
            },
            space: true,
            actorKey: 'space:fixture',
            busy: false,
            onAction: (_, _, _) async {},
            onReadProgram: (_) async => null,
            onCreateSpaceItem: (_, _, _) async => false,
            canMutate: true,
            canSpendRecognition: () => false,
            onRedeemRecognition: (_) async => null,
            onReloadRecognition: () async => null,
            allowed: (_, _, _) => false,
            onCreateLoyaltyProgram: () => create++,
          ),
        ),
      );
      final family = find.text('Tout voir');
      expect(family, findsOneWidget);
      await tester.ensureVisible(family);
      await tester.pumpAndSettle();
      _expectReadable(tester, 'Tout voir', MakoloSurfaces.dark.canvas);
      final action = find.text('Créer le programme de fidélité');
      await tester.ensureVisible(action);
      await tester.pumpAndSettle();
      _expectReadable(
        tester,
        'Créer le programme de fidélité',
        MakoloSurfaces.dark.canvas,
      );
      await tester.tap(action);
      await tester.pumpAndSettle();
      expect(create, 1);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'real commercial offer editor retains brand CTA and readable secondary action and focus',
    (tester) async {
      const session = AuthSession(
        accessToken: 'synthetic',
        refreshToken: 'synthetic',
        profileId: 'profile-a',
      );
      const activity = '00000000-0000-0000-0000-000000000001';
      final tokens = MemoryTokenStore(session: session);
      final requests = <MockRequest>[];
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((request) async {
          requests.add(request);
          return MockResponse(
            jsonEncode({
              'activity': {'id': activity, 'title': 'Activité synthétique'},
              'options': {
                'payment_modes': [
                  ['none', 'Sans paiement'],
                ],
                'statuses': [
                  ['draft', 'Brouillon'],
                ],
              },
              'items': [],
              'page': {'count': 0, 'offset': 0, 'limit': 20, 'has_more': false},
            }),
            200,
          );
        }).dio,
      );
      addTearDown(api.close);
      final runtime = AppRuntime(
        tokens: tokens,
        session: session,
        recovery: SessionRecoveryController(),
        api: api,
      );
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      await tester.pumpWidget(
        MaterialApp(
          theme: buildMakoloDarkTheme(),
          home: SpaceWorkOfferEditorScreen.personal(
            runtime: runtime,
            activityId: activity,
          ),
        ),
      );
      await tester.pumpAndSettle();
      final name = find.widgetWithText(TextFormField, 'Nom de l’offre');
      expect(name, findsOneWidget);
      await tester.tap(name);
      await tester.pumpAndSettle();
      final focused = tester.widget<InputDecorator>(
        find.descendant(of: name, matching: find.byType(InputDecorator)),
      );
      expect(focused.isFocused, isTrue);
      _expectReadable(tester, 'Nom de l’offre', MakoloSurfaces.dark.low);
      final border = focused.decoration.focusedBorder as OutlineInputBorder;
      expect(
        _contrast(border.borderSide.color, MakoloSurfaces.dark.low),
        greaterThanOrEqualTo(3),
      );
      FocusManager.instance.primaryFocus?.unfocus();
      await tester.pumpAndSettle();
      final primary = find.text('Créer en brouillon');
      await tester.scrollUntilVisible(
        primary,
        220,
        scrollable: find.byType(Scrollable).first,
      );
      final fill = tester
          .widget<Material>(
            find.descendant(
              of: find.byType(FilledButton),
              matching: find.byType(Material),
            ),
          )
          .color!;
      expect(fill, MakoloColors.indigo);
      _expectReadable(tester, 'Créer en brouillon', fill);
      final secondary = find.text('Retour aux offres');
      await tester.ensureVisible(secondary);
      await tester.pumpAndSettle();
      _expectReadable(tester, 'Retour aux offres', MakoloSurfaces.dark.canvas);
      expect(requests, isNotEmpty);
      expect(requests.every((r) => r.method == 'GET'), isTrue);
      expect(tester.takeException(), isNull);
    },
  );
}
