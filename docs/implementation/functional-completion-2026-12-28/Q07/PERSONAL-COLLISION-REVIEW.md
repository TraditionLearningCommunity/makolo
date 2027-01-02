# Q07 / R13 — Préflight de conflits des déclarations personnelles

Base 3aa0e886802f80f96fbccacf1969fb6aa16f1a6f. Sous-ensemble strictement déterministe, sans intelligence, préparation I3 après I0. Il ne s'agit ni d'une fusion, ni d'un plan confirmé.

Le contrat account-identity-consolidation.md établit que les identités métier exactes permettent d'examiner une déduplication ; une ressemblance n'est pas un doublon. La primauté du compte conservé n'autorise pas de modifier implicitement une permission, une restriction ou un consentement. Les domaines restent propriétaires de leurs données.

Quatre relations déjà répertoriées comme candidates à la revue des doublons possèdent les clés suivantes :

| Relation | Clé pertinente entre comptes | Contrat / preuve dans le code |
|---|---|---|
| Discovery / ActivityBookmark | activity_id | discovery/models.py, on_delete et unicité utilisateur + activité ; discovery/api/composition.py:set_saved_state utilise get_or_create pour une activité déjà accessible ; z3-discovery-projection-audit.md |
| Opportunities / OpportunitySave | opportunity_id exact enregistré | opportunities/models.py, unicité Profile + Opportunity ; opportunities/services.py:save_opportunity utilise canonical_opportunity et get_or_create ; service de fusion des opportunités distinct de celui des comptes |
| Topics / ProfileInterest | topic_id | topics/models.py et topics/services.py:replace_profile_interests préserve la visibilité des déclarations existantes |
| Topics / ProfileOpenTo | kind + topic_id, y compris NULL | topics/models.py et topics/services.py:replace_profile_open_to ; profile-relevance-action-network.md et profile-passport-visibility : consentement volontaire à la sollicitation, visibilité et recherche explicites |

Le préflight produit désormais, après consentements indépendants courants de tous les comptes :

1. Pour chaque relation, uniquement les groupes de clés exactes touchés par une source. Les favoris Activity, Service et Funding partagent la même activité là où le modèle est canonique ; aucun rapprochement entre territoires différents ni transformation de Bookmark en Interest/Watch/Journey.
2. Les références internes de lignes appartenant aux participants concernés. Aucun titre, texte, document, coordonnées, payload arbitraire ni nom de compte. Le résultat inclut les seuls booléens explicites de déclaration qui permettent de constater une divergence de visibilité/activité/recherche. L'accès au contenu sous-jacent n'est pas établi par le diagnostic.
3. Les cas source seule, mêmes clés entre sources, clé déjà présente chez la cible, divergence de visibilité/consentement ou plusieurs lignes d'un même compte pour une clé. Ce dernier cas inclut l'anomalie possible avec topic NULL dans ProfileOpenTo : une contrainte UNIQUE ordinaire n'assimile pas tous les NULL. Une réécriture aveugle risquerait de fusionner deux préférences contradictoires.
4. Dans tous les cas, décision propriétaire obligatoire. Le mandat n'autorise aucune suppression, replanification de droits ni ouverture de contenu privé. Une clé identique n'est pas une preuve de disponibilité actuelle ni de compatibilité du reste des références. OpportunitySave n'est pas normalisé par approximation si une ancienne Opportunity est fusionnée, la résolution owner reste nécessaire.
5. Si plus de 256 lignes des sources, ou 256 cibles déjà associées aux clés examinées dans une relation, le résultat est explicitement incomplet, sans liste partielle présentée comme exhaustive. La borne est un garde-fou local de coût, non une limite métier du nombre légitime de favoris ou d'intérêts.

Le résultat interne v3 est intégré à build_merge_preflight et à son empreinte d'inventaire. L'empreinte change notamment quand une préférence examinée change sans changement du nombre de lignes ; elle ne lie ni l'ensemble des données, ni les contenus, ni une décision finale et ne constitue pas une confirmation. Aucun nouvel endpoint n'expose ce résultat, la préparation Web et Flutter reste inchangée. L'inventaire et le diagnostic ne permettent pas à un utilisateur de consulter les favoris ou les déclarations d'un autre compte. Le préflight reste bloqué avant consentements courants.

## Décisions restantes

Même dans ce sous-ensemble, le contrat ne définit pas la conservation exacte des anciennes références de lignes, la compatibilité d'un ancien favori et les contrôles de visibilité et de lifecycle nécessaires après regroupement, le choix de déclaration quand public/privé, actif/inactif, sollicitation/recherche sont contradictoires, ou l'arbitrage entre plusieurs sources sans cible déclarée. Une clé déjà présente chez la cible ne signifie pas que la ligne source peut être supprimée (historique, index, liens externes, autres dispositifs). Ces traitements nécessitent la validation du propriétaire, une continuité définie et la confirmation finale par objet. Aucune politique nouvelle ni mutation n'est introduite. Les autres relations de l'inventaire, notamment obligations financières, mandats, accès, preuves, données privées, restent protégées par les blocages existants. Aucun adaptateur de transfert économique ou d'autorité n'est implémenté.

## Reproduction

    python manage.py test accounts.test_account_merge_preflight accounts.test_account_merge_preparation

Utiliser une base de test isolée seulement.

### Disposition individuelle provisoire (30/12/2026)

Le complément de direction est repris dans [PARTIAL-OWNER-PLAN.md](PARTIAL-OWNER-PLAN.md#30-décembre-2026--préparation-dune-disposition-individuelle-topics). Il introduit une proposition de disposition propre au titulaire du compte source pour un centre d'intérêt non public, sans résoudre la collision du compte cible ni modifier les déclarations Topics. Les choix ne sont pas des permissions.
