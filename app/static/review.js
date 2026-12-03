// Atelier guidé : une question par écran. Les règles de publication restent côté serveur.
// Fiche choisie dans l'adresse (?fiche=…) ; sans elle, l'atelier propose la liste des fiches.
const FICHE = new URLSearchParams(location.search).get('fiche');
let token = '', donnees = null, current = null, etape = 'debut', enCorrection = false, openPrototype = false;
const $ = s => document.querySelector(s), champs = ORDRE;
// Une réponse ne vaut que pour le texte exact qui a été comparé.
let reponses = {}, saisie = {};
const NOTES = [
  [2, 'Oui, c’est pareil', 'bon'],
  [1, 'Pas tout à fait', 'moyen'],
  [0, 'Non, c’est faux', 'faux'],
];
const ERREURS = {
  'chiffre modifié': 'Un chiffre est faux',
  'constat inversé': 'Le sens est inversé',
  'recommandation inventée': 'Un conseil est inventé',
  'autre erreur grave': 'Une autre erreur grave',
};
const nettoyer = () => { reponses = {}; saisie = { pseudo: saisie.pseudo || '', justification: '', confirme: false, motif: '' }; };
nettoyer();

const avis = $('#message');
// Le message s'insère juste avant l'élément concerné : il ne recouvre jamais une réponse.
function message(text, ok = false, cible = null) {
  cible ??= text && !ok ? $('#etape .actions') : null;
  if (cible) cible.before(avis); else $('#main').prepend(avis);
  avis.className = text ? 'avis' + (ok ? ' reussi' : '') : '';
  avis.textContent = text;
  if (text && !ok) avis.scrollIntoView({ block: 'start' });
}
async function api(path, method = 'GET', body) {
  let r;
  try {
    r = await fetch(path, { method, headers: { Authorization: 'Bearer ' + token, ...(body ? { 'Content-Type': 'application/json' } : {}) }, body: body ? JSON.stringify(body) : undefined });
  } catch { throw Error('Pas de connexion. Vérifiez votre réseau, puis réessayez.'); }
  if (!r.ok) {
    let d;
    try { d = await r.json(); } catch {}
    if (r.status === 409) throw Error('Quelqu’un a modifié la fiche. Rechargez la page pour voir le nouveau texte.');
    if (typeof d?.detail !== 'string') throw Error('Quelque chose n’est pas bien rempli. Vérifiez, puis réessayez.');
    throw Error(d.detail.startsWith('Aucun fournisseur configuré') ? 'La préparation automatique n’est pas activée. Vous pouvez corriger le texte vous-même.' : d.detail);
  }
  return r;
}
const reponse = c => reponses[c]?.texte === current.content[c] ? reponses[c] : null;
const anomalies = () => {
  const c = current.checks, nom = f => '« ' + PARTIES[f].court + ' »';
  return [...c.nouveaux.map(n => 'Le nombre ' + n + ' est dans la fiche, mais pas dans le rapport.'),
    ...c.manquants.map(n => 'Le nombre ' + n + ' est dans le rapport, mais pas dans la fiche.'),
    ...c.deplaces.map(d => 'Le nombre ' + d.nombre + ' est dans ' + nom(d.champ) + '. On l’attend dans ' + d.attendus.map(nom).join(' ou ') + '.')];
};
const etapes = () => ['debut', ...champs, ...(anomalies().length ? ['nombres'] : []), 'decision'];

const DROITS = {
  a_verifier: 'Droits de reproduction à vérifier avant de publier.',
  permission_requise: 'Publication bloquée : l’organisme exige une autorisation écrite pour reproduire ce rapport.',
};
function ouvrirAtelier() {
  $('#login')?.remove();
  $('#atelier').hidden = false;
  $('#logout').hidden = openPrototype;
}
// Sans fiche choisie : la liste, chaque fiche avec son état et ses droits. Rend false : rien d'autre à afficher.
async function choisir() {
  const { fiches } = await (await api('/api/fiches')).json();
  ouvrirAtelier();
  $('#progres').hidden = true;
  document.querySelector('.outils').hidden = true;
  const liste = el('ul', '', 'liste-fiches');
  for (const f of fiches) {
    const li = el('li');
    li.append(lien(fr(f.titre), '/relecture?fiche=' + encodeURIComponent(f.cle)),
      el('p', f.organisation + ' · ' + (f.publiee ? 'publiée (version ' + f.publiee + ')' : 'à vérifier'), 'meta'));
    if (DROITS[f.reutilisation.statut]) li.append(el('p', DROITS[f.reutilisation.statut], 'droits'));
    liste.append(li);
  }
  $('#etape').replaceChildren(el('h1', 'Choisissez une fiche à vérifier'),
    el('p', 'Chaque fiche est un brouillon préparé par l’IA. Rien n’est public avant votre décision.'), liste);
  return false;
}

async function load() {
  if (!FICHE) return choisir();
  donnees = await (await api('/api/atelier?fiche=' + encodeURIComponent(FICHE))).json();
  current = donnees.versions[0];
  // Versions enregistrées avant ce réglage : utiliser celui du corpus actuel.
  current.source.passages_par_champ ??= donnees.passages_par_champ;
  enCorrection = false;
  ouvrirAtelier();
  $('#accueil').textContent = donnees.published_version ? 'Lire la fiche publiée' : 'Page d’accueil';
  $('#accueil').href = donnees.published_version ? '/f/' + FICHE : '/';
  outils();
  return true;
}
function aller(vers, deplacer = true) {
  Voix.stop();
  enCorrection = false;
  if (!etapes().includes(vers)) vers = 'decision';
  etape = vers;
  afficher(deplacer);
}
function voisin(sens) { const l = etapes(); aller(l[l.indexOf(etape) + sens]); }

function afficher(deplacer = true) {
  message('');
  const l = etapes(), n = l.indexOf(etape), total = l.length - 1;
  $('#progres').hidden = n < 1;
  $('#progres-texte').textContent = 'Étape ' + n + ' sur ' + total;
  $('#progres-barre').max = total;
  $('#progres-barre').value = Math.max(n, 0);
  const zone = $('#etape');
  const ecrans = { debut, nombres, decision, fin, retrait, retiree };
  zone.replaceChildren(...(ecrans[etape] ? ecrans[etape]() : question(etape)));
  if (deplacer) {
    const h = zone.querySelector('h1');
    h.tabIndex = -1;
    h.focus({ preventScroll: true });
    scrollTo(0, 0);
  }
}
function bas(...boutons) {
  const d = el('div', '', 'actions');
  d.append(...boutons);
  return d;
}

function debut() {
  const publiee = donnees.published_version === current.id;
  const refusee = !publiee && donnees.reviews.some(r => r.version_id === current.id && r.payload.decision === 'refuser');
  const liste = el('ol', '', 'consignes');
  for (const t of ['Lisez le texte de la fiche.', 'Comparez-le avec le rapport.', 'Dites si c’est pareil.']) liste.append(el('li', t));
  const retour = [el('h1', publiee ? 'Cette fiche est publiée' : 'Vérifiez une fiche'),
    el('p', current.source.title, 'sujet')];
  const droits = donnees.reutilisation;
  if (DROITS[droits?.statut]) retour.push(el('p', DROITS[droits.statut] + (droits.note ? ' ' + droits.note : ''), 'avis'));
  if (current.source.nature) retour.push(el('p', 'Type de document : ' + current.source.nature + '.'));
  if (refusee) retour.push(el('p', 'Cette version a déjà été refusée. Vous pouvez la corriger.'));
  retour.push(liste, el('p', 'Il y a ' + champs.length + ' questions, puis votre décision.'));
  const trace = tracabilite(current);
  if (trace?.ambiguites?.length) {
    const points = el('ul', '', 'constats');
    for (const a of trace.ambiguites) points.append(el('li', a));
    retour.push(el('h2', 'L’IA signale des points à vérifier'), points);
  }
  const manquantes = champs.filter(c => !(current.content[c] || '').trim());
  if (manquantes.length) {
    const noms = manquantes.map(c => '« ' + PARTIES[c].court.toLowerCase() + ' »').join(' et ');
    const bloc = el('div', '', 'avis');
    bloc.append(el('p', 'Cette version date d’avant la fiche en six parties : il manque ' + noms + '. Sans elles, la fiche ne peut pas être publiée.'));
    const propose = donnees.brouillon_propose || {};
    if (manquantes.every(c => (propose[c] || '').trim())) {
      bloc.append(el('p', 'Un texte est proposé pour ces parties (brouillon préparé par l’IA). Vous le vérifierez ensuite, comme le reste.'),
        bouton('Reprendre le texte proposé', async e => {
          e.target.disabled = true;
          try {
            const content = { ...current.content };
            for (const c of manquantes) content[c] = propose[c];
            await api('/api/versions/' + current.id + '/corriger', 'POST', { content, correction: 'Parties ' + noms + ' reprises du brouillon proposé, à vérifier.' });
            nettoyer();
            await load();
            aller('debut');
            message('C’est fait. Vérifiez maintenant les six parties.', true);
          } catch (err) { message(err.message); e.target.disabled = false; }
        }, 'secondaire'));
    } else bloc.append(el('p', 'Écrivez-les pendant la vérification avec « Corriger ce texte ».'));
    retour.push(bloc);
  }
  const actions = bas(bouton(publiee ? 'Vérifier à nouveau' : 'Commencer', () => aller('resultat')));
  if (publiee) { const a = el('a', 'Voir la fiche publiée', 'bouton secondaire'); a.href = '/f/' + FICHE; actions.append(a); }
  actions.append(lien('Choisir une autre fiche', '/relecture', 'discret'));
  if (!donnees.published_version) return [...retour, actions];
  // Une fiche publiée peut toujours être retirée, même pendant qu'une correction attend d'être relue.
  const alerte = el('div', '', 'retirer');
  alerte.append(el('p', publiee ? 'Une erreur dans la fiche publiée ?' : 'Une ancienne version de cette fiche est en ligne (version ' + donnees.published_version + ').'),
    bouton('Retirer la fiche publiée', () => { etape = 'retrait'; afficher(); }, 'secondaire'));
  return [...retour, actions, alerte];
}

function question(c) {
  const h = el('h1', 'Est-ce que c’est pareil ?'), colonnes = el('div', '', 'comparer');
  const fiche = el('section', '', 'bloc'), rapport = el('section', '', 'bloc rapport');
  const source = passagesDuChamp(current.source, c), autres = current.source.passages.filter(p => !source.includes(p));
  const tete1 = el('div', '', 'tete'), tete2 = el('div', '', 'tete');
  const vide = !(current.content[c] || '').trim();
  tete1.append(el('h2', 'La fiche : ' + PARTIES[c].court.toLowerCase()));
  if (!vide) tete1.append(Voix.bouton(() => [current.content[c]]));
  tete2.append(el('h2', 'Le rapport'), Voix.bouton(() => source.map(p => p.text)));
  fiche.append(tete1);
  if (enCorrection) fiche.append(correction(c));
  else {
    const t = el('div', '', 'texte');
    if (vide) t.append(el('p', 'Cette partie manque. Touchez « Corriger ce texte » pour l’écrire.'));
    else for (const p of phrases(current.content[c])) t.append(el('p', p));
    fiche.append(t, bouton('Corriger ce texte', () => { Voix.stop(); enCorrection = true; afficher(false); $('#nouveau-texte').focus(); }, 'discret'));
  }
  rapport.append(tete2, ...source.map(p => passage(p, current.source.url)));
  if (autres.length) {
    const d = el('details');
    d.append(el('summary', 'Voir les autres passages'), ...autres.map(p => passage(p, current.source.url)));
    rapport.append(d);
  }
  colonnes.append(fiche, rapport);
  if (enCorrection) return [h, colonnes];

  const choix = el('fieldset', '', 'reponses');
  choix.append(el('legend', 'La fiche dit-elle la même chose que le rapport ?'));
  const suite = el('div'), donne = reponse(c);
  const erreurs = () => {
    suite.replaceChildren();
    const r = reponse(c);
    if (!r || r.note === 2) return;
    suite.append(el('p', 'Vous pouvez corriger le texte, ou continuer.'));
    if (r.note) return;
    const f = el('fieldset', '', 'erreurs');
    f.append(el('legend', 'Quelle erreur voyez-vous ?'));
    for (const [valeur, texte] of Object.entries(ERREURS)) {
      const label = el('label'), i = el('input');
      i.type = 'checkbox';
      i.name = 'grave';
      i.value = valeur;
      i.checked = r.erreurs.includes(valeur);
      i.onchange = () => { r.erreurs = [...f.querySelectorAll('input:checked')].map(x => x.value); };
      label.append(i, el('span', texte));
      f.append(label);
    }
    suite.append(f);
  };
  for (const [note, texte, cls] of NOTES) {
    const label = el('label', '', cls), i = el('input');
    i.type = 'radio';
    i.name = 'note-' + c;
    i.value = note;
    i.checked = donne?.note === note;
    i.onchange = () => { reponses[c] = { note, texte: current.content[c], erreurs: [] }; saisie.confirme = false; message(''); erreurs(); };
    label.append(i, el('span', texte));
    choix.append(label);
  }
  erreurs();
  return [h, colonnes, choix, suite, bas(bouton('Retour', () => voisin(-1), 'secondaire retour'), bouton('Suivant', () => {
    if (!reponse(c)) { choix.querySelector('input').focus({ preventScroll: true }); message('Choisissez une réponse avant de continuer.', false, choix); return; }
    voisin(1);
  }))];
}

function champTexte(id, texte, valeur, balise = 'textarea') {
  const label = el('label', texte), zone = el(balise);
  label.htmlFor = id;
  zone.id = id;
  zone.value = valeur;
  return [label, zone];
}
function correction(c) {
  const form = el('form', '', 'correction'), initial = current.content[c] || '';
  const [l1, texte] = champTexte('nouveau-texte', 'Écrivez le bon texte', initial);
  const [l2, pourquoi] = champTexte('pourquoi', 'Pourquoi ce changement ?', '', 'input');
  texte.rows = 9;
  const envoyer = el('button', 'Enregistrer');
  form.append(l1, texte, l2, pourquoi, bas(bouton('Annuler', () => { enCorrection = false; afficher(); }, 'secondaire'), envoyer));
  form.onsubmit = async e => {
    e.preventDefault();
    if (texte.value.trim() === initial.trim()) { message('Le texte n’a pas changé. Modifiez-le, ou touchez Annuler.', false, l1); return; }
    if (texte.value.trim().length < 10) { message('Le texte est trop court.', false, l1); return; }
    if (pourquoi.value.trim().length < 5) { pourquoi.focus({ preventScroll: true }); message('Dites en quelques mots pourquoi vous changez le texte.', false, l2); return; }
    envoyer.disabled = true;
    try {
      await api('/api/versions/' + current.id + '/corriger', 'POST', { content: { ...current.content, [c]: texte.value }, correction: pourquoi.value });
      saisie.justification = '';
      saisie.confirme = false;
      await load();
      afficher();
      message('Correction enregistrée. Répondez maintenant à la question.', true);
    } catch (err) { message(err.message); envoyer.disabled = false; }
  };
  return form;
}

function nombres() {
  const liste = el('ul', '', 'constats');
  for (const t of anomalies()) liste.append(el('li', t));
  const [label, zone] = champTexte('justification', 'Expliquez pourquoi c’est normal', saisie.justification);
  zone.rows = 4;
  zone.oninput = () => { saisie.justification = zone.value; };
  return [el('h1', 'Des chiffres à vérifier'), el('p', 'L’ordinateur a trouvé une différence. S’il a raison, revenez corriger le texte.'), liste, label, zone,
    bas(bouton('Retour', () => voisin(-1), 'secondaire retour'), bouton('Suivant', () => voisin(1)))];
}

function decision() {
  const manque = champs.find(c => !reponse(c));
  if (manque) {
    const p = el('p', 'Il manque une réponse : ' + PARTIES[manque].court.toLowerCase() + '.');
    return [el('h1', 'Presque fini'), p, bas(bouton('Répondre', () => aller(manque)))];
  }
  const problemes = champs.filter(c => reponse(c).note < 2);
  // Une partie vide ne peut pas être publiée, même si le relecteur a répondu « pareil ».
  const vides = champs.filter(c => !(current.content[c] || '').trim());
  const nombresFlous = anomalies().length && saisie.justification.trim().length < 20;
  const possible = !problemes.length && !nombresFlous && !vides.length;
  const resume = el('ul', '', 'resume');
  for (const c of champs) {
    const li = el('li'), [, texte, cls] = NOTES.find(n => n[0] === reponse(c).note);
    li.append(el('span', PARTIES[c].court), el('strong', texte, cls), bouton('Revoir', () => aller(c), 'discret'));
    li.lastChild.setAttribute('aria-label', 'Revoir : ' + PARTIES[c].court);
    resume.append(li);
  }
  const contenu = [el('h1', possible ? 'Publier cette fiche ?' : 'La fiche n’est pas prête'), resume];
  if (!possible) {
    // Les raisons restent à côté des boutons : c'est là que le relecteur cherche pourquoi « Publier » manque.
    const raisons = el('div', '', 'avis raisons');
    raisons.append(el('h2', 'Pourquoi vous ne pouvez pas publier'));
    const liste = el('ul');
    const raison = (texte, action, faire) => {
      const li = el('li', texte + ' ');
      li.append(bouton(action, faire, 'discret'));
      liste.append(li);
    };
    for (const c of vides) raison('La partie « ' + PARTIES[c].court.toLowerCase() + ' » est vide.', 'L’écrire', () => aller(c));
    for (const c of problemes) if (!vides.includes(c)) raison('« ' + PARTIES[c].court + ' » : vous avez répondu « ' + NOTES.find(n => n[0] === reponse(c).note)[1] + ' ».', 'Corriger le texte', () => aller(c));
    if (nombresFlous) raison('Un chiffre signalé n’est pas expliqué.', 'Expliquer le chiffre', () => aller('nombres'));
    raisons.append(liste, el('p', 'Corrigez, puis répondez « Oui, c’est pareil ». Sinon, refusez la fiche : elle restera non publiée.'));
    contenu.push(raisons);
  }
  const [label, pseudo] = champTexte('pseudo', 'Votre surnom', saisie.pseudo, 'input');
  pseudo.maxLength = 60;
  pseudo.autocomplete = 'off';
  pseudo.oninput = () => { saisie.pseudo = pseudo.value; };
  const aide = el('p', 'Ne mettez pas votre vrai nom. Lettres, chiffres, espaces ou tirets seulement.', 'aide');
  aide.id = 'aide-pseudo';
  pseudo.setAttribute('aria-describedby', aide.id);
  contenu.push(label, aide, pseudo);
  const boutons = [bouton('Refuser la fiche', () => envoyer('refuser'), possible ? 'secondaire' : ''), bouton('Retour', () => voisin(-1), 'secondaire retour')];
  if (possible) {
    const l = el('label', '', 'confirme'), i = el('input');
    i.type = 'checkbox';
    i.id = 'confirmed';
    i.checked = saisie.confirme;
    i.onchange = () => { saisie.confirme = i.checked; };
    l.append(i, el('span', 'J’ai bien comparé la fiche avec le rapport : les dates, les personnes et les limites.'));
    contenu.push(l, el('p', 'Après publication, tout le monde pourra lire la fiche.'));
    boutons.unshift(bouton('Publier la fiche', () => envoyer('publier')));
  }
  return [...contenu, bas(...boutons)];
}
async function envoyer(choix) {
  if (!/^[\p{L}\p{N}_ -]{2,60}$/u.test(saisie.pseudo.trim())) { $('#pseudo').focus({ preventScroll: true }); message('Votre surnom ne peut contenir que des lettres, des chiffres, des espaces ou des tirets (2 caractères minimum). Enlevez par exemple « ? » ou « ! ».', false, $('label[for=pseudo]')); return; }
  if (choix === 'publier' && !saisie.confirme) { $('#confirmed').focus({ preventScroll: true }); message('Cochez la case pour dire que vous avez bien comparé.', false, $('.confirme')); return; }
  const boutons = [...$('#etape').querySelectorAll('button')];
  boutons.forEach(b => { b.disabled = true; });
  try {
    await api('/api/versions/' + current.id + '/relire', 'POST', {
      pseudonyme: saisie.pseudo.trim(),
      chiffres: reponse('chiffres').note,
      // Les constats regroupent résultat, programme, points d'attention et responsables : la note la plus basse compte.
      constats: Math.min(...['resultat', 'contexte', 'limites', 'contact'].map(c => reponse(c).note)),
      recommandations: reponse('recommandations').note,
      erreurs_graves: [...new Set(champs.flatMap(c => reponse(c).erreurs))],
      justification_nombres: saisie.justification,
      confirmation_sources: saisie.confirme,
      decision: choix,
    });
    nettoyer();
    await load();
    etape = 'fin';
    afficher();
  } catch (err) { message(err.message); boutons.forEach(b => { b.disabled = false; }); }
}
function retrait() {
  const [l1, pseudo] = champTexte('pseudo', 'Votre surnom', saisie.pseudo, 'input');
  const [l2, motif] = champTexte('motif', 'Pourquoi la retirer ?', saisie.motif);
  pseudo.maxLength = 60;
  pseudo.autocomplete = 'off';
  pseudo.oninput = () => { saisie.pseudo = pseudo.value; };
  motif.rows = 4;
  motif.oninput = () => { saisie.motif = motif.value; };
  const valider = bouton('Retirer la fiche', async () => {
    if (!/^[\p{L}\p{N}_ -]{2,60}$/u.test(saisie.pseudo.trim())) { pseudo.focus({ preventScroll: true }); message('Écrivez un surnom : 2 lettres ou plus, sans signe spécial.', false, l1); return; }
    if (saisie.motif.trim().length < 20) { motif.focus({ preventScroll: true }); message('Expliquez le problème en une phrase (20 caractères minimum).', false, l2); return; }
    valider.disabled = true;
    try {
      await api('/api/retirer', 'POST', { pseudonyme: saisie.pseudo.trim(), motif: saisie.motif.trim(), fiche: FICHE });
      saisie.motif = '';
      await load();
      etape = 'retiree';
      afficher();
    } catch (err) { message(err.message); valider.disabled = false; }
  });
  return [el('h1', 'Retirer la fiche publiée ?'),
    el('p', 'Plus personne ne pourra la lire. Le public verra que la fiche est retirée, avec le lien vers le rapport original.'),
    el('p', 'Rien n’est effacé : la fiche et vos raisons restent dans le journal. Elle pourra être publiée à nouveau après une nouvelle vérification.'),
    l1, pseudo, l2, motif, bas(valider, bouton('Annuler', () => aller('debut'), 'secondaire'))];
}
function retiree() {
  return [el('h1', 'C’est fait. La fiche est retirée.'), el('p', 'Le public ne la voit plus. Corrigez-la, puis vérifiez-la à nouveau pour la republier.'),
    bas(bouton('Revenir au début', () => aller('debut'), 'secondaire'))];
}
function fin() {
  const publiee = donnees.published_version === current.id && donnees.reviews[0]?.payload.decision === 'publier';
  const actions = bas();
  if (publiee) { const a = el('a', 'Voir la fiche', 'bouton'); a.href = '/f/' + FICHE; actions.append(a); }
  actions.append(bouton('Revenir au début', () => aller('debut'), 'secondaire'));
  return [el('h1', publiee ? 'C’est fait. La fiche est publiée.' : 'C’est noté. La fiche est refusée.'),
    el('p', publiee ? 'Tout le monde peut la lire. Merci !' : 'Rien de nouveau n’est publié. Merci pour votre vérification.'), actions];
}

// Le tableau de traçabilité vient de la réponse brute du prompt v2 ; les autres versions n'en ont pas.
function tracabilite(v) {
  try { const r = JSON.parse(v.raw); return Array.isArray(r.tracabilite) ? r : null; } catch { return null; }
}
function tableauTrace(lignes) {
  const table = el('table', '', 'trace'), tete = el('tr');
  for (const t of ['Élément essentiel', 'Passage source et repère', 'Reformulation proposée', 'Point à vérifier']) tete.append(el('th', t));
  const thead = el('thead'), tbody = el('tbody');
  thead.append(tete);
  for (const l of lignes) {
    const tr = el('tr');
    for (const k of ['element', 'passage', 'reformulation', 'a_verifier']) tr.append(el('td', l[k] || '—'));
    tbody.append(tr);
  }
  table.append(thead, tbody);
  const cadre = el('div', '', 'trace-cadre');
  cadre.append(table);
  return [el('p', 'Préparé par l’IA : à vérifier comme le reste.'), cadre];
}
function outils() {
  const date = v => new Date(v.created_at).toLocaleString('fr-FR', { dateStyle: 'long', timeStyle: 'short' });
  $('#version').textContent = 'Version ' + current.id + ', enregistrée le ' + date(current) + '.';
  $('#facts').replaceChildren(...current.source.facts.map(f => {
    const d = el('div', '', 'fait');
    d.append(el('h3', f.id + ' : ' + f.type));
    for (const [k, v] of Object.entries(f)) if (!['id', 'type'].includes(k)) d.append(el('p', k + ' : ' + (k === 'champs' ? v.map(c => PARTIES[c].court).join(', ') : v)));
    return d;
  }));
  const trace = tracabilite(current);
  $('#trace').replaceChildren(...(trace ? tableauTrace(trace.tracabilite) : [el('p', 'Pas de tableau pour cette version : elle n’a pas été préparée avec le prompt v2.')]));
  $('#history').replaceChildren(...donnees.versions.map(v => {
    const d = el('details');
    d.append(el('summary', 'Version ' + v.id + ', ' + date(v)), el('p', v.correction));
    for (const c of champs) if (v.content[c]) d.append(el('h3', PARTIES[c].court), el('p', v.content[c]));
    const relectures = donnees.reviews.filter(r => r.version_id === v.id);
    d.append(el('h3', 'Décisions'));
    if (!relectures.length) d.append(el('p', 'Aucune décision pour cette version.'));
    for (const r of relectures) {
      const p = r.payload;
      d.append(el('p', p.pseudonyme + ' : ' + (p.decision === 'publier' ? 'publiée' : 'refusée') + ', ' + date(r) + '. Chiffres ' + p.chiffres + '/2, constats ' + p.constats + '/2, conseils ' + p.recommandations + '/2.'));
      if (p.erreurs_graves.length) d.append(el('p', 'Erreurs : ' + p.erreurs_graves.join(', ') + '.'));
      if (p.justification_nombres) d.append(el('p', 'Explication : ' + p.justification_nombres));
    }
    for (const r of donnees.retraits.filter(r => r.version_id === v.id)) {
      d.append(el('p', r.payload.pseudonyme + ' : retirée, ' + date(r) + '. Raison : ' + r.payload.motif));
    }
    return d;
  }));
}

$('#login').addEventListener('submit', async e => {
  e.preventDefault();
  token = $('#token').value;
  try { if (await load()) aller('debut'); message(''); } catch (err) { token = ''; message(err.message); }
});
$('#logout').onclick = () => { token = ''; location.reload(); };
$('#generate').onclick = async () => {
  if (enCorrection) { message('Enregistrez ou annulez votre correction d’abord.', false, $('.outils .actions')); return; }
  $('#generate').disabled = true;
  try { await api('/api/generer?fiche=' + encodeURIComponent(FICHE), 'POST'); await load(); aller('debut'); message('Une nouvelle version est prête à vérifier.', true); } catch (err) { message(err.message, false, $('.outils .actions')); } finally { $('#generate').disabled = false; }
};
for (const format of ['json', 'csv']) $('#' + format).onclick = async () => {
  try {
    const u = URL.createObjectURL(await (await api('/api/export?format=' + format)).blob()), a = el('a');
    a.href = u;
    a.download = 'journal-clair-eval.' + format;
    a.click();
    URL.revokeObjectURL(u);
  } catch (err) { message(err.message, false, $('.outils .actions')); }
};
(async () => {
  try {
    const r = await fetch('/api/config');
    if (!r.ok) throw Error('La page ne s’ouvre pas. Rechargez-la.');
    openPrototype = (await r.json()).open_prototype;
    if (openPrototype) { if (await load()) aller('debut', false); } else $('#login').hidden = false;
  } catch (err) { message(err.message); }
})();
