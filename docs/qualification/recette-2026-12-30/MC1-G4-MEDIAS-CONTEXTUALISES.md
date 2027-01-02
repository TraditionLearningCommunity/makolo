# MC1 — Créations / Productions : image d'une réalisation datée

Base exacte : `80a448d1cdd0316c1e06759bfa7f6f2eb093d94d`, PR #522. Lot indépendant ; aucune ref déplacée, aucun déploiement. Références : Creative UX §§25–26, 30–31, 56 ; Media UX §§4–5, 34–35 ; R08, SP-MET-14/16/19/21/23 et SP-ARCH-01 (partiels).

## Écart constaté

MT6 distingue déjà l'Activity durable de ses Occurrences. L'owner `presentations.media_management.ActivityMediaUploadView` accepte une Occurrence appartenant à l'Activity et utilise `associate_presentation_media`, `publish_presentation_media` ; `PresentationMediaUse` porte cette relation et `organizations.space_work_media.attach_space_work_recognition_media` en différencie les rendus. Mais le Studio ne transmet jamais l'Occurrence, et la profondeur ordinaire G4 d'une édition/présentation ne donne aucun geste pour associer son image. Le propriétaire peut donc déjà associer une image à la production durable, mais ne peut pas utiliser correctement l'association spécifique depuis cette interface.

## Raccordement

- Action visible dans la profondeur N2 de la vraie Occurrence Creative/Media, seulement lorsque la projection autorise la gestion et que le propriétaire ACTIVITY_MANAGE confirme ; l'action Jour J admissible conserve sa priorité.
- Mode contextualisé du Studio existant (pas de nouvelle route, aucun modèle). UUID précis, Occurrence sur la même Activity ; sélection et liste des usages de cette seule réalisation, retour au N2 G4 canonique. Pas de formulaire de configuration Activity dans ce mode ; Studio général conservé, section de médias mutualisée.
- Le même upload owner vérifie la relation avant écriture, transmet le même identifiant d'Occurrence, utilise les mêmes services et exige toujours le geste explicite de publication. Le retour conserve l'Occurrence. Retrait du même usage par le service existant, réponse contextualisée et relation exacte. Aucun nouveau droit, aucun changement de visibilité, de publication Activity/Occurrence, de média global, de livraison privée, d'Access, de Payment ou de Journey. Les règles existantes de projection/livraison publique restent inchangées. Une publication d'association ne signifie pas que ses octets sont publiquement délivrables.
- Aucune nouvelle gestion d'audio/vidéo ni feed ; aucune prétention de support média privé dans Work. Les droits sont réévalués à chaque owner GET/POST. Le retour canonique restaure l'identité de la réalisation, pas encore tous filtres/positions ou le lens sélectionné. Ce n'est pas une autorisation.

## Qualification et limites

Test préparé : `organizations.test_space_work_mt6.MT6CreativeMediaDepthTests.test_media_edition_images_have_an_exact_owner_and_normal_return`. Parcours normal N2 → Studio → upload PNG synthétique (vrai service, InMemoryStorage) → projection spécifique → lecture des octets → retrait ; autre réalisation et Activity distinctes, refus de contexte étranger/invalide, révocation du mandat sans mutation. Assertion Creative additionnelle dans le test N1/N2 existant. Tests ciblés à exécuter sur candidat intégré : `python manage.py test organizations.test_space_work_mt6` ; compléter les tests Presentation Media existants et PostgreSQL, vérifier visuellement la page et le retour. Le test ne fait pas appel à une source externe ou à des données réelles.

**État : implémenté, qualification d'exécution restante.** Environnement de travail réinitialisé, aucun checkout local Makolo ni SDK ; accès exact aux fichiers source via connecteur GitHub. Analyse syntaxique AST Python réelle du delta, vérification des blobs et comparaison détachée ; aucun test Django/PostgreSQL, navigateur ou Samsung exécuté dans ce lot. Les assertions ne sont pas des résultats. Convergence exacte, recette physique, connexion intermittente, prise en charge native et autres capacités des huit archétypes restent à qualifier. Aucun élargissement de politique ni CI contournée.
