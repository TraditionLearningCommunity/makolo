import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/features/discovery/discovery_selector.dart';
import 'package:makolo_mobile/network/api_error.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/presentation/possibilities/discovery_possibility_unit.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

const _a = AuthSession(
  accessToken: 'synthetic-a',
  refreshToken: 'refresh-a',
  profileId: 'profile-a',
  localSessionId: 'lineage-a',
);
const _b = AuthSession(
  accessToken: 'synthetic-b',
  refreshToken: 'refresh-b',
  profileId: 'profile-b',
  localSessionId: 'lineage-b',
);

DiscoveryItemPresentation _item() => DiscoveryItemPresentation(
  family: 'activity',
  id: 'same-item',
  candidateKey: 'activity:same-item',
  title: 'Atelier public',
  summary: 'Atelier public : Session ouverte.',
  wire: const {
    'detail': {
      'description': 'Atelier public\nSession ouverte. Matériel fourni.',
    },
  },
  savedState: 'not_saved',
  capabilities: const {'view', 'save'},
  links: const {},
);

void main() {
  test(
    'Profile-bound PUT refuses another current Profile before transport',
    () async {
      final tokens = MemoryTokenStore(session: _b);
      var calls = 0;
      final api = MakoloApiClient(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: tokens,
        dio: MockClient((_) async {
          calls++;
          return const MockResponse('{}', 200);
        }).dio,
      );
      addTearDown(api.close);
      await expectLater(
        api.putForProfile(
          'api/v1/discovery/items/activity/same-item/saved/',
          expectedProfileId: 'profile-a',
        ),
        throwsA(isA<MakoloRequestCancelled>()),
      );
      expect(calls, 0);
    },
  );

  for (final status in [200, 401]) {
    test(
      'PUT cannot borrow or confirm a replacement login of the same Profile ($status)',
      () async {
        final tokens = MemoryTokenStore(session: _a);
        final arrived = Completer<void>();
        final release = Completer<MockResponse>();
        var calls = 0;
        final api = MakoloApiClient(
          baseUri: Uri.parse('https://makolo.invalid/'),
          tokenStore: tokens,
          dio: MockClient((_) async {
            calls++;
            if (!arrived.isCompleted) arrived.complete();
            return release.future;
          }).dio,
        );
        addTearDown(api.close);
        final pending = api.putForProfile(
          'api/v1/discovery/items/activity/same-item/saved/',
          expectedProfileId: 'profile-a',
        );
        final expectation = expectLater(
          pending,
          throwsA(isA<MakoloRequestCancelled>()),
        );
        await arrived.future;
        tokens.session = _a.copyWith(
          accessToken: 'synthetic-new-a',
          refreshToken: 'refresh-new-a',
          localSessionId: 'new-lineage-a',
        );
        release.complete(MockResponse('{}', status));
        await expectation;
        expect(calls, 1);
      },
    );
  }

  testWidgets(
    'late Save confirmation never belongs to the same candidate in another Profile',
    (tester) async {
      final first = Completer<void>();
      final second = Completer<void>();
      final profile = ValueNotifier<String>('profile-a');
      addTearDown(profile.dispose);
      await PresentationHarness.pump(
        tester,
        viewport: const Size(360, 800),
        child: ValueListenableBuilder<String>(
          valueListenable: profile,
          builder: (_, value, _) => DiscoveryPossibilityUnit(
            item: _item(),
            profileId: value,
            onOpen: () {},
            onSave: () => value == 'profile-a' ? first.future : second.future,
          ),
        ),
      );
      final save = find.byKey(const Key('discover-save-n1'));
      await tester.tap(save);
      await tester.pump();
      profile.value = 'profile-b';
      await tester.pump();
      expect(tester.widget<IconButton>(save).tooltip, 'Enregistrer');
      await tester.tap(save);
      await tester.pump();
      first.complete();
      await tester.pump();
      expect(tester.widget<IconButton>(save).tooltip, 'Enregistrement…');
      second.complete();
      await tester.pump();
      expect(tester.widget<IconButton>(save).tooltip, 'Enregistré');
    },
  );

  testWidgets('owner refusal is not converted to a saved indicator', (
    tester,
  ) async {
    await PresentationHarness.pump(
      tester,
      viewport: const Size(360, 800),
      child: DiscoveryPossibilityUnit(
        item: _item(),
        profileId: 'profile-a',
        onOpen: () {},
        onSave: () async => throw StateError('Owner refused'),
      ),
    );
    final save = find.byKey(const Key('discover-save-n1'));
    await tester.tap(save);
    await tester.pump();
    expect(
      tester.widget<IconButton>(save).tooltip,
      'Échec de l’enregistrement. Réessayer',
    );
    expect(
      tester.widget<DiscoveryOrbitIcon>(find.byType(DiscoveryOrbitIcon)).saved,
      isFalse,
    );
  });

  test('old follow receipt cannot clear or confirm a new viewer request', () {
    final scope = DiscoveryFollowController();
    addTearDown(scope.dispose);
    const key = 'space:owner';
    expect(scope.begin(key), isTrue);
    final old = scope.generation;
    scope.clear();
    expect(scope.begin(key), isTrue);
    scope.confirm(key, true, expectedGeneration: old);
    scope.finish(key, expectedGeneration: old);
    expect(scope.followedFor(key), isNull);
    expect(scope.isPending(key), isTrue);
  });

  testWidgets(
    'shared card keeps exact title once and visibly names primary route',
    (tester) async {
      var opens = 0;
      await PresentationHarness.pump(
        tester,
        viewport: const Size(320, 720),
        child: DiscoveryPossibilityUnit(
          item: _item(),
          profileId: 'profile-a',
          onOpen: () => opens++,
          onSave: () async {},
        ),
      );
      expect(find.text('Atelier public'), findsOneWidget);
      expect(find.text('Session ouverte. Matériel fourni.'), findsOneWidget);
      expect(find.text('Détails'), findsOneWidget);
      await tester.ensureVisible(find.byKey(const Key('discover-primary-n1')));
      await tester.tap(find.byKey(const Key('discover-primary-n1')));
      await tester.pump();
      expect(opens, 1);
      expect(tester.takeException(), isNull);
    },
  );
}
