# Journal de conception

- Périmètre : premier parcours documentaire ; pas de RAG ni de signalements.
- FastAPI, SQLite et HTML/CSS/JS natifs : simplicité, faible volume transféré.
- Une seule fiche, un rapport public ; faits structurés préparés et inspectables.
- Trois passages sont regroupés explicitement, sans les présenter comme un extrait continu.
- PDF d'origine conservé dans l'espace de travail ; corpus JSON contient les passages nécessaires et leur provenance.
- Brouillon initial préparé avec Codex. Il n'est ni validé ni publié, et ne prétend pas provenir d'un appel API reproductible.
- API facultative : prompt exact et réponse brute conservés avec le modèle déclaré.
- Chaque correction crée une version immuable ; la publication pointe vers une version relue.
- Trois notes de 2 sont exigées par précaution pour ce prototype. Les erreurs graves bloquent côté serveur.
- La numérotation des paragraphes est séparée du texte ; les années font partie du contrôle automatique : des anomalies nécessitent une justification humaine exportée. Aucun algorithme ne garantit le sens.
- Token de relecture en variable d'environnement, jamais dans Git, conservé en mémoire JS uniquement.
- Aucun compte citoyen, cookie ou collecte analytique. Les relecteurs utilisent un pseudonyme.
- Les logs du serveur sont désactivés pour les accès HTTP ; l'hébergeur peut néanmoins conserver ses propres journaux.
- SQLite convient à un prototype sur une instance, pas à plusieurs réplicas sans adaptation.
- Une modification laisse la dernière version validée en ligne ; la nouvelle attend sa propre validation.
- La génération API en ligne et les engagements de confidentialité du fournisseur doivent être vérifiés avant usage réel.

## Adaptation demandée : prototype sans clé

OPEN_PROTOTYPE=true ouvre l’atelier sans authentification. La grille de fidélité et les
blocages de publication demeurent actifs. Comptes, rôles et vérification des relecteurs
sont reportés aux perspectives du mémoire. L’aperçu Cloud reste privé à son propriétaire.

## Atelier fermé par défaut

L’ouverture sans clé devient un choix explicite (`OPEN_PROTOTYPE=true`), réservé aux essais
locaux. Sans configuration, ou avec une valeur non reconnue, l’atelier exige `REVIEW_TOKEN` ;
si cette clé manque, il reste inaccessible. Un oubli de configuration ne permet plus de publier.

## Contrôle des nombres renforcé (version 2)

- Les nombres en lettres sont lus ; rangs et pourcentages restent distincts des quantités,
  pour que « deuxième année » ne soit pas masqué par « phase 2 ».
- Chaque fait chiffré déclare les champs où il est attendu. Un nombre ailleurs est une anomalie.
- Ces emplacements sont un choix éditorial à valider par les relecteurs.
- Les versions contrôlées avec l’ancienne méthode sont recontrôlées à la lecture ; leur résultat
  initial reste enregistré et exporté.

## Interface simplifiée

- Une seule idée par écran, phrases courtes, gros boutons, dessin et mot ensemble.
- Lecture à voix haute par le navigateur, sans service ajouté. Elle dépend de l’appareil.
- Les textes longs s’ouvrent par « Lire la suite » ; aucun mot de la fiche n’est retiré.
- L’atelier garde les trois notes, les erreurs graves et les blocages côté serveur ; seule leur
  présentation change. Une réponse est annulée si le texte comparé est modifié.
- Les outils avancés (exports, faits, versions) sont regroupés dans « Plus d’options ».
- Les passages liés à chaque champ sont un choix éditorial à valider par les relecteurs.
- Cette simplicité reste à vérifier avec des personnes peu à l’aise avec l’écrit.

## Refonte de l’interface (décembre 2026)

- Une seule feuille de style (`style.css`) et un même en-tête pour le catalogue, les notices,
  la fiche et l’atelier ; les deux anciennes feuilles du catalogue sont supprimées.
- Polices du système, aucune ressource externe : la page reste légère en 3G et respecte la CSP.
- Catalogue pensé pour le téléphone : recherche en tête, thèmes sur une ligne, filtres repliables ;
  le premier rapport apparaît sur le premier écran (il fallait auparavant défiler deux écrans).
- Chaque statut de fiche associe un dessin et un mot (disponible, en relecture, pas encore).
- Notice : la question « existe-t-il une fiche simple ? » vient d’abord ; les informations suivent
  sous forme de liste. La date de vérification vient du catalogue (elle était écrite en dur).
- Fiche : tampon « Relue par une personne » et lien vers le rapport original dès le haut ; les
  quatre questions restent visibles pendant la lecture.
- Sources d’inspiration : travaux sur les interfaces pour personnes peu lettrées (texte, dessin
  et voix ensemble), FALC, composants GOV.UK (résumé en liste, détails repliables), J-PAL Policy
  Insights et Africa Check (conclusion d’abord, preuves ensuite, relecture avant publication),
  recommandations pour les sites à faible débit.
- À vérifier avec le test d’utilisabilité : compréhension des dessins, lecture à voix haute,
  usage des filtres sur téléphone.

## Retrait d’une fiche publiée (décembre 2026)

- Première correction issue de la consigne de consolidation : une fiche publiée qui contient une
  erreur doit pouvoir être retirée tout de suite, sans attendre qu’une correction soit relue.
- Le retrait exige une raison (20 caractères minimum) et un surnom. Il est enregistré dans une
  table à part ; aucune version ni relecture n’est supprimée.
- Le public voit que la fiche est retirée, à quelle date, et garde l’accès au rapport original.
  La raison reste interne : elle peut citer une erreur qu’on ne veut pas diffuser.
- Le bouton est placé sous les actions de relecture, séparé par un trait, pour éviter un geste
  involontaire. Il reste visible quand une correction attend d’être relue, puisque c’est
  l’ancienne version qui est en ligne.

## Prompt v2 et fiche en six parties (décembre 2026)

- Le prompt de génération devient le texte de l’annexe 10 (`prompts/simplification_v2.txt`),
  complété par un format JSON. La v1 est conservée. Différence notable : la v1 ajoutait une
  fréquence naturelle à chaque pourcentage ; la v2 garde le pourcentage exact et n’ajoute une
  fréquence que si elle est utile et vérifiable.
- La fiche passe de quatre à six parties : résultat, programme, chiffres, limites, conseils,
  responsables. Les quatre questions restent en tête de la fiche publique ; « De quel programme
  s’agit-il ? » et « Qui est responsable ? » sont repliées dessous. Émetteur, date, référence et
  lien viennent des métadonnées, jamais du modèle.
- Le relecteur répond à six questions. Une version à quatre parties (créée avant ce changement)
  ne peut pas être publiée tant que les deux parties manquantes ne sont pas écrites.
- Le tableau de traçabilité et les ambiguïtés signalées par l’IA s’affichent dans l’atelier, avec
  la mention « à vérifier comme le reste ». Une génération qui cite un passage inexistant est rejetée.
- Le brouillon initial a été complété hors application (programme et responsables) à partir des
  trois passages. Les passages ne donnent ni l’objectif, ni le public, ni de contact : la fiche le
  dit (« passages retenus ») plutôt que d’affirmer que le rapport entier ne le précise pas.
- Pas encore testé avec un vrai modèle : la génération est vérifiée avec un fournisseur simulé.
  La grille de relecture reste celle du prototype ; l’alignement sur la grille de l’annexe 3 attend
  ce document.

## Plusieurs fiches (décembre 2026)

- Demande : rendre visibles plusieurs rapports pendant la phase de prototype. L’application ne
  gérait qu’une fiche ; elle en gère maintenant une par rapport du catalogue qui a un `summary_key`.
- Base : une table `publications` (une ligne par fiche) remplace la table `publication` à une
  ligne ; `versions` et `retraits` gagnent une colonne `fiche`. Une base existante est migrée au
  démarrage : tout ce qu’elle contient appartient à « cantines », et sa publication est conservée.
- Quatre nouveaux brouillons, préparés hors application par Claude Opus 5.5 en suivant le prompt v2
  (annexe 10) : évaluation du plan stratégique du PAM, deux analyses de situation de l’UNICEF (eau
  et hygiène ; santé), rapport annuel 2024 des Nations Unies. Chaque passage est vérifié mot pour
  mot dans le PDF téléchargé ; aucun chiffre de la fiche ne manque ni n’est ajouté.
- Le rapport annuel 2024 de l’UNICEF a été écarté : son PDF est fait d’images, le texte n’a pas pu
  être extrait de façon sûre.
- La nature du document est affichée au public : une analyse de situation ou un rapport d’activité
  n’est pas une évaluation indépendante.
- Droits : les conditions de l’UNICEF interdisent la reproduction sans autorisation écrite. Les
  fiches UNICEF peuvent être relues mais pas publiées tant que l’autorisation n’est pas notée.
  Les pages de conditions du PAM et des Nations Unies ont refusé la lecture automatique : à vérifier.
- Aucune fiche n’a été publiée par l’IA : la publication reste une décision humaine dans l’atelier.
