# Palier 20 — navigation personnelle et clavier du shell

Parent P19 8dcd7072fe9d1310aa6ed55597f5a4504625fbd8. Deux échecs P16 reproduits : ancien lien Conversations en en-tête remplacé par Discussions global (contrat 12 novembre), et libellé « Ce qui continue » remplacé par En cours. Les assertions consomment la navigation réellement définie, notamment la carte de continuité Inscription communautaire E2E et le vrai accès puis Moi.

Deux anomalies runtime révélées par les contrôles clavier renforcés :
- Escape depuis la saisie dans le panneau Discussions ne fermait pas l'interface ; le contrôle intermédiaire a échoué. Le même mécanisme propriétaire que le bouton de fermeture gère désormais Escape local, avec aria-expanded et restitution du focus au lancement.
- Escape fermait le menu de compte sans rendre le focus. Une première tentative de gestion inline a été rejetée par CSP Alpine ; elle n'est pas conservée. Le menu compte réutilise le contrôleur ActionMenu commun, prévu par interaction-grammar/04, sans nouvelle dépendance, assouplissement CSP, logique d'autorisation ou modification des actions de compte et déconnexion.

Exécution : 2/2 échecs P16 reproduits et deux défauts runtime séparément démontrés ; version finale exacte 4/4 Chromium (21,3 s). SkipLink Enter, Tab/Shift+Tab, Discussions Enter/Escape et focus, menu compte Enter/ArrowDown/Escape et focus, navigation Compte/Paramètres, vrai parcours En cours→Moi, mobile 320–767 puis 768, menu tactile et absence de débordement. Fixture de contrôle console/pageerror/CSP inchangée, aucun défaut de ces portes dans les quatre scénarios réussis. Node syntaxe et diff-check. [Compteurs](preuves/palier-20/compteurs.txt).

Pas de changement Django, Flutter, IA, données réelles, main ou déploiement. Firefox, appareil, axe complet du shell et CI intégrale restent distincts.
