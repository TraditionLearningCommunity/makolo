import 'dart:async';
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/design/surface_states.dart';
import 'package:makolo_mobile/features/now/now_media_viewer.dart';
import 'package:makolo_mobile/features/now/now_screen.dart';
import 'package:makolo_mobile/features/now/now_selector.dart';
import 'package:makolo_mobile/navigation/destination.dart';
import 'package:makolo_mobile/network/api_error.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/presentation/contracts/now_presentation.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

const _artifactId = '11111111-2222-4333-8444-555555555555';
const _imageId = 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee';
const _profile = 'profile-a';
const _document = NowMediaBindingPresentation(
  resourceRef: 'journey_artifact:$_artifactId',
  target: NowMediaTarget.makoloPreparation,
  purpose: NowMediaPurpose.prepare,
  kind: NowMediaKind.document,
  label: 'Document de préparation',
  authorized: true,
  url: '/api/v1/me/now/media/journey-artifacts/$_artifactId/?view=text',
);
const _recognition = NowMediaBindingPresentation(
  resourceRef: 'presentation_media_use:$_imageId',
  target: NowMediaTarget.subject,
  purpose: NowMediaPurpose.recognize,
  kind: NowMediaKind.image,
  label: 'Image de reconnaissance',
  authorized: true,
  url: '/presentation/media/uses/$_imageId/file/',
);
const _revoked = NowMediaBindingPresentation(
  resourceRef: 'journey_artifact:$_artifactId',
  target: NowMediaTarget.makoloPreparation,
  purpose: NowMediaPurpose.prepare,
  kind: NowMediaKind.document,
  label: 'Document retiré',
  authorized: false,
  url: '/api/v1/me/now/media/journey-artifacts/$_artifactId/?view=text',
);

NowSituationPresentation _item({
  String id = 'now-1',
  String title = 'Déplacement',
  String response = 'wait',
  List<NowMediaBindingPresentation> media = const [],
  bool composed = false,
}) => NowSituationPresentation(
  identity: id,
  reference: StructuredDestination(kind: 'now', id: id),
  ownerDestination: StructuredDestination(kind: 'journey', id: id),
  humanContext: title,
  meaning: 'Préparation nécessaire.',
  whyNow: 'Une étape reste ouverte.',
  consequence: 'Un autre engagement dépend de cette étape.',
  turnLabel: response == 'wait' ? 'Le prestataire doit répondre.' : null,
  horizon: response == 'wait' ? 'Vendredi' : null,
  responseType: response,
  responseLabel: 'Ouvrir la démarche',
  emphasis: NowPresentationEmphasis.primary,
  mediaBindings: media,
  relationMembers: composed
      ? const [
          NowRelationMemberPresentation(
            id: 'a',
            label: 'Voyage',
            subtext: 'Billet',
          ),
          NowRelationMemberPresentation(
            id: 'b',
            label: 'Rendez-vous',
            subtext: 'Horaire',
          ),
        ]
      : const [],
  relations: composed
      ? const [
          NowRelationPresentation(
            kind: 'dependency',
            memberIds: ['a', 'b'],
            summary: 'Contexte commun',
          ),
        ]
      : const [],
);

NowSelection _selection(List<NowSituationPresentation> items) => NowSelection(
  situations: items,
  continuation: const NowContinuationPresentation(
    state: NowContinuationState.end,
  ),
  state: const MakoloSurfacePresentation(
    availability: MakoloAvailabilityCue.content,
  ),
);

AuthSession _session(String profile, String line) => AuthSession(
  accessToken: 'access-$profile',
  refreshToken: 'refresh-$profile',
  profileId: profile,
  localSessionId: line,
);

class _Reader extends MakoloApiClient {
  _Reader()
    : super(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: MemoryTokenStore(session: _session(_profile, 'local-a')),
      );
  final reads = <String>[];

  @override
  Future<ApiResponse> downloadForProfile(
    String path, {
    required String destinationPath,
    required String expectedProfileId,
    MakoloCancelHandle? cancel,
  }) async {
    expect(expectedProfileId, _profile);
    reads.add(path);
    File(destinationPath)
        .writeAsStringSync('Contenu propriétaire du document.');
    return const ApiResponse(200, '', {});
  }
}

void main() {
  test('media scope forbids personal private artifacts from Space and checks exact resource', () {
    expect(nowAuthorizedMediaPath(_document), isNotNull);
    expect(nowAuthorizedMediaPath(_document, actorSpaceId: 'space-a'), isNull);
    expect(
      nowAuthorizedMediaPath(_recognition, actorSpaceId: 'space-a'),
      isNotNull,
    );
    expect(nowAuthorizedMediaPath(_revoked), isNull);
    const incoherent = NowMediaBindingPresentation(
      resourceRef: 'journey_artifact:$_imageId',
      target: NowMediaTarget.subject,
      purpose: NowMediaPurpose.prepare,
      kind: NowMediaKind.document,
      authorized: true,
      url: '/api/v1/me/now/media/journey-artifacts/$_artifactId/?view=text',
    );
    expect(nowAuthorizedMediaPath(incoherent), isNull);
  });

  test(
    'open-media scope generation cannot revive a revoked or switched binding',
    () async {
      final scope = NowMediaAccessScope();
      final item = _item(media: [_document]);
      scope.replace([item], _profile, null);
      final first = scope.generation;
      final firstLease = scope.leaseFor(
        item.identity,
        _document,
        _profile,
        null,
      );
      expect(scope.allows(item.identity, _document, _profile, null), isTrue);
      scope.replace([item], _profile, 'space-a');
      expect(
        scope.allows(item.identity, _document, _profile, 'space-a'),
        isFalse,
      );
      scope.replace([item], _profile, null);
      expect(scope.generation, greaterThan(first));
      expect(
        scope.allows(
          item.identity,
          _document,
          _profile,
          null,
          lease: firstLease,
        ),
        isFalse,
      );
      scope.replace(
        [
          _item(media: [_revoked]),
        ],
        _profile,
        null,
      );
      expect(scope.allows(item.identity, _document, _profile, null), isFalse);
      await Future<void>.delayed(Duration.zero);
      scope.dispose();
    },
  );

  test('scoped download refuses the wrong Profile before dispatch', () async {
    final root = Directory.systemTemp.createTempSync('now-scope-');
    addTearDown(() => root.deleteSync(recursive: true));
    var requests = 0;
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: MemoryTokenStore(session: _session('profile-b', 'local-b')),
      dio: MockClient((request) async {
        requests++;
        return const MockResponse('private', 200);
      }).dio,
    );
    addTearDown(api.close);
    final destination = '${root.path}/document';
    await expectLater(
      api.downloadForProfile(
        'api/v1/me/media/',
        destinationPath: destination,
        expectedProfileId: _profile,
      ),
      throwsA(isA<MakoloRequestCancelled>()),
    );
    expect(requests, 0);
    expect(File(destination).existsSync(), isFalse);
  });

  test('scoped delayed download removes bytes after Profile changes', () async {
    final root = Directory.systemTemp.createTempSync('now-scope-');
    addTearDown(() => root.deleteSync(recursive: true));
    final dispatched = Completer<void>();
    final response = Completer<MockResponse>();
    final tokens = MemoryTokenStore(session: _session(_profile, 'local-a'));
    final api = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokens,
      dio: MockClient((request) async {
        dispatched.complete();
        return response.future;
      }).dio,
    );
    addTearDown(api.close);
    final destination = '${root.path}/document';
    final pending = api.downloadForProfile(
      'api/v1/me/media/',
      destinationPath: destination,
      expectedProfileId: _profile,
    );
    final verification = expectLater(
      pending,
      throwsA(isA<MakoloRequestCancelled>()),
    );
    await dispatched.future;
    await tokens.writeSession(_session('profile-b', 'local-b'));
    response.complete(const MockResponse('private', 200));
    await verification;
    expect(File(destination).existsSync(), isFalse);
    expect(File('$destination.part').existsSync(), isFalse);
  });

  test('explicit attention governs visual emphasis without reordering', () {
    final selected = const NowSelector().select(
      projection: StoredProjection(
        kind: 'personal.now',
        schemaVersion: 1,
        receivedAt: DateTime.utc(2026, 12, 31),
        payload: {
          'items': [
            {
              'id': 'near',
              'human_context': 'Near',
              'state_meaning': 'À suivre',
              'attention': {'level': 'near'},
            },
            {
              'id': 'foreground',
              'human_context': 'Foreground',
              'state_meaning': 'Attention',
              'attention': {'level': 'foreground'},
            },
          ],
        },
      ),
      now: DateTime.utc(2026, 12, 31),
    );
    expect(selected.situations.map((item) => item.identity), [
      'near',
      'foreground',
    ]);
    expect(
      selected.situations.first.emphasis,
      NowPresentationEmphasis.secondary,
    );
    expect(selected.situations.last.emphasis, NowPresentationEmphasis.primary);
  });

  testWidgets(
    'S5 relations and S4 waiting compose without forcing a card on S1',
    (tester) async {
      await PresentationHarness.pump(
        tester,
        viewport: const Size(412, 915),
        child: NowView(selection: _selection([_item(composed: true)])),
      );
      expect(find.text('Voyage'), findsOneWidget);
      expect(find.text('Rendez-vous'), findsOneWidget);
      expect(find.byType(Card), findsNWidgets(2));
      await tester.ensureVisible(find.text('Le prestataire doit répondre.'));
      expect(find.text('Le prestataire doit répondre.'), findsOneWidget);
      expect(find.text('Voir les détails'), findsNothing);
      expect(find.text('Lire dans Makolo'), findsNothing);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'one decision card groups a real owner action and no generic command',
    (tester) async {
      final api = _Reader();
      addTearDown(api.close);
      const item = NowSituationPresentation(
        identity: 'owner-decision',
        reference: StructuredDestination(kind: 'now', id: 'owner-decision'),
        ownerDestination: StructuredDestination(
          kind: 'waitlist',
          id: _artifactId,
        ),
        humanContext: 'Place disponible',
        meaning: 'La place peut être réservée.',
        responseType: 'decide',
        emphasis: NowPresentationEmphasis.primary,
        businessActions: [
          NowBusinessActionPresentation(
            capability: 'accept',
            label: 'Accepter la place',
            interactionDepth: NowInteractionDepth.directNow,
            confirmationRequired: true,
            href: '/api/v1/tickets/waitlist/$_artifactId/accept/',
          ),
        ],
      );
      await PresentationHarness.pump(
        tester,
        child: NowView(
          profileId: _profile,
          api: api,
          selection: _selection([item]),
        ),
      );
      expect(find.byType(Card), findsOneWidget);
      expect(find.text('Accepter la place'), findsOneWidget);
      await tester.tap(find.text('Accepter la place'));
      await tester.pumpAndSettle();
      expect(find.text('Confirmer votre décision'), findsOneWidget);
      await tester.tap(find.text('Annuler'));
      await tester.pumpAndSettle();
      expect(
        find.text('Décision confirmée par le propriétaire.'),
        findsNothing,
      );
    },
  );

  testWidgets(
    'local response filter uses compact popup and preserves owner order',
    (tester) async {
      await PresentationHarness.pump(
        tester,
        child: NowView(
          selection: _selection([
            _item(id: 'one', title: 'Voyage', response: 'wait'),
            _item(id: 'two', title: 'Concert', response: 'act'),
          ]),
        ),
      );
      await tester.tap(find.byKey(const ValueKey('now-filter-button')));
      await tester.pumpAndSettle();
      expect(find.byType(BottomSheet), findsNothing);
      await tester.tap(find.text('Agir'));
      await tester.pumpAndSettle();
      expect(find.text('Concert'), findsOneWidget);
      expect(find.text('Voyage'), findsNothing);
      await tester.tap(find.byKey(const ValueKey('now-filter-button')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Toutes les réponses'));
      await tester.pumpAndSettle();
      expect(find.text('Voyage'), findsOneWidget);
    },
  );

  testWidgets(
    'document opens reader without opening domain; depth remains distinct and revocation closes content',
    (tester) async {
      final root = Directory.systemTemp.createTempSync('now-reader-');
      const paths = MethodChannel('plugins.flutter.io/path_provider');
      final messenger =
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(paths, (_) async => root.path);
      addTearDown(() {
        messenger.setMockMethodCallHandler(paths, null);
        if (root.existsSync()) root.deleteSync(recursive: true);
      });
      final api = _Reader();
      addTearDown(api.close);
      late StateSetter update;
      var item = _item(response: 'act', media: [_document]);
      var opened = 0;
      await PresentationHarness.pump(
        tester,
        child: StatefulBuilder(
          builder: (context, setState) {
            update = setState;
            return NowView(
              profileId: _profile,
              api: api,
              selection: _selection([item]),
              onOpenOwner: (_) => opened++,
            );
          },
        ),
      );
      await tester.ensureVisible(find.text('Document de préparation'));
      // Real file/path-provider IO must not be waited using only the
      // widget test's fake clock. Retain the actual end-to-end assertion.
      await tester.runAsync(() async {
        await tester.tap(find.text('Document de préparation'));
        await tester.pump();
        await Future<void>.delayed(const Duration(milliseconds: 100));
      });
      final body = find.text('Contenu propriétaire du document.');
      for (
        var attempt = 0;
        attempt < 40 && body.evaluate().isEmpty;
        attempt++
      ) {
        await tester.runAsync(() async {
          await Future<void>.delayed(const Duration(milliseconds: 25));
          await tester.pump(const Duration(milliseconds: 50));
        });
      }
      expect(find.byType(NowMediaViewer), findsOneWidget);
      expect(body, findsOneWidget);
      expect(api.reads, [
        'api/v1/me/now/media/journey-artifacts/$_artifactId/?view=text',
      ]);
      expect(opened, 0);
      expect(find.text('Maintenant'), findsNothing);
      update(() => item = _item(response: 'act', media: [_revoked]));
      await tester.pumpAndSettle();
      expect(
        find.text('Ce média n’est plus disponible dans ce contexte.'),
        findsOneWidget,
      );
      expect(find.byTooltip('Télécharger dans Téléchargements'), findsNothing);
      await tester.pageBack();
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('now-focus-now-1')));
      await tester.pump();
      expect(find.byType(NowMediaViewer), findsNothing);
      expect(find.text('Maintenant'), findsOneWidget);
      expect(opened, 0);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump();
    },
  );
  for (final archetype in <String, String>{
    'generic': 'Activités : date à préparer',
    'community': 'Initiatives : réponse attendue',
    'creative': 'Créations : version en préparation',
    'media': 'Productions : livraison à vérifier',
    'education': 'Programmes : prochaine étape',
    'service_provider': 'Prestations : demande reçue',
    'commerce': 'Commerce : commande à suivre',
    'transport_operator': 'Transport : départ à organiser',
  }.entries) {
    testWidgets('shared Now renderer for synthetic Space ${archetype.key}', (
      tester,
    ) async {
      final item = _item(title: archetype.value, response: 'monitor');
      await PresentationHarness.pump(
        tester,
        viewport: const Size(390, 844),
        textScale: 1.6,
        brightness: Brightness.dark,
        child: NowView(
          profileId: _profile,
          actorSpaceId: archetype.key,
          selection: _selection([item]),
        ),
      );
      expect(find.byType(NowView), findsOneWidget);
      expect(find.text(archetype.value), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  }

  // Opt-in, actual widget pixels only. No new golden baseline is certified
  // until these snapshots are generated and reviewed on a functioning SDK.
  for (final asSpace in [false, true]) {
    testWidgets(
      'optional visual capture of shared ${asSpace ? 'Space' : 'Profile'} Now',
      (tester) async {
        final boundary = GlobalKey();
        final captureDir = Platform.environment['MAKOLO_NOW_CAPTURE_DIR'];
        final fontDir = Platform.environment['MAKOLO_NOW_FONT_DIR'];
        final useCaptureFonts = captureDir != null && fontDir != null;
        if (useCaptureFonts) {
          // Flutter widget tests otherwise use Ahem. Optional visual evidence
          // uses the SDK's fallback sans-serif and actual Material icons.
          await tester.runAsync(() async {
            final textLoader = FontLoader('NowReviewRoboto');
            for (final name in [
              'Roboto-Regular.ttf',
              'Roboto-Medium.ttf',
              'Roboto-Bold.ttf',
            ]) {
              textLoader.addFont(
                Future.value(
                  ByteData.sublistView(
                    File('$fontDir/$name').readAsBytesSync(),
                  ),
                ),
              );
            }
            await textLoader.load();
            final icons = FontLoader('MaterialIcons');
            icons.addFont(
              Future.value(
                ByteData.sublistView(
                  File('$fontDir/MaterialIcons-Regular.otf').readAsBytesSync(),
                ),
              ),
            );
            await icons.load();
          });
        }
        await PresentationHarness.pump(
          tester,
          viewport: const Size(390, 844),
          child: Builder(
            builder: (context) {
              final theme = Theme.of(context);
              return Theme(
                data: useCaptureFonts
                    ? theme.copyWith(
                        textTheme: theme.textTheme.apply(
                          fontFamily: 'NowReviewRoboto',
                        ),
                        primaryTextTheme: theme.primaryTextTheme.apply(
                          fontFamily: 'NowReviewRoboto',
                        ),
                      )
                    : theme,
                child: RepaintBoundary(
                  key: boundary,
                  child: ColoredBox(
                    color: theme.scaffoldBackgroundColor,
                    child: NowView(
                      profileId: _profile,
                      actorSpaceId: asSpace ? 'space-a' : null,
                      selection: _selection([
                        _item(
                          title: asSpace
                              ? 'Notre prochain départ'
                              : 'Mon prochain départ',
                          composed: true,
                        ),
                        _item(
                          id: 'two',
                          title: asSpace
                              ? 'Une demande reçue'
                              : 'Un document attendu',
                          response: 'act',
                        ),
                      ]),
                    ),
                  ),
                ),
              );
            },
          ),
        );
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
        final render =
            boundary.currentContext!.findRenderObject()!
                as RenderRepaintBoundary;
        if (captureDir != null && captureDir.isNotEmpty) {
          await tester.runAsync(() async {
            final image = await render.toImage(pixelRatio: 1);
            final bytes = await image.toByteData(
              format: ui.ImageByteFormat.png,
            );
            expect(bytes, isNotNull);
            final directory = Directory(captureDir)
              ..createSync(recursive: true);
            File('${directory.path}/now-${asSpace ? 'space' : 'profile'}.png')
                .writeAsBytesSync(bytes!.buffer.asUint8List());
            image.dispose();
          });
        }
      },
    );
  }
}
