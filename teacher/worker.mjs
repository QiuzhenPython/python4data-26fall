import panel from './panel.html';
import client from './panel.js.txt';

const COURSE = 'https://qiuzhenpython.github.io/python4data-26fall/';
const REPO = 'QiuzhenPython/python4data-26fall';
const API = 'https://api.github.com';
const LIFE = 8 * 60 * 60;
const MAX = 10 * 1024 * 1024;
const enc = new TextEncoder();
const now = () => Math.floor(Date.now() / 1000);
const headers = {
  'Cache-Control':'private, no-store',
  'X-Frame-Options':'DENY',
  'X-Content-Type-Options':'nosniff',
  'Referrer-Policy':'no-referrer',
  'Content-Security-Policy':"default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
};

class Failure extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
function requireThat(ok, status, message) {
  if (!ok) throw new Failure(status, message);
}
function reply(body, type='text/plain', status=200) {
  return new Response(body, {status, headers:{...headers,'Content-Type':type+'; charset=utf-8'}});
}
function json(data, status=200) {return reply(JSON.stringify(data),'application/json',status)}
function base64(bytes) {
  if (bytes.toBase64) return bytes.toBase64();
  let s='';
  for(let i=0;i<bytes.length;i+=16384) s+=String.fromCharCode(...bytes.subarray(i,i+16384));
  return btoa(s);
}
function decode(s) {return Uint8Array.from(atob(s), c=>c.charCodeAt(0))}
const url64 = bytes=>base64(bytes).replaceAll('+','-').replaceAll('/','_').replaceAll('=','');
const random = ()=>url64(crypto.getRandomValues(new Uint8Array(32)));
const cookie = (name, value, seconds)=>'__Host-'+name+'='+value+'; Max-Age='+seconds+'; Path=/; HttpOnly; Secure; SameSite=Lax';
// Never return an access token to notebook code. Use separate authenticated
// contexts for the short login round trip and the signed-in teacher session.
async function seal(key, label, value) {
  const iv=crypto.getRandomValues(new Uint8Array(12));
  const bytes=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:enc.encode(label)},key,enc.encode(JSON.stringify(value)));
  return base64(iv)+'.'+base64(new Uint8Array(bytes));
}
async function read(req,key,label) {
  const prefix='__Host-'+label+'=';
  try {
    const raw=(req.headers.get('Cookie')||'').split(/;\s*/).find(v=>v.startsWith(prefix)).slice(prefix.length);
    const [a,b]=raw.split('.');
    const bytes=await crypto.subtle.decrypt({name:'AES-GCM',iv:decode(a),additionalData:enc.encode(label)},key,decode(b));
    const obj=JSON.parse(new TextDecoder().decode(bytes));
    if(obj.exp>now()) return obj;
  } catch {}
  throw new Failure(401,'登录已过期，请关闭窗口并重新登录。');
}
function redirect(url, ...cookies) {
  const h=new Headers({...headers,Location:url});
  for(const c of cookies) h.append('Set-Cookie',c);
  return new Response(null,{status:303,headers:h});
}
// The course uses workerd's 2026-07-01 compatibility date. Reject every
// redirect here, without forwarding a credential to a second destination.
async function githubRequest(url,init,stage) {
  let response;
  try {
    response=await fetch(url,{...init,redirect:'manual',signal:AbortSignal.timeout(20000)});
  } catch {
    throw new Failure(502,stage+'时无法连接 GitHub，请稍后重试。');
  }
  requireThat(response.status<300 || response.status>=400,502,stage+'时 GitHub 返回了重定向，已停止请求。');
  return response;
}
async function git(token,path,body) {
  const response=await githubRequest(API+path,{
    method:body?'PUT':'GET',
    headers:{Authorization:'Bearer '+token,'User-Agent':'Python4Data-Teacher','Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','Content-Type':'application/json'},
    body:body?JSON.stringify(body):undefined
  },body?'提交讲义':path.startsWith('/user')?'检查账号权限':'读取仓库版本');
  if(response.status===401) throw new Failure(401,'GitHub 授权已失效，请重新登录。');
  if(response.status===403) throw new Failure(403,'GitHub 拒绝了操作，请检查仓库权限、分支规则或 API 限额。');
  if(response.status===409 || response.status===422) throw new Failure(409,'提交冲突或文件不符合仓库规则。请核对 main 最新版本。');
  requireThat(response.ok,502,'GitHub 暂时无法完成操作，请稍后检查仓库状态。');
  return response.json();
}
async function identity(token) {
  const [user,apps]=await Promise.all([git(token,'/user'),git(token,'/user/installations')]);
  const installation=apps.installations.find(i=>i.account.login==='QiuzhenPython' &&
    i.permissions.contents==='write' && i.permissions.metadata==='read' &&
    Object.keys(i.permissions).every(key=>['metadata','contents'].includes(key)) && i.repository_selection==='selected' && !i.suspended_at);
  requireThat(installation,403,'此账号未获得课程应用的写入授权，请继续使用学生模式。');
  const access=await git(token,'/user/installations/'+installation.id+'/repositories');
  const repo=access.repositories.find(r=>r.id===1492695882 && r.full_name===REPO);
  requireThat(access.total_count===1 && repo && !repo.archived && repo.permissions?.push===true,
    403,'请确认应用仅安装于本课程，且此账号拥有写入权限。学生可直接使用本地保存。');
  return {id:user.id,login:user.login};
}
function validatePath(path,sha) {
  requireThat(typeof path==='string' && /^source\/lecture-\d{2}(?:-part-\d+)?\.ipynb$/.test(path),
    400,'仅允许更新课程讲义原稿。');
  requireThat(typeof sha==='string' && /^[a-f0-9]{40}$/.test(sha),409,'请先核对原稿版本。');
}
async function version(token,path,sha) {
  validatePath(path,sha);
  const tree=await git(token,'/repos/'+REPO+'/git/trees/main?recursive=1');
  const file=tree.tree.find(f=>f.path===path);
  requireThat(!tree.truncated && (!file || (file.type==='blob' && file.mode==='100644')) &&
    (file?.sha??null)===sha,409,'main 上的版本已改变或已有同名文件。本次未覆盖，请先备份并对照最新版本。');
}
function validateBody(path,text) {
  requireThat(typeof text==='string' && enc.encode(text).length<=MAX,413,'文件不能超过 10 MiB。');
  let nb;
  try {nb=JSON.parse(text)} catch {}
  requireThat(nb?.nbformat===4 && Array.isArray(nb.cells) && nb.cells.length &&
    nb.metadata && nb.cells.every(c=>c && ['code','markdown','raw'].includes(c.cell_type) &&
      (typeof c.source==='string'||Array.isArray(c.source))),400,'Notebook 格式错误，已停止发布。');
  {
    for(const cell of nb.cells) {
      if(cell.cell_type!=='markdown')continue;
      const source=[].concat(cell.source).join('');
      requireThat(!source.includes('/lite/lab/index.html?path=lecture-24-part-'),400,'请检查第 24 讲的跨篇目录。');
      for(const m of source.matchAll(/\]\(attachment:([^)\n]+)\)/g)) {
        requireThat(Object.hasOwn(cell.attachments||{},m[1]),400,'存在缺失的图片附件，无法发布。');
      }
      for(const obj of Object.values(cell.attachments||{})) {
        requireThat(['image/png','image/jpeg','image/gif'].some(k=>typeof obj[k]==='string'),400,'课程配图仅支持 PNG、JPEG 或 GIF。');
      }
    }
  }
}

async function handle(req,env) {
  const {origin,pathname:path,searchParams:query}=new URL(req.url);
  const ready=Boolean(env.SESSION_KEY && env.CLIENT_ID && env.CLIENT_SECRET);
  if(req.method==='GET' && path==='/health')return json({ready});
  if(req.method==='GET' && path==='/panel.js')return reply(client,'application/javascript');
  if(req.method==='GET' && ['/publish','/logout'].includes(path))return reply(panel,'text/html');
  requireThat(ready,503,'教师授权服务尚未配置完成。学生本地保存不受影响。');
  const key=await crypto.subtle.importKey('raw',decode(env.SESSION_KEY),'AES-GCM',false,['encrypt','decrypt']);
  if(path==='/login' && req.method==='GET') {
    const nonce=query.get('nonce');
    requireThat(/^[0-9a-f-]{36}$/.test(nonce||''),400,'请从课程网站点击教师登录。');
    const state=random(), verifier=random();
    const auth=new URL('https://github.com/login/oauth/authorize');
    auth.search=new URLSearchParams({client_id:env.CLIENT_ID,redirect_uri:origin+'/callback',state,
      code_challenge:url64(new Uint8Array(await crypto.subtle.digest('SHA-256',enc.encode(verifier)))),
      code_challenge_method:'S256'});
    return redirect(auth.href,cookie('p4d-login',await seal(key,'p4d-login',{state,verifier,nonce,exp:now()+600}),600));
  }
  if(path==='/callback' && req.method==='GET') {
    const login=await read(req,key,'p4d-login');
    requireThat(login.state===query.get('state') && query.get('code'),400,'登录取消或验证已过期，请从课程页重新登录。');
    const result=await githubRequest('https://github.com/login/oauth/access_token',{
      method:'POST',headers:{Accept:'application/json','Content-Type':'application/json','User-Agent':'Python4Data-Teacher'},
      body:JSON.stringify({client_id:env.CLIENT_ID,client_secret:env.CLIENT_SECRET,code:query.get('code'),
        redirect_uri:origin+'/callback',code_verifier:login.verifier})
    },'验证教师登录');
    const grant=await result.json().catch(()=>null);
    requireThat(result.ok && grant?.access_token,401,'GitHub 未能完成授权，请重新登录。');
    const token=grant.access_token;
    const user=await identity(token);
    const duration=Math.min(LIFE,grant.expires_in||LIFE);
    const exp=now()+duration;
    const session=await seal(key,'p4d',{id:user.id,token,exp,csrf:random()});
    // Only a non-authorizing UI indicator reaches the static course origin.
    const fragment=new URLSearchParams({nonce:login.nonce,login:user.login,exp});
    return redirect(COURSE+'teacher-login.html#'+fragment,cookie('p4d',session,duration),cookie('p4d-login','',0));
  }
  if(req.method==='POST' && path.startsWith('/api/')) {
    requireThat(req.headers.get('Origin')===origin && req.headers.get('Content-Type')==='application/json'
      && req.headers.get('X-Python4Data')==='1',403,'请求来源无效。');
    if(path==='/api/logout') {
      const r=json({ok:true});
      r.headers.append('Set-Cookie',cookie('p4d','',0));
      r.headers.append('Set-Cookie',cookie('p4d-login','',0));
      return r;
    }
    const session=await read(req,key,'p4d');
    requireThat(Number(req.headers.get('Content-Length')||0)<MAX*3,413,'文件过大。');
    const data=await req.json();
    const user=await identity(session.token);
    requireThat(user.id===session.id,403,'GitHub 账号已切换，请重新登录。');
    if(path==='/api/me')return json({login:user.login,csrf:session.csrf,exp:session.exp});
    requireThat(data.csrf===session.csrf,403,'请重新打开发布窗口。');
    await version(session.token,data.path,data.sha);
    if(path==='/api/check')return json({ok:true});
    if(path==='/api/commit') {
      requireThat(typeof data.message==='string' && data.message.trim() && data.message.length<=160,400,'请填写提交说明。');
      validateBody(data.path,data.content);
      const filename=data.path.split('/').map(encodeURIComponent).join('/');
      const result=await git(session.token,'/repos/'+REPO+'/contents/'+filename,{
        branch:'main',message:data.message.trim(),content:base64(enc.encode(data.content)),sha:data.sha
      });
      return json({sha:result.content.sha,commit:result.commit.sha});
    }
  }
  throw new Failure(404,'请通过课程网站进入教师模式。');
}
export default {
  async fetch(request,env) {
    try {return await handle(request,env)}
    catch(e) {
      const status=e instanceof Failure?e.status:502;
      const message=e instanceof Failure?e.message:'暂时无法连接 GitHub，请检查网络和仓库提交记录。';
      return new URL(request.url).pathname.startsWith('/api/')?json({message},status):reply(message,'text/plain',status);
    }
  }
};
