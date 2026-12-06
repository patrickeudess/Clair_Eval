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

L'atelier est fermé par défaut : placer la valeur générée dans `REVIEW_TOKEN` dans `.env`.
Sans cette valeur, l'atelier reste inaccessible et la vue citoyenne fonctionne.
Pour des essais locaux sans clé, mettre `OPEN_PROTOTYPE=true` ; ne jamais le faire en ligne.

```sh
uvicorn app.main:app --host 0.0.0.0 --port 3000 --no-access-log
```

Ouvrir `http://localhost:3000`, puis `/relecture` et saisir la clé de relecture.
L'atelier liste d'abord les fiches (une par rapport du catalogue qui a un `summary_key`) ;
chacune s'ouvre à `/relecture?fiche={clé}` et se publie à `/f/{clé}`, indépendamment des autres.
L'atelier pose une question par écran : la fiche dit-elle la même chose que le rapport ?
Corriger si nécessaire, expliquer les chiffres signalés, donner un surnom, confirmer, puis
publier ou refuser. La note des constats est la plus basse entre résultat et points d'attention.
La vue citoyenne montre alors la fiche en quatre questions, avec les passages du rapport
(`passages_par_champ` dans le corpus) et un bouton « Écouter » si l'appareil a une voix française.
La voix vient du navigateur ; certaines voix envoient le texte public de la fiche à leur fournisseur.
En mode ouvert (`OPEN_PROTOTYPE=true`), les visiteurs de cette instance peuvent consulter et modifier les brouillons,
exporter le journal et publier après la grille de relecture. Les pseudonymes ne sont pas vérifiés.
Les comptes et rôles restent une perspective ; ne pas présenter les validations comme officielles.

## Sources et limites

Chaque fiche a son fichier `corpus/{clé}.json` : références, passages recopiés du PDF, faits
structurés, brouillon, empreinte SHA-256 du PDF et date de téléchargement.

| Fiche | Document | Nature | Brouillon |
|---|---|---|---|
| `cantines` | PAM, évaluation à mi-parcours des cantines, avril 2025, DE/CICO/2023/012 | Évaluation | Codex puis Claude, hors application |
| `strategie-pam` | PAM, évaluation du plan stratégique 2019-2025, WFP/EB.2/2025/6-C/2 | Évaluation indépendante | Claude Opus 5.5, prompt v2, hors application |
| `eau-assainissement` | UNICEF, le droit à l'eau, l'assainissement et l'hygiène, août 2021 | Analyse de situation | Claude Opus 5.5, prompt v2, hors application |
| `sante-enfants-femmes` | UNICEF, le droit des enfants et des femmes à la santé, août 2021 | Analyse de situation | Claude Opus 5.5, prompt v2, hors application |
| `nations-unies-2024` | Nations Unies en Côte d'Ivoire, rapport annuel 2024 | Rapport d'activité | Claude Opus 5.5, prompt v2, hors application |

Les brouillons préparés avec le prompt v2 portent « Brouillon généré par IA — à vérifier », leur
tableau de traçabilité et leurs ambiguïtés : ils s'affichent dans l'atelier comme pour une génération.
Un passage peut sauter des morceaux du texte, marqués « […] » ; chaque morceau est recopié tel quel.
Pages PDF et pages imprimées diffèrent parfois (cantines : PDF 9, 11, 12 ; imprimées 10, 12, 13).
L'extraction PDF peut contenir des espaces parasites : comparer au PDF lors de la relecture.
Aucune fiche n'est une communication officielle de l'organisme concerné.

**Droits de reproduction.** Chaque rapport du catalogue porte un champ `reutilisation` :
`verifiee`, `a_verifier` ou `permission_requise`. L'atelier affiche l'avertissement et le serveur
refuse la publication tant que le statut est `permission_requise` (cas de l'UNICEF, dont les
conditions d'utilisation exigent une autorisation écrite). Une fois l'autorisation obtenue, noter
sa référence dans `note` et passer le statut à `verifiee`.

## Génération facultative

Configurer `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` pour un fournisseur compatible
Chat Completions et JSON Object. Le bouton appelle réellement l'API ; sans configuration,
il signale explicitement l'indisponibilité et le brouillon demeure utilisable.
Le prompt utilisé est `prompts/simplification_v2.txt` : le texte de l'annexe 10 du mémoire, suivi du
format JSON exigé par l'application (la v1 reste dans `prompts/` pour la traçabilité). Le modèle reçoit
les passages, leurs repères et les informations de l'opérateur (public, langue, support, longueur) ;
jamais les questions ni les réponses du test d'évaluation. Il doit rendre la fiche en six parties
(résultat, programme, chiffres, limites, conseils, responsables), les passages qui justifient chaque
partie, un tableau de traçabilité et la liste des ambiguïtés. Une réponse mal formée, sans tableau de
traçabilité ou citant un passage inexistant est rejetée : aucun brouillon n'est ajouté.
La réponse brute est sauvegardée sans écrasement ; le tableau et les ambiguïtés s'affichent dans l'atelier.
`store:false` est envoyé. Ce paramètre ne garantit pas à lui seul l'absence d'entraînement
ni la rétention zéro : vérifier le contrat du fournisseur et ses paramètres de confidentialité.
Seuls les passages publics sont envoyés, pas le pseudonyme ni les corrections.
Aucune clé API n'est nécessaire pour tester l'édition, la relecture et la publication.

## Contrôle des nombres

Le contrôle compare quantités, rangs (« deuxième » = 2e) et pourcentages, en chiffres ou en
lettres. Il signale les nombres absents, nouveaux, ou placés dans un champ inattendu. Les champs
autorisés sont déclarés par `champs` dans les faits du corpus : les vérifier à chaque nouveau rapport.
Toute anomalie exige une justification. Limites : « un » et « une » isolés, fractions en lettres
(moitié, tiers, quart) et « neuf » au sens de nouveau ; le sens n'est jamais vérifié.

## Tests

```sh
python -m pytest -q
```

Le verrou `requirements-lock.txt` correspond aux versions vérifiées.
Le test navigateur `scripts/verifier_interface.py` utilise une base temporaire sur le port 3001,
Playwright et Chromium installé ; il vérifie aussi le mobile à 390 px.

Couverture : fiches multiples (brouillons complets et sans anomalie, publication et retrait
par fiche, droits de reproduction, migration d'une base à fiche unique), brouillons privés, authentification, nombres modifiés, blocages de publication,
corrections et nouvelle validation, historique, refus, retrait d'une fiche publiée, génération
v2 simulée (format, traçabilité, passages inventés), fiche incomplète bloquée, exports,
indisponibilité API, score SUS.
Aucun module de questions-réponses n'est livré ici : le test « hors corpus » sera ajouté avec ce module.

## Retirer une fiche publiée

Dans l'espace de relecture, « Retirer la fiche publiée » demande un surnom et la raison du retrait.
La fiche disparaît aussitôt de la page publique, qui affiche « Cette fiche est retirée » avec la
date et le lien vers le rapport original ; la raison et le surnom ne sont pas publiés. Rien n'est
effacé : la version, ses relectures et le retrait restent dans le journal et dans les exports.
Pour republier, il faut une nouvelle relecture complète.

## Données et déploiement

SQLite dans `data/`, exclu de Git. Sauvegarder ce dossier pour conserver l'historique.
En production : HTTPS, stockage persistant, clé forte, accès relecteur restreint,
sauvegardes ; désactiver les logs d'accès côté serveur et configurer ceux de l'hébergeur.
Un petit VPS exécutant cette commande derrière un proxy HTTPS convient. Ne pas utiliser
un hébergement éphémère sans disque persistant : les versions seraient perdues.

### Mettre en ligne sur Render

GitHub Pages ne sert que des fichiers statiques : l'adresse `patrickeudess.github.io/Clair_Eval`
affiche ce README, pas l'application, qui a besoin d'un serveur Python.
`render.yaml` décrit le service : dans Render, *New → Blueprint*, choisir ce dépôt, valider.
Render installe `requirements-lock.txt`, lance `uvicorn` et monte un disque de 1 Go sur
`/var/data` pour la base SQLite (offre *Starter* payante : l'offre gratuite n'a pas de disque
et perdrait les versions à chaque redémarrage). La clé `REVIEW_TOKEN` est générée par Render :
la lire dans *Environment* et la transmettre aux seuls relecteurs. `OPEN_PROTOTYPE` reste à `false`.
Chaque push sur `main` redéploie l'application. Sauvegarder le disque depuis le tableau de bord.
Ne pas entrer de données personnelles dans les textes de correction.

## Prochaines étapes

Faire valider les fiches, puis mener le test exploratoire décrit dans
`docs/protocole-utilisabilite.md`. Ajouter ensuite les autres modules selon les résultats.
La structure possède une langue `fr` ; langues locales et audio restent à concevoir.

## Catalogue documentaire

L’accueil `/` référence dix documents publics du PAM, de l’UNICEF et des Nations Unies.
Recherche insensible aux accents, thèmes, organisme, année de référence, type de document,
zone et disponibilité de fiche peuvent être combinés. Les filtres sont conservés dans l’URL.
`/rapports/{id}` affiche la provenance, la période étudiée et les liens officiels.
`/f/{clé}` donne accès à chaque fiche publiée ; l’atelier est à `/relecture`.

Le catalogue est une sélection non exhaustive, pas une collecte automatique de tout Internet.
`corpus/catalogue.json` est la source éditoriale : une entrée par document, avec URL vérifiée,
catégories, date de vérification et explication de l’année. Les présentations sont des notices,
pas des synthèses validées de résultats. Les liens PDF sont externes et peuvent changer.
Certains PDF volumineux n’ont pas pu être intégralement analysés par l’outil documentaire ;
la page officielle de téléchargement est conservée dans chaque notice.

Une seule fiche est actuellement préparée ; sa disponibilité publique dépend de la
validation enregistrée. Les neuf autres rapports sont consultables sans fiche simplifiée.
Ne jamais ajouter un statut « relu » directement au fichier catalogue : il vient de SQLite.

## Vérifier les liens du catalogue

```sh
python -m scripts.verifier_liens                  # état de chaque lien, rien n'est modifié
python -m scripts.verifier_liens --mettre-a-jour  # écrit la date du jour dans checked_on
python -m scripts.verifier_liens --empreinte      # compare le PDF de la fiche à sha256_pdf
```

Chaque `source_url` et `pdf_url` reçoit un état : bon, cassé (404 ou 410) ou à vérifier à la
main (site qui bloque les robots, erreur passagère, réseau). Seul un lien cassé rend un code de
sortie non nul, ce qui permet de lancer la commande dans une tâche planifiée.
`--mettre-a-jour` ne change `checked_on` que pour les rapports dont tous les liens sont bons ;
il ne touche jamais au statut d'une fiche. Si `--empreinte` signale un PDF différent, le rapport
a peut-être été remplacé : relire la fiche avant de la laisser publiée.
Une pause d'une seconde sépare deux requêtes (`--pause`) ; le client s'annonce sous un nom
générique, auquel l'équipe peut ajouter une adresse de contact dans `ENTETES`.

## Repérer les nouveaux rapports (veille ReliefWeb)

```sh
python -m scripts.veille_rapports                      # évaluations sur la Côte d'Ivoire absentes du catalogue
python -m scripts.veille_rapports --depuis 2023-01-01  # seulement les rapports publiés depuis cette date
python -m scripts.veille_rapports --json candidats.json
```

Le script interroge l'API de ReliefWeb (format « Evaluation and Lessons Learned », pays
principal `CIV`) et écarte les rapports déjà au catalogue : même page, même PDF ou même titre.
Pour chaque nouveau rapport, `--json` donne une notice pré-remplie au format de
`catalogue.json` ; la description, les catégories, les zones et la période restent à écrire.
**Le catalogue n'est jamais modifié** : une personne vérifie chaque candidat puis suit le skill
`ajouter-un-rapport`.

L'API exige un nom d'application approuvé, gratuit, à demander à ReliefWeb
(<https://apidoc.reliefweb.int/#appname>). Il se place dans `.env` :
`RELIEFWEB_APPNAME=…` (ou `--appname`). Limites de l'API : 1 000 résultats par appel,
10 000 appels par jour ; le script lit 100 résultats par page avec une seconde de pause.
