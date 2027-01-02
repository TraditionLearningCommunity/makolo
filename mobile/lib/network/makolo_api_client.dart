import 'dart:async';
import 'dart:convert';
import 'dart:developer' as developer;
import 'dart:io';
import 'dart:typed_data';

import 'package:dio/dio.dart';

import '../auth/token_store.dart';
import 'api_error.dart';
import 'push_registration_receipt.dart';

typedef TransferProgress = void Function(int transferred, int total);

class ApiResponse {
  const ApiResponse(this.statusCode, this.body, this.headers);

  final int statusCode;
  final String body;
  final Map<String, String> headers;

  Map<String, dynamic> jsonObject() {
    final decoded = jsonDecode(body);
    if (decoded is! Map<String, dynamic>) {
      throw const FormatException('Expected a JSON object response');
    }
    return decoded;
  }
}

class MakoloCancelHandle {
  MakoloCancelHandle();

  final CancelToken _token = CancelToken();

  bool get isCancelled => _token.isCancelled;

  void cancel([String reason = 'cancelled']) {
    if (!_token.isCancelled) _token.cancel(reason);
  }
}

class MakoloUploadFile {
  const MakoloUploadFile({
    required this.fieldName,
    required this.path,
    this.filename,
    this.contentType,
  });

  final String fieldName;
  final String path;
  final String? filename;

  /// Explicit MIME type for owners that validate the multipart part.
  final String? contentType;
}

class MakoloApiClient {
  MakoloApiClient({
    required this.baseUri,
    required TokenStore tokenStore,
    Dio? dio,
    this.timeout = const Duration(seconds: 15),
  }) : _tokens = tokenStore,
       _dio =
           dio ??
           Dio(
             BaseOptions(
               baseUrl: _normalizedBase(baseUri),
               connectTimeout: timeout,
               sendTimeout: timeout,
               receiveTimeout: timeout,
             ),
           ) {
    _dio.options
      ..baseUrl = _normalizedBase(baseUri)
      ..connectTimeout = timeout
      ..sendTimeout = timeout
      ..receiveTimeout = timeout;
  }

  final Uri baseUri;
  final Dio _dio;
  final TokenStore _tokens;
  final Duration timeout;

  static String _normalizedBase(Uri uri) {
    final value = uri.toString();
    return value.endsWith('/') ? value : '$value/';
  }

  void close({bool force = false}) => _dio.close(force: force);

  Future<AuthSession> login({
    required String identifier,
    required String password,
  }) async {
    final response = await publicPost(
      'api/v1/accounts/auth/login/',
      body: {'username': identifier.trim(), 'password': password},
    );
    final json = response.jsonObject();
    final session = AuthSession(
      accessToken: json['access'] as String,
      refreshToken: json['refresh'] as String,
    );
    await _tokens.writeSession(session);
    return session;
  }

  Future<ApiResponse> register({
    String? email,
    required String username,
    required String password,
    required String passwordConfirm,
    String? firstName,
    String? lastName,
    String? phone,
  }) {
    final body = <String, dynamic>{
      if (email != null && email.trim().isNotEmpty) 'email': email.trim(),
      'username': username,
      'password': password,
      'password_confirm': passwordConfirm,
    };
    if (firstName != null && firstName.isNotEmpty) {
      body['first_name'] = firstName;
    }
    if (lastName != null && lastName.isNotEmpty) {
      body['last_name'] = lastName;
    }
    if (phone != null && phone.isNotEmpty) {
      body['phone'] = phone;
    }
    return publicPost('api/v1/accounts/auth/register/', body: body);
  }

  Future<ApiResponse> forgotPassword({required String email}) {
    return publicPost(
      'api/v1/accounts/auth/password/forgot/',
      body: {'email': email},
    );
  }

  Future<ApiResponse> changePassword({
    required String currentPassword,
    required String newPassword,
    required String newPasswordConfirm,
  }) {
    return post(
      'api/v1/accounts/auth/password/change/',
      body: {
        'current_password': currentPassword,
        'new_password': newPassword,
        'new_password_confirm': newPasswordConfirm,
      },
    );
  }

  Future<ApiResponse> publicGet(
    String path, {
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
  }) {
    return _publicRequest('GET', path, extraHeaders: headers, cancel: cancel);
  }

  Future<ApiResponse> publicPost(
    String path, {
    Map<String, dynamic>? body,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
  }) {
    return _publicRequest(
      'POST',
      path,
      bodyFactory: body == null ? null : () => body,
      extraHeaders: headers,
      cancel: cancel,
    );
  }

  Future<ApiResponse> get(
    String path, {
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
  }) {
    return _authorized(
      'GET',
      path,
      extraHeaders: headers,
      cancel: cancel,
      expectedProfileId: expectedProfileId,
    );
  }

  /// A session-scoped read cannot borrow a later login.
  Future<ApiResponse> getForSession(
    String path, {
    required AuthSession expectedSession,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
  }) => _authorized(
    'GET',
    path,
    extraHeaders: headers,
    cancel: cancel,
    expectedSession: expectedSession,
  );

  Future<ApiResponse> post(
    String path, {
    Map<String, dynamic>? body,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
  }) {
    return _authorized(
      'POST',
      path,
      bodyFactory: body == null ? null : () => body,
      extraHeaders: headers,
      cancel: cancel,
    );
  }

  /// Dispatch an exact Profile's deferred owner mutation, even if the
  /// active session changes while the outbox is being drained.
  Future<ApiResponse> postForProfile(
    String path, {
    required String expectedProfileId,
    Map<String, dynamic>? body,
    MakoloCancelHandle? cancel,
  }) => _authorized(
    'POST',
    path,
    bodyFactory: body == null ? null : () => body,
    expectedProfileId: expectedProfileId,
    cancel: cancel,
  );

  /// A session-scoped transport mutation cannot borrow a later login.
  Future<ApiResponse> postForSession(
    String path, {
    required AuthSession expectedSession,
    Map<String, dynamic>? body,
    Map<String, String>? headers,
  }) => _authorized(
    'POST',
    path,
    bodyFactory: body == null ? null : () => body,
    extraHeaders: headers,
    expectedSession: expectedSession,
  );

  Future<ApiResponse> put(
    String path, {
    Map<String, dynamic>? body,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
  }) {
    return _authorized(
      'PUT',
      path,
      bodyFactory: body == null ? null : () => body,
      extraHeaders: headers,
      cancel: cancel,
    );
  }

  /// Bind this deferred owner PUT to the Profile and the login lineage
  /// captured at transport entry. Neither retry nor response may borrow a
  /// replacement login. Legacy PUT calls keep their existing contract.
  Future<ApiResponse> putForProfile(
    String path, {
    required String expectedProfileId,
    Map<String, dynamic>? body,
    MakoloCancelHandle? cancel,
  }) async {
    final session = await _requireSession();
    if (session.profileId != expectedProfileId) {
      throw const MakoloRequestCancelled();
    }
    final response = await _authorized(
      'PUT',
      path,
      bodyFactory: body == null ? null : () => body,
      expectedProfileId: expectedProfileId,
      expectedSession: session,
      cancel: cancel,
    );
    if (!session.sameLineage(await _tokens.readSession())) {
      throw const MakoloRequestCancelled();
    }
    return response;
  }

  Future<ApiResponse> patch(
    String path, {
    Map<String, dynamic>? body,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
    AuthSession? expectedSession,
  }) {
    return _authorized(
      'PATCH',
      path,
      bodyFactory: body == null ? null : () => body,
      extraHeaders: headers,
      cancel: cancel,
      expectedProfileId: expectedProfileId,
      expectedSession: expectedSession,
    );
  }

  /// [expectedProfileId] binds sensitive user gestures to their original
  /// Profile even if the active token store changes before transport.
  Future<ApiResponse> delete(
    String path, {
    Map<String, dynamic>? body,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    String? expectedProfileId,
  }) {
    return _authorized(
      'DELETE',
      path,
      bodyFactory: body == null ? null : () => body,
      extraHeaders: headers,
      cancel: cancel,
      expectedProfileId: expectedProfileId,
    );
  }

  /// A credential removal cannot be sent using a replacement login.
  Future<ApiResponse> deleteForSession(
    String path, {
    required AuthSession expectedSession,
    Map<String, dynamic>? body,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
  }) => _authorized(
    'DELETE',
    path,
    bodyFactory: body == null ? null : () => body,
    extraHeaders: headers,
    cancel: cancel,
    expectedSession: expectedSession,
  );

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
  }) {
    return _authorized(
      method,
      path,
      bodyFactory: () async {
        final data = FormData(boundaryName: 'makolo');
        for (final entry in fields.entries) {
          final value = entry.value;
          if (value != null) {
            data.fields.add(MapEntry(entry.key, value.toString()));
          }
        }
        for (final file in files) {
          data.files.add(
            MapEntry(
              file.fieldName,
              await MultipartFile.fromFile(
                file.path,
                filename: file.filename,
                contentType: file.contentType == null
                    ? null
                    : DioMediaType.parse(file.contentType!),
              ),
            ),
          );
        }
        return data;
      },
      extraHeaders: headers,
      cancel: cancel,
      onSendProgress: onProgress,
      transferTimeout: transferTimeout,
      expectedProfileId: expectedProfileId,
    );
  }

  Future<ApiResponse> download(
    String path, {
    required String destinationPath,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    TransferProgress? onProgress,
  }) => _downloadScoped(
    path,
    destinationPath: destinationPath,
    headers: headers,
    cancel: cancel,
    onProgress: onProgress,
  );

  /// Now reads cannot borrow another Profile or a later login after a refresh
  /// or a delayed transfer. The ordinary download API remains unchanged.
  Future<ApiResponse> downloadForProfile(
    String path, {
    required String destinationPath,
    required String expectedProfileId,
    MakoloCancelHandle? cancel,
  }) => _downloadScoped(
    path,
    destinationPath: destinationPath,
    cancel: cancel,
    expectedProfileId: expectedProfileId,
  );

  Future<ApiResponse> _downloadScoped(
    String path, {
    required String destinationPath,
    Map<String, String>? headers,
    MakoloCancelHandle? cancel,
    TransferProgress? onProgress,
    String? expectedProfileId,
  }) async {
    var session = await _requireSession();
    final lineage = session;
    Future<void> validate() async {
      if (expectedProfileId != null &&
          (lineage.profileId != expectedProfileId ||
              !lineage.sameLineage(await _tokens.readSession()) ||
              cancel?.isCancelled == true)) {
        await _deleteIfExists('$destinationPath.part');
        throw const MakoloRequestCancelled();
      }
    }

    await validate();
    var response = await _downloadOnce(
      path,
      destinationPath: destinationPath,
      bearer: session.accessToken,
      extraHeaders: headers,
      cancel: cancel,
      onProgress: onProgress,
    );
    if (response.statusCode == 401) {
      await _deleteIfExists('$destinationPath.part');
      await validate();
      session = await _refreshAfterUnauthorized(session);
      await validate();
      if (expectedProfileId != null && !lineage.sameLineage(session)) {
        throw const MakoloRequestCancelled();
      }
      response = await _downloadOnce(
        path,
        destinationPath: destinationPath,
        bearer: session.accessToken,
        extraHeaders: headers,
        cancel: cancel,
        onProgress: onProgress,
      );
    }

    await validate();
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final errorBody = await _readBounded('$destinationPath.part');
      await _deleteIfExists('$destinationPath.part');
      throw MakoloApiError.fromResponse(response.statusCode, errorBody);
    }

    final partial = File('$destinationPath.part');
    final destination = File(destinationPath);
    await destination.parent.create(recursive: true);
    await validate();
    if (await destination.exists()) {
      await destination.delete();
    }
    await partial.rename(destinationPath);
    try {
      await validate();
    } on MakoloRequestCancelled {
      await _deleteIfExists(destinationPath);
      rethrow;
    }
    return response;
  }

  /// Read a published, owner-gated image through the authenticated Makolo
  /// transport. Widgets do not access bearer tokens, raw storage or Web.
  /// These bytes are only held in memory for the current presentation.
  Future<Uint8List> getPresentationImage(String path) =>
      _getPresentationImage(path);

  Future<Uint8List> getPresentationImageForProfile(
    String path, {
    required String expectedProfileId,
  }) => _getPresentationImage(path, expectedProfileId: expectedProfileId);

  Future<Uint8List> _getPresentationImage(
    String path, {
    String? expectedProfileId,
  }) async {
    final uri = Uri.tryParse(path);
    if (uri == null ||
        uri.hasScheme ||
        uri.hasAuthority ||
        !path.startsWith('/')) {
      throw const FormatException('Only same-origin media paths are permitted');
    }
    Future<Response<List<int>>> request(String bearer) async {
      final started = Stopwatch()..start();
      try {
        return await _dio.get<List<int>>(
          path,
          options: Options(
            responseType: ResponseType.bytes,
            validateStatus: (_) => true,
            headers: {
              'Authorization': 'Bearer $bearer',
              'Accept': 'image/jpeg, image/png',
            },
          ),
        );
      } on DioException catch (error) {
        throw _transportError(error, elapsed: started.elapsed);
      }
    }

    var session = await _requireSession();
    final lineage = session;
    Future<void> validate() async {
      if (expectedProfileId != null &&
          (lineage.profileId != expectedProfileId ||
              !lineage.sameLineage(await _tokens.readSession()))) {
        throw const MakoloRequestCancelled();
      }
    }

    await validate();
    var response = await request(session.accessToken);
    if (response.statusCode == 401) {
      await validate();
      session = await _refreshAfterUnauthorized(session);
      await validate();
      if (expectedProfileId != null && !lineage.sameLineage(session)) {
        throw const MakoloRequestCancelled();
      }
      response = await request(session.accessToken);
    }
    await validate();
    final status = response.statusCode ?? 0;
    if (status < 200 || status >= 300) {
      throw MakoloApiError.fromResponse(status, '');
    }
    final mime = response.headers
        .value(Headers.contentTypeHeader)
        ?.split(';')
        .first
        .trim()
        .toLowerCase();
    if (mime != 'image/jpeg' && mime != 'image/png' && mime != 'image/webp') {
      throw const FormatException('Unsupported presentation image type');
    }
    final data = response.data;
    if (data == null || data.isEmpty || data.length > 8 * 1024 * 1024) {
      throw const FormatException('Invalid presentation image payload');
    }
    return Uint8List.fromList(data);
  }

  Future<void> logoutCurrentSession() async {
    final session = await _tokens.readSession();
    if (session == null) return;
    await logoutSession(session);
  }

  Future<void> logoutSession(
    AuthSession session, {
    PushRegistrationReceipt? pushRegistration,
  }) async {
    var current = session;
    var response = await _send(
      'POST',
      'api/v1/accounts/auth/logout/',
      bearer: current.accessToken,
      body: {
        'refresh': current.refreshToken,
        if (pushRegistration != null)
          'push_registration': pushRegistration.toJson(),
      },
    );
    if (response.statusCode == 401) {
      final refreshed = _ensureSuccess(
        await _send(
          'POST',
          'api/v1/accounts/auth/refresh/',
          body: {'refresh': current.refreshToken},
        ),
      );
      final json = refreshed.jsonObject();
      current = current.copyWith(
        accessToken: json['access'] as String,
        refreshToken: (json['refresh'] as String?) ?? current.refreshToken,
      );
      // This refresh is only for revoking the remote session. Local logout
      // may already have cleared credentials or selected another Profile.
      response = await _send(
        'POST',
        'api/v1/accounts/auth/logout/',
        bearer: current.accessToken,
        body: {
          'refresh': current.refreshToken,
          if (pushRegistration != null)
            'push_registration': pushRegistration.toJson(),
        },
      );
    }
    _ensureSuccess(response);
  }

  Future<AuthSession> _requireSession() async {
    final session = await _tokens.readSession();
    if (session == null) {
      throw const MakoloApiError(
        statusCode: 401,
        code: 'authentication_required',
        message: 'Reconnectez-vous pour continuer.',
      );
    }
    return session;
  }

  Future<ApiResponse> _authorized(
    String method,
    String path, {
    FutureOr<Object?> Function()? bodyFactory,
    Map<String, String>? extraHeaders,
    MakoloCancelHandle? cancel,
    TransferProgress? onSendProgress,
    Duration? transferTimeout,
    String? expectedProfileId,
    AuthSession? expectedSession,
  }) async {
    var session = await _requireSession();
    if ((expectedProfileId != null && session.profileId != expectedProfileId) ||
        (expectedSession != null && !expectedSession.sameLineage(session))) {
      throw const MakoloRequestCancelled();
    }
    var response = await _send(
      method,
      path,
      bearer: session.accessToken,
      body: await bodyFactory?.call(),
      extraHeaders: extraHeaders,
      cancel: cancel,
      onSendProgress: onSendProgress,
      transferTimeout: transferTimeout,
    );
    if (response.statusCode != 401) {
      return _ensureSuccess(response);
    }

    if (expectedSession != null &&
        !expectedSession.sameLineage(await _tokens.readSession())) {
      throw const MakoloRequestCancelled();
    }
    session = await _refreshAfterUnauthorized(session);
    if (expectedSession != null && !expectedSession.sameLineage(session)) {
      throw const MakoloRequestCancelled();
    }
    response = await _send(
      method,
      path,
      bearer: session.accessToken,
      body: await bodyFactory?.call(),
      extraHeaders: extraHeaders,
      cancel: cancel,
      onSendProgress: onSendProgress,
      transferTimeout: transferTimeout,
    );
    return _ensureSuccess(response);
  }

  Future<ApiResponse> _publicRequest(
    String method,
    String path, {
    FutureOr<Object?> Function()? bodyFactory,
    Map<String, String>? extraHeaders,
    MakoloCancelHandle? cancel,
  }) async {
    final response = await _send(
      method,
      path,
      body: await bodyFactory?.call(),
      extraHeaders: extraHeaders,
      cancel: cancel,
    );
    return _ensureSuccess(response);
  }

  // A concurrent request may have rotated the credentials while this
  // request was in flight. Reuse the persisted session instead of rotating
  // the refresh token again for a late 401.
  Future<AuthSession> _refreshAfterUnauthorized(AuthSession rejected) async {
    final current = await _tokens.readSession();
    if (current == null || current.profileId != rejected.profileId) {
      throw const MakoloRequestCancelled();
    }
    if (!rejected.sameCredentials(current)) {
      if (current.profileId == null) throw const MakoloRequestCancelled();
      return current;
    }
    return _refreshSingleFlight(current);
  }

  Completer<AuthSession>? _refreshCompleter;
  AuthSession? _refreshingSession;

  Future<AuthSession> _refreshSingleFlight(AuthSession current) {
    final existing = _refreshCompleter;
    if (existing != null && current.sameCredentials(_refreshingSession)) {
      return existing.future;
    }

    final completer = Completer<AuthSession>();
    _refreshCompleter = completer;
    _refreshingSession = current;
    _performRefresh(current)
        .then(completer.complete, onError: completer.completeError)
        .whenComplete(() {
          if (identical(_refreshCompleter, completer)) {
            _refreshCompleter = null;
            _refreshingSession = null;
          }
        });
    return completer.future;
  }

  Future<AuthSession> _performRefresh(AuthSession current) async {
    try {
      final response = _ensureSuccess(
        await _send(
          'POST',
          'api/v1/accounts/auth/refresh/',
          body: {'refresh': current.refreshToken},
        ),
      );
      final json = response.jsonObject();
      final rotated = current.copyWith(
        accessToken: json['access'] as String,
        refreshToken: (json['refresh'] as String?) ?? current.refreshToken,
      );
      if (!await _tokens.replaceSessionIfCurrent(current, rotated)) {
        throw const MakoloRequestCancelled();
      }
      return rotated;
    } on Object catch (error) {
      if (error is MakoloApiError &&
          (error.statusCode == 400 || error.statusCode == 401)) {
        if (!await _tokens.replaceSessionIfCurrent(current, null)) {
          throw const MakoloRequestCancelled();
        }
      }
      rethrow;
    }
  }

  Future<ApiResponse> _send(
    String method,
    String path, {
    String? bearer,
    Object? body,
    Map<String, String>? extraHeaders,
    MakoloCancelHandle? cancel,
    TransferProgress? onSendProgress,
    Duration? transferTimeout,
  }) async {
    final started = Stopwatch()..start();
    try {
      final response = await _dio.request<Object?>(
        path,
        data: body,
        options: Options(
          method: method,
          sendTimeout: transferTimeout,
          receiveTimeout: transferTimeout,
          headers: {
            'Accept': 'application/json',
            if (bearer != null) 'Authorization': 'Bearer $bearer',
            ...?extraHeaders,
          },
          contentType: body is Map ? Headers.jsonContentType : null,
          responseType: ResponseType.json,
          validateStatus: (_) => true,
        ),
        cancelToken: cancel?._token,
        onSendProgress: onSendProgress,
      );
      return ApiResponse(
        response.statusCode ?? 0,
        _responseBody(response.data),
        _headers(response.headers),
      );
    } on DioException catch (error) {
      throw _transportError(error, elapsed: started.elapsed);
    }
  }

  Future<ApiResponse> _downloadOnce(
    String path, {
    required String destinationPath,
    required String bearer,
    Map<String, String>? extraHeaders,
    MakoloCancelHandle? cancel,
    TransferProgress? onProgress,
  }) async {
    final started = Stopwatch()..start();
    try {
      final response = await _dio.download(
        path,
        '$destinationPath.part',
        options: Options(
          headers: {
            'Accept': '*/*',
            'Authorization': 'Bearer $bearer',
            ...?extraHeaders,
          },
          validateStatus: (_) => true,
        ),
        cancelToken: cancel?._token,
        onReceiveProgress: onProgress,
        deleteOnError: true,
      );
      return ApiResponse(
        response.statusCode ?? 0,
        '',
        _headers(response.headers),
      );
    } on DioException catch (error) {
      throw _transportError(error, elapsed: started.elapsed);
    }
  }

  Object _transportError(DioException error, {Duration? elapsed}) {
    if (error.type == DioExceptionType.connectionTimeout ||
        error.type == DioExceptionType.sendTimeout ||
        error.type == DioExceptionType.receiveTimeout ||
        error.type == DioExceptionType.transformTimeout) {
      assert(() {
        final request = error.requestOptions;
        // Never include path identifiers, query, credentials or request body.
        final group = request.uri.pathSegments
            .take(3)
            .map((segment) {
              return RegExp(r'^[a-z][a-z0-9_-]{0,35}$').hasMatch(segment)
                  ? segment
                  : ':other';
            })
            .join('/');
        developer.log(
          'timeout phase=${error.type.name} method=${request.method} '
          'route_group=$group elapsed_ms=${elapsed?.inMilliseconds ?? -1}',
          name: 'makolo.network',
        );
        return true;
      }());
    }
    switch (error.type) {
      case DioExceptionType.cancel:
        return const MakoloRequestCancelled();
      case DioExceptionType.connectionTimeout:
      case DioExceptionType.sendTimeout:
      case DioExceptionType.receiveTimeout:
      case DioExceptionType.transformTimeout:
        return TimeoutException('Makolo network request timed out.');
      case DioExceptionType.connectionError:
        if (error.error is TlsException) {
          return const MakoloTransportError(
            'secure_connection_failed',
            'La connexion sécurisée à Makolo n’a pas pu être établie.',
          );
        }
        return const MakoloTransportError(
          'makolo_unreachable',
          'Les serveurs Makolo sont momentanément inaccessibles.',
        );
      case DioExceptionType.badCertificate:
        return const MakoloTransportError(
          'secure_connection_failed',
          'La connexion sécurisée à Makolo n’a pas pu être établie.',
        );
      case DioExceptionType.unknown:
        if (error.error is TlsException) {
          return const MakoloTransportError(
            'secure_connection_failed',
            'La connexion sécurisée à Makolo n’a pas pu être établie.',
          );
        }
        if (error.error is SocketException) {
          return const MakoloTransportError(
            'makolo_unreachable',
            'Les serveurs Makolo sont momentanément inaccessibles.',
          );
        }
        return const MakoloTransportError(
          'transport_error',
          'La requête réseau a échoué.',
        );
      case DioExceptionType.badResponse:
        return const MakoloTransportError(
          'transport_error',
          'La requête réseau a échoué.',
        );
    }
  }

  ApiResponse _ensureSuccess(ApiResponse response) {
    if (response.statusCode >= 200 && response.statusCode < 300) {
      return response;
    }
    throw MakoloApiError.fromResponse(response.statusCode, response.body);
  }

  static String _responseBody(Object? data) {
    if (data == null) return '';
    if (data is String) return data;
    return jsonEncode(data);
  }

  static Map<String, String> _headers(Headers headers) {
    return headers.map.map((key, values) => MapEntry(key, values.join(',')));
  }

  static Future<void> _deleteIfExists(String path) async {
    final file = File(path);
    if (await file.exists()) {
      await file.delete();
    }
  }

  static Future<String> _readBounded(String path) async {
    final file = File(path);
    if (!await file.exists()) return '';
    const maxBytes = 64 * 1024;
    final bytes = await file
        .openRead(0, maxBytes)
        .fold<List<int>>(<int>[], (buffer, chunk) => buffer..addAll(chunk));
    return utf8.decode(bytes, allowMalformed: true);
  }
}
