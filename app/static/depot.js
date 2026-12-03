const $ = s => document.querySelector(s);
let token = '', uploadId = '';
const message = text => { $('#message').textContent = text; $('#message').className = text ? 'avis' : ''; };
async function api(url, options = {}) {
 const response = await fetch(url, {...options, headers: {...options.headers, Authorization: 'Bearer ' + token}});
 const data = await response.json();
 if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Vérifiez les informations saisies.');
 return data;
}
function openReview(id) {
 // Clé en mémoire uniquement : envoyée à l'onglet de même origine après son chargement.
 const tab = window.open('/relecture?report_id=' + encodeURIComponent(id), '_blank');
 if (!tab) { message('Autorisez l’ouverture de l’atelier dans un nouvel onglet.'); return; }
 const handler = event => {
  if (event.origin === location.origin && event.source === tab && event.data === 'clair-ready') {
   tab.postMessage({type: 'clair-key', token}, location.origin); window.removeEventListener('message', handler);
  }
 };
 window.addEventListener('message', handler);
 setTimeout(() => window.removeEventListener('message', handler), 30000);
}
async function load() {
 const dossiers = await api('/api/dossiers');
 $('#workspace').hidden = false; $('#access').hidden = true;
 $('#dossiers').replaceChildren(...dossiers.map(d => {
  const p = el('p'); p.append(bouton(d.title + (d.published ? ' — publiée' : ' — brouillon'), () => openReview(d.id), 'secondaire')); return p;
 }));
}
$('#access').onsubmit = async e => { e.preventDefault(); token = $('#token').value; try { await load(); $('#token').value = ''; message(''); } catch (err) { message(err.message); } };
const fields = {title: 'Titre du rapport', organisation: 'Émetteur officiel', report_date: 'Date du rapport (AAAA-MM-JJ ou AAAA)', reference: 'Référence du rapport', project: 'Projet ou programme', locality: 'Localité ou territoire étudié', sector: 'Secteur', period: 'Période examinée', url: 'Lien public vers le rapport original'};
for (const [key, label] of Object.entries(fields)) {
 const l = el('label', label), input = el('input'); l.htmlFor = key; input.id = key; input.name = key; input.required = true; input.maxLength = 300;
 input.type = key === 'url' ? 'url' : 'text'; $('#fields').append(l, input);
}
$('#upload').onsubmit = async e => {
 e.preventDefault(); const button = $('#upload button'), file = $('#pdf').files[0];
 if (file.size > 8 * 1024 * 1024) { message('Le PDF doit faire moins de 8 Mo.'); return; }
 button.disabled = true; $('#metadata').hidden = true; uploadId = ''; message('Lecture du PDF…');
 try {
  const data = await api('/api/importer', {method: 'POST', headers: {'Content-Type': 'application/pdf'}, body: file}); uploadId = data.upload_id;
  $('#pages').replaceChildren(el('legend', 'Pages à reformuler'));
  for (const p of data.pages) {
   const section = el('section'), label = el('label'), input = el('input'); input.type = 'checkbox'; input.value = p.page_pdf; input.disabled = p.text.length < 30;
   label.append(input, el('span', 'Page PDF ' + p.page_pdf + (input.disabled ? ' — lecture à vérifier, texte insuffisant' : '')));
   const details = el('details'); details.append(el('summary', 'Vérifier le texte extrait'), el('p', p.text || 'Aucun texte extrait.', 'extrait'));
   section.append(label, details); $('#pages').append(section);
  }
  $('#metadata').hidden = false; $('#checked-extraction').checked = false; message('Vérifiez le texte extrait, puis choisissez les pages.');
 } catch (err) { message(err.message); } finally { button.disabled = false; }
};
$('#metadata').onsubmit = async e => {
 e.preventDefault(); const pages = [...$('#pages').querySelectorAll('input:checked')].map(i => Number(i.value));
 if (!pages.length || pages.length > 12) { message('Choisissez entre 1 et 12 pages.'); return; }
 const button = $('#metadata button'); button.disabled = true;
 try {
  const body = Object.fromEntries(Object.keys(fields).map(k => [k, $('#' + k).value.trim()]));
  const data = await api('/api/dossiers', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({...body, pages, upload_id: uploadId, public_document: $('#public-upload').checked})});
  $('#metadata').hidden = true; $('#upload').reset(); await load();
  message('Brouillon créé. Ouvrez-le dans la liste : vous pourrez rédiger ou demander une proposition IA si le service est configuré.');
 } catch (err) { message(err.message); } finally { button.disabled = false; }
};
(async () => { try { if ((await (await fetch('/api/config')).json()).open_prototype) await load(); } catch (err) { message('Impossible d’ouvrir l’atelier. Réessayez.'); } })();
