import '../../network/api_error.dart';
import '../../platform/network/device_connectivity.dart';

const makoloServerUnavailableMessage =
    'Makolo rencontre un problème temporaire. Réessayez plus tard.';
const makoloUnreachableMessage = 'Impossible de joindre Makolo. Réessayez.';
const googleUnavailableMessage =
    'La connexion avec Google est momentanément indisponible.';
const deviceOfflineMessage = 'Vous êtes hors connexion.';

Future<bool> deviceIsOffline() => const DeviceConnectivity().isOffline();

bool _mayBeConnectivityFailure(Object error) =>
    classifyMakoloFailure(error) == MakoloFailureKind.unreachable;

Future<String> resolvedAuthErrorMessage(
  Object error, {
  required String fallback,
  Future<bool> Function()? offlineProbe,
}) async {
  final probe = offlineProbe ?? deviceIsOffline;
  if (_mayBeConnectivityFailure(error) && await probe()) {
    return deviceOfflineMessage;
  }
  return authErrorMessage(error, fallback: fallback);
}

String authErrorMessage(Object error, {required String fallback}) {
  return switch (classifyMakoloFailure(error)) {
    MakoloFailureKind.unreachable => makoloUnreachableMessage,
    MakoloFailureKind.secureConnection =>
      'Impossible d’établir une connexion sécurisée avec Makolo.',
    MakoloFailureKind.server => makoloServerUnavailableMessage,
    MakoloFailureKind.throttled => 'Trop de tentatives. Réessayez plus tard.',
    MakoloFailureKind.cancelled => '',
    _ => fallback,
  };
}

String signupErrorMessage(Object error) {
  if (error is! MakoloApiError) {
    return authErrorMessage(
      error,
      fallback: 'Impossible de créer le compte. Réessayez.',
    );
  }

  if (error.statusCode >= 500 || error.statusCode == 429) {
    return authErrorMessage(error, fallback: makoloServerUnavailableMessage);
  }
  final fields = error.fields;
  if (fields.containsKey('email')) {
    final emailError = fields['email'].toString().toLowerCase();
    if (emailError.contains('already') ||
        emailError.contains('unique') ||
        emailError.contains('déjà')) {
      return 'Cette adresse e-mail est déjà associée à un compte. Connectez-vous ou utilisez « Mot de passe oublié ? ».';
    }
    return 'Vérifiez l’adresse e-mail indiquée.';
  }
  if (fields.containsKey('username')) {
    return 'Cet Identifiant Makolo ne peut pas être utilisé. Choisissez-en un autre.';
  }
  if (fields.containsKey('phone')) {
    return 'Vérifiez le numéro de téléphone indiqué.';
  }
  if (fields.containsKey('password') ||
      fields.containsKey('password_confirm')) {
    return 'Choisissez un mot de passe qui respecte les règles de sécurité et confirmez-le à l’identique.';
  }
  return authErrorMessage(
    error,
    fallback: 'Vérifiez les informations saisies puis réessayez.',
  );
}

String loginErrorMessage(Object error) {
  if (error is MakoloApiError &&
      (error.statusCode == 400 || error.statusCode == 401)) {
    return 'Identifiant Makolo, adresse e-mail ou mot de passe incorrect.';
  }
  return authErrorMessage(error, fallback: makoloServerUnavailableMessage);
}

Future<String> resolvedLoginErrorMessage(
  Object error, {
  Future<bool> Function()? offlineProbe,
}) async {
  if (error is MakoloApiError &&
      (error.statusCode == 400 || error.statusCode == 401)) {
    return loginErrorMessage(error);
  }
  return resolvedAuthErrorMessage(
    error,
    fallback: makoloServerUnavailableMessage,
    offlineProbe: offlineProbe,
  );
}

Future<String> resolvedSignupErrorMessage(
  Object error, {
  Future<bool> Function()? offlineProbe,
}) async {
  if (error is MakoloApiError) return signupErrorMessage(error);
  return resolvedAuthErrorMessage(
    error,
    fallback: 'Impossible de créer le compte. Réessayez.',
    offlineProbe: offlineProbe,
  );
}

Future<String> resolvedGoogleErrorMessage(
  Object error, {
  Future<bool> Function()? offlineProbe,
}) async {
  if (error is MakoloApiError && error.code == 'google_unavailable') {
    return googleUnavailableMessage;
  }
  if (error is MakoloApiError && error.statusCode == 401) {
    return 'Cette demande a expiré ou n’est plus valide. Reconnectez-vous avec Google.';
  }
  return resolvedAuthErrorMessage(
    error,
    fallback: 'Connexion Google impossible. Réessayez.',
    offlineProbe: offlineProbe,
  );
}
