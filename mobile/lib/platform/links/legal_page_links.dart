import 'package:flutter/material.dart';

import 'external_url_opener.dart';

enum MakoloLegalPage {
  privacy('Politique de confidentialité', '/privacy/'),
  terms('Conditions d’utilisation', '/terms/'),
  deletion('Suppression du compte', '/account/deletion/');

  const MakoloLegalPage(this.label, this.path);

  final String label;
  final String path;

  Uri uriFor(Uri base) => Uri(
    scheme: base.scheme,
    host: base.host,
    port: base.hasPort ? base.port : null,
    path: path,
  );
}

/// Public handoff only: never pass credentials or authenticated API headers.
Future<void> openMakoloLegalPage(
  BuildContext context,
  Uri base,
  MakoloLegalPage page,
) async {
  var opened = false;
  try {
    opened = await openExternalUrl(page.uriFor(base));
  } on Object {
    // A failed explicit user action is reported below.
  }
  if (!opened && context.mounted) {
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Impossible d’ouvrir cette page.')),
    );
  }
}
