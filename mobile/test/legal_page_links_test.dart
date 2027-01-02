import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/platform/links/legal_page_links.dart';

void main() {
  test('legal links use the configured origin and public routes only', () {
    final local = Uri.parse('http://127.0.0.1:9999/api/v1/?secret=ignored');
    expect(
      MakoloLegalPage.privacy.uriFor(local).toString(),
      'http://127.0.0.1:9999/privacy/',
    );
    expect(
      MakoloLegalPage.terms.uriFor(local).toString(),
      'http://127.0.0.1:9999/terms/',
    );
    final beta = Uri.parse('https://example.test/api/v1/');
    expect(
      MakoloLegalPage.deletion.uriFor(beta).toString(),
      'https://example.test/account/deletion/',
    );
  });
}
