import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/features/me/passport_public_link.dart';

void main() {
  test('Owner URL is public origin, never inferred from API path', () {
    expect(
      passportPublicLink(
        enabled: true,
        path: '/profil/',
        url: 'https://public.makolo.test/profil/',
      ),
      'https://public.makolo.test/profil/',
    );
    expect(
      passportPublicLink(
        enabled: true,
        path: '/atelier/',
        url: 'http://192.168.0.2:8000/atelier/',
      ),
      'http://192.168.0.2:8000/atelier/',
    );
  });
  test('Withdrawn, missing and mismatched owner links are not shareable', () {
    expect(
      passportPublicLink(
        enabled: false,
        path: '/profil/',
        url: 'https://public.makolo.test/profil/',
      ),
      isNull,
    );
    expect(
      passportPublicLink(enabled: true, path: '/profil/', url: null),
      isNull,
    );
    expect(
      passportPublicLink(
        enabled: true,
        path: '/profil/',
        url: 'https://public.makolo.test/autre/',
      ),
      isNull,
    );
    expect(
      passportPublicLink(
        enabled: true,
        path: '/profil/',
        url: 'https://public.makolo.test/profil/?token=x',
      ),
      isNull,
    );
    expect(
      passportPublicLink(
        enabled: true,
        path: '/profil/',
        url: 'https://user@public.makolo.test/profil/',
      ),
      isNull,
    );
    expect(
      passportPublicLink(
        enabled: true,
        path: '//profil/',
        url: 'https://public.makolo.test/profil/',
      ),
      isNull,
    );
  });
}
