import '../../auth/token_store.dart';
import '../../data/local/makolo_database.dart';
import '../../data/local/profile_store.dart';
import '../../features/access/access_repository.dart';
import '../../notifications/notification_repository.dart';
import '../../features/continuity/conversation_repository.dart';
import '../../features/continuity/history_repository.dart';
import '../../features/continuity/objective_repository.dart';
import '../../features/day_of/day_of_repository.dart';
import '../../features/live/live_repository.dart';
import '../../features/discovery/discovery_repository.dart';
import '../../features/journey/journey_repository.dart';
import '../../features/preparation/preparation_repository.dart';
import '../../features/questionnaires/questionnaire_repository.dart';
import '../../features/questionnaires/questionnaire_submit_coordinator.dart';
import '../../features/resources/resource_repository.dart';
import '../../features/resources/trust_resource_repository.dart';
import '../../features/space/space_repository.dart';
import '../../features/space/space_occurrence_repository.dart';
import '../../network/makolo_api_client.dart';
import '../../network/push_registration_receipt.dart';
import '../../platform/location/location_capability.dart';
import '../../platform/location/geo_search_gateway.dart';
import '../../platform/routing/routing_gateway.dart';
import '../../presentation/mps/mps_repository.dart';
import '../../repositories/draft_repository.dart';
import '../../repositories/interoperability_repository.dart';
import '../../repositories/personal_repository.dart';
import '../../sync/outbox/outbox_processor.dart';
import '../../sync/outbox/outbox_repository.dart';
import '../../sync/sync_engine.dart';
import '../environment.dart';
import '../launch_preferences.dart';
import '../resumable_interaction_store.dart';
import '../session_recovery.dart';
import 'actor_context_controller.dart';

class AppRuntime {
  AppRuntime({
    required this.tokens,
    required this.session,
    required this.recovery,
    this.launchPreferences,
    this.preferences,
    this.config,
    this.interactions,
    this.api,
    this.database,
    this.store,
    this.publicDatabase,
    this.publicStore,
    this.personal,
    this.interoperability,
    this.discovery,
    this.location,
    this.geoSearch,
    this.routing,
    this.accesses,
    this.dayOf,
    this.live,
    this.journeys,
    this.objectives,
    this.history,
    this.conversations,
    this.notifications,
    this.requirements,
    this.preparationResources,
    this.resources,
    this.trustResources,
    this.questionnaires,
    this.drafts,
    this.questionnaireSubmit,
    this.outbox,
    this.outboxProcessor,
    this.sync,
    this.actorContext,
    this.space,
    this.spaceOccurrences,
    this.mps,
  });

  final TokenStore tokens;
  final AuthSession? session;
  final SessionRecoveryController recovery;
  final LaunchPreferencesStore? launchPreferences;
  final AppPreferencesController? preferences;
  final MakoloRuntimeConfig? config;
  final ResumableInteractionAccess? interactions;

  MakoloMapsConfig get mapConfig =>
      config?.maps ?? const MakoloMapsConfig(enabled: false, style: null);

  bool get isDevelopment => config?.environment == MakoloRuntimeEnvironment.dev;
  final MakoloApiClient? api;
  final MakoloDatabase? database;
  final ProfileStore? store;
  final MakoloDatabase? publicDatabase;
  final ProfileStore? publicStore;
  final PersonalRepository? personal;
  final ProfileInteroperabilityRepository? interoperability;
  final DiscoveryRepository? discovery;
  final LocationCapability? location;
  final GeoSearchGateway? geoSearch;
  final RoutingGateway? routing;
  final AccessRepository? accesses;
  final DayOfRepository? dayOf;
  final LiveRepository? live;
  final JourneyRepository? journeys;
  final ObjectiveRepository? objectives;
  final HistoryRepository? history;
  final ConversationRepository? conversations;
  final NotificationRepository? notifications;
  final RequirementRepository? requirements;
  final PreparationResourcesRepository? preparationResources;
  final ResourceRepository? resources;
  final TrustResourceRepository? trustResources;
  final QuestionnaireRepository? questionnaires;
  final DraftRepository? drafts;
  final QuestionnaireSubmitCoordinator? questionnaireSubmit;
  final OutboxRepository? outbox;
  final OutboxProcessor? outboxProcessor;
  final SyncEngine? sync;
  final ActorContextController? actorContext;
  final WorkspaceContextRepository? space;
  final SpaceOccurrenceRepository? spaceOccurrences;
  final MpsPresentationRepository? mps;

  PushRegistrationReceipt? _pushRegistration;
  bool _pushRegistrationClosed = false;
  bool _closed = false;

  bool get isClosed => _closed;

  bool get acceptsPushRegistration => !_pushRegistrationClosed;

  void recordPushRegistration(PushRegistrationReceipt receipt) {
    if (_pushRegistrationClosed) return;
    final previous = _pushRegistration;
    if (previous != null &&
        previous.endpointId == receipt.endpointId &&
        previous.generation >= receipt.generation) {
      return;
    }
    _pushRegistration = receipt;
  }

  /// Captured only in this Profile runtime. A late registration response may
  /// no longer update the receipt used for logout.
  PushRegistrationReceipt? sealPushRegistration() {
    _pushRegistrationClosed = true;
    return _pushRegistration;
  }

  bool get isAuthenticated => session?.profileId != null;
  bool get apiConfigured => api != null;

  Future<void> close() async {
    _closed = true;
    sealPushRegistration();
    sync?.deactivate();
    outboxProcessor?.deactivate();
    api?.close();
    routing?.close();
    preferences?.dispose();
    actorContext?.dispose();
    await database?.close();
    await publicDatabase?.close();
  }
}
