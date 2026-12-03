# Écarts entre le prototype et la consigne de consolidation

État au 3 décembre 2026, branche `main` (PR #1 à #7 fusionnées). Chaque ligne a été vérifiée dans
le code, pas dans la documentation.

**Légende de l'état**
- **Développé** : le code existe.
- **Testé** : un test automatique ou un parcours navigateur du dépôt le vérifie.
- **Validé** : confirmé par vous ou par des utilisateurs réels. **Aucune ligne n'est validée à ce
  jour** : le test exploratoire (`docs/protocole-utilisabilite.md`) n'a pas encore été mené, et
  aucune relecture de fond n'a été faite hors des essais locaux.
- **Partiel** / **Absent** : développé en partie, ou pas du tout.

## 1. Positionnement

| Exigence | État actuel | Écart constaté | Action proposée | Test de vérification |
|---|---|---|---|---|
| Le rapport officiel reste sur son site d'origine, sans double dépôt | Développé, testé. Chaque notice renvoie à `source_url` et `pdf_url` ; aucun fichier n'est hébergé | Aucun | Aucune | `test_catalogue_provenance_and_routes` ; `scripts/verifier_liens.py` |
| Une fiche n'existe que si la réutilisation est autorisée | **Absent**. Le catalogue n'enregistre pas les conditions de réutilisation | Rien n'empêche de préparer une fiche sur un rapport dont la licence l'interdit | Ajouter à chaque notice un champ `reutilisation` (statut, lien vers les conditions, date de vérification). Interdire `summary_key` si le statut n'est pas « autorisée » | Test : une notice avec `summary_key` et sans réutilisation autorisée fait échouer le chargement du catalogue |

## 2. Parcours complet sur un rapport

| Exigence | État actuel | Écart constaté | Action proposée | Test de vérification |
|---|---|---|---|---|
| Rapport sélectionné | Développé, testé. 10 notices, 1 seule avec fiche (PAM, cantines) | L'application ne gère qu'une fiche (`/f/cantines`, publication à une ligne) | Suffisant pour la démonstration ; à généraliser ensuite | `scripts/verifier_catalogue.py` |
| Extraction | **Partiel**. 3 passages copiés à la main dans `corpus/pam-2025.json`, avec page PDF, page imprimée et empreinte sha256 du PDF | Aucun script d'extraction ; rien ne prouve que chaque passage figure à la page indiquée ; le README signale des espaces parasites | Script qui extrait le texte du PDF page par page, vérifie que chaque passage s'y trouve et marque « incertain » ce qui ne se retrouve pas | Test : chaque passage du corpus est retrouvé dans le PDF à sa `page_pdf` ; un passage altéré est marqué incertain |
| Brouillon simplifié | Développé, testé sans appel réel. Prompt versionné (`prompts/simplification_v1.txt`), bouton « générer », réponse brute conservée | Le brouillon actuel a été préparé hors API (enregistré comme « sans appel API ») ; aucune génération réelle n'est tracée dans le dépôt | Une génération réelle avec le prompt v2 (voir §5), conservée dans le journal | Export JSON : la version porte le nom du modèle, le prompt v2 et la réponse brute |
| Contrôle de fidélité | **Partiel**. Contrôle des nombres : manquants, nouveaux, déplacés, comparés aux passages | Le sens, les acteurs et la causalité ne sont pas vérifiés (l'outil l'affiche) ; la comparaison porte sur 3 passages, pas sur le rapport | Contrôle séparé qui reçoit les passages originaux (jamais le seul brouillon) et rend des alertes par phrase : affirmation sans passage, objectif présenté comme réalisé, recommandation présentée comme faite, cause affirmée. Il produit des alertes, jamais une validation | Jeu de brouillons piégés (chiffre modifié, constat inversé, recommandation inventée, objectif devenu résultat) : chacun doit déclencher au moins une alerte |
| Validation humaine | Développé, testé. Grille de 3 notes, erreurs graves, confirmation des sources, justification des anomalies ; publication bloquée sinon | L'identité du relecteur est un pseudonyme déclaré ; le mode `OPEN_PROTOTYPE` ouvre l'atelier à tous | Pour la démonstration : atelier fermé, une clé par relecteur. Comptes nominatifs plus tard | `test_block_publication`, `test_closed_by_default`, `test_open_prototype_keeps_review_gate` |
| Publication | Développé, testé. Une fiche n'est publique qu'après « publier » | Aucun | Aucune | `test_no_draft_leak`, `test_status_follows_real_publication` |

## 3. Deux espaces distincts

| Exigence | État actuel | Écart constaté | Action proposée | Test de vérification |
|---|---|---|---|---|
| Recherche par projet, secteur, localité | Développé, testé. Recherche libre, thèmes, zones, organisme, année, type | « Projet » passe par la recherche libre | Aucune pour la démonstration | `scripts/verifier_catalogue.py` |
| Seules les fiches validées sont publiques | Développé, testé | Aucun | Aucune | `test_no_draft_leak` |
| Rapport officiel et passages sources depuis la fiche | Développé, testé | Aucun | Aucune | `test_publication_shows_its_source_passages` |
| Poser une question sur le corpus | **Absent** | — | **Reporter** (risque élevé d'inventer, chantier lourd) et le classer avec les fonctions du §9 | — |
| Proposer un rapport à partir de son lien | Par fichier, avec le skill `ajouter-un-rapport` ; pas dans l'interface | Pas d'écran | Garder le fichier pour la démonstration | Revue du skill |
| Vérifier provenance, version, conditions de réutilisation | **Partiel**. Empreinte sha256 et date de récupération dans le corpus ; `verifier_liens --empreinte` compare | Rien n'est affiché dans l'atelier ; conditions absentes (§1) | Bloc « Provenance » dans l'atelier : lien, date, empreinte, conditions | Parcours navigateur : le bloc s'affiche avant la relecture |
| Examiner le texte extrait et les passages incertains | **Partiel**. Les passages s'affichent à l'étape de comparaison | Aucune notion d'incertitude | Afficher les marques « incertain » issues de l'extraction (§2) | Parcours navigateur avec un passage incertain |
| Comparer la reformulation à sa source | Développé, testé. Étape « comparer » de l'atelier, passages par question | Aucun | Aucune | `scripts/verifier_interface.py` |
| Corriger, valider, publier | Développé, testé. Chaque correction crée une version ; la fiche publiée n'est pas remplacée avant une nouvelle validation | Aucun | Aucune | `test_publish_correct_and_revalidate` |
| **Retirer une fiche** | **Absent**. Refuser une version ne dépublie pas la fiche déjà publiée | Une fiche fausse ne peut pas être retirée depuis l'atelier | Action « retirer » avec motif obligatoire, tracée dans le journal ; la page publique affiche « fiche retirée » | Test : après retrait, `/api/publication` répond « non publiée » et le catalogue repasse « en préparation » |

## 4. Structure de la fiche

| Exigence | État actuel | Écart constaté | Action proposée | Test de vérification |
|---|---|---|---|---|
| 1. Résultat principal | Développé (question « Résultat ») | Aucun | Aucune | Grille de relecture |
| 2. Programme, objectif, période, public | **Partiel**. Titre et période dans « À propos du rapport » | Objectif et public absents | Carte « Le programme » courte, tirée de passages sourcés et relue | Test : la carte n'apparaît que si chaque élément renvoie à un passage |
| 3. Chiffres clés et leur sens | Développé (question « Chiffres ») | Aucun | Aucune | Contrôle des nombres |
| 4. Limites et nuances | Développé (question « Attention ») | Aucun | Aucune | Grille de relecture |
| 5. Recommandations non présentées comme réalisées | Développé. Règle du prompt, erreur grave « recommandation inventée » | Seul le relecteur le vérifie | Alerte dédiée dans le contrôle de fidélité (§2) | Brouillon piégé « recommandation déjà faite » |
| 6. Responsables et contacts documentés | **Absent** | — | Champ facultatif, affiché seulement avec un passage source. Le rapport du PAM n'en fournit probablement pas : rien ne s'affichera, et ce n'est pas un défaut | Test : sans passage, aucun contact n'est affiché |
| 7. Émetteur, date, référence, lien officiel | **Partiel**. Titre, lien, période, références publiés | La date du rapport (`report_date`) et l'émetteur ne sont pas transmis à la page | Ajouter organisme et date au bloc source de la fiche | `test_publication_shows_its_source_passages` étendu |
| Format léger et partageable sans perdre réserves ni sources | Développé. 4 questions, partage WhatsApp du titre et du lien | Les ajouts 2, 6 et 7 peuvent alourdir la fiche | Les placer en blocs repliés, sous les 4 questions | Mesure : premier écran mobile inchangé à 390 px |

## 5. Prompt de référence (annexe 10)

| Exigence | État actuel | Écart constaté | Action proposée | Test de vérification |
|---|---|---|---|---|
| Utiliser l'annexe 10 comme base | **Partiel**. Le prompt v1 interdit les ajouts, garde chiffres, unités, populations, périodes et réserves, distingue objectif et réalisation, observation et causalité, signale ce qui manque | L'annexe 10 n'est pas dans le dépôt. La v1 ne traite ni réalisation / utilisation / effet, ni les stéréotypes, ni l'interdiction d'inventer exemples, contacts ou pages. Elle ajoute une fréquence naturelle (« environ 1 sur 4 ») que l'annexe ne demande peut-être pas | Écrire `prompts/simplification_v2.txt` à partir de l'annexe ; garder la v1 pour la traçabilité | Le journal indique la v2 ; le jeu de brouillons piégés est rejoué |

## 6. Traitements automatisés et traçabilité

| Exigence | État actuel | Écart constaté | Action proposée | Test de vérification |
|---|---|---|---|---|
| Tâches séparées, sans multiplier les agents | Développé : une génération, un contrôle des nombres | Aucun agent multiple | Ajouter seulement le contrôle de fidélité (§2) | — |
| Contrôle sur le document original | **Partiel** : sur les passages extraits | Voir §2 | Voir §2 | Voir §2 |
| Conserver source et version | Développé. Chaque version garde une copie du corpus, empreinte sha256 comprise | Aucun test ne vérifie que la copie est complète | Ajouter ce test | Test : la version exportée contient `sha256_pdf` et les passages |
| Conserver prompt, modèle, date, brouillon, alertes, corrections, décision | Développé. Export JSON et CSV ; les relectures exportées sont testées | Aucun test ne vérifie la présence du prompt et du modèle dans l'export | Ajouter ce test | `test_refusal_exports_provider`, à étendre |
| Aucun agent ne valide ni ne publie seul | Développé, testé. La génération n'ajoute qu'une version ; seule la relecture publie | Un script qui détiendrait la clé de relecture pourrait appeler la relecture | Clé réservée aux personnes ; ne jamais la donner à un outil automatique ; le noter dans le README | `test_closed_by_default` |

## 7. Cas d'échec

| Exigence | État actuel | Écart constaté | Action proposée | Test de vérification |
|---|---|---|---|---|
| Signaler un téléchargement impossible ou un lien rompu | Développé, testé, **en ligne de commande** (`verifier_liens`) | Pas visible dans l'application | Suffisant pour la démonstration | `tests/test_verifier_liens.py` |
| Bloquer la publication si l'extraction d'un élément essentiel est incertaine | **Absent** | Dépend de l'extraction (§2) | Publication refusée tant qu'un passage utilisé reste « incertain » | Test : passage incertain → publication bloquée |
| Signaler les contradictions entre passages | **Absent** | — | Alerte du contrôle de fidélité ; le relecteur tranche | Paire de passages contradictoires dans le jeu de test |
| Répondre « information non documentée dans les sources » | **Partiel**. Le prompt v1 signale dénominateur et période manquants | Formule non imposée | Formule exacte dans le prompt v2 et dans les champs vides | Brouillon généré sur un passage sans période |
| Nouvelle version du rapport : fiche « à revoir » sans remplacement silencieux | **Partiel**. L'empreinte détecte un PDF changé ; une correction ne remplace jamais la fiche publiée | Le statut ne change pas ; le public n'est pas averti | Si l'empreinte diffère : bandeau « à revoir » sur la fiche publique et dans l'atelier, fiche gardée | Test : empreinte différente → bandeau, publication inchangée |

## 8. Séparer développement et évaluation

| Exigence | État actuel | Écart constaté | Action proposée | Test de vérification |
|---|---|---|---|---|
| Les questions et réponses du test ne vont pas au modèle | Développé : la génération n'envoie que les passages | **Le protocole de test porte sur la même fiche que le développement** (cantines : « 25 jours », objectif ou résultat, destinataire). Le brouillon a été préparé par un outil d'IA qui avait accès au dépôt, donc aux questions | Garder la fiche des cantines comme exemple de travail. Choisir un **autre rapport et d'autres questions** pour l'évaluation finale, gardés hors du dépôt | Vérification : aucune question d'évaluation dans `corpus/`, `prompts/` ou le dépôt |
| Les scores 4,65/6 et 3,34/6 ne sont pas présentés comme des performances | Conforme : ces chiffres n'apparaissent nulle part | Aucun | Si on les cite, les présenter comme résultats de l'expérimentation du mémoire | Recherche dans le dépôt |
| Pas de données individuelles d'enquête dans le corpus | Conforme. Le calcul SUS lit un CSV sans identité ; `data/` est exclu du dépôt | Aucun | Aucune | Revue de `corpus/` |

## 9. Fonctions secondaires

| Exigence | État actuel | Écart constaté | Action proposée | Test de vérification |
|---|---|---|---|---|
| Lecture à voix haute (« Écouter ») | Développé, non testé | Présentée comme une fonction normale | La garder ; la mentionner comme extension non validée dans le README | — |
| Veille ReliefWeb (`scripts/veille_rapports.py`) | Développé, testé sans réseau, jamais lancée (nom d'application ReliefWeb non obtenu) | Contraire au §2 si elle devient une collecte | La garder comme **extension non validée** ; ne pas l'utiliser avant la démonstration | — |
| Signalements, suivi des recommandations, langues locales, vidéo, collecte massive | Absent | Aucun | Aucune | — |

## Ordre de correction proposé

Les blocages de fidélité, de traçabilité et de validation humaine d'abord, sur le seul rapport des cantines.

1. **Retirer une fiche** (§3). Sans cela, une erreur publiée ne peut pas être corrigée à temps. Petit changement.
2. **Fiche « à revoir » si le PDF change** (§7). Réutilise l'empreinte déjà calculée.
3. **Vérification de l'extraction** (§2) : chaque passage retrouvé à sa page dans le PDF, marque « incertain », publication bloquée tant qu'un passage utilisé est incertain.
4. **Prompt v2 depuis l'annexe 10** (§5). **Bloqué : il me faut le texte de l'annexe.**
5. **Contrôle de fidélité par alertes** (§2), contre les passages originaux, avec un jeu de brouillons piégés. Il sert aussi aux contradictions (§7).
6. **Génération réelle tracée** avec le prompt v2, puis relecture humaine complète.
7. **Compléments de la fiche** (§4) : émetteur et date, carte « Le programme », contacts seulement s'ils sont documentés.
8. **Conditions de réutilisation** (§1) dans le catalogue et dans l'atelier.
9. **Séparer l'évaluation** (§8) : choisir le rapport et les questions du test final, hors du dépôt.
10. **Mentions d'extension** (§9) dans le README.

## Décisions qui vous reviennent

- Fournir le texte de l'**annexe 10**.
- Garder ou non la **fréquence naturelle** (« environ 1 sur 4 ») à côté des pourcentages.
- Valider le **format des ajouts à la fiche** (§4) avant qu'ils soient construits.
- Choisir le **rapport et les questions de l'évaluation finale** (§8).
- Confirmer le **report** de la question sur le corpus.
- **Dépense** : la génération réelle (étape 6) et le contrôle de fidélité (étape 5) appellent un modèle payant. Coût faible pour un rapport, mais à approuver avant.

Aucune suppression ni changement d'architecture n'est proposé.
