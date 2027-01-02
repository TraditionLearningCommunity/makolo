# Q04 — Financement : comprendre les conditions et poursuivre vers l'obligation

Base locale `80346fbfec88561a7694ff0b6be754bc49345314`, après palier 06.
Contrats : `docs/architecture/funding.md`, `payments.md`,
Preparation, Découvrir N2 et propriétaire Finance/Payment. Aucun
mécanisme avancé d'intelligence ou nouveau fournisseur.

## Écarts constatés et interventions

1. Les limites de contribution et la fenêtre du Funding existaient
   dans le propriétaire. Découvrir N2 ne présentait pas les limites
   avec les ressources disponibles. La projection N2 les reprend
   désormais directement du Funding admis : devise, minimum,
   maximum, dates si renseignées. Pas de score, éligibilité inventée
   ni nouvel état de financement. Les ressources gardent les
   permissions et le lecteur Preparation existants. Le geste
   Contribuer en N2 suit la consultation des conditions et ressources
   et rejoint l'entrée propriétaire existante. Aucun CTA collectif.
2. Le détail Web direct ne contrôlait ni la visibilité actuelle
   du propriétaire ni les Group gates déjà appliqués par Discovery
   et l'API. Le détail et le POST Web réutilisent maintenant
   le filtre owner public et la même éligibilité de Groupe.
   Le service de contribution revalide également ce Groupe
   avant création. Le détail Web d'une collecte publique fermée
   peut encore être consulté sans nouvelle contribution, comme
   auparavant. La sélection Discovery et l'entrée native
   de contribution restent bornées à la fenêtre ouverte.
3. L'API public detail et le choix Flutter restituent les conditions
   et la progression réellement déterminées par le propriétaire,
   dont porteur, fenêtre et reste/dépassement lorsqu'établis.
   Une donnée absente n'est pas un montant zéro. Le Profile
   authentifié relit cette entrée avec son authentification,
   plutôt que comme visiteur anonyme (important pour les Group gates).
   Les clients Web et Flutter transmettent la devise qu'ils ont
   confirmée. Le propriétaire vérifie cette devise sous verrou
   avant création de l'obligation ; les montants restent validés
   par les limites actuelles. Le paramètre demeure facultatif
   pour les clients historiques. La devise ne peut plus changer
   après la première contribution auditée, via service métier
   et validation du modèle : aucune conversion implicite, aucun
   mélange de quantités monétaires. Pas d'audit des anciennes
   données réelles ni de correction rétroactive.
4. Flutter conserve l'intention (référence, montant et devise)
   en cas d'incertitude. La récupération exige la référence
   personnelle et une réponse cohérente avec Funding et montant
   (et devise, si enregistrée). Un refus 400 et une absence
   explicitement confirmée par l'owner permettent de relire
   les nouvelles conditions et de corriger le montant ; un
   transport interrompu ne vaut pas absence de contribution.
   Une réponse d'une autre collecte ne peut ouvrir son obligation.
5. La recette Chromium a reproduit un défaut bloquant au-delà
   de la redirection : l'obligation Funding est **sans Journey**,
   et le template Payment tentait systématiquement de résoudre
   `participant-journey-detail(None)`, HTTP 500. Le retour est
   maintenant le Funding exact associé à l'obligation du payer,
   à condition que ce Funding reste visible pour lui, sinon
   En cours. La route Journey existante est préservée lorsqu'elle
   existe. Aucun fournisseur n'est inventé : si l'acteur ne
   peut engager le paiement ou si aucun provider n'est configuré,
   le bouton n'est pas proposé. La création d'une obligation
   reste distincte de l'acte de paiement.

## Vérifications effectives

- **26/26 Django** (3 nouvelles méthodes + 18 historiques
  Funding et 5 Payment), base de test SQLite synthétique
  isolée, schéma migré réutilisé. Conditions N2, ressource
  publique lue par son propriétaire, absence de ressource
  privée, collectif lecture seule, redirection exacte
  vers Funding, GET Payment owner sans Journey corrigé,
  10 USD avec payeur/porteur exacts, obligation unique pending,
  zéro Payment sur ce scénario, progression toujours zéro
  avant règlement, répétition API même obligation, autre
  bénéficiaire refusé. Ancienne devise refusée Web/API
  après modification, nouvelle devise explicitement
  confirmée acceptée, modification ultérieure bloquée.
  Groupe suspendu et retrait de publicité du porteur
  refusés en Web/API et service owner. GET Payment avec
  et sans provider de test, sans soumettre le formulaire.
  Labels :
  `discovery.api.test_funding_preparation funding.tests funding.test_views funding.test_discovery funding.test_z15_api payments.test_task33_obligations`.
  Les scénarios historiques Payment comportent des
  paiements sandbox simulés, aucun acte réel ou fournisseur
  externe n'a été appelé.
- **Playwright Chromium headless réel**, 390×840,
  données exclusivement synthétiques, réseau filtré
  localhost, staticfiles collectés. Visiteur N2 lit limites
  et ressource publique, suit Contribuer jusqu'au propriétaire,
  authentification du Profile de recette, saisie de 10.00 USD
  puis confirmation de la contribution. Première fois : HTTP
  302 vers Payment puis 500 propriétaire non-Journey,
  démonstration du défaut. Dernière exécution : HTTP 200 sur
  `/payments/obligation/<id>/new/`, titre attendu, retour
  Funding exact, obligation réelle persistée en attente.
  Le provider sandbox local était configuré, formulaire
  visible mais jamais soumis ; le scénario Django sans
  provider atteste l'absence d'action. Aucun Payment créé
  par ce parcours. Deuxième essai intermédiaire avait une
  assertion de recette inadaptée au sandbox activé ; l'assertion
  finale vérifie le provider réellement disponible.
- **Flutter 3/3 nouveaux tests** : rendu N2, pression
  owner après les conditions, refus action périmée/collective ;
  lecture authentifiée, devise envoyée, refus de devise
  devenue obsolète et absence owner confirmée, relire puis
  confirmer réellement, navigation vers obligation exacte
  (transport simulé) ; réponse/reprise d'une collecte
  étrangère refusée, aucun montant zéro inventé.
  **3/3 historiques Obtention** réussis dans la suite ciblée
  antérieure (6/6 ensemble). Format canonique 677 fichiers,
  contrôle zéro changement. Pas de validation Android
  physique ni d'essai PostgreSQL concurrent spécifique.
- Aucun modèle nouveau, migration, nouvelle permission,
  déploiement, appel financier réel ou changement des
  modèles/intégrations IA.

La qualification couvre la préparation et le raccordement
au propriétaire de l'obligation. Elle ne certifie pas un
provider financier en production, ni le règlement d'une
obligation sur une plateforme réelle. Le rapprochement de
données historiques de devises, si nécessaire, reste une
qualification distincte ; ne pas déduire l'absence d'un
écart historique du nouveau garde de création/mise à jour.
