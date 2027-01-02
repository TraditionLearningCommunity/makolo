import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/discovery/discovery_selector.dart';
import 'package:makolo_mobile/features/discovery/discovery_share_sheet.dart';
import 'package:makolo_mobile/features/ongoing/ongoing_screen.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/repositories/personal_repository.dart';

import 'dio_testing.dart';
import 'fakes.dart';
import 'support/presentation_harness.dart';

const _opportunity = '11111111-2222-4333-8444-555555555555';
const _privateTitle = 'Libellé de démarche synthétique personnelle';
const _privateSummary = 'Synthèse de continuité synthétique personnelle';
const _publicLink = 'https://makolo.invalid/share/public-test/';
const _shareChannel = MethodChannel('dev.fluttercommunity.plus/share');

class _UnusedStore implements ProfileStore {
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

StoredProjection _projection({required bool admitted}) => StoredProjection(
  kind: 'personal.ongoing',
  schemaVersion: 1,
  receivedAt: DateTime.utc(2026, 12, 31),
  payload: {
    'items': [
      {
        'id': 'ongoing-personal',
        'kind': 'journey',
        'source': {
          'kind': 'journey',
          'id': 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee',
        },
        'title': _privateTitle,
        'summary': _privateSummary,
        'state': 'waiting',
        'capabilities': ['open_detail'],
        'links': {'web': '/me/journeys/aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee/'},
        'n1': {
          'primary_action': {
            'label': 'Voir la démarche',
            'icon': 'route',
            'intent': 'open_owner',
          },
          'possibility': {
            'id': _opportunity,
            'family': 'activity',
            'saved_state': 'not_saved',
            'capabilities': [if (admitted) 'share'],
            'links': {
              'share': '/api/v1/sharing/possibilities/activity/$_opportunity/',
            },
          },
        },
      },
    ],
    'continuation': {'state': 'end', 'token': null},
  },
);

MakoloApiClient _api(List<MockRequest> requests) => MakoloApiClient(
  baseUri: Uri.parse('https://makolo.invalid/'),
  tokenStore: MemoryTokenStore(
    session: const AuthSession(
      accessToken: 'test',
      refreshToken: 'test',
      profileId: 'profile-a',
    ),
  ),
  dio: MockClient((request) async {
    requests.add(request);
    return const MockResponse('{"state":"link","url":"$_publicLink"}', 200);
  }).dio,
);

void main() {
  testWidgets(
    'real Ongoing public-share action sends only the neutral opportunity caption and confirmed link',
    (tester) async {
      final requests = <MockRequest>[];
      final api = _api(requests);
      addTearDown(api.close);
      final shared = <Map<Object?, Object?>>[];
      final messenger =
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(_shareChannel, (call) async {
        expect(call.method, 'share');
        shared.add(Map<Object?, Object?>.from(call.arguments as Map));
        return 'synthetic-share';
      });
      addTearDown(
        () => messenger.setMockMethodCallHandler(_shareChannel, null),
      );
      await PresentationHarness.pump(
        tester,
        child: OngoingScreen(
          repository: PersonalRepository(_UnusedStore()),
          projectionStream: Stream.value(_projection(admitted: true)),
          api: api,
          baseUri: api.baseUri,
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text(_privateTitle), findsWidgets);
      final share = find.byTooltip('Partager l’opportunité');
      expect(share, findsOneWidget);
      await tester.ensureVisible(share);
      await tester.pumpAndSettle();
      await tester.tap(share);
      await tester.pumpAndSettle();
      expect(requests, isEmpty);
      expect(find.byType(BottomSheet), findsOneWidget);
      await tester.tap(find.text('Partager avec…'));
      await tester.pumpAndSettle();
      expect(requests, hasLength(1));
      expect(
        requests.single.url.path,
        '/api/v1/sharing/possibilities/activity/$_opportunity/',
      );
      expect(requests.single.data, {'intent': 'view'});
      expect(shared.single['text'], 'Opportunité Makolo\n$_publicLink');
      expect(shared.single.keys, ['text']);
      final control = tester.widget<DiscoveryShareControl>(
        find.byType(DiscoveryShareControl),
      );
      expect(control.item.title, 'Opportunité Makolo');
      expect(control.item.summary, isEmpty);
      expect(find.text(_privateTitle), findsWidgets);

      await tester.tap(share);
      await tester.pumpAndSettle();
      expect(
        find.text(
          'Ce partage concerne l’opportunité publique, pas votre démarche.',
        ),
        findsOneWidget,
      );
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      expect(requests, hasLength(1));
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'Ongoing with an unadmitted opportunity still has no share action',
    (tester) async {
      final requests = <MockRequest>[];
      final api = _api(requests);
      addTearDown(api.close);
      await PresentationHarness.pump(
        tester,
        child: OngoingScreen(
          repository: PersonalRepository(_UnusedStore()),
          projectionStream: Stream.value(_projection(admitted: false)),
          api: api,
          baseUri: api.baseUri,
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text(_privateTitle), findsWidgets);
      expect(find.byType(DiscoveryShareControl), findsNothing);
      expect(requests, isEmpty);
    },
  );

  testWidgets(
    'actual public Discovery share retains its projected public title',
    (tester) async {
      final requests = <MockRequest>[];
      final api = _api(requests);
      addTearDown(api.close);
      String? shared;
      final messenger =
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(_shareChannel, (call) async {
        shared = (call.arguments as Map)['text'] as String?;
        return 'synthetic-share';
      });
      addTearDown(
        () => messenger.setMockMethodCallHandler(_shareChannel, null),
      );
      await PresentationHarness.pump(
        tester,
        child: DiscoveryShareControl(
          item: const DiscoveryItemPresentation(
            family: 'activity',
            id: _opportunity,
            candidateKey: 'activity:$_opportunity',
            title: 'Atelier public projeté',
            summary: '',
            savedState: 'not_saved',
            capabilities: {'view'},
            links: {'web_share': '/discovery/share/activity/$_opportunity/'},
          ),
          api: api,
          authenticated: true,
          iconOnly: true,
          baseUri: api.baseUri,
        ),
      );
      await tester.tap(find.byTooltip('Partager l’opportunité'));
      await tester.pumpAndSettle();
      expect(
        find.text(
          'Ce partage concerne l’opportunité publique, pas votre démarche.',
        ),
        findsNothing,
      );
      await tester.tap(find.text('Partager avec…'));
      await tester.pumpAndSettle();
      expect(shared, 'Atelier public projeté\n$_publicLink');
      expect(requests, hasLength(1));
      expect(tester.takeException(), isNull);
    },
  );
}
