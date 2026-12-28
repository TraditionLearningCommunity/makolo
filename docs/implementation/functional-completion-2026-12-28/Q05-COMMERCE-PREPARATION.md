# Q05 / R08 — Première préparation commerciale et continuité des responsabilités

Base applicative `398cf5aa75a6cc1cdc4fe300b439c371a30aaac8`, plus le lot local WS4/R04 `7b378c0`. Pas de relecture redondante de WS4, Relations ou Appuis.

## Écart utilisateur et références

Dans un Espace nouveau d'archétype Commerce, Métier ne proposait aucune création de départ. Les formulaires existants de création d'Offer (MT5) exigeaient déjà une Activity parente et sa permission Commerce Activity. Le formulaire Web Activity contextuel et l'API native Activity n'acceptaient que les quatre archétypes G1/G4. Ce n'est pas un défaut du moteur Commerce.

Le §33 du contrat `Makolo_UX_Space_Metier_Commerce_Contrat_Consolide_2026-10-08.md` exige une création contextuelle et précise que si une Activity doit précéder l'Offer, l'expérience doit guider cette création. Le §35 interdit d'inférer une permission depuis l'archétype. Le référentiel `authorization-boundaries.md` distingue les Mandates Space, Activity et Platform. Les MT3–MT8 fournissent déjà les formulaires, projections et profondeurs propriétaires nécessaires.

## Correction fonctionnelle

1. Le N1 Commerce Web/Flutter offre désormais une préparation commerciale si l'utilisateur possède la capability serveur `create_activity` et agit au niveau global de son Espace. L'action n'annonce pas une offre déjà créée.
2. Le formulaire Activity propriétaire est réutilisé. Dans ce contexte Commerce, le Web verrouille l'Espace, contrôle une permission directe à l'ouverture et à l'enregistrement et refuse la modification du propriétaire. L'API native réutilise le même service Activity et contrôle Espace, Mandat direct, responsabilité globale et données. L'abonnement demeure vérifié par le propriétaire Activity. Aucun nouveau modèle, migration, moteur ou contrat d'offre.
3. La création confirmée est un brouillon non publié. Les deux clients ouvrent ensuite la profondeur G3 exacte de cette Activity, et non une liste générique. Le Web propose l'entrée Équipe existante si le viewer dispose du droit de gérer l'équipe mais pas encore du Mandate Commerce Activity. La gestion existante des responsabilités autorise l'affectation explicite du rôle Activity à un membre ; la suite peut alors créer l'Offer via le vrai owner MT5.
4. La projection, l'action Web et le formulaire/API Offer avaient recours au résolveur général permettant à une autorité Platform héritée de satisfaire Commerce lorsqu'un accès Work direct existait. Ils vérifient désormais l'autorité Activity directe correspondante ; aucune permission ou rôle ajouté. Un superviseur Platform disposant uniquement d'un Mandate Space de lecture ne gagne pas une capacité d'offre dans ce contexte.
5. Sur Flutter, le manque d'autorité Activity est distingué de l'absence d'offre : aucun bouton de mutation inventé. L'attribution des Mandates Activity par le parcours mobile spécifique reste à achever ou qualifier ; l'exécution de cette attribution est établie en Web, pas sur Android.

## Vérification effectuée

- `organizations.test_space_work_mt5 organizations.test_space_work_mt3_native_create activities.tests` : **33/33** réussites sur SQLite privée, base déjà migrée, durée 19,739 s hors préparation.
- Test Web fonctionnel du premier Commerce vide : action N1, formulaire contextuel et falsification du propriétaire refusée, création persistante d'Activity brouillon, profondeur G3, absence du bouton Offer sans Mandate, entrée Équipe, attribution **explicite** par service Team, création persistante d'Offer brouillon avec prix/quantité, retour vers la profondeur.
- Test API native : réponse 201 owner/id/archétype, brouillon dans le seul Espace, refus de responsabilité falsifiée et de Platform sans mandat Space, projection Commerce sans droit et formulaire Offer refusé sous combinaison Platform/Space lecteur.
- Suite complémentaire MT2/MT3/MT4/MT6/MT7/MT5 Operations/WS3 Web : **70/70** réussites en 55,900 s, couvrant les grammaires, les profondeurs, les capacités et les opérations métier existantes des huit archétypes. Total des deux suites : **103/103** ; ce n’est pas une recette intégrale sur appareil.
- Contrôles existants G1 et Activity core conservés, y compris refus d'un Mandate Activity utilisé comme autorité de création Space et refus d'abonnement.
- Quatre fichiers Dart formatés avec le SDK Dart canonique, test widget ajouté pour quatre situations de capability/archétype/responsabilité. Dépendances Flutter non résolues dans cette copie : pas de prétention d'exécution Flutter, Android ou de validation visuelle.
- `git diff --check` réussi.

## Limites

Cette intervention ne clôt pas tous les parcours économiques ni tous les gestes des huit archétypes. Elle ferme un défaut de commencement et de continuation Commerce sans créer de droit implicite. La publication effective des offres, l'attribution mobile des responsabilités locales, les validations des paiements/Obtention et la qualification sur appareil restent distinctes. Aucun paiement réel, migration nouvelle, déploiement ni IA.
