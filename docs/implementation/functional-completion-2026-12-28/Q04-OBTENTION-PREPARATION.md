# Q04 — Préparer et commencer une Obtention sans intelligence

Base locale `ba6ad577803e481878fea1d2ae5f4600af4adacd`, après palier 05.
Contrats existants : `docs/architecture/obtention.md`, Requirements,
Readiness, Preparation et Découvrir N2. Aucun changement de Mayele,
Molongo, Observateur, Mark ni de politique Collective.

## Écart vérifié

La verticale Obtention avait déjà des configurations publiées et
versionnées, Targets, Modes, RequirementDefinitions, JourneyPlanTemplate,
Assessments et opérations propriétaire. L'API détail exposait ses
conditions, mais les deux interfaces de choix (Web et Flutter) ne les
montraient pas avant la création. Découvrir N2 présentait les ressources
publiques admises sans les conditions de la même proposition. Le Web
démarrait une nouvelle Journey à chaque POST et n'appliquait pas le contrôle
Group de l'API native. Les formulaires ne renvoyaient pas la version des
conditions qu'ils venaient de présenter.

## Raccordement

- Découvrir N2 reçoit le résultat attendu et les conditions du seul
  contrat Obtention publié et admis pour cette Activity, sans
  `evaluator_config`, résultat évalué, note privée ou prétendue
  éligibilité personnelle. Le sélecteur de Requirements publics est
  mutualisé avec l'API propriétaire existante. La ressource publique
  continue d'être admise et lue par Preparation ; aucune ressource
  participante ou privée n'est rendue publique.
- L'entrée Web « Préparer ma démarche » conduit après les conditions
  et les ressources au détail propriétaire exact, avec les modes,
  cibles et conditions publiés. La reprise d'une Journey Obtention
  conduit au vrai espace de démarche de cette verticale. Une Journey
  générique sans contexte Obtention n'est pas une telle démarche :
  ses identifiants sont refusés dans les profondeurs owner.
- Flutter présente ces conditions en N2 ; le geste principal owner
  existant est placé après les conditions et ressources affichées.
  Il n'est disponible ni en détail périmé/non vérifié ni en contexte
  collectif. Le choix de mode relit le propriétaire, en contexte
  Profile authentifié lorsque pertinent ; il présente cibles,
  conditions et résultat, puis confirme le mode et la version.
  Une démarche associée à une autre Occurrence n'est pas reprise
  à la place de celle demandée sans Occurrence.
- Les deux entrées POST Web/API passent par le même service owner,
  sérialisé sur l'Obtention. Il vérifie l'admission actuelle (public/
  unlisted, publiée, Group éligible), l'Occurrence exacte si applicable,
  et reprend la Journey personnelle non terminale selon le contrat
  de répétition préexistant (même mode, même Occurrence). Une nouvelle
  Journey ne peut être créée depuis une révision explicitement
  périmée. Les clients actuels envoient la version ; le paramètre
  demeure facultatif pour compatibilité avec les anciens consommateurs
  API. Une reprise idempotente ne réépingle pas les anciennes
  conditions. Les deux profondeurs publiques sont non cacheables.
- L'utilisateur confirme réellement, et les services existants
  matérialisent les Requirements et Steps sous la version pinnée.
  Lire un guide n'est pas satisfaire une condition. Découvrir ne
  crée pas de Journey par consultation. Aucune mutation collective
  n'a été introduite (lecture publique seulement du Space).

## Vérifications effectivement réalisées

- Django : **19/19** méthodes (les deux nouvelles et les 17
  historiques de la verticale), SQLite synthétique locale, schéma
  déjà migré et catalogue permissions conservé. Première exécution :
  seules les deux nouvelles fixtures étaient invalides (mauvais
  statut d'Occurrence puis profil public absent / collision nom
  de méthode) ; corrections de fixtures avec véritables contrats,
  aucune permission affaiblie. Cas validés : N2 public, lecture
  réelle Preparation, condition/Step materialisés, état initial
  unassessed, reprise Web et API sans seconde Journey, autre
  bénéficiaire et Journey générique refusés, collectif sans CTA,
  changement de version refusé, nouveau Group gate donnant 404
  sur N2 et owner Web/API sans nouvelle Journey.
  Labels : `discovery.api.test_obtention_preparation obtention.tests`.
- Playwright Chromium headless 390×840 réel, réseau navigateur
  limité à localhost, données synthétiques. Consultation invitée
  de la condition et ouverture du texte public, aucune ressource
  privée, accès owner et demande de connexion. Après connexion,
  clic Préparer → mode Réception/attribution → Journey owner avec
  version 1 et condition, clic Commencer → Marquer comme terminé.
  La Step est effectivement persistée completed en base, pas
  seulement un rendu. Les deux premiers essais navigateur ont buté
  sur des sélecteurs de recette (libellé réel du mode et deux
  occurrences du titre Step/Readiness) et le manifeste static absent ;
  collectstatic et sélecteurs précis, relance réussie.
- Flutter **3/3** tests nouveaux exécutés, SDK 3.47.3, Dart 3.13.3,
  dépendances offline : lecture de conditions uniquement sur
  l'Activity exacte, vraie pression de l'action N2 après les
  conditions, absence de CTA non vérifié/Space, choix du mode
  et contrat propriétaire, rejet du versionnement périmé, relire
  les nouvelles conditions, puis navigation vers la vraie identité
  de Journey retournée ; occurrence étrangère non reprise.
  **7/7** tests N2 historiques également réussis dans
  `test/discovery_n2_depth_test.dart` lors de la première suite
  ciblée. Test Widget avec transport simulé, pas d'exécution Android.
- `git diff --check` et format canonique Flutter `write` + `check`.
  Aucun nouveau modèle/migration. Pas de validation spécifique
  PostgreSQL concurrente dans ce lot, pas de recette mobile
  physique, pas de nouvelle capacité métier IA, aucun déploiement.

## Limite du lot

Ce lot raccorde uniquement le commencement et la reprise vériﬁables
du parcours Obtention. Il ne prétend pas couvrir toutes les actions
verticales dans la profondeur Journey Flutter, tous les archétypes,
ou un mandat de bénéficiaire collectif qui n'est pas établi par
le propriétaire. Aucun paiement, compte ou donnée réelle modifié.
