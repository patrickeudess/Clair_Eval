# Test exploratoire — 12 à 15 participants

Ne pas enregistrer nom, téléphone, adresse, GPS ou identifiant d'appareil.
Expliquer le caractère volontaire et expérimental, recueillir le consentement selon
le protocole du mémoire. Ne pas présenter la fiche comme une communication du PAM.
Utiliser une instance séparée avec une fiche effectivement relue et publiée.

1. Trouver et lire la fiche des cantines.
2. Expliquer à voix haute le résultat principal.
3. Retrouver le passage qui indique les 25 jours.
4. Répondre : s'agit-il d'un objectif ou d'un résultat réalisé ?
5. Répondre : le rapport dit-il qu'aucun repas n'a été servi ? (Non.)
6. Identifier le destinataire de la recommandation (PAM) et une réserve.
7. Tester le lien de partage sans obligation d'envoyer un message.
8. Remplir le SUS, de 1 (pas du tout d'accord) à 5 (tout à fait d'accord).

Relever réussite, difficultés et compréhension, sans identité. Le SUS mesure
l'utilisabilité perçue, pas la fidélité du texte ni son effet causal. Les résultats
sont exploratoires ; ne pas généraliser à la population ivoirienne.

## SUS — formulation française de travail à harmoniser avec le mémoire
1. Je pense que j'aimerais utiliser ce système fréquemment.
2. J'ai trouvé ce système inutilement complexe.
3. J'ai trouvé ce système facile à utiliser.
4. Je pense avoir besoin d'une aide technique pour utiliser ce système.
5. Les différentes fonctions de ce système sont bien intégrées.
6. J'ai trouvé trop d'incohérences dans ce système.
7. La plupart des personnes apprendraient rapidement à utiliser ce système.
8. J'ai trouvé ce système très contraignant à utiliser.
9. Je me suis senti à l'aise en utilisant ce système.
10. J'ai dû apprendre beaucoup de choses avant de pouvoir utiliser ce système.

Utiliser une traduction validée adaptée au protocole avant une étude formelle.
CSV : item1,item2,item3,item4,item5,item6,item7,item8,item9,item10.
Calcul : items impairs réponse − 1 ; pairs 5 − réponse ; somme × 2,5.
`python scripts/calculer_sus.py reponses.csv`. Quartiles inclusifs documentés.
Les questions libres et signalements sont hors de cette première version.
