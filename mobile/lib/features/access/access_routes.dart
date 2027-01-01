import 'package:go_router/go_router.dart';

import '../../app/runtime/app_runtime.dart';
import '../../navigation/secondary_screen.dart';
import '../../presentation/mps/mps_access_presentation_screen.dart';
import 'access_collection_screen.dart';
import 'access_credential_screen.dart';
import 'access_detail_screen.dart';
import 'access_transfer_web.dart';

List<RouteBase> accessRoutes(AppRuntime runtime) => [
  GoRoute(
    path: '/accesses',
    builder: (context, state) {
      runtime.recovery.rememberLocation(state.uri.toString());
      final repository = runtime.accesses;
      if (repository == null) {
        return const MakoloSecondaryScreen(
          title: 'Mes accès',
          message: 'Vos accès ne sont pas disponibles sur cet appareil.',
        );
      }
      return AccessCollectionScreen(
        repository: repository,
        onOpenAccess: (id) => context.push('/accesses/$id'),
        onOpenHistory: () => context.push('/history?type=accesses'),
      );
    },
  ),
  GoRoute(
    path: '/accesses/:id',
    builder: (context, state) {
      runtime.recovery.rememberLocation(state.uri.toString());
      final repository = runtime.accesses;
      final accessId = state.pathParameters['id']!;
      if (repository == null) {
        return const MakoloSecondaryScreen(
          title: 'Accès',
          message: 'Cet accès n’est pas disponible sur cet appareil.',
        );
      }
      return AccessDetailScreen(
        accessId: accessId,
        repository: repository,
        onOpenDayOf: (handoff) =>
            context.push('/occurrences/${handoff.occurrenceId}/day-of'),
        onOpenTicketTransfer: (path, stillCurrent) => openAccessTransferWeb(
          runtime: runtime,
          accessId: accessId,
          observedPath: path,
          stillCurrent: stillCurrent,
        ),
        onOpenJourney: (journeyId) => context.push('/journeys/$journeyId'),
        onOpenCredential: (credentialPath) => context.push(
          '/accesses/$accessId/credential',
          extra: credentialPath,
        ),
        onOpenPresentation: runtime.mps == null
            ? null
            : () => context.push('/accesses/$accessId/presentation'),
      );
    },
  ),
  GoRoute(
    path: '/accesses/:id/presentation',
    builder: (context, state) {
      runtime.recovery.rememberLocation(state.uri.toString());
      final repository = runtime.mps;
      final accessId = state.pathParameters['id']!;
      if (repository == null) {
        return const MakoloSecondaryScreen(
          title: 'Présentation',
          message: 'Cette présentation n’est pas disponible sur cet appareil.',
        );
      }
      return MpsAccessPresentationScreen(
        accessId: accessId,
        repository: repository,
        onOpenCredential: (credentialPath) => context.push(
          '/accesses/$accessId/credential',
          extra: credentialPath,
        ),
      );
    },
  ),
  GoRoute(
    path: '/accesses/:id/credential',
    builder: (context, state) {
      runtime.recovery.rememberLocation(state.uri.toString());
      final repository = runtime.accesses;
      final credentialPath = state.extra is String
          ? state.extra! as String
          : null;
      if (repository == null) {
        return const MakoloSecondaryScreen(
          title: 'QR d’accès',
          message: 'Cet accès n’est pas disponible sur cet appareil.',
        );
      }
      return AccessCredentialScreen(
        accessId: state.pathParameters['id']!,
        credentialPath: credentialPath,
        repository: repository,
        actorContext: runtime.actorContext,
      );
    },
  ),
];
