// Each immutable course edition already has its own filename. Never overwrite
// a student's earlier notebook, renumber its checkpoints, or merge its outputs.
const root=new URL('.',import.meta.url);
const lecture=/^(?:(lecture-\d\d)\/)?(lecture-\d\d(?:-part-\d+)?)(?:-v[a-f0-9]{12})?\.ipynb$/;
const preview=new URL(location.href).searchParams.get('preview')||'';
const prefix='python4data-26fall/edition/';
export function originalName(path){
  const m=lecture.exec(path);
  if(!m||(m[1]&&m[1]!==m[2]))return '';
  return path.replace(/-v[a-f0-9]{12}\.ipynb$/,'.ipynb');
}
export async function manifest() {
  const file=/^lecture-\d\d$/.test(preview)?preview+'-preview.json':'notebook-versions.json';
  const res=await fetch(new URL(file,root),{cache:'no-store',credentials:'omit',signal:AbortSignal.timeout(10000)});
  if(!res.ok)throw new Error('暂时无法核对网站版本，请检查网络。');
  return res.json();
}
function decide(original,edition){
  try{localStorage.setItem(prefix+original,edition)}catch{}
}
function previous(original){
  try{return localStorage.getItem(prefix+original)}catch{return null}
}
function title(original){
  return original.split('/').pop().replace('lecture-','Lecture ').replace('-part-',' · Part ').replace('.ipynb','');
}

async function candidates(fs,versions,active){
  const dirs=new Map();
  const results=[];
  for(const [original,edition] of Object.entries(versions.paths)){
    if(!originalName(edition) || (active && originalName(active)!==original))continue;
    const last=previous(original);
    if(last===edition && (!active||active===edition))continue;
    const folder=original.slice(0,original.lastIndexOf('/')+1).replace(/\/$/,'');
    if(!dirs.has(folder))dirs.set(folder,fs.get(folder,{content:true}).catch(()=>null));
    const rows=(await dirs.get(folder))?.content||[];
    const old=rows.filter(r=>r.type==='notebook' && r.path!==edition && originalName(r.path)===original);
    // The catalog entry is only a file descriptor. A stored notebook has
    // content in BrowserStorageDrive's merged directory listing.
    if(!last && (!active || active===edition) && rows.some(r=>r.path===edition&&r.content?.cells))continue;
    const prior=old.find(r=>r.path===active)||old.find(r=>r.path===last)||
      old.sort((a,b)=>Date.parse(b.last_modified)-Date.parse(a.last_modified))[0];
    if(!prior)continue;
    if(last===edition && active===prior.path)continue; // intentionally reviewing history
    results.push({original,edition,local:prior.path,slidesOnly:!!versions.slidesOnly?.[original]});
  }
  return results;
}

function choose(items,app,widget,notice,checked){
  const dialog=document.createElement('dialog');
  dialog.id='p4d-update';
  dialog.lang='zh-CN';
  dialog.setAttribute('aria-labelledby','p4d-title');
  dialog.innerHTML='<div class="p4d-label">Python for Data and Computation · 版本检查</div>'+
    '<h2 id="p4d-title"></h2><select aria-label="选择讲义"></select>'+
    '<p>新版和本地副本使用不同文件名。两份文件可分别打开，代码、批注和输出不会自动合并。</p>'+
    '<div class="p4d-copy">保留的本地副本<code></code></div>'+
    '<div class="p4d-actions"><button class="keep" autofocus>继续使用本地副本</button>'+
    '<button class="update">打开最新版</button></div>';
  const get=sel=>dialog.querySelector(sel);
  const pick=get('select');
  for(const item of items)pick.add(new Option(title(item.original)));
  pick.hidden=items.length===1;
  const current=()=>items[pick.selectedIndex];
  pick.onchange=()=>{
    get('h2').textContent=title(current().original)+' 有新版本';
    get('code').textContent=current().local;
  };
  pick.onchange();
  dialog.onclose=()=>dialog.remove();
  async function select(keep){
    const {original,edition,local}=current(),path=keep?local:edition;
    const ctx=widget?.context;
    if(widget!==app.shell.currentWidget||ctx?.isDisposed){dialog.close();return}
    if(ctx?.path!==path && ctx?.model.dirty){
      dialog.close();notice('请先保存当前修改，再重新打开讲义。');return;
    }
    if(ctx?.path===path){
      decide(original,path);dialog.close();return;
    }
    if(keep){
      try{await app.serviceManager.contents.get(local,{content:false})}
      catch{dialog.close();notice('未找到本地副本，请检查文件列表。');return}
    }
    const slides=document.querySelector('.rise-lite-overlay') || new URL(location.href).searchParams.get('presentation')==='1' ||
      (!ctx && current().slidesOnly);
    if(!slides && location.pathname.includes('/lab/') && (keep || (!ctx && !preview))){
      try{
        const opened=await app.commands.execute('docmanager:open',{path});
        if(!opened?.context)throw new Error();
        checked.add(opened.context);
        decide(original,path);
        dialog.close();
        // Native dialog close restores focus to the previous notebook.
        await opened.context.ready;
        if(!opened.isDisposed)app.shell.activateById(opened.id);
        return;
      }catch{ /* The catalog may have changed while this tab was open. */ }
    }
    if(Array.from(app.shell.widgets('main')).some(w=>w.context?.model?.dirty)){
      dialog.close();notice('请先保存各标签页中的修改，再切换版本。');return;
    }
    const url=new URL('lab/index.html',root);
    url.searchParams.set('path',original);
    if(slides)url.searchParams.set('presentation','1');
    if(preview)url.searchParams.set('preview',preview);
    if(keep)url.searchParams.set('saved',local);
    decide(original,path);
    location.assign(url.href);
  }
  get('.keep').onclick=()=>select(true);
  get('.update').onclick=()=>select(false);
  document.body.append(dialog);
  dialog.showModal();
}

export async function watchLectures(notice){
  for(let i=0;!window.jupyterapp?.shell&&i<600;i++)await new Promise(r=>setTimeout(r,100));
  const app=window.jupyterapp;
  if(!app?.shell)return;
  const firstURL=new URL(performance.getEntriesByType('navigation')[0]?.name||location.href);
  const sought=firstURL.searchParams.get('path')||firstURL.searchParams.get('lecture');
  const saved=firstURL.searchParams.get('saved');
  const checked=new WeakSet();
  let timer, first=true, sequence=0;
  await app.restored;
  const target=new URL(location.href).searchParams.get('lecture');
  if(target && originalName(target) && location.pathname.includes('/lab/')){
    const match=Array.from(app.shell.widgets('main')).find(w=>w.context?.path===target);
    if(match && match!==app.shell.currentWidget)app.shell.activateById(match.id);
  }
  async function check(token){
    const widget=app.shell.currentWidget,ctx=widget?.context,path=ctx?.path;
    const index=first&&!ctx&&!sought&&/\/(lab|tree)\/(?:index\.html)?$/.test(location.pathname);
    first=false;
    if(!index && (!ctx||!originalName(path)||checked.has(ctx)))return;
    if(ctx)await ctx.ready;
    if(ctx && path===saved){checked.add(ctx);return;}
    const versions=await manifest();
    const items=await candidates(app.serviceManager.contents,versions,path);
    if(token!==sequence||widget!==app.shell.currentWidget||ctx?.isDisposed||document.getElementById('p4d-update'))return;
    if(ctx)checked.add(ctx);
    if(items.length)choose(items,app,widget,notice,checked);
  }
  function schedule(){
    clearTimeout(timer);
    const token=++sequence;
    timer=setTimeout(()=>check(token).catch(()=>{}),first?400:220);
  }
  app.shell.currentChanged?.connect(schedule);
  schedule();
}
