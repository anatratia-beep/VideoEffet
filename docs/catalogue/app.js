"use strict";
const data=window.VIDEOEFFET_CATALOGUE;
const categories={all:'Toutes les catégories',camera:'Caméra',color:'Couleurs',depth:'Profondeur',text:'Texte',graphics:'Graphiques',social:'Réseaux sociaux',media:'Médias',particles:'Particules',transition:'Transitions',skill:'Skills'};
const needs={mask:'Masque synchronisé',face:'Suivi de visage confirmé',assets:'Visuels autorisés',audio:'Piste audio source'};
const $=id=>document.getElementById(id);
let mode='all',category='all',active=null;
let saved=new Set();try{saved=new Set(JSON.parse(localStorage.getItem('videoeffet-fav-v1')||'[]'))}catch{}
function toggle(id){saved.has(id)?saved.delete(id):saved.add(id);try{localStorage.setItem('videoeffet-fav-v1',JSON.stringify([...saved]))}catch{}render();if(active)updateSave()}
function norm(s){return s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()}
function textEl(tag,cls,text){let el=document.createElement(tag);if(cls)el.className=cls;el.textContent=text;return el}
function categoryButtons(){let cats=mode==='skill'?['all','skill']:mode==='effect'?Object.keys(categories).filter(k=>k!=='skill'):Object.keys(categories);$('categories').replaceChildren(...cats.map(k=>{let b=textEl('button',k===category?'active':'',categories[k]);b.addEventListener('click',()=>{category=k;render()});b.setAttribute('aria-pressed',String(k===category));return b}))}
function render(){
 categoryButtons();document.querySelectorAll('[data-mode]').forEach(b=>{b.classList.toggle('active',b.dataset.mode===mode);b.setAttribute('aria-pressed',String(b.dataset.mode===mode))});
 let q=norm($('search').value.trim());
 let matches=data.items.filter(e=>(mode==='all'||(mode==='saved'?saved.has(e.id):e.type===mode))&&(category==='all'||e.category===category)&&(!q||norm([e.label,e.id,e.description,e.use,categories[e.category]].join(' ')).includes(q)));
 $('resultTitle').textContent=mode==='saved'?'Mes favoris':category==='all'?(mode==='skill'?'Tous les skills':mode==='effect'?'Tous les effets':'Tous les effets et skills'):categories[category];
 $('resultCount').textContent=matches.length+' / '+data.items.length;
 $('empty').hidden=matches.length!==0;
 $('grid').replaceChildren(...matches.map(e=>{
 let card=textEl('article','card',''),open=textEl('button','open','');open.setAttribute('aria-label','Voir '+e.label);open.onclick=()=>show(e);
 let thumb=textEl('div','thumb','');thumb.style.backgroundSize=(data.cols*100)+'% '+(data.rows*100)+'%';
 thumb.style.backgroundPosition=(e.poster[0]/(data.cols-1)*100)+'% '+(e.poster[1]/(data.rows-1)*100)+'%';
 thumb.append(textEl('span','play','▶'),textEl('span','duration','0:0'+e.duration));let content=textEl('div','card-content','');
 content.append(textEl('div','cat',categories[e.category]),textEl('h3','',e.label),textEl('p','',e.description));open.append(thumb,content);
 let fav=textEl('button','fav'+(saved.has(e.id)?' saved':''),saved.has(e.id)?'★':'☆');fav.setAttribute('aria-label',(saved.has(e.id)?'Retirer des':'Ajouter aux')+' favoris : '+e.label);fav.setAttribute('aria-pressed',String(saved.has(e.id)));fav.onclick=()=>toggle(e.id);card.append(open,fav);return card;
 }));
}
function updateSave(){if(active){$('saveDetail').textContent=saved.has(active.id)?'★ Favori enregistré':'☆ Ajouter aux favoris'}}
function show(e){active=e;$('detailTitle').textContent=e.label;$('detailCat').textContent=categories[e.category];$('desc').textContent=e.description;$('use').textContent=e.use;$('needs').textContent=e.needs.length?'Pré-requis : '+e.needs.map(x=>needs[x]).join(' · '):'';$('prompt').textContent=e.prompt;$('planWrap').hidden=!e.plan;$('plan').textContent=e.plan?JSON.stringify(e.plan,null,2):'';$('documentation').hidden=!e.doc;if(e.doc)$('documentation').href='https://github.com/anatratia-beep/VideoEffet/blob/main/'+e.doc;
 let src='clips/'+e.id+'.mp4';$('player').src=src;$('download').href=src;$('download').download=e.id+'.mp4';updateSave();$('detail').showModal();$('player').play().catch(()=>{});
}
async function copy(id,button){let val=$(id).textContent;try{await navigator.clipboard.writeText(val)}catch{let t=document.createElement('textarea');t.value=val;document.body.append(t);t.select();document.execCommand('copy');t.remove()}button.textContent='Copié ✓';setTimeout(()=>button.textContent='Copier',1300)}
$('search').addEventListener('input',render);document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{mode=b.dataset.mode;category='all';render()});
$('close').onclick=()=>$('detail').close();$('detail').addEventListener('click',e=>{if(e.target===$('detail'))$('detail').close()});$('detail').addEventListener('close',()=>{$('player').pause();$('player').removeAttribute('src');$('player').load();active=null});
$('copyPrompt').onclick=()=>copy('prompt',$('copyPrompt'));$('copyPlan').onclick=()=>copy('plan',$('copyPlan'));$('saveDetail').onclick=()=>active&&toggle(active.id);
$('effectCount').textContent=data.items.filter(e=>e.type==='effect').length;$('skillCount').textContent=data.items.filter(e=>e.type==='skill').length;
render();
