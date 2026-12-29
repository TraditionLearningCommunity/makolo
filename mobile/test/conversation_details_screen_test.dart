import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/data/local/profile_store.dart';
import 'package:makolo_mobile/features/continuity/conversation_details_screen.dart';
import 'package:makolo_mobile/features/continuity/conversation_repository.dart';

import 'support/presentation_harness.dart';

void main() {
  late MakoloDatabase database;
  late ProfileStore store;
  late ConversationRepository repository;

  setUp(() async {
    database = MakoloDatabase.memory();
    store = ProfileStore(database, 'profile-a');
    await database.customSelect('SELECT 1').getSingle();
    repository = ConversationRepository(
      database: database,
      store: store,
      profileId: 'profile-a',
    );
  });

  tearDown(() async {
    await database.close();
  });

  Future<void> putDetail({
    String scope = 'restricted',
    String title = 'Préparation pratique — Salon des mines',
    String purpose = 'Préparer la participation et suivre les décisions.',
    bool canManage = false,
    bool canInvite = false,
    List<Map<String, dynamic>> people = const [],
    List<Map<String, dynamic>> media = const [],
    List<Map<String, dynamic>> resources = const [],
  }) => store.putProjection(
    kind: ConversationRepository.detailProjectionKind,
    resourceKey: 'conv-1',
    schemaVersion: 1,
    payload: {
      'id': 'conv-1',
      'title': title,
      'purpose': purpose,
      'context': {'kind': 'group', 'label': 'Salon des mines'},
      'subject': {
        'kind': 'group',
        'label': 'Salon des mines',
        'image_url': null,
      },
      'members': {
        'scope': scope,
        'people': people,
        'can_manage': canManage,
        'can_invite': canInvite,
      },
      'media': media,
      'resources': resources,
      'personal_state': {
        'muted': true,
        'pinned': false,
        'revisit': false,
        'hidden': false,
        'archived': false,
      },
      'points': [],
      'essential': [],
      'elsewhere': [],
    },
  );

  PresentationHarness.testWithLocalStorage(
    'detail hero and restricted members are local-first',
    (tester) async {
      await tester.runAsync(putDetail);
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationDetailsScreen(
            repository: repository,
            conversationId: 'conv-1',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Salon des mines'), findsOneWidget);
      expect(
        find.text('Préparer la participation et suivre les décisions.'),
        findsOneWidget,
      );
      expect(
        find.byKey(const Key('conversation-details-tabs')),
        findsOneWidget,
      );
      expect(find.text('Liste privée'), findsOneWidget);
      expect(find.text('Partager'), findsNothing);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'restricted members show the confirmed personal participation',
    (tester) async {
      await tester.runAsync(
        () => putDetail(
          people: const [
            {
              'id': 'profile-a',
              'participation_id': 'participation-a',
              'identifier': 'marie',
              'label': 'Marie',
              'is_me': true,
              'status': 'active',
            },
          ],
        ),
      );
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationDetailsScreen(
            repository: repository,
            conversationId: 'conv-1',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Marie'), findsOneWidget);
      expect(find.text('@marie · Vous'), findsOneWidget);
      expect(find.text('Aucun participant ajouté'), findsNothing);
      expect(
        find.byKey(const Key('conversation-invite-identifier')),
        findsNothing,
      );
    },
  );

  PresentationHarness.testWithLocalStorage(
    'detail avoids duplicate identity and empty invitation sections',
    (tester) async {
      await tester.runAsync(
        () => putDetail(
          scope: 'explicit',
          title: 'Salon des mines',
          purpose: 'Salon des mines',
          canManage: true,
        ),
      );
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationDetailsScreen(
            repository: repository,
            conversationId: 'conv-1',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Salon des mines'), findsOneWidget);
      expect(find.text('Aucune invitation en attente'), findsNothing);
      expect(find.text('Aucun collectif invité'), findsNothing);
      expect(
        find.byKey(const Key('conversation-invite-identifier')),
        findsNothing,
      );
      await tester.tap(find.text('Paramètres'));
      await tester.pumpAndSettle();
      final requests = find.text('Gérer les demandes d’entrée');
      final settings = find.byKey(
        const Key('conversation-details-settings-list'),
      );
      await tester.scrollUntilVisible(
        requests,
        150,
        scrollable: find.descendant(
          of: settings,
          matching: find.byType(Scrollable),
        ),
      );
      await tester.pumpAndSettle();
      expect(requests.hitTestable(), findsOneWidget);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'authorized media index and personal settings are separate',
    (tester) async {
      await tester.runAsync(
        () => putDetail(
          scope: 'direct',
          people: const [
            {'label': 'Vous', 'is_me': true},
            {'label': 'Marie', 'is_me': false},
          ],
          media: const [
            {
              'id': 'media-1',
              'kind': 'image',
              'name': 'salon.jpg',
              'mime_type': 'image/jpeg',
            },
          ],
          resources: const [
            {
              'id': 'resource-1',
              'kind': 'text',
              'title': 'Préparer mon badge',
              'description': 'Consignes pratiques',
            },
          ],
        ),
      );
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationDetailsScreen(
            repository: repository,
            conversationId: 'conv-1',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Marie'), findsOneWidget);

      await tester.tap(find.text('Médias'));
      await tester.pumpAndSettle();
      expect(find.text('salon.jpg'), findsOneWidget);

      await tester.ensureVisible(find.text('Ressources'));
      await tester.tap(find.text('Ressources'));
      await tester.pumpAndSettle();
      expect(find.text('Préparer mon badge'), findsOneWidget);

      await tester.ensureVisible(find.text('Paramètres'));
      await tester.tap(find.text('Paramètres'));
      await tester.pumpAndSettle();
      expect(
        find.byKey(const Key('conversation-detail-setting-mute')),
        findsOneWidget,
      );
      expect(
        find.byKey(const Key('conversation-detail-setting-archive')),
        findsOneWidget,
      );
      final mute = tester.widget<SwitchListTile>(
        find.byKey(const Key('conversation-detail-setting-mute')),
      );
      expect(mute.value, isTrue);
    },
  );
}
