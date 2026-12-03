// Notice d'un rapport : la question « puis-je lire une version simple ? » d'abord, puis la provenance.
function panneauFiche(r) {
  const statut = STATUTS[r.summary_status];
  const side = el('aside', '', 'fiche-etat ' + r.summary_status);
  side.setAttribute('aria-labelledby', 'fiche-titre');
  const h = el('h2', 'La fiche en mots simples');
  h.id = 'fiche-titre';
  side.append(h, avecDessin(el('p', '', 'statut ' + r.summary_status), statut.dessin, statut.court));
  if (r.summary_status === 'available') {
    side.append(el('p', 'Le résultat, les chiffres, les points d’attention et les conseils. Relue par une personne.'),
      lien('Lire la fiche', '/f/' + r.summary_key, 'bouton'));
  } else if (r.summary_status === 'pending') {
    side.append(el('p', 'Une proposition est prête. Elle sera publiée ici après sa relecture.'),
      lien('Vous êtes relecteur ? Vérifier la fiche', '/relecture?fiche=' + encodeURIComponent(r.summary_key), 'discret'));
  } else {
    side.append(el('p', 'Aucune fiche simplifiée n’est encore publiée pour ce rapport. Le document original reste accessible.'));
  }
  return side;
}

(async () => {
  const target = document.querySelector('#detail');
  try {
    const id = location.pathname.split('/').filter(Boolean).pop();
    const response = await fetch('/api/rapports/' + encodeURIComponent(id));
    if (!response.ok) throw Error();
    const r = await response.json();
    document.title = r.title + ' | Clair_Eval';

    const tete = el('div', '', 'notice-tete');
    tete.append(el('h1', fr(r.title)),
      el('p', r.organisation + ' · ' + r.type + ' · ' + r.year + ' · ' + r.categories.join(', '), 'themes-ligne'));

    const corps = el('section', '', 'notice-corps');
    corps.setAttribute('aria-labelledby', 'apropos');
    const h = el('h2', 'À propos du document');
    h.id = 'apropos';
    const infos = el('dl', '', 'infos');
    for (const [label, text] of [['Organisme', r.organisation], ['Année', r.year + ' (' + r.year_note + ')'], ['Période étudiée', r.period],
      ['Régions', r.zones.join(', ')], ['Langue du document', r.language], ['Lien vérifié le', dateFr(r.checked_on)]]) {
      const ligne = el('div');
      ligne.append(el('dt', label), el('dd', text));
      infos.append(ligne);
    }
    const actions = el('div', '', 'actions');
    actions.append(avecDessin(lien('', r.source_url, 'bouton', true), 'source', 'Consulter la source officielle'));
    if (r.pdf_url) actions.append(avecDessin(lien('', r.pdf_url, 'bouton secondaire', true), 'source',
      r.id === 'strategie-pam-2025' ? 'Ouvrir le rapport succinct (PDF)' : 'Ouvrir le document (PDF)'));
    corps.append(h, el('p', r.description, 'chapeau'), infos, actions,
      el('p', 'Les liens ouvrent le site de l’organisme. Cette présentation décrit le sujet du rapport, pas ses résultats.', 'note'));
    if (r.type === 'Rapport annuel') corps.append(el('p', 'Ce bilan décrit les activités de l’organisme. Il ne constitue pas une évaluation indépendante de leurs effets.', 'avis'));

    const colonnes = el('div', '', 'notice');
    colonnes.append(panneauFiche(r), corps);
    target.replaceChildren(tete, colonnes);
  } catch {
    target.replaceChildren(el('h1', 'Rapport indisponible'), el('p', 'La notice ne peut pas être chargée. Réessayez depuis le catalogue.'),
      lien('Revenir au catalogue', '/', 'bouton'));
  }
})();
