# Clair_Eval

Prototype en français pour transformer une évaluation publique en fiche compréhensible,
avec sources visibles, contrôle numérique, relecture et journal exportable.
**Aucune fiche n'est publiée au premier lancement.**

## Installation

Python 3.11 ou plus récent.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-lock.txt
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Le prototype démarre sans clé (`OPEN_PROTOTYPE=true`). Pour réactiver la protection,
mettre `OPEN_PROTOTYPE=false` et placer la valeur générée dans `REVIEW_TOKEN` dans `.env`.

```sh
uvicorn app.main:app --host 0.0.0.0 --port 3000 --no-access-log
```

Ouvrir `http://localhost:3000`, puis `/relecture`. En mode expérimental, aucun accès par clé n’est demandé.
Lire les trois passages ; corriger si nécessaire ; enregistrer une nouvelle version ;
remplir les trois notes, le pseudonyme et les réserves ; justifier les anomalies ;
confirmer la comparaison aux sources ; publier. La vue citoyenne montre alors la fiche.
En mode ouvert, les visiteurs de cette instance peuvent consulter et modifier les brouillons,
exporter le journal et publier après la grille de relecture. Les pseudonymes ne sont pas vérifiés.
Les comptes et rôles restent une perspective ; ne pas présenter les validations comme officielles.

## Source et limites

PAM Côte d'Ivoire, évaluation à mi-parcours, avril 2025, DE/CICO/2023/012.
[Page officielle](https://www.wfp.org/publications/cote-divoire-mcgovern-dole-food-education-and-child-nutrition-2021-2026-evaluations).
`corpus/pam-2025.json` conserve références, passages, faits structurés et proposition.
Pages PDF 9, 11, 12 ; pages imprimées 10, 12, 13. Ne pas confondre les deux paginations.
L'extraction PDF peut contenir des espaces parasites : comparer au PDF lors de la relecture.
La fiche n'est pas une communication officielle du PAM.

## Génération facultative

Configurer `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` pour un fournisseur compatible
Chat Completions et JSON Object. Le bouton appelle réellement l'API ; sans configuration,
il signale explicitement l'indisponibilité et le brouillon demeure utilisable.
Le prompt versionné est dans `prompts/`. La réponse brute est sauvegardée sans écrasement.
`store:false` est envoyé. Ce paramètre ne garantit pas à lui seul l'absence d'entraînement
ni la rétention zéro : vérifier le contrat du fournisseur et ses paramètres de confidentialité.
Seuls les passages publics sont envoyés, pas le pseudonyme ni les corrections.
Aucune clé API n'est nécessaire pour tester l'édition, la relecture et la publication.

## Tests

```sh
python -m pytest -q
```

Le verrou `requirements-lock.txt` correspond aux versions vérifiées.
Le test navigateur `scripts/verifier_interface.py` utilise une base temporaire sur le port 3001,
Playwright et Chromium installé ; il vérifie aussi le mobile à 390 px.

Couverture : brouillons privés, authentification, nombres modifiés, blocages de publication,
corrections et nouvelle validation, historique, refus, exports, indisponibilité API, score SUS.
Aucun module de questions-réponses n'est livré ici : le test « hors corpus » sera ajouté avec ce module.

## Données et déploiement

SQLite dans `data/`, exclu de Git. Sauvegarder ce dossier pour conserver l'historique.
En production : HTTPS, stockage persistant, clé forte, accès relecteur restreint,
sauvegardes ; désactiver les logs d'accès côté serveur et configurer ceux de l'hébergeur.
Un petit VPS exécutant cette commande derrière un proxy HTTPS convient. Ne pas utiliser
un hébergement éphémère sans disque persistant : les versions seraient perdues.
Le prototype n'a pas été déployé publiquement. L'aperçu Cloud est temporaire et privé.
Ne pas entrer de données personnelles dans les textes de correction.

## Prochaines étapes

Faire valider la première fiche, puis mener le test exploratoire décrit dans
`docs/protocole-utilisabilite.md`. Ajouter ensuite les autres modules selon les résultats.
La structure possède une langue `fr` ; langues locales et audio restent à concevoir.

## Catalogue documentaire

L’accueil `/` référence dix documents publics du PAM, de l’UNICEF et des Nations Unies.
Recherche insensible aux accents, thèmes, organisme, année de référence, type de document,
zone et disponibilité de fiche peuvent être combinés. Les filtres sont conservés dans l’URL.
`/rapports/{id}` affiche la provenance, la période étudiée et les liens officiels.
`/f/cantines` reste l’accès à la fiche publiée ; l’atelier est inchangé à `/relecture`.

Le catalogue est une sélection non exhaustive, pas une collecte automatique de tout Internet.
`corpus/catalogue.json` est la source éditoriale : une entrée par document, avec URL vérifiée,
catégories, date de vérification et explication de l’année. Les présentations sont des notices,
pas des synthèses validées de résultats. Les liens PDF sont externes et peuvent changer.
Certains PDF volumineux n’ont pas pu être intégralement analysés par l’outil documentaire ;
la page officielle de téléchargement est conservée dans chaque notice.

Une seule fiche est actuellement préparée ; sa disponibilité publique dépend de la
validation enregistrée. Les neuf autres rapports sont consultables sans fiche simplifiée.
Ne jamais ajouter un statut « relu » directement au fichier catalogue : il vient de SQLite.
