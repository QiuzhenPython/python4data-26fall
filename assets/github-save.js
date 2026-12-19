// Teacher mode controls the popup only. The Worker checks every read and write.
import {teacher,openPublisher} from './teacher-ui.js?v=COURSE';
import {prepareNotebook} from './publish-notebook.js?v=COURSE';
import {watchLectures,originalName,manifest} from './lecture-updates.js?v=COURSE';
let saving=false;
const revisions=new WeakMap();
function notice(message){
  document.getElementById('p4d-notice')?.remove();
  const box=document.createElement('div');
  box.id='p4d-notice';
  box.setAttribute('role','status');
  box.textContent=message;
  document.body.append(box);
  setTimeout(()=>box.remove(),6500);
}
async function proposal(ctx,user){
  saving=true;
  try{
    await ctx.ready;
    if(ctx.isDisposed||ctx.model.readOnly)throw new Error('讲义已关闭或只读，请返回原页面。');
    await ctx.save();
    if(ctx.model.dirty)throw new Error('仍有未保存的修改。请保存后重试。');
    const path=ctx.path;
    const text=ctx.model.toString();
    const original=originalName(path);
    const versions=await manifest();
    const entry=versions.sources?.[original];
    if(!entry || !original)throw new Error('已保存到当前浏览器。仅支持发布课程目录中的原讲义。');
    const nb=JSON.parse(text);
    const revision=revisions.get(ctx)??nb.metadata.python4data_revision;
    const published=revision?.path===entry.path?revision.sha:null;
    if(versions.paths[original]!==path && !published){
      throw new Error('已保留本地修改。旧版不能直接覆盖原稿，请从课程页打开最新版，合并修改后再提交。');
    }
    const {content,images}=await prepareNotebook(nb,entry);
    if(teacher()?.login!==user.login)throw new Error('登录状态已变更。草稿已保存，请重新登录。');
    return {path:entry.path,sha:published||entry.sha,content,login:user.login,
      note:'已保存到浏览器。'+(images?'已核对 '+images+' 张配图。':'')};
  }finally{saving=false}
}
function publish(ctx,user){
  const path=ctx.path;
  const opened=openPublisher(()=>proposal(ctx,user),(sha,draft)=>{
    if(!ctx.isDisposed && ctx.path===path){
      const revision={path:draft.path,sha,previous:draft.sha,submittedAt:Date.now()};
      revisions.set(ctx,revision);
      if(typeof ctx.model.setMetadata==='function'){
        ctx.model.setMetadata('python4data_revision',revision);
        ctx.save().catch(()=>notice('GitHub 提交成功，请另存本地修改。'));
      }
    }
    notice('已提交到 main，课程网站正在更新。');
  });
  if(!opened)ctx.save().then(()=>notice('已本地保存。允许弹窗后请重新按保存快捷键。')).catch(()=>notice('本地保存失败，请保留原页面。'));
}
window.addEventListener('keydown',event=>{
  if(!(event.metaKey||event.ctrlKey)||event.altKey||event.shiftKey||event.isComposing||
      (event.key.toLowerCase()!=='s'&&event.code!=='KeyS'))return;
  if(document.getElementById('p4d-update')){event.preventDefault();event.stopImmediatePropagation();return}
  const ctx=window.jupyterapp?.shell?.currentWidget?.context;
  const user=teacher();
  // Leave all student saves and other Lab documents to native JupyterLite.
  if(!user || !ctx || !originalName(ctx.path))return;
  event.preventDefault();
  event.stopImmediatePropagation();
  if(!event.repeat && !saving)publish(ctx,user);
},true);
watchLectures(notice).catch(()=>{});
