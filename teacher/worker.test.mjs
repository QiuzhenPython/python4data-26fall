// Run with node --test teacher/worker.test.mjs. Never contacts GitHub.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const code=readFileSync(new URL('worker.mjs',import.meta.url),'utf8').replace(/^import .*?;$/gm,'');
const {default:worker}=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'));
const env={CLIENT_ID:'fixture',CLIENT_SECRET:'test',SESSION_KEY:Buffer.alloc(32,11).toString('base64')};
const base='https://test.example.com';
const gh='/repos/QiuzhenPython/python4data-26fall';
const path='source/lecture-02.ipynb', sha='b'.repeat(40);
const content=JSON.stringify({nbformat:4,metadata:{},cells:[{cell_type:'markdown',source:'hello'}]});
const msg={path,sha,content,message:'更新讲义'};
function request(path,init,config=env){return worker.fetch(new Request(base+path,init),config)}
test('login, authorization, optimistic concurrency and explicit publication',async t=>{
  let current=sha,write=true,posted=0,target='selected', count=1, permissions={contents:'write',metadata:'read'};
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    assert.equal(options.redirect,'manual');
    const {pathname,host}=new URL(url);
    if(host==='github.com' && pathname==='/login/oauth/access_token'){
      assert.equal(JSON.parse(options.body).code_verifier.length,43);
      return Response.json({access_token:'mock-user-access',expires_in:3600});
    }
    assert.equal(host,'api.github.com');
    assert.equal(options.headers.Authorization,'Bearer mock-user-access');
    if(pathname==='/user')return Response.json({id:999,login:'teacher'});
    if(pathname==='/user/installations')return Response.json({installations:[{id:1,account:{login:'QiuzhenPython'},repository_selection:target,permissions}]});
    if(pathname==='/user/installations/1/repositories')return Response.json({total_count:count,repositories:[{full_name:'QiuzhenPython/python4data-26fall',id:1492695882,permissions:{push:write}}]});
    if(pathname===gh+'/git/trees/main')return Response.json({tree:[{path,sha:current,type:'blob',mode:'100644'}]});
    if(pathname===gh+'/contents/'+path && options.method==='PUT'){
      const data=JSON.parse(options.body);
      assert.equal(data.branch,'main');assert.equal(data.sha,current);
      assert.equal(Buffer.from(data.content,'base64').toString(),content);
      posted++; current='c'.repeat(40);
      return Response.json({content:{sha:current},commit:{sha:'d'.repeat(40)}});
    }
    throw new Error('unexpected route');
  });
  const start=await request('/login?nonce='+crypto.randomUUID());
  assert.equal(start.status,303);
  const u=new URL(start.headers.get('Location'));
  assert.equal(u.origin,'https://github.com');
  assert.equal(u.searchParams.get('code_challenge_method'),'S256');
  const cookie=r=>r.headers.getSetCookie()[0].split(';')[0];
  const callbackHeaders={headers:{Cookie:cookie(start)}};
  assert.equal((await request('/callback?code=fake&state=bad',callbackHeaders)).status,400);
  const finish=await request('/callback?code=fake&state='+u.searchParams.get('state'),callbackHeaders);
  assert.equal(finish.status,303);
  assert.ok(finish.headers.get('Location').startsWith('https://qiuzhenpython.github.io/python4data-26fall/teacher-login.html#'));
  assert.ok(!JSON.stringify([...finish.headers]).includes('mock-user-access'));
  assert.match(finish.headers.getSetCookie()[0],/HttpOnly; Secure; SameSite=Lax/);
  const post=(action,data={},session=cookie(finish),origin=base)=>request('/api/'+action,{method:'POST',
    headers:{'Content-Type':'application/json','X-Python4Data':'1',Cookie:session,Origin:origin},body:JSON.stringify(data)});
  assert.equal((await post('me',{},'')).status,401);
  assert.equal((await post('me',{},cookie(finish)+'error')).status,401);
  assert.equal((await post('commit',msg,cookie(finish),'https://other.example')).status,403);
  assert.equal((await post('commit',msg)).status,403);
  const me=await (await post('me')).json();
  assert.equal(me.login,'teacher');
  const valid={...msg,csrf:me.csrf};
  for(const bad of ['source/../a.py','.github/workflows/pages.yml','index.html','source/extra/sub.py','source/evil.html','source/random.ipynb','source/lecture-02.py','assets/lecture.css','source/a.ipynb?ref=fake'])
    assert.equal((await post('commit',{...valid,path:bad})).status,400);
  assert.equal((await post('check',valid)).status,200);
  assert.equal((await post('commit',{...valid,content:'{}'})).status,400);
  assert.equal((await post('commit',{...valid,content:content.replace('hello','![x](attachment:missing.png)')})).status,400);
  assert.equal((await post('commit',{...valid,sha:null})).status,409);
  assert.equal((await post('commit',{...valid,sha:'a'.repeat(40)})).status,409);
  target='all';assert.equal((await post('commit',valid)).status,403);target='selected';
  permissions.issues='write';assert.equal((await post('commit',valid)).status,403);delete permissions.issues;
  count=2;assert.equal((await post('commit',valid)).status,403);count=1;
  write=false;assert.equal((await post('commit',valid)).status,403);write=true;
  assert.equal(posted,0);
  assert.equal((await post('commit',valid)).status,200);
  assert.equal((await post('commit',valid)).status,409);
  assert.equal(posted,1);
  const signout=await post('logout');
  assert.match(signout.headers.getSetCookie()[0],/Max-Age=0/);
});
