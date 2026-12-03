const zone = document.querySelector('#publication'), titre = document.querySelector('#titre'), intro = document.querySelector('#intro');

function afficher(data) {
  // « Sujet : précision » devient un titre court et une ligne dessous.
  const [sujet, ...precision] = data.source.title.split(/\s:\s/);
  titre.textContent = sujet;
  if (precision.length) {
    const p = precision.join(' : ');
    intro.before(el('p', p.charAt(0).toUpperCase() + p.slice(1), 'sujet'));
  }
  // Le tampon de confiance : relue par une personne, avec le rapport d'origine à portée de main.
  const tampon = el('div', '', 'tampon');
  tampon.append(avecDessin(el('p', '', 'statut available'), 'relue', 'Relue par une personne'),
    avecDessin(lien('', data.source.url, 'discret', true), 'source', 'Rapport original'));
  intro.before(tampon);
  intro.textContent = 'Touchez une question. Lisez ou écoutez la réponse.';
  const cles = Object.keys(CHAMPS), choix = el('nav', '', 'choix'), carte = el('section', '', 'feuille');
  choix.setAttribute('aria-label', 'Les quatre questions');
  carte.setAttribute('aria-labelledby', 'question');
  const boutons = cles.map((cle, i) => {
    const b = bouton('', () => montrer(i, true));
    b.append(dessin(cle), el('span', CHAMPS[cle].court));
    choix.append(b);
    return b;
  });

  function montrer(i, deplacer) {
    Voix.stop();
    const cle = cles[i];
    boutons.forEach((b, j) => j === i ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current'));
    const h = el('h2', CHAMPS[cle].question);
    h.id = 'question';
    h.tabIndex = -1;
    const tete = el('div', '', 'tete');
    tete.append(h, Voix.bouton(() => [CHAMPS[cle].question, data.content[cle]]));
    const preuve = el('details');
    preuve.append(el('summary', 'D’où vient cette information ?'));
    for (const p of passagesDuChamp(data.source, cle)) preuve.append(passage(p, data.source.url));
    const bas = el('div', '', 'actions');
    if (i) bas.append(bouton('Retour', () => montrer(i - 1, true), 'secondaire retour'));
    if (i < cles.length - 1) bas.append(bouton('Suivant', () => montrer(i + 1, true)));
    else {
      const partage = el('a', 'Partager sur WhatsApp', 'bouton');
      partage.href = 'https://wa.me/?text=' + encodeURIComponent('Clair_Eval — ' + data.source.title + ' : ' + location.origin + location.pathname);
      partage.target = '_blank';
      partage.rel = 'noopener';
      bas.append(partage);
    }
    carte.replaceChildren(tete, texteAere(data.content[cle]), preuve, bas);
    if (deplacer) {
      h.focus({ preventScroll: true });
      // Les onglets restent collés en haut : placer la carte juste en dessous, jamais derrière eux.
      window.scrollTo({ top: carte.getBoundingClientRect().top + window.scrollY - choix.offsetHeight - 8 });
    }
  }

  const complements = el('div', '', 'complements');
  for (const [cle, partie] of Object.entries(COMPLEMENTS)) {
    if (!data.content[cle]) continue;
    const d = el('details', '', 'bloc-replie');
    const preuve = el('details');
    preuve.append(el('summary', 'D’où vient cette information ?'));
    for (const p of passagesDuChamp(data.source, cle)) preuve.append(passage(p, data.source.url));
    d.append(el('summary', partie.question), texteAere(data.content[cle]), preuve);
    complements.append(d);
  }
  const notes = el('div', '', 'notes');
  // Un rapport d'activité n'est pas une évaluation : le dire sans le cacher dans un volet.
  if (data.source.nature) notes.append(el('p', fr('Type de document : ' + data.source.nature + '.')));
  notes.append(el('p', 'Fiche ' + data.mention + '. Version ' + data.version + '.'),
    el('p', 'Cette fiche n’est pas un document officiel.'));
  const details = el('details');
  details.append(el('summary', 'À propos du rapport'));
  if (data.source.emetteur) details.append(el('p', fr('Émetteur : ' + data.source.emetteur)));
  if (data.source.report_date) details.append(el('p', fr('Date du rapport : ' + data.source.report_date)));
  details.append(el('p', data.source.period), el('p', fr('Référence : ' + data.source.references)), lien('Ouvrir le rapport original', data.source.url, '', true));
  notes.append(details);
  zone.replaceChildren(choix, carte, complements, notes);
  montrer(0, false);
}

(async () => {
  try {
    const cle = location.pathname.split('/').filter(Boolean).pop();
    const r = await fetch('/api/publication?fiche=' + encodeURIComponent(cle));
    if (!r.ok) throw Error();
    const data = await r.json();
    if (data.published) { afficher(data); return; }
    if (data.retiree) {
      const retiree = el('section', '', 'feuille');
      retiree.append(el('h2', 'Cette fiche est retirée'),
        el('p', 'Une personne l’a retirée le ' + dateFr(data.retiree.date.slice(0, 10)) + ' pour la vérifier à nouveau.'),
        el('p', 'Elle reviendra seulement après une nouvelle relecture. Le rapport original reste disponible.'),
        lien('Lire le rapport original', data.retiree.rapport, 'bouton secondaire', true));
      zone.replaceChildren(retiree);
      return;
    }
    const vide = el('section', '', 'feuille');
    vide.append(el('h2', 'Cette fiche n’est pas encore publiée'),
      el('p', 'Une personne la vérifie avant de la publier.'),
      lien('Voir tous les rapports', '/', 'bouton secondaire'));
    zone.replaceChildren(vide);
  } catch {
    const erreur = el('section', '', 'feuille');
    erreur.append(el('h2', 'La fiche ne s’ouvre pas'), el('p', 'Vérifiez votre connexion, puis réessayez.'),
      bouton('Réessayer', () => location.reload()));
    zone.replaceChildren(erreur);
  }
})();
