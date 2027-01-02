# Palier 15 — intégrité de l'autorité collective et des surfaces

Base exacte : d0a7907ac7c1901b8f3baa15d8475dfe30ccc792, PR #522. Aucun changement IA, aucune fusion ni déploiement. Le palier 14 conserve sa CI indépendante.

La CI globale du palier 13 (52475973470, job 162338688572) a réellement terminé en échec : 4 481 méthodes, 45 échecs et 18 erreurs rapportés au journal, 86 ignorées. Certains nombres sont des sous-cas. Il ne s'agit pas d'un verdict sur la totalité du périmètre fonctionnel (des suites d'intelligence sont volontairement reportées). On ne masque aucun contrôle utile pour obtenir du vert.

## Corrections vérifiées, non simples assertions

- Jour J / profondeur : quatre erreurs de rendu Django ont été reproduites. Les expressions default en cascade évaluaient des arguments absents malgré une autre valeur déjà disponible. Le choix conditionnel de libellé et de section d'opérateur est explicite ; aucun contexte/mandat n'est inventé, et l'opérateur reçoit uniquement la section propriétaire. Les refus attendus ne deviennent pas des pages ouvertes. Quatre tests réexécutés avec succès.
- Journey d'un Space bénéficiaire : le wrapper installé par le service ignorait le propriétaire d'autorité déjà utilisé par les notes et pièces. Il réutilise le helper canonique **pour la lecture seulement**, sans convertir le bénéficiaire en opérateur, et sans ouvrir les données restreintes ou l'écriture. Quatre anciens échecs levés, sept tests dont refus d'écriture et de données restreintes, vingt régressions API Services/Journey réussies.
- Dossier/Projet : les formulaires collectifs n'affichaient pas le Space cible pourtant déterminé par le serveur. Les deux surfaces réutilisent le contexte propriétaire ; aucune autorisation nouvelle. Le test vérifie l'échappement exact du lien ainsi que les refus serveur et l'isolation du contexte.

## Fixtures et assertions obsolètes (sans changement de politique)

- Annulation via service propriétaire et responsabilité réellement attribuée, fichier DOCX valide ; occurrence publiée explicitement SCHEDULED ; Activity créée via propriétaire, pas par contournement.
- Mandats cumulés : ajout Marketing ne révoque pas Finance ; la révocation explicite est vérifiée séparément. Ressource Space : véritable snapshot signé et route canonique.
- Comparaison d'instants avec fuseau et URL Scanner existante. Le jeton inconnu est un refus établi par l'owner (HTTP 200 avec accepted=false), distinct de la requête malformée (400). Contrôles de secrets, de révocation, d'AccessUse et d'idempotence maintenus.

## Exécution et limites

4 + 7 + 20 + 20 + 33 = 84 succès lors des exécutions ciblées (au plus 84 méthodes distinctes, des recouvrements restent possibles). Le lot fixtures a compté initialement 19/20, puis le dernier test 1/1 après correction du mandat de fixture, pas un unique run 20/20. [Compteurs](preuves/palier-15/compteurs.txt).

Django sur copie synthétique SQLite ; pas de PostgreSQL, Android ni de recette graphique complète dans cette tranche. Les échecs résiduels CI et les contrats non couverts restent ouverts, les fonctionnalités intelligentes sont reportées par mandat. Ne pas revendiquer une qualification Q08 complète.
