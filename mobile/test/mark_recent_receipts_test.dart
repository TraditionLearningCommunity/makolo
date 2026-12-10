import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/app/runtime/actor_context.dart';
import 'package:makolo_mobile/app/runtime/app_runtime.dart';
import 'package:makolo_mobile/app/session_recovery.dart';
import 'package:makolo_mobile/features/mark/mark_recent_receipts.dart';
import 'package:makolo_mobile/features/mark/mark_repository.dart';
import 'package:makolo_mobile/network/makolo_api_client.dart';

import 'fakes.dart';

class _ReceiptApi extends MakoloApiClient {
  _ReceiptApi()
    : super(
        baseUri: Uri.parse('https://makolo.invalid/'),
        tokenStore: MemoryTokenStore(),
      );

  int reads = 0;

  @override
  Future<ApiResponse> get(
    String path, {
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
  }) async {
    reads++;
    final space = path.contains('/organizations/workspaces/');
    return ApiResponse(
      200,
      '{"data":{"receipts":[{"receipt_id":"receipt-1",'
      '"state":"received","capture_count":1,"file_count":1,'
      '"action_confirmed":false,"received_at":"2026-12-10T09:00:00Z",'
      '"captures":[{"kind":"file","status":"pending",'
      '"filename":"${space ? 'space-file.jpg' : 'personal-file.jpg'}"}]}]}}',
      const {},
    );
  }
}

void main() {
  testWidgets('the receipt history is loaded only on user demand', (
    tester,
  ) async {
    final api = _ReceiptApi();
    final repository = MarkRepository(
      AppRuntime(
        tokens: MemoryTokenStore(),
        session: null,
        recovery: SessionRecoveryController(),
        api: api,
      ),
    );
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: MarkRecentReceipts(
            repository: repository,
            actor: const PersonalActorContext(),
          ),
        ),
      ),
    );
    expect(api.reads, 0);
    expect(find.text('Mes réceptions'), findsOneWidget);
    await tester.tap(find.text('Mes réceptions'));
    await tester.pumpAndSettle();
    expect(api.reads, 1);
    expect(find.textContaining('personal-file.jpg'), findsOneWidget);
    expect(
      find.textContaining('Aucune action encore confirmée'),
      findsOneWidget,
    );
    api.close(force: true);
  });

  testWidgets('changing actor removes the previous private receipts', (
    tester,
  ) async {
    final api = _ReceiptApi();
    final repository = MarkRepository(
      AppRuntime(
        tokens: MemoryTokenStore(),
        session: null,
        recovery: SessionRecoveryController(),
        api: api,
      ),
    );
    Widget view(ActorContext actor) => MaterialApp(
      home: Scaffold(
        body: MarkRecentReceipts(repository: repository, actor: actor),
      ),
    );
    await tester.pumpWidget(view(const PersonalActorContext()));
    await tester.tap(find.text('Mes réceptions'));
    await tester.pumpAndSettle();
    expect(find.textContaining('personal-file.jpg'), findsOneWidget);

    await tester.pumpWidget(
      view(
        SpaceActorContext(
          space: SpaceActorIdentity(id: 'space-id', slug: 'atelier'),
          perspective: ActorPerspective.opaque('mandate:1'),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.textContaining('personal-file.jpg'), findsNothing);
    expect(api.reads, 1);
    await tester.tap(find.text('Mes réceptions'));
    await tester.pumpAndSettle();
    expect(api.reads, 2);
    expect(find.textContaining('space-file.jpg'), findsOneWidget);
    api.close(force: true);
  });
}
