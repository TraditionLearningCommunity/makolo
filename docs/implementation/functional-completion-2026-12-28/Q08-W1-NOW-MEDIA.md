# W1 — Médias Now : reprise des trois contrôles et lecture Web

Base `1884467308e797335a42564cff7300198a3d974d`. Contrats NowMe/Now, projection propriétaire, autorisation de JourneyArtifact et publication explicite PresentationMediaUse. Aucun traitement intelligent, nouveau fournisseur ou assouplissement de sécurité.

## Écarts et corrections

- Les trois tests W1 en échec sur la base utilisaient d'anciennes références génériques `file:*` ou `proof:*`. Le contrat actuel exige le couple exact `journey_artifact:<UUID>` et URL owner correspondante (ou un véritable usage de média publié). Les contrôles positifs utilisent désormais la vraie identité et les refus conservent les cas externe, non autorisé, traversal, référence étrangère et query non admise. L'identité propriétaire reste obligatoire.
- Un binding refusé pouvait malgré tout imposer une topologie média s'il partageait l'URL d'un binding secondaire admis. Les labels et la topologie dérivent maintenant des mêmes bindings effectivement admis; un alias non autorisé ne confère aucun rang à un autre média.
- Un écart d'exécution réel existait dans les trois surfaces Web : les iframes PDF et texte étaient incompatibles avec le CSP `frame-src 'none'` et X-Frame-Options DENY du produit. Les représentations communes n'emploient plus d'iframe. Un PDF dispose d'une ouverture propriétaire dans un nouvel onglet et d'un téléchargement; le document textuel est lu dans Now à la demande, par GET authentifié vers le lecteur Journey existant. Le texte borné est inséré uniquement comme texte, pas comme HTML, jamais persisté et effacé à la fermeture. Chaque réouverture relit le propriétaire; une erreur reste explicite, et le lien direct demeure utilisable. Images, audio et vidéo continuent à utiliser leurs représentations existantes. Aucun chargement automatique des textes privés.
- Les fichiers sont présentés par leurs vrais libellés avant la lecture ou le téléchargement. La répétition exacte de trois paragraphes de la même situation, observée dans la recette réelle, est supprimée sans retirer d'information distincte.

## Preuves

- 34/34 Django sur SQLite isolé : suite W1 complète, API Now média, contrôle réel de projection et autorisation Journey, garde CSP et quatre épreuves N1 Now. Les trois anciens échecs sont résolus. Les trois échecs En cours de la suite plus large `test_now_ongoing_n1_templates` sont indépendants, reproduits 3/3 sur la base 18844673 (libellés/partage), sans modification ni affaiblissement de tests hors périmètre.
- Chromium local réel 390×840 et 1440×900 : authentification, vraie projection Now, ouverture du texte dans N1 puis N2, fermeture et réouverture avec un nouveau GET, réception exact propriétaire d'un PDF valide, aucune iframe ni violation de frame-src. Une chaîne contenant une balise et un gestionnaire d'événement est rendue littéralement comme texte; aucune image injectée ni boîte de dialogue. L'autre Profile ne voit aucune liaison privée et reçoit 404 sur les deux fichiers. Les captures des deux formats ont été examinées.
- Les documents synthétiques ont été créés par le service Journey, pas par une réponse front inventée. Le PDF est une page valide générée pour la recette. Le lecteur PDF natif spécifique au navigateur n'est pas certifié, mais la ressource complète, les octets et son Content-Disposition sont vérifiés.

Pas de modification de la règle d'accès Journey, du CSP, ni du stockage ; pas de migration, données réelles, intelligence, déploiement ou changement Flutter. Recherche et qualification des trois échecs En cours à traiter séparément.
