# CONV-24 — Envoi média accessible sous clavier

La deuxième recette Samsung signalait le bouton Envoyer partiellement coupé dans la légende. Le composant partagé ConversationMediaSheet, déjà utilisé par trois points d'entrée, plaçait les deux actions à la fin de l'unique liste scrollable, au-dessous de l'aperçu et des choix. Ce lot conserve la capture, la légende facultative, le Point ou audience owner, et la logique d'envoi/reprise existants. Dans un viewport ordinaire, le contenu peut défiler tandis que les actions restent au-dessus du clavier; les actions s'enroulent à police large et, si l'espace disponible devient trop faible, elles reviennent dans un seul scroll sans concurrence entre deux zones. Aucune action n'est envoyée automatiquement.

Deux tests widgets préparés avec aperçu/choix et clavier simulé, 360×800 à texte 1,5, paysage 640×360 à texte 2: action atteignable, tap réel sur mock callback, conservation de la légende, absence de débordement. Aucun accès au microphone, média ni service réel. Runtime, format/analyse et recette Samsung non exécutés par l'agent.

## Qualification exécutée le 1er janvier 2027

Source convergente `ab4a171f305a6d596a6e40ad1242e4779cb24d9a`, arbre `b469d7153df18f835b8e16295009e78df0f027a1`. Flutter trois fichiers formatés, analyse sans problème. 59/59 tests quatre suites : conversation_media_sheet_layout, conversation_lot7_media_cleanup, conversation_c5_mature, conversation_mature_repository. Journal SHA256 `df608f1498de6889ef235c0b3b5496debecbb619b36d3eb8ede6c651cd1c50c6`. Les deux nouveaux témoins widget vérifient action accessible au-dessus du clavier en 360×800 et texte agrandi, repli scroll paysage 640×360/insets et retour au texte. Aucun envoi réel, aucune recette physique Samsung, aucune régression owner observée dans les suites ciblées.

L'anomalie de clavier est techniquement traitée et attend la recette physique. Le registre 2 CONV-22–59 est une observation d'ensemble : les autres libellés, densité et parcours ne sont pas clos par cette correction.
