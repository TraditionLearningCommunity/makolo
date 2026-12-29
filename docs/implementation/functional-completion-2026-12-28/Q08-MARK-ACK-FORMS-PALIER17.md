# Palier 17 — requalification des brouillons, ACK et Forms

Base publiée : f8689a084b94c3678c3c69ebc66160509aee8c7f. La CI P14 Django a terminé : 4 486 méthodes, 41 échecs, 17 erreurs, 86 ignorées (2 680,298 s) ; P13 4 481 méthodes ne constituait pas un ensemble strictement identique. P15/P16 ont déjà corrigé plusieurs défauts d'autorité, rendu et fixtures ; la CI du P16 est indépendante.

## Causes effectivement discriminées

Cinq échecs E2E P14 reproduits sur les scénarios Mark, ACK des conversations et M2 Forms. Les trois scénarios de panne volontaire (ACK perdu, requête Mark interrompue, consultation hors connexion) satisfaisaient les exigences métier mais le contrôle console traitait l'interruption volontaire comme défaut imprévu. L'exception est limitée à une requête API locale déclarée avant intervention, méthode, URL exacte, code réseau, fenêtre et une occurrence, effectivement corrélée à requestfailed et au message console exact. Aucun élargissement au statut HTTP, erreur page, CSP, static ou fournisseur externe ; les autres contrôles restent inchangés. Cinq tests Node du registre sont exécutés dans le script E2E existant.

M2 : les assertions anciennes ne correspondaient plus au formulaire soumis réellement affiché et à sa valeur conservée. Le scénario participant vérifie readiness "Tout est prêt", preuve de soumission et accès au guide réellement ouvert. Opérateur : création, publication et demande sur le bon identifiant, sans ambiguïté de sélecteur. Aucun changement de règle métier, de permission ou d'intelligence dans ce lot.

## Exécution

5 échecs reproduits en baseline ; 8/9 scénarios Chromium sur passe fraîche puis 1/1 reprise M2 participant après correction du dernier libellé/disclosure obsolète. Les neuf scénarios distincts couvrent aussi les régressions adjacentes révocation, ACK périmé, HTTP sans realtime et brouillon modifié. 5/5 contrôles Node du registre, syntaxe Node/bash et diff-check. [Compteurs](preuves/palier-17/compteurs.txt).

Les preuves ne constituent pas une recette Firefox, PostgreSQL, Android ou CI globale. Aucun changement runtime, aucun appel IA, aucune donnée réelle ni déploiement.
