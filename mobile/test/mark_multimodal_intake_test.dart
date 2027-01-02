import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:dio/dio.dart';
import 'package:makolo_mobile/auth/token_store.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/data/local/makolo_database.dart';
import 'package:makolo_mobile/features/mark/mark_repository.dart';
import 'package:makolo_mobile/network/api_error.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';
import 'package:makolo_mobile/repositories/draft_repository.dart';
import 'package:makolo_mobile/sync/outbox/outbox_repository.dart';

import 'fakes.dart';

class _IntakeApi extends MakoloApiClient {
  _IntakeApi()
    : super(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: MemoryTokenStore(),
      );

  String? lastPath;
  Map<String, Object?>? lastFields;
  List<MakoloUploadFile> lastFiles = const [];
  bool shouldTimeout = false;
  bool receiptExists = false;
  bool confirmAttach = true;
  String? lastInspection;
  Map<String, dynamic>? lastAction;
  bool cancelOnUpload = false;
  int? serverErrorStatus;
  MakoloCancelHandle? lastCancel;

  @override
  Future<ApiResponse> get(
    String path, {
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
  }) async {
    if (path.endsWith('?inspect=1')) {
      lastInspection = path;
      return ApiResponse(
        200,
        '{"data":{"state":"received","inspection":{"items":[{"capture_id":"file-1","kind":"file"}],"journeys":[{"id":"journey-1","label":"Test"}]}}}',
        const {},
      );
    }
    expect(path, contains('request_key='));
    if (!receiptExists) throw TimeoutException('server unavailable');
    return ApiResponse(
      200,
      '{"data":{"state":"received","receipt_id":"test-receipt-1",'
      '"action_confirmed":false,"message":"Demande reçue."}}',
      const {},
    );
  }

  @override
  Future<ApiResponse> post(
    String path, {
    Map<String, dynamic>? body,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
  }) async {
    lastAction = body;
    if (body?['action'] == 'save_space_document') {
      expect(
        path,
        'api/v1/organizations/workspaces/atelier/mark/intake/test-receipt-1/',
      );
      return ApiResponse(
        200,
        confirmAttach
            ? '{"data":{"action_confirmed":true,"capture_id":"file-1","space_document_id":"doc-1"}}'
            : '{"data":{"action_confirmed":false}}',
        const {},
      );
    }
    if (path ==
        'api/v1/organizations/workspaces/atelier/mark/intake/test-receipt-1/') {
      expect(body?['action'], 'add_to_journey');
      return ApiResponse(
        200,
        confirmAttach
            ? '{"data":{"action_confirmed":true,"capture_id":"file-1","journey_id":"journey-1","artifact_id":"artifact-1"}}'
            : '{"data":{"action_confirmed":false}}',
        const {},
      );
    }
    expect(path, equals('api/v1/me/mark/intake/test-receipt-1/'));
    if (body?['action'] == 'link_journey_to_dossier') {
      return ApiResponse(
        200,
        confirmAttach
            ? '{"data":{"action_confirmed":true,"capture_id":"file-1","journey_id":"journey-1","dossier_id":"dossier-1","link_id":"link-1"}}'
            : '{"data":{"action_confirmed":false}}',
        const {},
      );
    }

    return ApiResponse(
      200,
      confirmAttach
          ? '{"data":{"action_confirmed":true,"capture_id":"file-1","journey_id":"journey-1"}}'
          : '{"data":{"action_confirmed":false}}',
      const {},
    );
  }

  @override
  Future<ApiResponse> postForProfile(
    String path, {
    required String expectedProfileId,
    Map<String, dynamic>? body,
    MakoloCancelHandle? cancel,
  }) async {
    expect(expectedProfileId, 'profile-intake');
    return post(path, body: body, cancel: cancel);
  }

  @override
  Future<ApiResponse> upload(
    String path, {
    String method = 'POST',
    Map<String, Object?> fields = const {},
    List<MakoloUploadFile> files = const [],
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    TransferProgress? onProgress,
    Duration? transferTimeout,
    String? expectedProfileId,
  }) async {
    lastPath = path;
    lastFields = fields;
    lastFiles = files;
    lastCancel = cancel;
    if (cancelOnUpload) {
      cancel?.cancel();
      throw const MakoloRequestCancelled();
    }
    if (shouldTimeout) {
      throw TimeoutException('connection was interrupted');
    }
    if (serverErrorStatus != null) {
      throw MakoloApiError(
        statusCode: serverErrorStatus!,
        code: 'http_error',
        message: 'Le serveur n’a pas pu traiter cette demande.',
      );
    }
    return ApiResponse(
      201,
      '{"data":{"state":"received","receipt_id":"test-receipt-1",'
      '"action_confirmed":false,"message":"Demande reçue."}}',
      const {},
    );
  }
}

void main() {
  late MakoloDatabase database;
  late _IntakeApi api;
  late DraftRepository drafts;
  late MarkRepository repository;

  setUp(() {
    database = MakoloDatabase.memory();
    api = _IntakeApi();
    drafts = DraftRepository(
      database: database,
      outbox: OutboxRepository(database, 'profile-intake'),
      profileId: 'profile-intake',
    );
    repository = MarkRepository(
      AppRuntime(
        tokens: MemoryTokenStore(),
        session: const AuthSession(
          accessToken: 'access',
          refreshToken: 'refresh',
          profileId: 'profile-intake',
        ),
        recovery: SessionRecoveryController(),
        api: api,
        drafts: drafts,
      ),
    );
  });

  test('explicit receipt inspection and owner-confirmed attachment', () async {
    final data = await repository.inspectReceipt(
      const PersonalActorContext(),
      'test-receipt-1',
    );
    expect(
      api.lastInspection,
      'api/v1/me/mark/intake/test-receipt-1/?inspect=1',
    );
    expect(data['items'], hasLength(1));
    await repository.attachReceiptItem(
      const PersonalActorContext(),
      'test-receipt-1',
      'file-1',
      'journey-1',
    );
    expect(api.lastAction, {
      'action': 'add_to_journey',
      'capture_id': 'file-1',
      'journey_id': 'journey-1',
    });
    api.confirmAttach = false;
    await expectLater(
      repository.attachReceiptItem(
        const PersonalActorContext(),
        'test-receipt-1',
        'file-1',
        'journey-1',
      ),
      throwsStateError,
    );
  });

  test('collective receipt attachment uses applicant owner scope', () async {
    final actor = SpaceActorContext(
      space: SpaceActorIdentity(id: 'space-id', slug: 'atelier'),
    );
    await repository.attachReceiptItem(
      actor,
      'test-receipt-1',
      'file-1',
      'journey-1',
    );
    expect(api.lastAction, {
      'action': 'add_to_journey',
      'capture_id': 'file-1',
      'journey_id': 'journey-1',
    });
    api.confirmAttach = false;
    await expectLater(
      repository.attachReceiptItem(
        actor,
        'test-receipt-1',
        'file-1',
        'journey-1',
      ),
      throwsStateError,
    );
  });

  test(
    'confidential Space document confirmation is collective and explicit',
    () async {
      final actor = SpaceActorContext(
        space: SpaceActorIdentity(id: 'space-id', slug: 'atelier'),
      );
      await repository.saveSpaceDocument(actor, 'test-receipt-1', 'file-1');
      expect(api.lastAction, {
        'action': 'save_space_document',
        'capture_id': 'file-1',
      });
      api.confirmAttach = false;
      await expectLater(
        repository.saveSpaceDocument(actor, 'test-receipt-1', 'file-1'),
        throwsStateError,
      );
      await expectLater(
        repository.saveSpaceDocument(
          const PersonalActorContext(),
          'test-receipt-1',
          'file-1',
        ),
        throwsStateError,
      );
    },
  );

  test(
    'explicit receipt Journey link checks the owner result and actor',
    () async {
      final scopedRepository = MarkRepository(
        AppRuntime(
          tokens: MemoryTokenStore(),
          session: const AuthSession(
            accessToken: 'access',
            refreshToken: 'refresh',
            profileId: 'profile-intake',
          ),
          recovery: SessionRecoveryController(),
          api: api,
        ),
      );
      await scopedRepository.linkReceiptJourneyToDossier(
        const PersonalActorContext(),
        'test-receipt-1',
        'file-1',
        'journey-1',
        'dossier-1',
      );
      expect(api.lastAction, {
        'action': 'link_journey_to_dossier',
        'capture_id': 'file-1',
        'dossier_id': 'dossier-1',
      });
      api.confirmAttach = false;
      await expectLater(
        scopedRepository.linkReceiptJourneyToDossier(
          const PersonalActorContext(),
          'test-receipt-1',
          'file-1',
          'journey-1',
          'dossier-1',
        ),
        throwsStateError,
      );
      final collective = SpaceActorContext(
        space: SpaceActorIdentity(id: 'space-id', slug: 'atelier'),
      );
      await expectLater(
        scopedRepository.linkReceiptJourneyToDossier(
          collective,
          'test-receipt-1',
          'file-1',
          'journey-1',
          'dossier-1',
        ),
        throwsStateError,
      );
    },
  );

  test('receipt Journey-Dossier and collective file cannot travel with another Profile token', () async {
    const first = AuthSession(
      accessToken: 'access-a',
      refreshToken: 'refresh-a',
      profileId: 'profile-a',
    );
    const second = AuthSession(
      accessToken: 'access-b',
      refreshToken: 'refresh-b',
      profileId: 'profile-b',
    );
    final tokenStore = MemoryTokenStore(session: first);
    int calls = 0;
    final dio = Dio();
    dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (request, handler) {
          calls++;
          expect(request.headers['Authorization'], 'Bearer access-a');
          handler.resolve(
            Response(
              requestOptions: request,
              statusCode: 200,
              data: {
                'data': {
                  'action_confirmed': true,
                  'capture_id': 'file-1',
                  'journey_id': 'journey-1',
                  'dossier_id': 'dossier-1',
                  'link_id': 'link-1',
                  'artifact_id': 'artifact-1',
                },
              },
            ),
          );
        },
      ),
    );
    final client = MakoloApiClient(
      baseUri: Uri.parse('https://makolo.invalid/'),
      tokenStore: tokenStore,
      dio: dio,
    );
    addTearDown(() => client.close(force: true));
    final oldRepository = MarkRepository(
      AppRuntime(
        tokens: tokenStore,
        session: first,
        recovery: SessionRecoveryController(),
        api: client,
      ),
    );
    Future<void> send() => oldRepository.linkReceiptJourneyToDossier(
      const PersonalActorContext(),
      'test-receipt-1',
      'file-1',
      'journey-1',
      'dossier-1',
    );
    Future<void> attach() => oldRepository.attachReceiptItem(
      SpaceActorContext(
        space: SpaceActorIdentity(id: 'space-id', slug: 'atelier'),
      ),
      'test-receipt-1',
      'file-1',
      'journey-1',
    );
    await send();
    await attach();
    expect(calls, 2);
    await tokenStore.writeSession(second);
    await expectLater(send(), throwsA(isA<MakoloRequestCancelled>()));
    await expectLater(attach(), throwsA(isA<MakoloRequestCancelled>()));
    expect(calls, 2);
  });

  tearDown(() async {
    await database.close();
    api.close(force: true);
  });

  test(
    'audio-only receives server receipt and never claims a business action',
    () async {
      final result = await repository.submitIntake(
        actor: const PersonalActorContext(),
        input: '',
        attachments: const [
          {'file_id': 'voice', 'kind': 'audio', 'purpose': 'mark_intake'},
        ],
        links: const [],
        uploads: const [
          MakoloUploadFile(
            fieldName: 'files',
            path: '/private/voice.m4a',
            filename: 'voice.m4a',
            contentType: 'audio/mp4',
          ),
        ],
        requestKey: '0123456789abcdef0123456789abcdef',
        submissionFingerprint: 'media-payload-v1',
      );
      expect(result.state, 'received');
      expect(result.raw['action_confirmed'], isFalse);
      expect(api.lastPath, 'api/v1/me/mark/intake/');
      expect(api.lastFields?['text'], '');
      expect(api.lastFiles.single.contentType, 'audio/mp4');
      expect(await repository.readDraft(const PersonalActorContext()), isNull);
    },
  );

  test('timeout retains durable same-key draft for explicit retry', () async {
    api.shouldTimeout = true;
    final result = await repository.submitIntake(
      actor: const PersonalActorContext(),
      input: 'Texte initial',
      attachments: const [],
      links: const ['https://example.org/a'],
      uploads: const [],
      requestKey: 'abcdefabcdefabcdefabcdefabcdefab',
      submissionFingerprint: 'payload-v1',
    );
    expect(result.state, 'receipt_unknown');
    final stored = await repository.readDraft(const PersonalActorContext());
    expect(stored?['submission_key'], 'abcdefabcdefabcdefabcdefabcdefab');
    expect(stored?['submission_fingerprint'], 'payload-v1');
    expect(stored?['links'], ['https://example.org/a']);
  });

  test('uncertain POST resolves an already received request', () async {
    api.shouldTimeout = true;
    api.receiptExists = true;
    final result = await repository.submitIntake(
      actor: const PersonalActorContext(),
      input: '',
      attachments: const [],
      links: const ['https://example.org/receipt'],
      uploads: const [],
      requestKey: '11111111111111111111111111111111',
      submissionFingerprint: 'link-received',
    );
    expect(result.state, 'received');
    expect(result.raw['action_confirmed'], isFalse);
    expect(await repository.readDraft(const PersonalActorContext()), isNull);
  });

  test(
    'space intake is routed to its own owner without personal authority',
    () async {
      final space = SpaceActorContext(
        space: SpaceActorIdentity(id: 'space-id', slug: 'atelier'),
        perspective: ActorPerspective.opaque('mandate:1'),
      );
      final result = await repository.submitIntake(
        actor: space,
        input: '',
        attachments: const [],
        links: const ['https://example.org/a'],
        uploads: const [],
        requestKey: 'fedcfedcfedcfedcfedcfedcfedcfedc',
        submissionFingerprint: 'link-space-v1',
      );
      expect(result.state, 'received');
      expect(
        api.lastPath,
        'api/v1/organizations/workspaces/atelier/mark/intake/',
      );
      expect(api.lastFields?['context'], contains('mandate:1'));
    },
  );
  test(
    'HTTP 500 without receipt retains the same idempotent request',
    () async {
      api.serverErrorStatus = 500;
      final result = await repository.submitIntake(
        actor: const PersonalActorContext(),
        input: '',
        attachments: const [],
        links: const ['https://example.org/failing-receipt'],
        uploads: const [],
        requestKey: '22222222222222222222222222222222',
        submissionFingerprint: 'server-error-payload',
      );
      expect(result.state, 'receipt_unknown');
      expect(
        (await repository.readDraft(
          const PersonalActorContext(),
        ))?['submission_key'],
        '22222222222222222222222222222222',
      );
    },
  );

  test(
    'HTTP 500 after commit resolves a real receipt by request key',
    () async {
      api.serverErrorStatus = 500;
      api.receiptExists = true;
      final result = await repository.submitIntake(
        actor: const PersonalActorContext(),
        input: '',
        attachments: const [],
        links: const ['https://example.org/already-received'],
        uploads: const [],
        requestKey: '33333333333333333333333333333333',
        submissionFingerprint: 'post-commit-error',
      );
      expect(result.state, 'received');
      expect(result.raw['action_confirmed'], isFalse);
      expect(await repository.readDraft(const PersonalActorContext()), isNull);
    },
  );

  test('cancelling the phone transfer preserves the local request', () async {
    api.cancelOnUpload = true;
    final cancel = MakoloCancelHandle();
    final result = await repository.submitIntake(
      actor: const PersonalActorContext(),
      input: '',
      attachments: const [
        {'file_id': 'voice', 'kind': 'audio', 'purpose': 'mark_intake'},
      ],
      links: const [],
      uploads: const [
        MakoloUploadFile(
          fieldName: 'files',
          path: '/private/voice.m4a',
          filename: 'voice.m4a',
          contentType: 'audio/mp4',
        ),
      ],
      requestKey: '44444444444444444444444444444444',
      submissionFingerprint: 'cancelled-audio-payload',
      cancel: cancel,
    );
    expect(identical(api.lastCancel, cancel), isTrue);
    expect(cancel.isCancelled, isTrue);
    expect(result.state, 'receipt_unknown');
    final stored = await repository.readDraft(const PersonalActorContext());
    expect(stored?['submission_key'], '44444444444444444444444444444444');
    expect((stored?['attachments'] as List).single['file_id'], 'voice');
  });

  test('cancelled transfer never hides a confirmed server receipt', () async {
    api.cancelOnUpload = true;
    api.receiptExists = true;
    final result = await repository.submitIntake(
      actor: const PersonalActorContext(),
      input: '',
      attachments: const [],
      links: const ['https://example.org/received-after-cancel'],
      uploads: const [],
      requestKey: '55555555555555555555555555555555',
      submissionFingerprint: 'cancel-received',
      cancel: MakoloCancelHandle(),
    );
    expect(result.state, 'received');
    expect(result.raw['action_confirmed'], isFalse);
    expect(await repository.readDraft(const PersonalActorContext()), isNull);
  });
}
