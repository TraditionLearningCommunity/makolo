# En cours Web — requalification des trois contrôles N1

Base `95f0eda61f974397c3c910afb2bbdff771e9be5e`. Contrats En cours, Discovery conservation personnelle et Sharing des possibilités publiques.

## Résultats

- Les trois assertions historiques échouaient déjà avant le chantier : elles supposaient un libellé de continuation invariant et des placeholders Enregistrer/Partager pour des démarches privées. La projection actuelle porte le libellé propriétaire; les fixtures positives lui fournissent désormais cette propriété et vérifient sa restitution exacte avec le lien. Une démarche privée n'expose aucun faux geste, ni action ou placeholder désactivé.
- La possibilité partageable n'est pas la continuité personnelle. Les gestes Web sont admis uniquement pour la famille Discovery supportée, l'identité UUID exacte, l'état/capacité correspondant et les URLs propriétaire exactes. Une URL modifiée ou étrangère est refusée. Les propriétaires réautorisent indépendamment chaque requête.
- Le JS En cours attendait un champ `projection` racine alors que Discovery répond par `meta.projection` et `data.item`. L'écriture pouvait réussir en base et être déclarée non confirmée à tort. Maintenant, seuls l'enveloppe, l'identité familiale et ressource, et l'état `saved/not_saved` réellement retournés peuvent actualiser les gestes correspondants. Aucun état n'est déduit par inversion locale.
- Le menu de partage pouvait transmettre en secours un titre/résumé de continuité privée si le résumé public était vide. Les attributs de secours privés sont supprimés; la réponse du propriétaire Sharing fournit le titre/texte/lien publics. Le résumé personnel reste lisible seulement à son utilisateur dans En cours.
- Le rendu visuel montrait les variantes compact et expanded simultanément : une règle tardive `display:flex` annulait la règle de masquage. Les sélecteurs existants sont rendus suffisamment spécifiques pour montrer exactement une variante par continuité à chaque seuil. Aucune nouvelle composition ni révision esthétique générale.

## Preuves

- 12/12 Django : sept tests Now/En cours N1 (dont les trois repris), nouveau test intégré de la projection réelle et refus privé/stale, quatre tests API Sharing existants. La campagne complémentaire Stage07 a rencontré un défaut de fixture `OpportunityRevision.timezone` obligatoire, reproduit à l'identique sur la base; cette suite hors périmètre n'est pas modifiée.
- Chromium local réel : 390, 768, 1440 px, deux continuations synthétiques (publique/privée), une seule variante visible pour chacune. À 390 px, PUT puis DELETE Discovery effectifs et état UI/persistance concordants; absence de gestes sur la démarche privée; POST Sharing véritable vers le propriétaire public, données retournées et transmises au relais système limitées au contenu public. Le partage natif du système est simulé pour **ne rien transmettre réellement** à un tiers. Capture examinée.
- Pas de modifications Flutter, migrations, données réelles, déploiement ni intelligence.
