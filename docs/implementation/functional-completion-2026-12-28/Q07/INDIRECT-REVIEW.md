# Q07 / R13 — Qualification complémentaire des références indirectes

Base examinée : 398cf5aa75a6cc1cdc4fe300b439c371a30aaac8 ; PR #522. Objet : ne pas confondre un champ JSON inventorié, une catégorie de traitement candidate et une référence effectivement fermée. Aucun transfert, aucune migration, aucune modification des données d'exploitation.

## Résultat du contrôle installé

Le registre Django de la base contient toujours 370 modèles et les 316 relations directes du premier lot ; aucune révision des catégories directes n'a été nécessaire. Les 97 champs indirects précédents existent toujours et sont des JSONField. Le registre [actualisé](INDIRECT-REFERENCES.csv) indique la déclaration de chaque champ, le propriétaire, l'orientation conservatoire, la décision attendue de l'owner et, pour les cas contrôlés en profondeur, les chemins consommateurs et leurs conséquences. Il ne contient aucune valeur issue d'un compte. Les 17 champs des bibliothèques d'intelligence existantes sont conservés, sans traitement.

| Orientation | Champs | Conséquence avant activation d'une fusion |
|---|---:|---|
| Snapshots scellés | 2 | Aucun changement des faits émis ou des empreintes ; autorisation de divulgation réévaluée indépendamment |
| Historique, preuve, audit et conséquences | 28 | Préserver provenance et valeurs déjà constatées ; distinguer état courant, fait historique et mécanisme de présentation |
| Configuration et règles actives | 21 | Identifier références typées, propriétaire et portée ; aucune extension des autorisations ni rejeu |
| Contenu privé | 10 | Déterminer portée de partage, références et droits de consultation ; ne pas inspecter/copier le contenu systématiquement |
| Objet du domaine | 7 | Traiter au propriétaire de l'objet ; ne pas assimiler contenu, sujet et contrôleur |
| Sécurité technique | 5 | Pas de copie de métadonnées d'authentification ou de sessions ; politique de révocation/continuité explicite |
| Droits et économie | 3 | Aucun transfert de destination, allocation, paiement ou droit |
| Préférences et identité | 2 | Choix des seules valeurs personnelles compatibles ; séparer les références historiques, privés et authentification |
| Événements et notifications | 2 | Distinguer faits confirmés, en attente ou distribués ; pas de migration des identifiants ni de replay |
| Intelligence volontairement reportée | 17 | Conserver le stockage, pas d'intégration ; sécurité résiduelle avant fusion réelle |
| **Total** | **97** | **97 orientés, 0 référence attestée fermée pour l'exécution** |

Le symbole « historique » est une règle de conservation dans une future fusion, pas une affirmation que la table est immuable lors de son cycle métier ordinaire. Par exemple l'état de l'évaluation d'un abonnement peut évoluer sous son service normal. Les snapshots de commande et de passeport ont, en revanche, des gardes explicites contre la réécriture historique dans leurs modèles.

## Cas où une décision owner est indispensable

- **Identité/Accounts + Sharing.** Le payload du passeport est contrôlé par l'empreinte et l'identité enregistrée à l'émission. Les représentations de l'identité courante ne doivent donc pas remplacer la pièce émise. Maintenir le compte source comme référence historique sans permettre une connexion et sans élargir les lecteurs demande la politique de canonicalisation, de préservation/publication des identifiants et de révocation. La durée de protection des usernames, les collisions et les chemins d'inscription ne sont pas tranchés par ce lot. Aucune règle de réutilisation n'est introduite.
- **Données économiques.** Le snapshot financier d'une commande alimente l'allocation ; le remboursement référence la ligne et le montant. Une copie ou un remplacement par UUID peut modifier l'attribution, le règlement, l'audit ou le bénéficiaire. Une destination appartient à un seul Profile ou Space. Le paiement, l'obligation, le ledger, le solde de fidélité et la couverture ne deviennent pas la propriété du compte conservé par simple consentement Accounts. Les propriétaires doivent définir les cas non transférables, les continuités éventuelles, la préservation des dettes/droits et le traitement des conflits avant d'autoriser une mutation.
- **Règles et événements.** DomainEventOutbox.payload véhicule notamment des sujets causaux ; Recognition utilise des identifiants de bénéficiaire/initiateur et de contributeurs explicites. Changer ces valeurs peut falsifier la provenance et créer de nouvelles attributions. Ne pas repasser un événement dans les consommateurs parce qu'un compte a changé. Il faut un protocole d'événement de consolidation distinct et une règle sur les événements anciens/pendants. L'automatisation ne doit jamais hériter implicitement des capacités d'un compte disparu.
- **Contenu, CRM et contexte.** Le filtre CRM est contextuel à l'organisation et utilise des champs personnalisés ; la réponse de conversation est liée à l'acteur ou au Space et soumise à des contraintes d'unicité. Mark accepte un contexte validé selected.kind/id/family, parfois une responsabilité : le sens d'un identifiant ne se déduit pas de sa forme UUID. Une URL, une réponse, un token ou une valeur de formulaire n'est pas une permission. Les propriétaires doivent définir la résolution des conflits et les restrictions de lecture ainsi que les éventuels transferts consentis. L'accès par un tiers ne devient pas permis après fusion.
- **Sécurité et appareils.** La préparation existante ne transfère pas les sessions, secrets de fournisseurs, appareils, stores locaux ni intentions. Pour l'exécution future : définir le traitement des comptes MFA/passwordless et les invitations fiables entre appareils, le retrait des anciennes sessions/tokens, la reprise des appareils absents et le sort des brouillons privés. Le serveur doit rester seul propriétaire des nouvelles autorisations. Aucun transfert de secret ni replay local sous un autre acteur n'est implémenté.
- **Droits, fonctions, règles et évaluations.** Les paramètres d'exigence et de droits ne sont pas les droits eux-mêmes ; les types, dates, titulaires et portées restent indispensables. Il faut préserver les restrictions, révocations, validations et preuves en place. Les changements de portée ou les droits réellement reconduits requièrent des politiques propriétaires explicites. Les règles de reconnaissance, agrégation des avantages et obligations ne sont pas déduites de la simple égalité d'identifiants.
- **Intelligence.** Les 17 champs sont inventoriés seulement pour prévenir une perte de patrimoine ou une mutation indue. Leur mécanisme n'est pas à intégrer pour achever Makolo fonctionnel. Ces champs ne justifient pas une nouvelle investigation d'intelligence. Une fusion réelle n'est pas autorisée tant que la protection de toutes les références concernées n'est pas définie, quelle que soit l'origine de leurs données.

## Contrôle ajouté, conservateur et exploitable

accounts/merge_indirect_inventory.py est une table de classification **candidate** par clé complète et type de champ. Un futur champ inconnu, un type modifié ou une entrée devenue obsolète ne peut pas être considéré automatiquement qualifié. Le contrôle audit_account_merge --require-indirect-classified est indépendant du contrôle direct déjà existant. Les deux contrôles valident la couverture de leurs registres, jamais le consentement ni la sûreté d'une fusion.

Le préflight interne passe à la version 2. Il contient les catégories, les champs inconnus/obsolètes et un blocage supplémentaire si le registre indirect dérive. La fermeture propriétaire des références reste un verrou inconditionnel. Le résultat est un inventaire de schéma et de comptages directs autorisé par les consentements ; jamais un plan final, jamais une autorisation de mutation. Les contenus opaques ne sont pas lus (ni copiés dans le résultat) et ne sont pas inclus dans l'empreinte. Une modification de contenu à effectif constant ne change donc pas nécessairement l'empreinte. Cette limite empêche d'utiliser l'empreinte comme consentement final.

Il serait dangereux de construire ici un scan global par UUID, un exécuteur générique ou un transfert par défaut des champs d'une liste inverse. Un adaptateur owner de mutation n'est pas ajouté, les choix nécessaires n'étant pas définis. Même les deux snapshots scellés sont conservés sans modification : il reste à valider la continuité des références historiques et la politique de divulgation après désactivation de la source.

Le périmètre I0 des champs JSON et génériques ne garantit pas la fermeture des identifiants dans les textes, UUID non relationnels, événements externes, caches, stores mobiles, fichiers et anciennes URLs. Ces éléments restent à inventorier et qualifier en fonction des politiques propriétaires. Il n'existe aucune action d'exécution de fusion, côté Web ou Flutter. I3–I6 restent incomplets ; la préparation I2/I7 continue sans modification de ses comportements. La prochaine étape n'est pas une réécriture des 316 FK ni une fusion réelle : adopter les décisions précises ci-dessus et développer des traitements propriétaires vérifiables, le plan final et ses confirmations, avant un exécuteur transactionnel.

## Reproduction

    python manage.py audit_account_merge --require-classified --require-indirect-classified
    python manage.py audit_account_merge --format=json
    python manage.py test accounts.test_account_merge_indirect accounts.test_account_merge_preflight accounts.test_account_merge_consents accounts.test_account_merge_inventory accounts.test_account_merge_preparation

Exécuter uniquement dans une base de tests isolée. Le registre ne lit pas de lignes métier ; préflight et tests utilisent des comptes synthétiques. Aucun test de ce lot ne constitue une recette d'une fusion réelle ou une qualification PostgreSQL/Android.
