import 'dart:async';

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
    'invitation dismissed while owner response is pending keeps lifecycle safe',
    (tester) async {
      await tester.runAsync(
        () => putDetail(scope: 'explicit', canInvite: true, canManage: true),
      );
      final delayed = _DelayedInvitationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
      );
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationDetailsScreen(
            repository: delayed,
            conversationId: 'conv-1',
          ),
        ),
      );
      await tester.pumpAndSettle();
      final invite = find.byKey(const Key('conversation-invite-identifier'));
      await tester.ensureVisible(invite);
      await tester.tap(invite);
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), 'marie');
      await tester.pumpAndSettle();
      final exact = find.byKey(const Key('conversation-invite-exact'));
      await tester.ensureVisible(exact);
      await tester.tap(exact);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Envoyer une invitation'));
      await tester.pump();
      expect(delayed.invites, 1);
      Navigator.of(tester.element(find.byType(TextField))).pop();
      await tester.pumpAndSettle();
      expect(tester.widget<FilledButton>(invite).onPressed, isNull);
      delayed.response.complete({'kind': 'profile', 'status': 'pending'});
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(delayed.invites, 1);
      expect(
        find.text('Invitation enregistrée. Une acceptation est nécessaire.'),
        findsOneWidget,
      );
      expect(tester.widget<FilledButton>(invite).onPressed, isNotNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'owner acknowledgement closes invitation once and distinguishes active participation',
    (tester) async {
      await tester.runAsync(
        () => putDetail(scope: 'explicit', canInvite: true, canManage: true),
      );
      final delayed = _DelayedInvitationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
      );
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationDetailsScreen(
            repository: delayed,
            conversationId: 'conv-1',
          ),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('conversation-invite-identifier')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), 'marie');
      await tester.pumpAndSettle();
      final exact = find.byKey(const Key('conversation-invite-exact'));
      await tester.ensureVisible(exact);
      await tester.tap(exact);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Envoyer une invitation'));
      await tester.pump();
      expect(
        tester
            .widget<FilledButton>(find.widgetWithText(FilledButton, 'Envoi…'))
            .onPressed,
        isNull,
      );
      delayed.response.complete({'kind': 'profile', 'status': 'active'});
      await tester.pumpAndSettle();
      expect(find.byType(TextField), findsNothing);
      expect(find.text('Participation confirmée.'), findsOneWidget);
      expect(delayed.invites, 1);
      expect(tester.takeException(), isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'dismissed invitation with uncertain acknowledgement is not retried automatically',
    (tester) async {
      await tester.runAsync(
        () => putDetail(scope: 'explicit', canInvite: true, canManage: true),
      );
      final delayed = _DelayedInvitationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
      );
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationDetailsScreen(
            repository: delayed,
            conversationId: 'conv-1',
          ),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('conversation-invite-identifier')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), 'marie');
      await tester.pumpAndSettle();
      final exact = find.byKey(const Key('conversation-invite-exact'));
      await tester.ensureVisible(exact);
      await tester.tap(exact);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Envoyer une invitation'));
      await tester.pump();
      Navigator.of(tester.element(find.byType(TextField))).pop();
      await tester.pump();
      delayed.response.completeError(StateError('acknowledgement unknown'));
      await tester.pumpAndSettle();
      expect(
        find.text(
          'Invitation non confirmée. Vérifiez les invitations avant de réessayer.',
        ),
        findsOneWidget,
      );
      expect(
        find.text('Invitation enregistrée. Une acceptation est nécessaire.'),
        findsNothing,
      );
      expect(delayed.invites, 1);
      expect(tester.takeException(), isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'late candidate results cannot rebuild a dismissed or reopened invitation',
    (tester) async {
      await tester.runAsync(
        () => putDetail(scope: 'explicit', canInvite: true, canManage: true),
      );
      final delayed = _DelayedInvitationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
        deferSearch: true,
      );
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationDetailsScreen(
            repository: delayed,
            conversationId: 'conv-1',
          ),
        ),
      );
      await tester.pumpAndSettle();
      final invite = find.byKey(const Key('conversation-invite-identifier'));
      await tester.tap(invite);
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), 'marie');
      await tester.pump();
      Navigator.of(tester.element(find.byType(TextField))).pop();
      await tester.pumpAndSettle();
      await tester.tap(invite);
      await tester.pumpAndSettle();
      delayed.searchResponse.complete([
        {'kind': 'profile', 'label': 'Marie ancienne', 'identifier': 'marie'},
      ]);
      await tester.pumpAndSettle();
      expect(find.text('Marie ancienne'), findsNothing);
      expect(
        tester.widget<TextField>(find.byType(TextField)).controller!.text,
        isEmpty,
      );
      expect(delayed.invites, 0);
      expect(tester.takeException(), isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'invitation uses an explicit candidate or exact identifier and remains accessible with keyboard',
    (tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      addTearDown(tester.view.resetViewInsets);
      await tester.runAsync(
        () => putDetail(scope: 'explicit', canInvite: true, canManage: true),
      );
      final delayed = _DelayedInvitationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
        deferSearch: true,
      );
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationDetailsScreen(
            repository: delayed,
            conversationId: 'conv-1',
          ),
        ),
      );
      await tester.pumpAndSettle();
      final invite = find.byKey(const Key('conversation-invite-identifier'));
      await tester.ensureVisible(invite);
      await tester.tap(invite);
      await tester.pumpAndSettle();
      tester.view.viewInsets = const FakeViewPadding(bottom: 300);
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), 'mar');
      await tester.pump();
      final send = find.widgetWithText(FilledButton, 'Envoyer une invitation');
      expect(tester.widget<FilledButton>(send).onPressed, isNull);
      expect(delayed.invites, 0);
      delayed.searchResponse.complete([
        {
          'kind': 'profile',
          'label': 'Marie distincte',
          'identifier': 'marie-unique',
        },
        {
          'kind': 'space',
          'label': 'Collectif non offert',
          'identifier': 'autre',
        },
      ]);
      await tester.pumpAndSettle();
      expect(find.text('Collectif non offert'), findsNothing);
      expect(find.byType(DropdownButtonFormField<String>), findsNothing);
      final candidate = find.text('Marie distincte');
      await tester.ensureVisible(candidate);
      await tester.tap(candidate);
      await tester.pumpAndSettle();
      expect(
        find.byKey(const Key('conversation-invite-selected')),
        findsOneWidget,
      );
      expect(tester.widget<FilledButton>(send).onPressed, isNotNull);
      expect(send.hitTestable(), findsOneWidget);
      await tester.tap(send);
      await tester.pump();
      expect(delayed.invites, 1);
      expect(delayed.lastKind, 'profile');
      expect(delayed.lastIdentifier, 'marie-unique');
      delayed.response.complete({'kind': 'profile', 'status': 'pending'});
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    },
  );

  PresentationHarness.testWithLocalStorage(
    'changing a manually confirmed identifier requires a fresh choice',
    (tester) async {
      await tester.runAsync(
        () => putDetail(scope: 'explicit', canInvite: true, canManage: true),
      );
      final delayed = _DelayedInvitationRepository(
        database: database,
        store: store,
        profileId: 'profile-a',
      );
      await tester.pumpWidget(
        MaterialApp(
          home: ConversationDetailsScreen(
            repository: delayed,
            conversationId: 'conv-1',
          ),
        ),
      );
      await tester.pumpAndSettle();
      final invite = find.byKey(const Key('conversation-invite-identifier'));
      await tester.ensureVisible(invite);
      await tester.tap(invite);
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), 'private-id');
      await tester.pumpAndSettle();
      final exact = find.byKey(const Key('conversation-invite-exact'));
      await tester.ensureVisible(exact);
      await tester.tap(exact);
      await tester.pumpAndSettle();
      final send = find.widgetWithText(FilledButton, 'Envoyer une invitation');
      expect(tester.widget<FilledButton>(send).onPressed, isNotNull);
      await tester.enterText(find.byType(TextField), 'different-id');
      await tester.pumpAndSettle();
      expect(tester.widget<FilledButton>(send).onPressed, isNull);
      expect(delayed.invites, 0);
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

class _DelayedInvitationRepository extends ConversationRepository {
  _DelayedInvitationRepository({
    required super.database,
    required super.store,
    required super.profileId,
    this.deferSearch = false,
  });
  final bool deferSearch;
  final searchResponse = Completer<List<Map<String, dynamic>>>();
  final response = Completer<Map<String, dynamic>>();
  int invites = 0;
  String? lastKind;
  String? lastIdentifier;
  @override
  Future<List<Map<String, dynamic>>> searchInvitationCandidates({
    required String conversationId,
    required String query,
  }) async => deferSearch ? searchResponse.future : [];
  @override
  Future<Map<String, dynamic>> inviteIdentifier({
    required String conversationId,
    required String kind,
    required String identifier,
  }) {
    invites++;
    lastKind = kind;
    lastIdentifier = identifier;
    return response.future;
  }
}
