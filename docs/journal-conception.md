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

## Deux parcours et reformulation fidèle (décembre 2026)

Le cadrage ultérieur remplace le périmètre initial à une fiche : dépôt de PDF texte et plusieurs
dossiers indépendants, tout en conservant les anciennes données. La lecture devient continue,
sans question obligatoire. Les quiz, commentaires et statistiques restent hors de cette version.

Le déposant sélectionne et vérifie des pages extraites ; le PDF original demeure accessible via
son lien public. Les sources sont associées phrase par phrase. Les anciennes associations de
rubriques servent de préremplissage, pas de preuve automatique de fidélité. Les modifications
invalident la relecture du navigateur ; le serveur exige une décision sur la version la plus récente.

La grille finale couvre aussi les acteurs, réserves et recommandations. Une conversion en fréquence
n'est pas systématique. L'émetteur officiel du rapport est distinct de la personne relisant la fiche ;
aucune validation institutionnelle n'est revendiquée. Le prompt v2 reste une proposition méthodologique
à tester, sans garantie de compréhension. Le texte partagé garde les limites et références.
