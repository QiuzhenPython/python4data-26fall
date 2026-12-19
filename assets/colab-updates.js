// A course launch records a public source revision, never a Drive document.
// Colab/Drive credentials and personal notebooks are outside the course site.
const root=new URL('.',import.meta.url);
const repo='/github/QiuzhenPython/python4data-26fall/blob/main/source/';
const prefix='python4data-26fall/colab/';
const preview=location.pathname.match(/\/(lecture-\d\d)\/(?:index\.html)?$/)?.[1];
const pattern=/^lecture-\d\d(?:-part-\d+)?\.ipynb$/;
async function revision(file){
  const read=async path=>{
    const r=await fetch(new URL(path,root),{cache:'no-store',credentials:'omit',signal:AbortSignal.timeout(4500)});
    if(r.ok)return (await r.json()).sources?.[file]?.sha;
  };
  let sha=await read('notebook-versions.json');
  if(!sha && preview && file===preview+'.ipynb')sha=await read(preview+'-preview.json');
  return /^[a-f0-9]{40}$/.test(sha)?sha:null;
}
function next(file,url,sha){
  if(!sha){location.assign(url);return}
  const key=prefix+file;
  let old;
  try{old=localStorage.getItem(key)}catch{}
  function launch(){
    try{localStorage.setItem(key,sha)}catch{}
    location.assign(url);
  }
  if(!old || old===sha){launch();return}
  const dlg=document.createElement('dialog');
  dlg.id='p4d-update';
  dlg.setAttribute('aria-labelledby','p4d-title');
  dlg.innerHTML='<div class="p4d-label">Google Colab · 讲义更新</div><h2 id="p4d-title"></h2>'+
    '<p>课程原稿已更新。打开新版不会修改云端硬盘中的个人副本。需要保留新版时，请在 Colab 中另存一份。</p>'+
    '<div class="p4d-copy">本次检查仅比较两次从课程网站打开的版本，未读取你的云端硬盘。</div>'+
    '<div class="p4d-actions"><button class="keep" autofocus>继续使用个人副本</button><button class="update">在 Colab 打开新版</button></div>';
  dlg.querySelector('h2').textContent=file.replace('.ipynb','').replace('lecture-','Lecture ').replace('-part-',' · Part ')+' 有新版本';
  dlg.querySelector('.keep').onclick=()=>{
    dlg.close();
    location.assign('https://drive.google.com/drive/search?q='+encodeURIComponent(file.replace('.ipynb','')));
  };
  dlg.querySelector('.update').onclick=()=>{dlg.close();launch()};
  dlg.onclose=()=>dlg.remove();
  document.body.append(dlg);dlg.showModal();
}
let pending=false;
document.addEventListener('click',async event=>{
  if(event.button!==0||event.ctrlKey||event.metaKey||event.altKey||event.shiftKey||event.defaultPrevented)return;
  const link=event.target.closest?.('a[href]');
  if(!link || link.origin!=='https://colab.research.google.com'||!link.pathname.startsWith(repo))return;
  const file=link.pathname.slice(repo.length);
  if(!pattern.test(file))return;
  event.preventDefault();
  event.stopImmediatePropagation();
  if(pending)return;
  pending=true;
  const href=link.href;
  link.setAttribute('aria-busy','true');
  const sha=await revision(file).catch(()=>null);
  pending=false;
  link.removeAttribute('aria-busy');
  next(file,href,sha);
},true);
