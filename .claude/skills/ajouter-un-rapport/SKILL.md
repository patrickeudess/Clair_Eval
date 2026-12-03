---
name: ajouter-un-rapport
description: À utiliser quand on ajoute, modifie ou retire un rapport dans Clair_Eval (corpus/catalogue.json), quand on prépare une nouvelle fiche simplifiée ou un nouveau fichier de corpus (passages, faits, brouillon), ou quand on demande « ajoute ce rapport », « mets ce PDF dans le catalogue », « prépare la fiche de… ».
---

# Ajouter un rapport à Clair_Eval

Clair_Eval promet trois choses : des sources publiques vérifiables, aucun résultat
présenté comme validé sans relecture humaine, et rien qui passe pour une communication
officielle. Chaque ajout doit tenir ces promesses. En cas de doute, on s'arrête et on
demande à la personne, plutôt que de deviner.

## D'abord : quel niveau d'ajout ?

| Demande | Niveau | Possible aujourd'hui ? |
|---|---|---|
| Faire apparaître un rapport dans le catalogue, avec sa notice | **A. Notice** | Oui |
| Préparer une fiche simplifiée en six parties pour ce rapport | **B. Fiche** | Oui, avec l'accord de la personne |

L'application gère une fiche par rapport qui a un `summary_key` : elle charge
`corpus/{summary_key}.json` au démarrage, crée la première version, et publie chaque fiche
à `/f/{summary_key}` après relecture. Un `summary_key` sans fichier de corpus empêche
l'application de démarrer : faire les deux ensemble.

## Niveau A — Ajouter une notice au catalogue

### 1. Vérifier la source

- Ouvrir la **page officielle** de l'organisme (pas un miroir, pas un agrégateur).
- Noter l'URL de la page (`source_url`) et, s'il existe, le lien direct du PDF (`pdf_url`).
- Les hôtes acceptés par les tests sont `www.wfp.org`, `www.unicef.org` et
  `cotedivoire.un.org`. Un autre organisme est possible, mais c'est un choix éditorial :
  demander l'accord de la personne, puis l'ajouter explicitement dans
  `tests/test_catalogue.py`.
- Ne jamais inventer une URL, une date ou une période. Ce qu'on n'a pas pu vérifier reste
  vide (`null`) ou est demandé.

### 2. Écrire l'entrée dans `corpus/catalogue.json`

Une entrée par document. Le fichier est en UTF-8 : garder les accents et les apostrophes
typographiques (’), ne pas les échapper.

| Champ | Règle |
|---|---|
| `id` | En minuscules, avec des tirets, unique, stable (il sert dans l'URL `/rapports/{id}`). |
| `title` | Titre court et compréhensible en français, pas forcément le titre officiel. |
| `organisation` | Réutiliser une valeur existante : `PAM`, `UNICEF`, `Nations Unies`. |
| `year` | Année de **référence** du document (publication ou notice), un entier. |
| `year_note` | Explique d'où vient `year`, surtout si elle diffère de la période étudiée. |
| `period` | Période **étudiée** par le rapport, à ne pas confondre avec `year`. |
| `type` | Réutiliser : `Évaluation`, `Étude de situation`, `Rapport annuel`. |
| `categories` | Réutiliser les thèmes existants (Éducation, Santé, Protection sociale…). |
| `zones` | Régions étudiées par le document ; `["Côte d’Ivoire"]` s'il porte sur tout le pays (même apostrophe ’ que les entrées existantes, sinon le filtre crée une deuxième zone). |
| `description` | **Notice** : ce que le document examine. Jamais ses résultats. |
| `language` | Langue réelle du document (ex. `Anglais`), pas celle de la notice. |
| `pdf_url` | Lien direct du PDF ou `null`. |
| `checked_on` | Date du jour de vérification des liens, au format `AAAA-MM-JJ`. |
| `summary_key` | `null`, sauf au niveau B : la clé du fichier `corpus/{clé}.json`. |
| `reutilisation` | Au niveau B : `{"statut": "verifiee" \| "a_verifier" \| "permission_requise", "note": …, "verifie_le": …}`. Lire les conditions d'utilisation de l'organisme ; si elles exigent une autorisation, `permission_requise` bloque la publication. |

Un nouveau thème, type ou organisme crée un nouveau filtre dans l'interface : le signaler
à la personne au lieu de l'ajouter en silence.

**Jamais de statut « relu », « validé » ou « publié » dans `catalogue.json`.** Ce statut vient
uniquement de la base SQLite, après une vraie relecture.

### 3. Mettre à jour ce qui compte les rapports

- `tests/test_catalogue.py` : le nombre de rapports attendu (`len(reports)==…`) et, si
  besoin, la liste des hôtes acceptés.
- `scripts/verifier_catalogue.py` : les nombres de cartes attendus après chaque filtre
  (recherche « cantines », année, thème Santé, zone Poro, type, tri, statut…). Recompter
  chaque cas à la main à partir du fichier : ne pas ajuster les nombres jusqu'à ce que ça passe.
- `README.md`, section « Catalogue documentaire » : le nombre de documents (« dix documents »).

### 4. Vérifier, puis seulement annoncer

```sh
python -m pytest -q
```

Le test navigateur (`scripts/verifier_interface.py`, `scripts/verifier_catalogue.py`) demande
Playwright et Chromium ; `verifier_catalogue.py` vise `/usr/bin/chromium` et une instance sur
le port 3000. S'il n'a pas pu tourner, le dire clairement au lieu d'affirmer qu'il passe.

Ouvrir ensuite `/` et `/rapports/{id}` et vérifier : les accents s'affichent, les liens
officiels s'ouvrent, la notice dit « Aucune fiche simplifiée » pour ce rapport.

## Niveau B — Règles pour un fichier de corpus

Modèles : `corpus/cantines.json` (brouillon sans traçabilité) et `corpus/strategie-pam.json`
(brouillon préparé avec le prompt v2). Ces règles valent aussi pour toute modification.

- **Passages** (`passages`) : texte recopié du rapport, jamais reformulé. Chaque passage a un
  `id`, une `section` (avec le numéro de paragraphe), `page_pdf` **et** `page_imprimee`. Ce sont
  deux numérotations différentes : les vérifier toutes les deux dans le PDF. L'extraction PDF
  peut ajouter des espaces parasites : comparer au PDF.
- Plusieurs passages regroupés ne doivent jamais être présentés comme un extrait continu. Dans
  un même passage, un morceau sauté est marqué « […] » ; chaque morceau reste mot pour mot.
- **`passages_par_champ`** : pour chacune des six parties (`resultat`, `contexte`, `chiffres`,
  `limites`, `recommandations`, `contact`), les passages qui la justifient. Choix éditorial à faire valider.
- **`nature`** : ce qu'est le document (« Évaluation indépendante… », « Analyse de situation… »,
  « Rapport d'activité…, pas une évaluation indépendante »). Elle est affichée au public.
- **Faits** (`facts`) : chaque fait chiffré a `valeur`, `unite`, `source` (un `id` de passage) et
  `champs`, la liste des champs où ce nombre a le droit d'apparaître. Le contrôle des nombres
  (`check()` dans `app/main.py`) s'en sert : un nombre ailleurs est signalé comme anomalie.
  Garder la nuance du rapport dans `type` (« objectif non réalisé », « réserve »,
  « recommandation »…) : ne pas transformer un objectif en résultat ni une recommandation
  en action.
- **Brouillon** (`brouillon`) : proposition **non validée**, en six parties. Elle n'est publiée
  qu'après la relecture dans l'atelier (`/relecture?fiche={clé}`). Indiquer honnêtement comment elle
  a été produite dans `brouillon_origine` : `modele`, `prompt` (`"v2"` si le prompt de l'annexe 10 a
  été suivi) et `brut` (statut « Brouillon généré par IA — à vérifier », fiche, repères, tableau de
  traçabilité, ambiguïtés). Ne jamais publier soi-même : la relecture est humaine.
- Ne pas reprendre d'adresse électronique personnelle ; un contact de service publié dans le rapport est possible.
- **Provenance** : `url` du PDF, `references` (cote, paragraphes, pages PDF et imprimées),
  `sha256_pdf` du PDF téléchargé, `retrieved_at`, `langue`.
- Après modification, lancer `python -m pytest -q` : `tests/test_fiches.py` vérifie que chaque
  brouillon a ses six parties, des repères existants et aucune anomalie de nombre.

## Signaux d'alerte : s'arrêter

| Tentation | Ce qu'il faut faire |
|---|---|
| « Je mets un `summary_key` pour que la fiche apparaisse » | Seulement avec un fichier de corpus complet et l'accord de la personne. |
| « Je publie la fiche pour la démo » | Jamais : seule une personne publie, dans l'atelier. |
| « Je résume les résultats dans `description` » | Non : une notice décrit le sujet, pas les conclusions. |
| « Je n'ai pas trouvé la date exacte, je mets l'année probable » | Demander ou laisser `year_note` l'expliquer ; ne pas inventer. |
| « Le test compte 10, je mets 11 et ça passe » | Recompter chaque filtre à la main dans `verifier_catalogue.py`. |
| « J'ajoute un statut relu pour la démo » | Jamais dans le JSON : seule la relecture l'enregistre. |
| « Le PDF est trop long, je cite de mémoire » | Ne citer que ce qu'on a lu dans le document. |
| « Les tests passent sûrement » | Les lancer et donner le résultat réel. |

## Pour finir

Dire à la personne : quel rapport a été ajouté et à quel niveau, les choix éditoriaux faits
(thème, type, année, nouvel hôte éventuel), le résultat réel des tests, et ce qui n'a pas pu
être vérifié.
