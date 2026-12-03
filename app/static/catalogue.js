/* Catalogue local : aucune recherche ni donnée utilisateur transmise aux organismes. */
const $ = s => document.querySelector(s);
let reports = [], category = '';
const controls = ['organisation', 'year', 'type', 'zone', 'status', 'sort'];
const filtres = controls.filter(c => c !== 'sort');

function normalize(s) {
  return String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[’']/g, ' ');
}
function pluriel(n, mot) { return n + ' ' + mot + (n > 1 ? 's' : ''); }

// Sur grand écran, les filtres restent ouverts dans la colonne de gauche.
const large = matchMedia('(min-width: 960px)');
function ouvrirFiltres() { if (large.matches) $('#filtres').open = true; }
large.addEventListener('change', ouvrirFiltres);

function updateURL() {
  const q = new URLSearchParams();
  if ($('#query').value.trim()) q.set('q', $('#query').value.trim());
  if (category) q.set('category', category);
  for (const key of controls) {
    const value = $('#' + key).value;
    if (value && !(key === 'sort' && value === 'recent')) q.set(key, value);
  }
  history.replaceState(null, '', location.pathname + (q.size ? '?' + q : ''));
}

function carte(report) {
  const statut = STATUTS[report.summary_status];
  const card = el('article', '', 'report-card');
  const titre = el('h2');
  titre.append(lien(fr(report.title), '/rapports/' + report.id));
  const pied = el('div', '', 'carte-pied');
  pied.append(avecDessin(el('span', '', 'statut ' + report.summary_status), statut.dessin, statut.court));
  if (report.summary_status === 'available') pied.append(lien('Lire la fiche', '/f/' + report.summary_key, 'bouton petit'));
  card.append(el('p', report.organisation + ' · ' + report.type + ' · ' + report.year, 'meta'), titre,
    el('p', report.description, 'description'), pied);
  return card;
}

function render() {
  const words = normalize($('#query').value).trim().split(/\s+/).filter(Boolean);
  const found = reports.filter(r => {
    const text = normalize([r.title, r.description, r.organisation, ...r.categories, ...r.zones, r.type, r.period].join(' '));
    return words.every(w => text.includes(w))
      && (!category || r.categories.includes(category))
      && (!$('#organisation').value || r.organisation === $('#organisation').value)
      && (!$('#year').value || String(r.year) === $('#year').value)
      && (!$('#type').value || r.type === $('#type').value)
      && (!$('#zone').value || r.zones.includes($('#zone').value))
      && (!$('#status').value || r.summary_status === $('#status').value);
  });
  const sort = $('#sort').value;
  found.sort((a, b) => sort === 'title' ? a.title.localeCompare(b.title, 'fr') : sort === 'oldest' ? a.year - b.year : b.year - a.year);

  $('#result-count').textContent = pluriel(found.length, 'rapport') + ' sur ' + reports.length;
  $('#results').replaceChildren(...found.map(carte));
  if (!found.length) {
    const empty = el('div', '', 'vide');
    empty.append(el('h2', 'Aucun rapport ne correspond'), el('p', 'Essayez un autre mot, ou retirez des filtres.'),
      bouton('Effacer les filtres', resetFilters, 'secondaire'));
    $('#results').append(empty);
  }
  const actifs = filtres.filter(k => $('#' + k).value).length;
  $('#filtres-actifs').textContent = actifs ? pluriel(actifs, 'actif') : '';
  document.querySelectorAll('#category-tabs button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.category === category)));
  updateURL();
}

function resetFilters() {
  category = '';
  $('#query').value = '';
  for (const key of controls) $('#' + key).value = key === 'sort' ? 'recent' : '';
  render();
}

async function load() {
  try {
    const response = await fetch('/api/catalogue');
    if (!response.ok) throw Error();
    reports = (await response.json()).reports;
    $('#retry').hidden = true;
    const fiches = reports.filter(r => r.summary_status === 'available').length;
    const attente = reports.filter(r => r.summary_status === 'pending').length;
    const s = n => n > 1 ? 's' : '';
    $('#summary-stat').textContent = pluriel(reports.length, 'rapport') + ' · ' + (fiches ? pluriel(fiches, 'fiche') + ' simple' + s(fiches) + ' relue' + s(fiches)
      : attente ? pluriel(attente, 'fiche') + ' simple' + s(attente) + ' en relecture' : 'aucune fiche simple pour l’instant');

    const valeurs = { organisation: reports.map(r => r.organisation), year: reports.map(r => String(r.year)), type: reports.map(r => r.type), zone: reports.flatMap(r => r.zones) };
    for (const [key, values] of Object.entries(valeurs)) {
      const select = $('#' + key);
      while (select.options.length > 1) select.remove(1);
      for (const value of [...new Set(values)].sort((a, b) => key === 'year' ? Number(b) - Number(a) : a.localeCompare(b, 'fr'))) {
        const option = el('option', value);
        option.value = value;
        select.append(option);
      }
    }
    $('#category-tabs').replaceChildren(...['', ...new Set(reports.flatMap(r => r.categories))].map(value => {
      const b = bouton(value || 'Tous les thèmes', () => { category = value; render(); });
      b.dataset.category = value;
      return b;
    }));

    const params = new URLSearchParams(location.search);
    $('#query').value = params.get('q') || '';
    category = params.get('category') || '';
    for (const key of controls) {
      const value = params.get(key);
      if (value && [...$('#' + key).options].some(o => o.value === value)) $('#' + key).value = value;
    }
    render();
  } catch {
    $('#result-count').textContent = 'Le catalogue ne s’ouvre pas pour le moment.';
    $('#results').replaceChildren(el('p', 'Vérifiez votre connexion, puis réessayez.'));
    $('#retry').hidden = false;
  }
}

$('#search-form').addEventListener('submit', e => {
  e.preventDefault();
  render();
  const calme = matchMedia('(prefers-reduced-motion: reduce)').matches;
  $('#result-count').scrollIntoView({ block: 'start', behavior: calme ? 'auto' : 'smooth' });
});
$('#query').addEventListener('input', render);
for (const key of controls) $('#' + key).addEventListener('change', render);
$('#reset').onclick = resetFilters;
$('#retry').onclick = load;
ouvrirFiltres();
load();
