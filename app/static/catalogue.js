/* Catalogue local : aucune recherche ni donnée utilisateur transmise aux organismes. */
const $=s=>document.querySelector(s);
let reports=[],category='';
const controls=['organisation','year','type','zone','status','sort'];
const statuses={available:'Fiche simplifiée disponible',pending:'Fiche en cours de relecture',unavailable:'Fiche simplifiée non disponible'};
function el(tag,text,cls){const n=document.createElement(tag);n.textContent=text;if(cls)n.className=cls;return n;}
function normalize(s){return String(s).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[’']/g,' ');}
function link(text,href,cls,external=false){const n=el('a',text,cls);n.href=href;if(external){n.target='_blank';n.rel='noopener';}return n;}
function updateURL(){const q=new URLSearchParams();if($('#query').value.trim())q.set('q',$('#query').value.trim());if(category)q.set('category',category);for(const key of controls){const value=$('#'+key).value;if(value && !(key==='sort'&&value==='recent'))q.set(key,value);}history.replaceState(null,'',location.pathname+(q.size?'?'+q:''));}
function render(){
 const words=normalize($('#query').value).trim().split(/\s+/).filter(Boolean);
 let found=reports.filter(r=>{
  const text=normalize([r.title,r.project || '',r.description,r.organisation,...r.categories,...r.zones,r.type,r.period].join(' '));
  return words.every(w=>text.includes(w))&&(!category||r.categories.includes(category))&&(!$('#organisation').value||r.organisation===$('#organisation').value)&&(!$('#year').value||String(r.year)===$('#year').value)&&(!$('#type').value||r.type===$('#type').value)&&(!$('#zone').value||r.zones.includes($('#zone').value))&&(!$('#status').value||r.summary_status===$('#status').value);
 });
 const sort=$('#sort').value;found.sort((a,b)=>sort==='title'?a.title.localeCompare(b.title,'fr'):sort==='oldest'?String(a.year).localeCompare(String(b.year)):String(b.year).localeCompare(String(a.year)));
 $('#result-count').textContent=found.length+' rapport'+(found.length>1?'s':'')+' sur '+reports.length;$('#results').replaceChildren();
 for(const report of found){const card=el('article','','report-card');const top=el('div','','report-top');top.append(el('span',report.categories[0],'tag'),el('span',report.type+' · '+report.year,'report-meta'));const title=el('h2','');title.append(link(report.title,'/rapports/'+report.id));const bottom=el('div','','report-bottom');bottom.append(el('span',statuses[report.summary_status],'status-label '+report.summary_status),link('Consulter le rapport','/rapports/'+report.id));card.append(top,title,el('p',report.organisation+' · '+report.language,'report-meta'),el('p',report.description,'description'),bottom);$('#results').append(card);}
 if(!found.length){const empty=el('div','','empty-results');empty.append(el('h2','Aucun rapport ne correspond'),el('p','Essayez un autre mot-clé ou retirez certains filtres.'));const reset=el('button','Effacer les filtres','secondary');reset.onclick=resetFilters;empty.append(reset);$('#results').append(empty);}
 document.querySelectorAll('#category-tabs button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.category===category)));updateURL();
}
function resetFilters(){category='';$('#query').value='';for(const key of controls)$('#'+key).value=key==='sort'?'recent':'';render();}
async function load(){try{const response=await fetch('/api/catalogue');if(!response.ok)throw Error();const data=await response.json();reports=data.reports;$('#retry').hidden=true;$('#total-stat').textContent=reports.length;const count=reports.filter(r=>r.summary_status==='available').length;$('#summary-stat').textContent=count+' fiche'+(count>1?'s':'')+' simplifiée'+(count>1?'s':'')+' disponible'+(count>1?'s':'');
 for(const [key,values] of Object.entries({organisation:reports.map(r=>r.organisation),year:reports.map(r=>String(r.year)),type:reports.map(r=>r.type),zone:reports.flatMap(r=>r.zones)})){const select=$('#'+key);while(select.options.length>1)select.remove(1);for(const value of [...new Set(values)].sort((a,b)=>key==='year'?Number(b)-Number(a):a.localeCompare(b,'fr'))){const option=el('option',value);option.value=value;select.append(option);}}
 $('#category-tabs').replaceChildren();for(const value of ['',...new Set(reports.flatMap(r=>r.categories))]){const b=el('button',value||'Tous les thèmes');b.type='button';b.dataset.category=value;b.onclick=()=>{category=value;render();};$('#category-tabs').append(b);}
 const params=new URLSearchParams(location.search);$('#query').value=params.get('q')||'';category=params.get('category')||'';for(const key of controls){const value=params.get(key);if(value&&[...$('#'+key).options].some(o=>o.value===value))$('#'+key).value=value;}render();
 }catch{$('#result-count').textContent='Catalogue indisponible pour le moment.';$('#results').textContent='Vérifiez votre connexion et réessayez.';$('#retry').hidden=false;}}
$('#search-form').addEventListener('submit',e=>{e.preventDefault();render();});$('#query').addEventListener('input',render);for(const key of controls)$('#'+key).addEventListener('change',render);$('#reset').onclick=resetFilters;$('#retry').onclick=load;load();
