import 'package:flutter_test/flutter_test.dart';
import 'package:makolo_mobile/presentation/fields/contextual_loaded_search.dart';

void main() {
  test(
    'literal loaded search supports accents, AND terms and title filter',
    () {
      final search = LoadedContextSearch();
      addTearDown(search.dispose);
      search.input.text = 'depart  kolwezi';
      expect(search.matches('Départ', ['Vers Kolwezi']), isTrue);
      expect(search.matches('Départ', ['Vers Lubumbashi']), isFalse);
      search.setTitleOnly(true);
      expect(search.matches('Départ', ['Vers Kolwezi']), isFalse);
      expect(search.matches('Départ Kolwezi', []), isTrue);
      search.clear();
      expect(search.active, isFalse);
      expect(search.titleOnly, isFalse);
      expect(search.matches('Tout autre titre', []), isTrue);
    },
  );
}
