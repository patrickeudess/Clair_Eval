const reportId = new URLSearchParams(location.search).get('report_id') || 'cantines';
const ficheURL = '/f/' + encodeURIComponent(reportId);
// Atelier guidé : une question par écran. Les règles de publication restent côté serveur.
let token = '', donnees = null, current = null, etape = 'debut', enCorrection = false, openPrototype = false;
const $ = s => document.querySelector(s), champs = Object.keys(CHAMPS);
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
const nettoyer = () => { reponses = {}; saisie = { pseudo: saisie.pseudo || '', justification: '', confirme: false, checklist: {} }; };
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
    path += (path.includes('?') ? '&' : '?') + 'report_id=' + encodeURIComponent(reportId);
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
  const c = current.checks, nom = f => '« ' + CHAMPS[f].court + ' »';
  return [...c.nouveaux.map(n => 'Le nombre ' + n + ' est dans la fiche, mais pas dans le rapport.'),
    ...c.manquants.map(n => 'Le nombre ' + n + ' est dans le rapport, mais pas dans la fiche.'),
    ...c.deplaces.map(d => 'Le nombre ' + d.nombre + ' est dans ' + nom(d.champ) + '. On l’attend dans ' + d.attendus.map(nom).join(' ou ') + '.')];
};
const etapes = () => ['debut', ...champs, ...(anomalies().length ? ['nombres'] : []), 'decision'];

async function load() {
  donnees = await (await api('/api/atelier')).json();
  current = donnees.versions[0];
  // Versions enregistrées avant ce réglage : utiliser celui du corpus actuel.
  current.source.passages_par_champ ??= donnees.passages_par_champ;
  enCorrection = false;
  $('#login')?.remove();
  $('#atelier').hidden = false;
  $('#logout').hidden = openPrototype;
  $('#accueil').textContent = donnees.published_version ? 'Lire la fiche publiée' : 'Page d’accueil';
  $('#accueil').href = donnees.published_version ? ficheURL : '/';
  outils();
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
  zone.replaceChildren(...(etape === 'debut' ? debut() : etape === 'nombres' ? nombres() : etape === 'decision' ? decision() : etape === 'fin' ? fin() : question(etape)));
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
  const retour = [el('h1', publiee ? 'Cette fiche est publiée' : 'Préparer et vérifier une fiche'),
    el('p', current.source.title, 'sujet')];
  if (refusee) retour.push(el('p', 'Cette version a déjà été refusée. Vous pouvez la corriger.'));
  retour.push(el('p', 'Brouillon — à vérifier. Corrigez le texte et ses sources avant de remplir la liste finale de fidélité.'), liste, el('p', 'Comparez les quatre rubriques au rapport. Chaque phrase doit avoir une source.'));
  const actions = bas(bouton(publiee ? 'Vérifier à nouveau' : 'Commencer', () => aller('resultat')));
  if (publiee) { const a = el('a', 'Voir la fiche publiée', 'bouton secondaire'); a.href = ficheURL; actions.append(a); }
  return [...retour, actions];
}

function question(c) {
  const h = el('h1', 'Est-ce que c’est pareil ?'), colonnes = el('div', '', 'comparer');
  const fiche = el('section', '', 'bloc'), rapport = el('section', '', 'bloc rapport');
  const source = passagesDuChamp(current.source, c), autres = current.source.passages.filter(p => !source.includes(p));
  const tete1 = el('div', '', 'tete'), tete2 = el('div', '', 'tete');
  tete1.append(el('h2', 'La fiche : ' + CHAMPS[c].court.toLowerCase()), Voix.bouton(() => [current.content[c]]));
  tete2.append(el('h2', 'Le rapport'), Voix.bouton(() => source.map(p => p.text)));
  fiche.append(tete1);
  if (enCorrection) fiche.append(correction(c));
  else {
    const t = el('div', '', 'texte');
    for (const p of phrases(current.content[c])) t.append(el('p', p));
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
  const form = el('form', '', 'correction'), initial = current.content[c];
  const [l1, texte] = champTexte('nouveau-texte', 'Écrivez le bon texte', initial);
  const [l2, pourquoi] = champTexte('pourquoi', 'Pourquoi ce changement ?', '', 'input');
  texte.rows = 9;
  const sources = el('div');
  let selected = current.source.citations?.[c] || phrases(initial).map(() => current.source.passages_par_champ?.[c] || []);
  function citationsEditor() {
    sources.replaceChildren(el('h3', 'Une source pour chaque phrase'));
    phrases(texte.value).forEach((sentence, index) => {
      const field = el('fieldset'); field.append(el('legend', sentence));
      selected[index] ||= [];
      for (const passage of current.source.passages) {
        const label = el('label'), input = el('input'); input.type = 'checkbox'; input.checked = selected[index].includes(passage.id);
        input.onchange = () => { selected[index] = [...field.querySelectorAll('input:checked')].map(i => i.value); };
        input.value = passage.id; label.append(input, el('span', passage.section + ' — page PDF ' + passage.page_pdf)); field.append(label);
      }
      sources.append(field);
    });
  }
  texte.oninput = () => { selected = phrases(texte.value).map(() => []); citationsEditor(); };
  citationsEditor();
  const envoyer = el('button', 'Enregistrer');
  form.append(l1, texte, sources, l2, pourquoi, bas(bouton('Annuler', () => { enCorrection = false; afficher(); }, 'secondaire'), envoyer));
  form.onsubmit = async e => {
    e.preventDefault();
    if (texte.value.trim().length < 10) { message('Le texte est trop court.', false, l1); return; }
    if (pourquoi.value.trim().length < 5) { pourquoi.focus({ preventScroll: true }); message('Dites en quelques mots pourquoi vous changez le texte.', false, l2); return; }
    envoyer.disabled = true;
    try {
      await api('/api/versions/' + current.id + '/corriger', 'POST', { content: { ...current.content, [c]: texte.value }, correction: pourquoi.value, citations: { ...Object.fromEntries(champs.map(f => [f, current.source.citations?.[f] || phrases(current.content[f]).map(() => current.source.passages_par_champ?.[f] || [])])), [c]: selected.slice(0, phrases(texte.value).length) } });
      nettoyer();
      await load();
      aller('debut');
      message('Correction enregistrée. La nouvelle version doit être relue entièrement.', true);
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
    const p = el('p', 'Il manque une réponse : ' + CHAMPS[manque].court.toLowerCase() + '.');
    return [el('h1', 'Presque fini'), p, bas(bouton('Répondre', () => aller(manque)))];
  }
  const problemes = champs.filter(c => reponse(c).note < 2);
  const nombresFlous = anomalies().length && saisie.justification.trim().length < 20;
  const sourcesManquantes = champs.some(f => { const refs = current.source.citations?.[f] || phrases(current.content[f]).map(() => current.source.passages_par_champ?.[f] || []); return refs.length !== phrases(current.content[f]).length || refs.some(r => !r.length); });
  const possible = !problemes.length && !nombresFlous && !sourcesManquantes;
  const resume = el('ul', '', 'resume');
  for (const c of champs) {
    const li = el('li'), [, texte, cls] = NOTES.find(n => n[0] === reponse(c).note);
    li.append(el('span', CHAMPS[c].court), el('strong', texte, cls), bouton('Revoir', () => aller(c), 'discret'));
    li.lastChild.setAttribute('aria-label', 'Revoir : ' + CHAMPS[c].court);
    resume.append(li);
  }
  const contenu = [el('h1', possible ? 'Publier cette fiche ?' : 'La fiche n’est pas prête'), resume];
  if (sourcesManquantes) contenu.push(el('p', 'Associez un passage source à chaque phrase avec « Revoir », puis « Corriger ce texte ».'));
  if (nombresFlous) {
    const p = el('p', 'Un chiffre n’est pas expliqué. ');
    p.append(bouton('Expliquer le chiffre', () => aller('nombres'), 'discret'));
    contenu.push(p);
  }
  if (problemes.length) contenu.push(el('p', 'Pour publier, les 4 réponses doivent être « Oui ». Corrigez le texte, ou refusez la fiche.'));
  const [label, pseudo] = champTexte('pseudo', 'Votre surnom', saisie.pseudo, 'input');
  pseudo.maxLength = 60;
  pseudo.autocomplete = 'off';
  pseudo.oninput = () => { saisie.pseudo = pseudo.value; };
  const aide = el('p', 'Ne mettez pas votre vrai nom.', 'aide');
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
    const controle = el('fieldset'); controle.id = 'checklist'; controle.append(el('legend', 'Contrôle final de fidélité — obligatoire'));
    const labels = {nombres: 'Chiffres : valeurs, unités, périodes et populations sont fidèles.', pourcentages: 'Les fréquences conservent le pourcentage, la population et les arrondis.', realisation: 'Une réalisation n’est pas présentée comme une utilisation ou un effet.', causalite: 'Les liens de cause à effet respectent ce que le rapport permet d’affirmer.', sources: 'Chaque phrase renvoie à un passage qui la justifie ; aucun fait ni exemple n’est ajouté.', acteurs: 'Les acteurs, territoires et responsabilités sont conservés.', reserves: 'Les limites, incertitudes et résultats négatifs sont conservés.', recommandations: 'Les recommandations et leurs conditions ne sont pas présentées comme des actions réalisées.'};
    for (const [key, text] of Object.entries(labels)) {
      const label = el('label'), input = el(key === 'pourcentages' ? 'select' : 'input');
      input.id = 'controle-' + key; label.htmlFor = input.id;
      if (key === 'pourcentages') {
        for (const [value, text] of [['', 'Choisir'], ['verifie', 'Conversion vérifiée'], ['sans_objet', 'Sans objet : aucune conversion']]) { const option = el('option', text); option.value = value; input.append(option); }
        input.value = saisie.checklist[key] || '';
      } else { input.type = 'checkbox'; input.checked = saisie.checklist[key] === 'verifie'; }
      input.onchange = () => { saisie.checklist[key] = key === 'pourcentages' ? input.value : input.checked ? 'verifie' : ''; };
      label.append(input, el('span', text)); controle.append(label);
    }
    contenu.push(controle, l, el('p', 'Après publication, tout le monde pourra lire la fiche.'));
    boutons.unshift(bouton('Publier la fiche', () => envoyer('publier')));
  }
  return [...contenu, bas(...boutons)];
}
async function envoyer(choix) {
  if (!/^[\p{L}\p{N}_ -]{2,60}$/u.test(saisie.pseudo.trim())) { $('#pseudo').focus({ preventScroll: true }); message('Écrivez un surnom : 2 lettres ou plus, sans signe spécial.', false, $('label[for=pseudo]')); return; }
  if (choix === 'publier' && !saisie.confirme) { $('#confirmed').focus({ preventScroll: true }); message('Cochez la case pour dire que vous avez bien comparé.', false, $('.confirme')); return; }
  if (choix === 'publier' && (Object.keys(saisie.checklist).length !== 8 || Object.values(saisie.checklist).some(v => !v))) { message('Complétez les huit points de contrôle.', false, $('#checklist')); return; }
  const boutons = [...$('#etape').querySelectorAll('button')];
  boutons.forEach(b => { b.disabled = true; });
  try {
    await api('/api/versions/' + current.id + '/relire', 'POST', {
      pseudonyme: saisie.pseudo.trim(),
      chiffres: reponse('chiffres').note,
      // Les constats regroupent résultat et points d'attention : la note la plus basse compte.
      constats: Math.min(reponse('resultat').note, reponse('limites').note),
      recommandations: reponse('recommandations').note,
      erreurs_graves: [...new Set(champs.flatMap(c => reponse(c).erreurs))],
      justification_nombres: saisie.justification,
      confirmation_sources: saisie.confirme,
      checklist: saisie.checklist,
      decision: choix,
    });
    nettoyer();
    await load();
    etape = 'fin';
    afficher();
  } catch (err) { message(err.message); boutons.forEach(b => { b.disabled = false; }); }
}
function fin() {
  const publiee = donnees.published_version === current.id && donnees.reviews[0]?.payload.decision === 'publier';
  const actions = bas();
  if (publiee) { const a = el('a', 'Voir la fiche', 'bouton'); a.href = ficheURL; actions.append(a); }
  actions.append(bouton('Revenir au début', () => aller('debut'), 'secondaire'));
  return [el('h1', publiee ? 'C’est fait. La fiche est publiée.' : 'C’est noté. La fiche est refusée.'),
    el('p', publiee ? 'Tout le monde peut la lire. Merci !' : 'Rien de nouveau n’est publié. Merci pour votre vérification.'), actions];
}

function outils() {
  const date = v => new Date(v.created_at).toLocaleString('fr-FR', { dateStyle: 'long', timeStyle: 'short' });
  $('#version').textContent = 'Version ' + current.id + ', enregistrée le ' + date(current) + '.';
  $('#facts').replaceChildren(...current.source.facts.map(f => {
    const d = el('div', '', 'fait');
    d.append(el('h3', f.id + ' : ' + f.type));
    for (const [k, v] of Object.entries(f)) if (!['id', 'type'].includes(k)) d.append(el('p', k + ' : ' + (k === 'champs' ? v.map(c => CHAMPS[c].court).join(', ') : v)));
    return d;
  }));
  $('#history').replaceChildren(...donnees.versions.map(v => {
    const d = el('details');
    d.append(el('summary', 'Version ' + v.id + ', ' + date(v)), el('p', v.correction));
    for (const c of champs) d.append(el('h3', CHAMPS[c].court), el('p', v.content[c]));
    const relectures = donnees.reviews.filter(r => r.version_id === v.id);
    d.append(el('h3', 'Décisions'));
    if (!relectures.length) d.append(el('p', 'Aucune décision pour cette version.'));
    for (const r of relectures) {
      const p = r.payload;
      d.append(el('p', p.pseudonyme + ' : ' + (p.decision === 'publier' ? 'publiée' : 'refusée') + ', ' + date(r) + '. Chiffres ' + p.chiffres + '/2, constats ' + p.constats + '/2, conseils ' + p.recommandations + '/2.'));
      if (p.erreurs_graves.length) d.append(el('p', 'Erreurs : ' + p.erreurs_graves.join(', ') + '.'));
      if (p.justification_nombres) d.append(el('p', 'Explication : ' + p.justification_nombres));
    }
    return d;
  }));
}

$('#login').addEventListener('submit', async e => {
  e.preventDefault();
  token = $('#token').value;
  try { await load(); message(''); aller('debut'); } catch (err) { token = ''; message(err.message); }
});
$('#logout').onclick = () => { token = ''; location.reload(); };
$('#generate').onclick = async () => {
  if (enCorrection) { message('Enregistrez ou annulez votre correction d’abord.', false, $('#generate')); return; }
  $('#generate').disabled = true;
  try { await api('/api/generer', 'POST'); nettoyer(); await load(); aller('debut'); message('Une nouvelle version est prête à vérifier.', true); } catch (err) { message(err.message, false, $('#generate')); } finally { $('#generate').disabled = false; }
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
    if (openPrototype) { await load(); aller('debut', false); } else $('#login').hidden = false;
  } catch (err) { message(err.message); }
})();

window.addEventListener('message', async event => {
  if (event.origin !== location.origin || event.source !== window.opener || event.data?.type !== 'clair-key' || typeof event.data.token !== 'string') return;
  token = event.data.token;
  try { await load(); aller('debut'); } catch (err) { token = ''; message(err.message); }
});
if (window.opener) window.opener.postMessage('clair-ready', location.origin);
