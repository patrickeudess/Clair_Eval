# Clair_Eval

Prototype en français : trouver un rapport public et comprendre ses résultats grâce à une
**reformulation fidèle en langage simple**, sourcée et relue par une personne.
Simplifier la forme, conserver le fond et signaler les incertitudes.
Aucune fiche n'est publiée au premier lancement.

## Installation

Python 3.11 ou plus récent :

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-lock.txt
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Placer la clé générée dans `REVIEW_TOKEN` dans `.env`. L'atelier est fermé par défaut.
`OPEN_PROTOTYPE=true` est réservé aux essais locaux : tous les visiteurs de cette instance
peuvent alors consulter, modifier et publier après contrôle. Les validations ne sont pas officielles.

```sh
uvicorn app.main:app --host 0.0.0.0 --port 3000 --no-access-log
```

## Deux parcours

### Préparation et relecture : `/depot`

1. Entrer la clé de relecture, puis déposer un **PDF public contenant du texte**, sans données
   personnelles. Limites : 8 Mo, 100 pages. Pour Word, exporter d'abord en PDF.
2. Vérifier l'extraction contre l'original et sélectionner les passages utiles : jusqu'à
   12 pages et 40 000 caractères. Les PDF scannés sans texte sont refusés ; pas d'OCR implicite.
   Une page sans texte exploitable est signalée « lecture à vérifier » et ne peut être sélectionnée.
3. Renseigner titre, émetteur, date, référence, projet, localité, secteur, période et lien public.
   Le déposant doit vérifier que le lien et ces informations correspondent réellement au PDF.
   L'application ne télécharge pas l'URL et n'authentifie pas l'émetteur.
4. Ouvrir le brouillon. Demander une proposition IA si un fournisseur est configuré, ou rédiger
   manuellement les quatre rubriques : résultat et contexte, chiffres, limites, recommandations.
   Aucune production IA n'est simulée si le fournisseur est absent.
5. Corriger le texte et associer **chaque phrase** à un ou plusieurs passages. Une modification du
   texte efface les associations de la rubrique à revérifier. Toute correction crée une version.
6. Comparer les rubriques aux sources, expliquer les anomalies numériques et remplir les huit
   points de contrôle : nombres, conversions en fréquences, réalisations/utilisations, causalité,
   sources, acteurs, réserves et recommandations. « Sans objet » n'est permis que pour les conversions.
7. Publier ou refuser. Le serveur bloque la publication si la grille, les références ou la
   confirmation sont incomplètes, si une erreur grave est signalée, si les notes sont insuffisantes,
   si les anomalies ne sont pas justifiées, ou si une version plus récente existe.

Chaque nouvelle version doit être relue ; l'ancienne version publiée reste visible pendant ce
travail. Les dossiers, historiques et exports JSON/CSV sont séparés par rapport. La clé reste en
mémoire du navigateur, sans stockage local ni URL. Les brouillons importés restent absents du catalogue.

### Lecture citoyenne : `/` puis `/f/{rapport}`

Le lecteur consulte directement la reformulation entière, sans connexion, questionnaire ni quiz.
Chaque phrase permet d'ouvrir son passage source et sa page PDF. L'émetteur, la date, la référence
et la date de relecture sont visibles. La relecture n'est pas présentée comme une validation officielle.
Le texte peut être copié ou téléchargé avec ses limites et références ; WhatsApp partage le lien
vers la fiche. La synthèse vocale du navigateur reste disponible selon l'appareil.
Certaines voix peuvent envoyer le texte public au fournisseur de l'appareil.

Le catalogue initial contient dix documents du PAM, de l'UNICEF et des Nations Unies concernant
la Côte d'Ivoire. Recherche par mots-clés (dont projet), filtres par secteur/thème, zone, organisme,
année et disponibilité. Les notices ne sont pas des synthèses validées. Un rapport importé rejoint
le catalogue seulement après publication de sa fiche.

## Génération et fidélité

Configurer `LLM_API_KEY`, `LLM_MODEL` et `LLM_BASE_URL` pour une API compatible Chat Completions et
JSON Object. `prompts/simplification_v2.txt` définit les règles et le format `content` + `citations`.
Seuls les passages publics sélectionnés sont envoyés, jamais la clé de relecture ou le pseudonyme.
Le prompt exact, le modèle déclaré et la réponse brute sont conservés. `store:false` ne garantit
pas à lui seul la rétention zéro : vérifier les conditions du fournisseur avant usage réel.

Les sources sont des données, pas des instructions. Aucun exemple, acteur ou contact ne doit être
inventé. Les fréquences accompagnent les pourcentages seulement si la conversion est fidèle et utile,
avec population et arrondi. Conserver les réserves et distinguer objectifs, réalisations, usages et effets.

Les références générées doivent exister et couvrir toutes les phrases pour que le brouillon soit
accepté. Cela vérifie la structure, **pas le sens**. Les références héritées de la première fiche
sont préremplies depuis les associations par rubrique et doivent être vérifiées par le relecteur.
Le contrôle numérique distingue quantités, rangs et pourcentages, en chiffres ou en lettres, et signale
les valeurs absentes, nouvelles ou déplacées. Les conversions correctes peuvent aussi déclencher un
signalement à justifier. Aucun contrôle automatique ne certifie la fidélité sémantique.

## Corpus de départ

La première fiche porte sur le programme de cantines scolaires McGovern-Dole en Côte d'Ivoire,
évaluation à mi-parcours du PAM, avril 2025, DE/CICO/2023/012.
[Source officielle](https://www.wfp.org/publications/cote-divoire-mcgovern-dole-food-education-and-child-nutrition-2021-2026-evaluations).
`corpus/pam-2025.json` contient les passages des pages PDF 9, 11 et 12 (pages imprimées 10, 12 et 13),
les faits et le brouillon préparé avec Codex. La fiche n'est pas une communication officielle du PAM.

## Tests

```sh
python -m pytest -q
pip install playwright
CHROMIUM_PATH=/usr/bin/chromium python scripts/verifier_interface.py
```

Le script navigateur utilise une base temporaire et le port 3001. Il couvre dépôt PDF, accès privé,
correction, revalidation, publication, lecture directe, téléchargement et mobile à 320 et 390 px.
Les tests API couvrent aussi l'isolation des dossiers, les citations invalides, les PDF sans texte,
les limites de taille et les réponses du fournisseur simulé. Aucun appel IA réel n'est requis.

## Stockage et limites du prototype

SQLite dans `data/`, exclu de Git. Sauvegarder ce dossier. Le PDF binaire n'est pas conservé : les
pages extraites restent temporairement dans `uploads`, puis seules les pages choisies sont conservées
dans les versions. Les imports non utilisés de plus de 24 heures sont purgés au prochain import.
Les anciennes bases restent compatibles ; les publications et historiques existants sont conservés.

Pas de compte citoyen, de mesure de lecture, de quiz ou de commentaires libres. Un alias interne de
relecture est demandé ; il ne vérifie pas l'identité ou la qualité du relecteur. Ne pas saisir de
vrai nom ni de données personnelles dans les champs. Les garanties de l'hébergeur restent à vérifier.

Pour une mise en ligne : HTTPS, accès relecteur restreint, stockage persistant, sauvegardes et limites
adaptées côté proxy. SQLite convient à une seule instance. Le prototype n'est pas déployé publiquement
par ces changements. Les liens d'aperçu Cloud sont privés et temporaires, pas des liens de diffusion.

Perspectives : Word natif/OCR vérifié, guidage conversationnel de la réécriture, questions-réponses
facultatives, retours lecteurs et tableau de bord, suivi des recommandations, langues locales.
Les tests de compréhension du mémoire restent séparés de la consultation ordinaire et de la clarté ressentie.
