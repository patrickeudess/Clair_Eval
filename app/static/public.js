const zone = document.querySelector('#publication'), titre = document.querySelector('#titre'), intro = document.querySelector('#intro');
const reportId = location.pathname.split('/').filter(Boolean).pop();
function afficher(data) {
 titre.textContent = data.source.title;
 intro.textContent = 'Une version en langage simple, relue avant publication. Lisez directement ; les sources restent à votre disposition.';
 const article = el('article', '', 'feuille');
 const labels = {resultat: 'L’essentiel', chiffres: 'Les chiffres expliqués', limites: 'Les limites à connaître', recommandations: 'Les recommandations et les responsables'};
 for (const [field, label] of Object.entries(labels)) {
  const section = el('section', '', 'rubrique'), heading = el('div', '', 'tete');
  heading.append(el('h2', label), Voix.bouton(() => [data.content[field]])); section.append(heading);
  phrases(data.content[field]).forEach((text, index) => {
   const row = el('div', '', 'phrase-source'); row.append(el('p', text));
   const refs = data.citations?.[field]?.[index] || [];
   const source = el('details'); source.append(el('summary', 'Voir la source de cette phrase'));
   for (const p of data.source.passages.filter(p => refs.includes(p.id))) source.append(passage(p, data.source.url));
   if (!refs.length) source.append(el('p', 'Référence de cette phrase à compléter. Consultez le rapport original.'));
   row.append(source); section.append(row);
  });
  article.append(section);
 }
 const metadata = el('section', '', 'notes'); metadata.append(el('h2', 'Le rapport d’origine'));
 for (const [label, value] of [['Émetteur', data.source.organisation], ['Date', data.source.report_date], ['Projet', data.source.project], ['Territoire', data.source.locality], ['Période examinée', data.source.period], ['Référence', data.source.references]]) {
  if (value) metadata.append(el('p', label + ' : ' + value));
 }
 const original = el('a', 'Lire le rapport complet', 'bouton secondaire'); original.href = data.source.url; original.target = '_blank'; original.rel = 'noopener';
 const date = data.reviewed_at ? new Date(data.reviewed_at).toLocaleDateString('fr-FR') : 'date non renseignée';
 metadata.append(original, el('p', 'Version reformulée, relue le ' + date + '. Version ' + data.version + '.'), el('p', 'Cette reformulation n’est pas une publication officielle de l’émetteur du rapport.'));
 const sharing = el('section', '', 'feuille'); sharing.append(el('h2', 'Partager cette fiche'));
 // Partager des rubriques complètes : ne jamais couper une réserve pour raccourcir.
 const text = [data.source.title, ...Object.entries(labels).map(([k, label]) => label + '\n' + data.content[k]), 'Source : ' + data.source.url, 'Version relue le ' + date + '. Ce texte n’est pas un document officiel.', location.href].join('\n\n');
 const actions = el('div', '', 'actions'), status = el('p'); status.setAttribute('role', 'status');
 actions.append(bouton('Copier le texte', async () => {
  try { await navigator.clipboard.writeText(text); status.textContent = 'Texte copié, avec les limites et la source.'; }
  catch { status.textContent = 'Copie indisponible. Vous pouvez télécharger le texte.'; }
 }));
 actions.append(bouton('Télécharger le texte', () => {
  const url = URL.createObjectURL(new Blob([text], {type: 'text/plain;charset=utf-8'}));
  const a = el('a'); a.href = url; a.download = 'clair-eval.txt'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
 }, 'secondaire'));
 const whatsapp = el('a', 'Partager sur WhatsApp', 'bouton secondaire');
 whatsapp.href = 'https://wa.me/?text=' + encodeURIComponent(data.source.title + '\nVersion en langage simple, avec résultats, limites et sources :\n' + location.href); whatsapp.target = '_blank'; whatsapp.rel = 'noopener'; actions.append(whatsapp);
 sharing.append(el('p', 'Le texte partagé conserve les chiffres, les limites et les références.'), actions, status);
 zone.replaceChildren(article, metadata, sharing);
}
(async () => {
 try {
  const r = await fetch('/api/publication?report_id=' + encodeURIComponent(reportId)); if (!r.ok) throw Error(); const data = await r.json();
  if (data.published) { afficher(data); return; }
  const vide = el('section', '', 'feuille'); vide.append(el('h2', 'Cette fiche attend sa relecture'), el('p', 'Elle sera accessible après vérification humaine. Consultez les rapports disponibles dans le catalogue.')); zone.replaceChildren(vide);
 } catch { zone.replaceChildren(el('h2', 'La fiche ne s’ouvre pas'), el('p', 'Vérifiez votre connexion, puis réessayez.'), bouton('Réessayer', () => location.reload())); }
})();
