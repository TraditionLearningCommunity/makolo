import '../network/api_error.dart';
import '../network/makolo_api_client.dart';
import 'token_store.dart';

class AuthRepository {
  AuthRepository(this.api, this.tokens);

  final MakoloApiClient api;
  final TokenStore tokens;

  Future<AuthSession> login({
    required String identifier,
    required String password,
    bool rememberOnDevice = false,
  }) async {
    var session = await api.login(identifier: identifier, password: password);
    try {
      final me = await _readConfirmedProfile();
      final payload = me.jsonObject();
      final profileId = payload['id']?.toString();
      if (profileId == null || profileId.isEmpty) {
        throw const FormatException('auth/me missing id');
      }

      session = AuthSession(
        accessToken: session.accessToken,
        refreshToken: session.refreshToken,
        profileId: profileId,
      );
      await tokens.writeSession(session);

      final rawEmail = payload['email'];
      final canonicalEmail = rawEmail is String && rawEmail.trim().isNotEmpty
          ? rawEmail.trim()
          : null;
      final fullName = payload['full_name'] is String
          ? (payload['full_name'] as String).trim()
          : '';
      final username = payload['username'] is String
          ? (payload['username'] as String).trim()
          : '';
      if (username.isEmpty) {
        throw const FormatException('auth/me missing username');
      }
      final displayName = fullName.isNotEmpty ? fullName : '@$username';

      await tokens.saveAccount(
        DeviceAccount(
          profileId: profileId,
          username: username,
          email: canonicalEmail,
          displayName: displayName,
          hasQuickAccess: rememberOnDevice,
          lastUsedAt: DateTime.now().toUtc(),
        ),
        quickAccessSession: rememberOnDevice ? session : null,
      );
      return session;
    } on Object {
      await tokens.clearSession();
      rethrow;
    }
  }

  // The credential POST must never be replayed automatically: its outcome
  // may be unknown after a transport interruption. Only the confirmed,
  // read-only Profile lookup can be safely retried once.
  Future<ApiResponse> _readConfirmedProfile() async {
    try {
      return await api.get('api/v1/accounts/auth/me/');
    } on Object catch (error) {
      if (classifyMakoloFailure(error) != MakoloFailureKind.unreachable) {
        rethrow;
      }
      return api.get('api/v1/accounts/auth/me/');
    }
  }

  Future<AuthSession> acceptGoogleSession(Map<String, dynamic> result) async {
    final user = result['user'] as Map<String, dynamic>;
    final profileId = user['id'] as String;
    final username = user['username'] as String;
    if (profileId.isEmpty ||
        username.isEmpty ||
        user['username_configured'] != true) {
      throw const FormatException('Incomplete Makolo identity');
    }
    final session = AuthSession(
      accessToken: result['access'] as String,
      refreshToken: result['refresh'] as String,
      profileId: profileId,
    );
    final fullName = (user['full_name'] as String?)?.trim() ?? '';
    final email = user['email'] as String?;
    try {
      await tokens.saveAccount(
        DeviceAccount(
          profileId: profileId,
          username: username,
          email: email,
          displayName: fullName.isEmpty ? '@$username' : fullName,
          hasQuickAccess: false,
          lastUsedAt: DateTime.now().toUtc(),
        ),
      );
      await tokens.writeSession(session);
      return session;
    } on Object {
      await tokens.clearSession();
      rethrow;
    }
  }

  Future<void> register({
    String? email,
    required String username,
    required String password,
    required String passwordConfirm,
    String? firstName,
    String? lastName,
    String? phone,
  }) async {
    await api.register(
      email: email,
      username: username,
      password: password,
      passwordConfirm: passwordConfirm,
      firstName: firstName,
      lastName: lastName,
      phone: phone,
    );
  }

  Future<AuthSession> registerAndLogin({
    String? email,
    required String username,
    required String password,
    required String passwordConfirm,
    String? firstName,
    String? lastName,
    String? phone,
    bool rememberOnDevice = false,
  }) async {
    await register(
      email: email,
      username: username,
      password: password,
      passwordConfirm: passwordConfirm,
      firstName: firstName,
      lastName: lastName,
      phone: phone,
    );
    return login(
      identifier: username,
      password: password,
      rememberOnDevice: rememberOnDevice,
    );
  }

  Future<PasswordResetRequestResult> forgotPassword({
    required String email,
  }) async {
    final response = await api.forgotPassword(email: email);
    final payload = response.jsonObject();
    return PasswordResetRequestResult(
      externalDelivery: payload['email_delivery'] == 'external',
    );
  }

  Future<void> changePassword({
    required String currentPassword,
    required String newPassword,
    required String newPasswordConfirm,
  }) async {
    await api.changePassword(
      currentPassword: currentPassword,
      newPassword: newPassword,
      newPasswordConfirm: newPasswordConfirm,
    );
    final profileId = (await tokens.readSession())?.profileId;
    await tokens.clearSession();
    if (profileId != null) {
      await tokens.clearAccountSession(profileId);
    }
  }

  Future<void> logout({
    String? expectedProfileId,
    void Function()? onLocalSessionEnded,
  }) async {
    final session = await tokens.readSession();
    if (session == null) {
      if (expectedProfileId == null) onLocalSessionEnded?.call();
      return;
    }
    if (expectedProfileId != null && session.profileId != expectedProfileId) {
      return;
    }

    // A late action from an old runtime must never clear the newly active
    // credentials. The TokenStore performs this comparison atomically.
    if (!await tokens.replaceSessionIfCurrent(session, null)) return;
    // Best-effort blacklist of the captured session only. Attach the error
    // handler before any further await; an offline response may fail promptly.
    final serverLogout = api.logoutSession(session).catchError((Object _) {});
    // A new login can follow the atomic removal while transport cleanup is
    // still starting. Do not invalidate that new runtime through an old
    // logout callback.
    if (await tokens.readSession() == null) onLocalSessionEnded?.call();
    await serverLogout;
  }
}

class PasswordResetRequestResult {
  const PasswordResetRequestResult({required this.externalDelivery});

  final bool externalDelivery;
}
