# P44 — Préserver une restriction d'audience lors d'une édition de promotion

Base P42 `4144bf6e520f54599a519367645bc94f43db9cfa`, Q05/R05. La fiche Web bénéficiaire collective de Journey mentionnée comme réserve Q03 est déjà présente et raccordée (route canonique et tests Mark). Aucun doublon créé.

## Défaut démontré
L'interface Promotions autorise le gestionnaire à choisir explicitement une Audience réservée ou à laisser le champ vide pour une promotion publique. En édition, le formulaire protège déjà l'Activity canonique lorsqu'un ancien formulaire omet ce champ. Mais l'omission de la clé `audience` produisait `None` et effaçait silencieusement l'Audience au moment de `set_promotion_targeting`.

Reproduction effective, exacts blobs P42 forms/views/services/canonical_services/tests comparés à GitHub : sur base synthétique SQLite entièrement migrée, acteur autorisé crée une promotion restreinte, non-membre du groupe refusé par le calcul propriétaire de remise. POST Web d'une description modifiée omettant `audience` → HTTP 302 et description enregistrée, puis le même outsider obtient la cotation sans erreur : test rouge `ValidationError not raised` (baseline.log, 1 échec, 2,085 s). Ni paiement ni commande réels.

## Correction minimale
Dans `PromotionForm._save_m2m`, préserver l'Audience actuellement détenue par le propriétaire `PromotionTargeting` seulement si la clé `audience` manque. Lecture du dernier état sous la transaction et le verrou Promotion existants de PromotionEditView, pas une copie pré-verrou du formulaire. Une valeur vide explicitement soumise par l'acteur autorisé conserve la sémantique actuelle « public ». Les champs invalides, droits d'édition et le propriétaire du calcul restent inchangés. Aucun modèle, migration, endpoint, nouvelle politique ni IA. L'historique de remises existant est intact.

## Preuve
11/11 méthodes TestCase réellement réussies (4,197 s) sur copie synthétique indépendante, MigrationExecutor zéro migration en attente : PromotionActivityHandoffTests, PromotionFormTests, CommercePromotionTests. Nouveau test vérifie édition et description persistées, refus de l'outsider malgré l'omission, cotation du membre légitime, refus HTTP 403 de modification par un tiers, élargissement uniquement après choix explicite du propriétaire et maintien de la restriction à l'Activity. Les comparateurs de quotas, prix, déductions, validation des Offers et panier restent testés. Syntaxe Python des 2 fichiers validée. Pas de test concurrent PostgreSQL nouveau ni de certification générale, aucun accès production.

Fichiers seuls : `promotions/forms.py`, `promotions/test_activity_target_handoff.py`. Rapports numériques baseline.log/corrected.log et manifeste SHA256 gelés.
