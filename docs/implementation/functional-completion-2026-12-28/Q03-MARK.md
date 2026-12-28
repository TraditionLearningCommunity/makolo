# Q03 — Mark, réception et suite déterministe

Base : runtime 2683041, qualification ad19cfb. Périmètre : R01, R02 et défaut Q02 de confirmation Web. Aucun fournisseur d'intelligence requis ; aucune modification de Mayele, Molongo, Observateur ou des algorithmes d'interprétation. Pas de migration.

## Réalisé

- La confirmation Recognition Web utilise désormais l'identité sélectionnée validée, sans variable indéfinie. Le propriétaire demeure Recognition. La validation API Mark renvoie les erreurs de requête DRF appropriées.
- La réception Sharing existante conserve texte, liens et pièces. Le reçu ordinaire n'expose toujours pas le contenu privé. Après réception, une consultation explicite et authentifiée donne la nature des pièces, un aperçu borné TXT/DOCX (réutilisation du lecteur DOCX sûr existant), le lien d'origine, et le téléchargement privé exact. Aucune requête vers les sites soumis. Les liens de l'origine Makolo configurée qui désignent une possibilité existante sont résolus par le sélecteur déterministe de Discovery, dans le contexte correspondant ; aucune correspondance inventée.
- Le propriétaire d'une réception personnelle peut choisir une démarche active à laquelle ajouter un élément compatible (PDF/DOC/DOCX/TXT/JPEG/PNG ; texte et lien sous forme de note). Le serveur vérifie de nouveau identité, état, appartenance et disponibilité. Reprise idempotente par identité de capture, conflit de destination refusé. L'envoi seul n'exécute jamais cette action ni ne satisfait une Requirement. Les captures de Space ne peuvent pas être récupérées par les imports personnels historiques.
- Web : même page Mark, état de réception courant, inspection, reprise du texte, lien exact vers la possibilité, téléchargement, choix et confirmation de la démarche, restitution du résultat propriétaire. Le dernier reçu peut être rouvert dans la session de navigation. Pas d'interface « Mes réceptions ».
- Flutter : même état de reçu, pointeur local unique isolé par Profile et acteur, réinspection serveur, ouverture des médias supportés, téléchargement Android explicite, choix et confirmation propriétaire, navigation vers la démarche/possibilité. Aucun résultat d'intelligence simulé.

## Qualification effective

- Cinq nouveaux scénarios Django/DRF exécutés individuellement et tous réussis sur une copie isolée de la base de recette SQLite (DJANGO_ENV=test, fixtures annulées à la fin de chaque scénario) : confirmation Recognition Web réelle et relance (100 → 80 crédits, une seule redemption) ; réception mixte sans fournisseur, inspection, correspondance exacte et restitution à l'octet ; ajout à Journey et idempotence/refus d'une destination étrangère ; isolation collective et révocation de mandat ; requête Mark mal formée refusée 400.
- Le premier passage de 47 méthodes a utilisé par erreur DJANGO_ENV=e2e sans manifeste staticfiles et a produit 22 erreurs de rendu ; ce passage n'est pas une suite verte. Les vérifications ciblées relancées avec les paramètres test appropriés sont distinguées.
- Node : syntaxe du JS et du nouveau scénario E2E vérifiée. Dart 3.13.3 : quatre sources modifiées formatées, contrôle canonique de ces sources zéro changement. Le contrôle global du dépôt avant corrections Q01 signalait des problèmes hors Mark.
- Tests ajoutés : core/test_mark_receipt_continuations.py, mobile/test/mark_multimodal_intake_test.dart (contrat de dépôt et refus), e2e/specs/mark-reception-web.spec.mjs (réception, reprise après reload, ajout réel à Journey). Les deux derniers ne sont pas attestés exécutés : le binaire Chromium est absent malgré son wrapper et la toolchain Flutter complète/packages/appareil n'est pas établie.

## Limites et suites

Cette tranche ne prétend pas achever toutes les formes d'exploitation multimodales : interprétation sémantique, reconnaissance visuelle et transcription avancée sont volontairement reportées ; audio transmissible et consultable sans transcription. Les contenus PDF et images sont consultables/téléchargeables, sans extraction de sens. La mutation explicite depuis réception Space vers un propriétaire collectif reste à raccorder selon son contrat, sans transfert implicite vers un profil. Les autres destinations (ressources, Dossiers, etc.) restent à qualifier au niveau des continuations réellement prévues ; les propriétaires existants et leurs formulaires antérieurs sont préservés. Le parcours Web graphique et Android natif, l'essai PostgreSQL et la recette hors connexion réelle restent indispensables avant une certification d'exécution.

Commits locaux d'intégration : 09c7574 (implémentation), 5cbd78f (tests complémentaires). Aucune fusion main ni déploiement.
