# Deux recettes — A-21 : partager l'opportunité depuis En cours

Référence applicative intégrale : [fcf7b2af](https://github.com/TraditionLearningCommunity/makolo/commit/fcf7b2af2f3911815c5b46210073c7c258a6c0f7) + candidat de présentation partagée [62a7baa](https://github.com/TraditionLearningCommunity/makolo/commit/62a7baa13ac15aac3cfdabde209739cba62d1475), [qualification A-20](AUDIT-DEUX-RECETTES-PARTAGE.md). [Registre 01](REGISTRE-ANOMALIES.md) A-21 ; [contrat API/mobile Sharing](../../architecture/discovery-sharing-mobile-handoff.md) ; [Sharing / Action Network](../../architecture/sharing-action-network.md).

## Règle et périmètre

Le contrat distingue le sujet partageable public d'une démarche individuelle. La projection N1 de la continuité peut contenir une possibilité publique admise par le domaine propriétaire. `OngoingPossibilityPresentation` garde son admission existante et ne possède pas de titre public. Un partage d'opportunité n'est pas un partage de dossier, de paiement, d'Access, de Permission ou de Journey ; Sharing fournit le lien ou la délivrance, les règles propriétaire restent intactes. Le parcours séparé de réutilisation d'une démarche obéit à ses propres règles.

Un écart de présentation est reproduit dans une fixture synthétique : le libellé transmis au partage public depuis En cours reflétait la continuité personnelle, au lieu d'une représentation neutre de l'opportunité. Aucune donnée réelle ni incident effectif n'est affirmé. Le Web possède déjà une preuve de contrat source dans `core/test_now_ongoing_n1_templates.py` (ne pas transmettre une représentation personnelle dans les attributs de partage) ; test serveur non réexécuté dans ce lot Flutter.

## Correction

- L'adaptateur En cours ne réutilise plus le titre et la synthèse de la continuité personnelle pour construire la représentation publique à partager. Le titre public n'étant pas présent dans cette projection, utiliser exclusivement le libellé générique « Opportunité Makolo » et une synthèse vide. Le contenu de la démarche reste affiché normalement à son titulaire.
- Le menu partagé explique, dans ce contexte uniquement : « Ce partage concerne l’opportunité publique, pas votre démarche. » L'explication n'est pas une capacité métier.
- Préserver le titre public projeté dans Découvrir, tous les choix existants, le propriétaire du lien, l'admission, les appels autorisés, les autorisations, le canal de partage natif et la réconciliation. Aucune nouvelle vérité, aucun transfert implicite, aucun changement côté serveur.

## Vérification

Flutter 3.47.3/Dart 3.13.3, verrou de dépendances et génération standard conservés. Projections et libellés exclusivement synthétiques, API Sharing et passerelle native simulées. Aucun partage à une personne ou service réel.

RED : 2/3 réussissent sur la référence A-20, 1/3 échoue dans le parcours En cours ; GREEN : 3/3.

- Véritable widget `OngoingScreen` avec projection synthétique : la continuité personnelle est visible, le menu public seulement lorsque la possibilité est admise, le lien confirmé provient d'un seul appel Sharing simulé autorisé. Le partage natif simulé contient seulement l'intitulé générique de l'opportunité et le lien public ; la notice de portée est présente dans le menu.
- Possibilité non admise : aucune commande de partage dans En cours, aucun appel.
- Découvrir : le titre public explicitement projeté reste transmis, sans notice de démarche personnelle.

Qualification ciblée complémentaire des suites existantes de Partage, Découvrir, Carte, En cours et de sa réflexion d'enregistrement. La présentation commune A-20 et les comportements d'autorité vérifiés auparavant sont préservés.
Total 109/109 sur dix fichiers, aucun ignoré. Analyse ciblée des trois fichiers Dart sans anomalie ; format canonique 715 fichiers, zéro changement ; verrou inchangé.

## Limites et suivi

A-21 : la distinction de représentation publique depuis En cours est corrigée techniquement. Le parcours dédié de partage/réutilisation de la démarche privée, le partage physique depuis Samsung, l'ouverture par destinataire réellement autorisé, révocation et interaction avec plusieurs comptes ne sont pas recertifiés par ce correctif. Aucun nouveau test d'autorité serveur n'est revendiqué. Pas de généralisation à des domaines différents du contrat existant.

Candidat détaché, dépendant de [62a7baa](https://github.com/TraditionLearningCommunity/makolo/commit/62a7baa13ac15aac3cfdabde209739cba62d1475) ; aucun changement de branche, de données réelles ou de déploiement.
