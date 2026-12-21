const $ = (id) => document.getElementById(id);
const store = {scope:null,ticket:0};
function el(tag, value, css) {
  const e = document.createElement(tag); e.textContent = value;
  if(css) e.className = css;
  return e;
}
async function request(path, options) {
  const response = await fetch(path,options); const value = await response.json();
  if (!response.ok) throw new Error(value.error || 'Request failed.');
  return value;
}
async function load() {
  const docs = await request('/api/documents');
  $('count').textContent = docs.length + (docs.length === 1 ? ' FILE' : ' FILES');
  const buttons = [[null,'All documents','Explore the collection'], ...docs.map(d=>[d.id,d.title,d.pages + (d.pages === 1 ? ' page' : ' pages')])];
  $('documents').replaceChildren(...buttons.map(([id, title, sub])=>{
    const b=el('button','','doc'); b.type='button'; b.setAttribute('aria-pressed',String(id===store.scope));
    const glyph=el('span',id?'▤':'▦','doc-icon'); glyph.setAttribute('aria-hidden','true');
    const details=el('span',''); details.append(el('strong',title),el('small',sub)); b.append(glyph,details);
    b.onclick=()=>{store.scope=id; load().catch(showError); if($('question').value.trim()) ask();}; return b;
  }));
}
function showError(e){$('result').replaceChildren(el('p',e.message,'feedback'));}
async function openSource(src){
  try {
    const value=await request(src.source); $('source-title').textContent=value.title;
    $('source-meta').textContent='PDF PAGE '+value.page;
    $('source-text').textContent=value.text || 'This page has no selectable text.';
    if(!$('source').open) $('source').showModal();
  } catch(e){showError(e);}
}
async function ask() {
  const question=$('question').value.trim();
  if(!question) return;
  const my=++store.ticket; $('result').replaceChildren(el('p','Looking through your documents…','muted'));
  try {
    const v=await request('/api/search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question,document:store.scope})});
    if(my!==store.ticket) return;
    if(!v.answer){$('result').replaceChildren(el('p','No matching passage. Try a key term or select all documents.','empty'));return;}
    const card=el('div','','answer');card.append(el('div','BEST MATCH · EXTRACTED PASSAGE','eyebrow'),el('blockquote',v.answer));
    const list=el('div','','evidence');list.append(el('h3','Source evidence'));
    v.sources.forEach((s,i)=>{
      const button=el('button','','source-row');button.type='button';
      const labels=el('span','');labels.append(el('strong',s.document),el('small','Page '+s.page+' · '+s.coverage+'% term coverage'));
      button.append(el('span',String(i+1).padStart(2,'0'),'index'),labels,el('span','↗','arrow'));
      button.onclick=()=>openSource(s);list.append(button);
    });
    $('result').replaceChildren(card,list);
  } catch(e){if(my===store.ticket)showError(e);}
}
$('search').addEventListener('submit',e=>{e.preventDefault();ask();});
document.querySelectorAll('.examples button').forEach(b=>b.onclick=()=>{$('question').value=b.textContent;ask();});
$('upload').onchange=async(e)=>{
  const f=e.target.files[0]; if(!f)return; const note=$('upload-feedback');
  try{
    note.textContent='Reading PDF…';
    const value=await request('/api/documents',{method:'POST',headers:{'Content-Type':'application/pdf','X-Filename':encodeURIComponent(f.name)},body:f});
    store.scope=value.id;await load();note.textContent='Added '+value.title+'.';
    if($('question').value.trim()) ask();
  }catch(err){note.textContent=err.message;}finally{e.target.value='';}
};
load().catch(showError);
