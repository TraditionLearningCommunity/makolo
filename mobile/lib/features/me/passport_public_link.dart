/// Only the canonical public link emitted by the Passport owner may be
/// shared. A relative path alone cannot establish an external public origin.
String? passportPublicLink({
  required bool enabled,
  required Object? path,
  required Object? url,
}) {
  if (!enabled ||
      path is! String ||
      url is! String ||
      !path.startsWith('/') ||
      path.startsWith('//')) {
    return null;
  }
  final target = Uri.tryParse(url);
  final relative = Uri.tryParse(path);
  if (target == null ||
      relative == null ||
      !const {'http', 'https'}.contains(target.scheme) ||
      !target.hasAuthority ||
      target.host.isEmpty ||
      target.userInfo.isNotEmpty ||
      target.hasQuery ||
      target.hasFragment ||
      relative.hasAuthority ||
      relative.hasQuery ||
      relative.hasFragment ||
      target.path != relative.path) {
    return null;
  }
  return target.toString();
}
