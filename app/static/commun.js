// Éléments partagés par la vue citoyenne et l'atelier.
const CHAMPS = {
  resultat: { court: 'Résultat', question: 'Quel est le résultat ?' },
  chiffres: { court: 'Chiffres', question: 'Quels sont les chiffres ?' },
  limites: { court: 'Attention', question: 'À quoi faut-il faire attention ?' },
  recommandations: { court: 'Conseils', question: 'Que conseillent les évaluateurs ?' },
};
// Parties ajoutées par le prompt v2 (annexe 10) : repliées sous les quatre questions.
const COMPLEMENTS = {
  contexte: { court: 'Programme', question: 'De quel programme s’agit-il ?' },
  contact: { court: 'Responsables', question: 'Qui est responsable ?' },
};
const PARTIES = { ...CHAMPS, ...COMPLEMENTS };
// Ordre de relecture : celui de la fiche décrite par l'annexe 10.
const ORDRE = ['resultat', 'contexte', 'chiffres', 'limites', 'recommandations', 'contact'];
const DESSINS = {
  resultat: 'M6 3h9l4 4v14H6zM9.5 11h6M9.5 15.5h6',
  chiffres: 'M5 20v-7M12 20V4M19 20v-11',
  limites: 'M12 3.5L2.5 20h19zM12 10v4.5M12 17.2v.3',
  recommandations: 'M4 5h16v11h-9l-5 4v-4H4z',
  ecouter: 'M4 9.5v5h4l5 4v-13l-5 4zM16.5 9a4 4 0 010 6M19 6.5a8 8 0 010 11',
  arreter: 'M6 6h12v12H6z',
  relue: 'M12 21a9 9 0 100-18 9 9 0 000 18zM8 12.5l2.7 2.7L16 9.8',
  attente: 'M12 21a9 9 0 100-18 9 9 0 000 18zM12 7.5V12l3 2',
  absente: 'M12 21a9 9 0 100-18 9 9 0 000 18zM8 12h8',
  source: 'M14 4h6v6M20 4l-9 9M18 14v6H4V6h6',
  retour: 'M19 12H5M11 6l-6 6 6 6',
  filtres: 'M4 6h16M7 12h10M10 18h4',
};

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function dessin(nom) {
  const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg'), p = document.createElementNS(ns, 'path');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  p.setAttribute('d', DESSINS[nom]);
  svg.append(p);
  return svg;
}
function bouton(text, action, cls) {
  const b = el('button', text, cls);
  b.type = 'button';
  b.onclick = action;
  return b;
}
function lien(text, href, cls, externe = false) {
  const a = el('a', text, cls);
  a.href = href;
  if (externe) { a.target = '_blank'; a.rel = 'noopener'; }
  return a;
}
// Un dessin suivi de son mot : jamais une icône seule.
function avecDessin(noeud, nom, text) {
  noeud.replaceChildren(dessin(nom), el('span', text));
  return noeud;
}
// « 2026-12-01 » devient « 1er décembre 2026 ».
function dateFr(iso) {
  const [a, m, j] = iso.split('-').map(Number);
  const mois = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
  return (j === 1 ? '1er' : j) + ' ' + mois[m - 1] + ' ' + a;
}
// Typographie française : espace insécable avant « : ; ? ! », pour ne jamais commencer une ligne par eux.
function fr(text) { return String(text).replace(/ ([:;?!])/g, ' $1'); }
// Ce que chaque statut de fiche dit au lecteur.
const STATUTS = {
  available: { dessin: 'relue', court: 'Fiche simple disponible' },
  pending: { dessin: 'attente', court: 'Fiche simple en relecture' },
  unavailable: { dessin: 'absente', court: 'Pas encore de fiche simple' },
};
function phrases(text) {
  return text.trim().split(/(?<=[.!?])\s+/);
}
// Une phrase par ligne ; la suite s'ouvre d'un geste pour ne pas fatiguer.
function texteAere(text, visibles = 4) {
  const bloc = el('div', '', 'texte'), toutes = phrases(text);
  const debut = toutes.length <= visibles + 1 ? toutes : toutes.slice(0, visibles);
  for (const p of debut) bloc.append(el('p', p));
  const suite = toutes.slice(debut.length);
  if (suite.length) {
    const b = bouton('Lire la suite (' + suite.length + ' phrases)', () => {
      const ajouts = suite.map(p => el('p', p));
      b.replaceWith(...ajouts);
      ajouts[0].tabIndex = -1;
      ajouts[0].focus();
    }, 'discret');
    bloc.append(b);
  }
  return bloc;
}

// Lecture à voix haute par le navigateur, phrase par phrase.
const Voix = {
  actif: null,
  disponible() {
    if (!('speechSynthesis' in window)) return false;
    const voix = speechSynthesis.getVoices();
    return !voix.length || voix.some(v => v.lang.toLowerCase().startsWith('fr'));
  },
  stop() {
    if (!this.actif) return;
    const fin = this.actif;
    this.actif = null;
    speechSynthesis.cancel();
    fin();
  },
  bouton(lire) {
    const b = bouton('', null, 'ecouter');
    const etat = (nom, text) => b.replaceChildren(dessin(nom), el('span', text));
    const repos = () => etat('ecouter', 'Écouter');
    let lecture = null;
    repos();
    b.hidden = !this.disponible();
    if ('speechSynthesis' in window) speechSynthesis.addEventListener('voiceschanged', () => { b.hidden = !this.disponible(); });
    b.onclick = () => {
      const enCours = lecture && this.actif === lecture;
      this.stop();
      if (enCours) return;
      // Une fonction neuve par lecture : les événements d'une lecture arrêtée sont ignorés.
      const cetteLecture = lecture = this.actif = () => repos();
      etat('arreter', 'Arrêter');
      const francaise = speechSynthesis.getVoices().find(v => v.lang.toLowerCase().startsWith('fr'));
      const liste = lire().flatMap(phrases);
      liste.forEach((p, i) => {
        const u = new SpeechSynthesisUtterance(p);
        u.lang = 'fr-FR';
        u.rate = 0.9;
        if (francaise) u.voice = francaise;
        u.onerror = () => { if (this.actif === cetteLecture) this.stop(); };
        if (i === liste.length - 1) u.onend = u.onerror;
        speechSynthesis.speak(u);
      });
    };
    return b;
  },
};
window.addEventListener('pagehide', () => Voix.stop());

function passagesDuChamp(source, champ) {
  const ids = source.passages_par_champ?.[champ];
  const choisis = ids ? source.passages.filter(p => ids.includes(p.id)) : [];
  return choisis.length ? choisis : source.passages;
}
function passage(p, url) {
  const bloc = el('div', '', 'passage'), lien = el('a', 'Ouvrir le rapport, page ' + p.page_pdf);
  lien.href = url + '#page=' + p.page_pdf;
  lien.target = '_blank';
  lien.rel = 'noopener';
  bloc.append(el('blockquote', p.text), lien);
  return bloc;
}
