# Moi / collectifs — mutualiser le scope Space du portrait privé

Base GitHub `33142f0c88963bd06723816e3186d2b70cfaad30`. Les fichiers source concernés ont été vérifiés exacts contre les blobs GitHub (me_projection fd02f47d4ee4a526347ac3d926053398cacaae8d, console_context 6061c818b72a224b94beef5637e158fb86fc1fa9). Le banc local reprend la composition backend qualifiée précédemment; les autres modifications Flutter du SHA de base ne sont pas exécutées dans ce banc Django.

## Constat

Le portrait Moi présentait un contexte Space déjà autorisé, mais appelait `has_space_authority` pour chaque Space non public afin de déterminer s'il pouvait présenter sa description privée. Un mandat Activity seul doit permettre le contexte, jamais divulguer cette description. Le sélecteur canonique existant `_space_authority_ids` calcule précisément le même ensemble de mandats Space actifs, non révoqués, dans l'intervalle de validité et avec rôle actif. On expose ce sélecteur sans modifier sa logique, puis on le résout paresseusement une seule fois dans chaque projection. Pas de cache inter-requête/Profile, pas d'ajout de droit; une description publique ne nécessite toujours pas cette résolution. La valeur None conserve le cas superuser. La sélection des Espaces, leurs responsabilités, leurs actions et l'autorisation détaillée restent propriétaires; le console context n'a pas changé.

## Mesure et oracle

Deux, puis vingt Spaces privés, chacun avec mandat Activity accordé réellement par le service propriétaire; la moitié avec mandat Space supplémentaire. Un Space privé entièrement étranger contrôle l'exclusion. Par HTTP authentifié `personal-projections:collectives`, toutes les SQL comptées via `connection.execute_wrapper`; comparaison au sélecteur canonique historique pour chacune des identités et descriptions. Le prochain GET après expiration synthétique du premier mandat Space ne révèle plus sa description privée tout en conservant le contexte Activity. Aucun mock d'autorité, aucune modification de données réelles.

| Moteur / version | Spaces | SQL | Temps (ms) | Octets |
|---|---:|---:|---:|---:|
| SQLite référence | 2 | 21 | 1933.57 | 783 |
| SQLite référence | 20 | 39 | 151.58 | 4682 |
| SQLite candidat | 2 | 20 | 1109.45 | 783 |
| SQLite candidat | 20 | 20 | 80.91 | 4682 |
| PostgreSQL 16.2 candidat | 2 | 20 | 814.13 | 783 |
| PostgreSQL 16.2 candidat | 20 | 20 | 225.69 | 4682 |

À 20 Spaces : 39→20 requêtes, **−48,72%**, croissance supprimée sur les deux moteurs. La référence échoue seulement au budget de croissance après les contrôles d'identité/descriptions. Tailles égales et contenu vérifié contre l'oracle, pas identité binaire entre fixtures créées séparément. Temps isolés influencés par chauffe et charge; pas de SLA ni extrapolation utilisateur.

## Qualification

- SQLite candidat final : 3/3 tests PASS en 4.641 s.
- PostgreSQL 16.2 : les mêmes 3/3 PASS en 8.893 s; serveur synthétique arrêté.
- Nouveau test HTTP, portrait Z8 et distinction appartenance/autorité. Les tests existants n'ont pas été modifiés.
- Schéma courant et seeds historiques des rôles (recette décrite en 03); pas de qualification complète des migrations historiques. Aucun schéma, migration, IA, production ou appareil réel.

```text
python manage.py test core.test_me_collectives_performance \
  core.test_z8_secondary_surfaces_api.Z8SecondarySurfacesAPIContractTests.test_me_collectives_portrait_uses_only_authorized_space_identity \
  core.test_mature_personal_experience.MaturePersonalExperienceTests.test_membership_is_visible_as_collective_but_not_as_authorized_space
```

Fichiers exacts : `core/api/me_projection.py` d35ce170667946332636bf80d05c1a05975f76fa ; `organizations/console_context.py` 74e3517f5df18e9c81a04b1f6109aa75bd3a283d ; `core/test_me_collectives_performance.py` d04197eec6976f6ba7b019c369c93c09c7fe4877.
