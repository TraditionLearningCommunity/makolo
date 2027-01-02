# Nous — sélection explicite de collaborateur pour la propriété

Base exacte `45f1e47276f80e1281f99ca662ac45237e5d91ea`. Registre 02 SP-GOV-13 (sélecteur rudimentaire sans recherche), lié SP-GOV-01/02/03/11/12. La matrice historique décrit correctement le problème initial; le HEAD dispose déjà de `SpaceOwnershipFlow` et de deux commandes distinctes. Elles sont préservées. La liste propriétaire peut comporter de nombreux collaborateurs; l'ancien DropdownButtonFormField les présentait sans recherche, et le nom seul ne distingue pas toujours les profils.

## Intervention bornée

- Même dialogue de propriété, deux effets distincts, même route owner et même préflight. Remplacement du dropdown par liste à construction paresseuse, recherche locale sans nouvel appel ni nouveau plafond. Filtrage insensible à la casse sur le nom et la référence exacte déjà reçue.
- Aucun choix initial, aucun choix automatique après recherche. Une sélection devenue invisible par filtrage est annulée; la confirmation reste désactivée jusqu'à sélection explicite. Le nom et la qualité de propriétaire déjà projetée sont visibles; en cas d'homonymie, la référence exacte du profil déjà présente dans les options owner permet de distinguer les entrées et reste visible dans le choix. Aucune photo, e-mail, numéro, username ou donnée privée additionnelle n'est projetée; si cette référence ne suffit pas à l'utilisateur pour reconnaître une personne, ne pas confirmer.
- L'utilisateur peut annuler même après sélection. La confirmation transmet le candidat original (adhésion et profil exacts), sans remapper par nom ou index. Contrôle propriétaire avant dispatch, session, contexte, relecture, refus d'auto-renonciation et acquits liés à la conservation des mandats sont inchangés. Aucun droit fabriqué, aucun nouveau composant métier ni accès à une liste de membres plus large. Le dialogue est spécifique à cette décision sensible, partagé par addition et transmission; pas de duplication du flux dans Profile, où cette autorité collective n'existe pas.

## Qualification

Flutter 3.47.3 / Dart 3.13.3, dépendances verrouillées existantes, sans pub get. Sources générées reprises du banc qualifié précédent : entrées locales et DTO, pubspec et lock identiques au parent. **42/42 PASS**, zéro échec, sur `space_ownership_flow_test.dart space_us_authority_facts_test.dart space_us_surface_test.dart`. Format des trois fichiers Dart conforme; journal SHA256 c3e7b02330fceb52482322d77dd4786ea8fbdb7c288812eb0aeb539d760649ba.

Le parcours normal Nous → propriété utilise une projection locale et les options owner synthétiques (62 candidats), vérifie distinction des deux effets, refus d'afficher le copropriétaire dans l'ajout, recherche sans requête additionnelle, choix puis annulation sans mutation, recherche du copropriétaire en transmission et POST exact. Le second scénario construit 80 candidats de noms dont deux identiques, choisit la deuxième identité puis filtre vers la première sans transfert automatique de sélection, confirme uniquement l'identité explicitement choisie, et annule une nouvelle tentative sans choix. Les tests historiques conservent les refus autre Space/soi, session remplacée, changement de candidat à la relecture, changement de contexte, reçu inattendu sans rejeu et les cas de révocation/visibilité de Nous.

SP-GOV-13 corrigée techniquement dans le périmètre du dialogue natif, en attente de recette physique (notamment sur petit écran avec clavier, thèmes, et homonymes réels). Les autres identifiants liés conservent leurs réserves de réception. Aucun test serveur supplémentaire, aucune recette Samsung, mutation réelle, migration, ref ou déploiement.

Analyseur Flutter ciblé final : trois fichiers, aucune anomalie.
