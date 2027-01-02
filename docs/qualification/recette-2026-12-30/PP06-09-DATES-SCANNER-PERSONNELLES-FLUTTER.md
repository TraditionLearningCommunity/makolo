# PP06 / PP09 — raccordement Flutter des dates personnelles à contrôler

Base exacte : `8d2620887f8fb7b31c02be1064aa6157cf5e66ad`, arbre `0592b93a5641d0fdf5236bc9314176383473780d`. Candidat Flutter source : `e9a2177fa527ed479f08c0109bb8c6ac01c27a5a`, arbre `cb9480e28b03d920ed912fd37034ea03517b6667`. Prolonge [PP06/09 backend](PP06-09-DATES-SCANNER-PERSONNELLES.md) et [PP01–03 Flutter](PP01-03-ACTIVITES-PERSONNELLES-FLUTTER.md), sans modifier les contrats ou validations propriétaires.

## Raccordement effectif

- Moi > Mes activités conserve son entrée en fin de hub et ses destinations existantes. Seul un `data.links.scanner_occurrences` canonique provenant de la projection Activity ouvre le raccourci « Dates à contrôler », même lorsque la collection générale Activity est vide. Un lien absent ou incohérent ne crée pas de capacité.
- `/me/activities/scanner-dates` est une profondeur personnelle protégée; lecture de `GET /api/v1/scanner/personal-occurrences/?offset=0&limit=20`. Aucun ACTIVITY_VIEW, mandat, Assignment, rôle ni contrôle déduit de ces lignes. La page affiche les faits du propriétaire (titre, libellé, date/heure/fuseau si fournis, Assignment propre facultatif). Elle ne remplace ni la fiche Activity, ni une liste d'autorité générale. Page suivante 0→20 même si le propriétaire retire une ligne pendant sa projection; les identifiants sont dédupliqués.
- Une ligne valide associe identity occurrence, occurrence.id, statut scheduled, capability open_scanner et chemin context exact. Une incohérence refuse le handoff. Le clic ouvre exclusivement la route Flutter existante `/occurrences/:id/scanner`, qui effectue un nouveau GET context et contrôle les actions métier sous sa propre autorité. Le code Scanner existant n'est pas modifié.
- Pas de cache persistant de données de mandat, ni de copie d'informations Scanner dans une autre collection. Les lignes sont retirées en arrière-plan, en cas d'erreur, changement d'acteur ou avant navigation; la collection est reconsultée au retour. Le raccourci Activity conditionnel est retiré à la mise en arrière-plan et réévalué au retour; une ancienne requête ne le réactive pas par erreur. Un contrôle de lignée de session et Profile est effectué avant/après lecture; le changement de compte ne permet pas de récupérer ni d'envoyer une requête sous son ancienne identité. L'autorité réelle demeure côté serveur; aucune confirmation d'un accès ne peut être extrapolée des données de collection.

## Vérification synthétique réelle

Flutter 3.47.3 / Dart 3.13.3, aucun accès réel, transport Dio fictif. Première exécution : 11/11 (5 nouveaux Scanner lookup, 6 owner Activity). Rejeu au candidat `ebf689c` après ajout cycle de vie et attente d'une réponse Scanner propriétaire :

```text
flutter test --no-pub --concurrency=1 --timeout=3m test/personal_scanner_dates_test.dart test/personal_activity_owner_test.dart
```

**13/13 PASS**, 16 s rapportés au test runner :

1. Catalogue général vide d'un scanner-only avec lien distinct; date ouvert à la route Scanner existante puis refus 403; aucune commande ni contrôle affiché; retour collection vide et disparition du raccourci après révocation.
2. Lien absent/erroné n'ouvre pas le Scanner.
3. Date annulée, capability absente ou lien de contexte discordant refusent la navigation.
4. Réponse tardive de collection après changement de Profile rejetée; demande suivante interdite, aucun emprunt de compte.
5. Pagination respecte l'offset owner même si une ligne est omise durant la projection.
6. Passage en arrière-plan puis reprise : raccourci autorisé retiré lorsque le mandat n'est plus confirmé.
7. Le Scanner ne présente pas une autorisation confirmée avant son propre GET context positif; uniquement deux GET, aucun QR, contrôle ou action.
8. Les six tests précédents de création/modification/lecture Activity et changement de Profile sont conservés sans affaiblissement.

Aucune modification de code du Scanner, des API, de Django, des contrats, des modèles; aucune migration ni dépendance. La vérification backend SQLite/PostgreSQL 8/8 de la tranche PP06/09 reste un acquis distinct, non rejoué ici. Aucun scan, QR, credential, AccessUse, paiement, service extérieur ou base réelle. La présente preuve ne constitue pas un test end-to-end Flutter-serveur réel, ni une recette Samsung, ni une validation des usages physi­ques, caméra, révocation concurrente pendant un vrai contrôle ou de toutes les permissions opérationnelles. PP06 invitation/acceptation/transfert et PP09 recette caméra/contrôle AccessUse restent ouverts; PP04, PP07, PP08, PP10 hors de ce candidat. Aucun mouvement de ref, fusion ou déploiement.

Analyse cinq fichiers : zéro erreur/avertissement, deux infos de style (accolade et null-aware map de fixture), corrigées sans changement fonctionnel. Rejeu sept tests Scanner sur `e9a2177` : **7/7 PASS**, 6 s; les trois autres fichiers et les six tests Activity restent identiques. Analyse finale des deux fichiers modifiés : `No issues found!` (exit 0). Format 5/5 sans changement et `git diff --check` PASS.