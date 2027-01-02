# F09/F23 — Continuité complète de la recherche du doublon

Base de travail `80a448d1cdd0316c1e06759bfa7f6f2eb093d94d`.

## Constat et contrat

§213.6 prévoit le rapprochement et la fusion des opportunités ; §213.7 exige les destinations de travail réelles et une navigation intelligible. Le dossier de fusion Platform limitait sa liste de candidats à `[:100]`, sans suite explicite ; de plus, le filtre recherchait le seul titre publié, alors que la curation peut préparer des révisions non publiées. Le parcours normal ne permettait donc pas de retrouver un doublon plus ancien ou certains dossiers préparés, bien que le service propriétaire puisse déjà les traiter.

## Réalisation

Le registre principal de curation et la recherche du doublon partagent désormais le même constructeur de requête : titre/organisme (courant ou révisions enregistrées), déduplication des correspondances et titre de la dernière révision. La recherche du doublon accepte aussi la référence UUID canonique exacte. L'autorité de la vue et les exclusions préexistantes restent inchangées (le survivant lui-même et les dossiers déjà fusionnés ne sont pas candidats). Le registre affiche 25 candidats par page, ordre déterministe date de modification puis référence, liens de continuation conservant le filtre courant. Les libellés distinguent l'absence de publication, la dernière révision enregistrée, l'état et la référence exacte. Aucun modèle, état ou règle de fusion introduit.

Le formulaire existant conserve le couple référence/version de la cible, la version du survivant, la confirmation et le motif. Une modification intermédiaire ou une autorité révoquée demeure refusée ; le service owner et l'audit transactionnel sont inchangés. Rien n'est fusionné automatiquement à la recherche, à la pagination ou à la sélection. Le déplacement des sauvegardes, l'historique et l'événement de domaine demeurent au propriétaire. Pas de manipulation de données privées ou réelles, de nouvelle politique ou de fusion effective hors recette synthétique.

## Preuves

Sur l'environnement cloud redémarré, le checkout et la venv antérieurs sont indisponibles, Python 3.12.16 ne dispose pas de Django. Compilation Python effective des trois sources, puis contrôle réel et ciblé de la section AST du code candidat avec requête et pagination factices : 105 entrées accessibles en cinq pages (25/25/25/25/5), aucune duplication, exclusion survivant/fusionné, recherche du brouillon et de la référence exacte, références inconnues/exclues sans retour d'un autre dossier. Ce contrôle ne valide pas SQL/ORM ni le rendu Django.

Trois tests Django préparés : 105 cibles, recherche titre/organisme sur révisions préparées multiples sans doublon et référence exacte ; fusion de recette confirmée par service owner, sauvegardes dédupliquées et historique conservé sans publication ; révision intermédiaire, rejeu, acteur ordinaire et révocation. À exécuter sur le SHA intégré, avec les tests historiques :

`python manage.py test core.test_platform_curation_merge_continuation core.test_platform_web core.test_platform_curation_source_history --noinput`

PostgreSQL, navigateur et recette opérateur restent à vérifier. Cette tranche ne clôture ni F09 ni le programme Platform. Le droit de fusion et son domaine d'application ne sont pas élargis. Aucune ref déplacée, fusion main ou mise en production.
