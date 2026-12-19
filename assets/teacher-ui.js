// No access token is exposed on the shared github.io origin. This local flag
// controls the UI only. The publishing service authorizes each operation.
const service = 'https://python4data-teacher.qiuzhenpython.workers.dev';
const prefix = 'python4data-26fall/';
const key = prefix + 'teacher';
export function teacher() {
  try {
    const state = JSON.parse(localStorage.getItem(key));
    if (state && /^[a-zA-Z0-9-]{1,39}$/.test(state.login) && state.exp * 1000 > Date.now()) return state;
  } catch {}
  return null;
}
function clear() {
  localStorage.removeItem(key);
  render();
}
function popup(action, channel) {
  const url = service + '/' + action + (action === 'login' ? '?nonce=' : '#') + channel;
  return window.open(url, '_blank', 'popup=yes,width=610,height=625');
}
function login() {
  const nonce = crypto.randomUUID();
  try {
    for (const name of Object.keys(localStorage)) {
      if (name.startsWith(prefix + 'request/') && Date.now()-Number(localStorage.getItem(name)) > 600000) {
        localStorage.removeItem(name);
      }
    }
    localStorage.setItem(prefix + 'request/' + nonce, Date.now());
  }
  catch { return alert('请允许浏览器存储课程偏好后再登录。'); }
  if (!popup('login',nonce)) alert('请允许本课程网站打开 GitHub 授权窗口。');
}
function logout() {
  const channel = crypto.randomUUID();
  const child = popup('logout',channel);
  if (!child) return alert('请允许弹窗以便退出教师模式。');
  // The server must expire the HttpOnly cookie before we show a signed-out UI.
  listen(child,channel,()=>{});
}
function listen(child,channel,handle) {
  const receive = event => {
    if (event.source !== child || event.origin !== service || event.data?.channel !== channel) return;
    if (event.data.type === 'expired') clear();
    else handle(event.data);
  };
  window.addEventListener('message',receive);
  const timer = setInterval(()=>{
    if (child.closed) {
      clearInterval(timer);
      window.removeEventListener('message',receive);
    }
  }, 1000);
}
export function openPublisher(makeDraft, committed) {
  const channel = crypto.randomUUID();
  const child = popup('publish',channel);
  if (!child) return false;
  const draft = makeDraft().then(proposal=>({proposal}),error=>({error:error.message || '无法保存，请保留原始讲义。'}));
  let sent = false;
  listen(child,channel,async data=>{
    if (data.type === 'ready' && !sent) {
      sent = true;
      const result = await draft;
      child.postMessage({channel,...result},service);
    }
    if (data.type === 'committed' && sent && /^[a-f0-9]{40}$/.test(data.sha)) {
      const {proposal} = await draft;
      if (proposal?.path === data.path) committed(data.sha,proposal);
    }
  });
  return true;
}
// The homepage uses the course byline. The guide and editor keep the account bar.
function bindByline(host) {
  const name = host.querySelector('.author-name');
  const author = name.textContent.trim();
  const panel = host.querySelector('.author-menu');
  const account = panel.querySelector('[data-teacher-user]');
  const leave = panel.querySelector('.author-logout');
  function expand(open) {
    panel.hidden = !open;
    name.setAttribute('aria-expanded', String(open));
  }
  function dismiss(event) {
    if (!panel.hidden && !host.contains(event.target)) expand(false);
  }
  document.addEventListener('click', dismiss);
  document.addEventListener('focusin', dismiss);
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !panel.hidden) {
      event.preventDefault();
      expand(false);
      name.focus();
    }
  });
  leave.addEventListener('click', () => {
    expand(false);
    name.focus();
    logout();
  });
  name.disabled = false;
  return user => {
    if (panel.contains(document.activeElement)) name.focus();
    expand(false);
    account.textContent = user ? '@' + user.login : '';
    name.setAttribute('aria-label', author + (user ? '，教师模式，查看账号和退出选项' : '，教师登录'));
    if (user) {
      name.setAttribute('aria-controls', panel.id);
      name.onclick = () => expand(panel.hidden);
    } else {
      name.removeAttribute('aria-expanded');
      name.removeAttribute('aria-controls');
      name.onclick = login;
    }
  };
}
const byline = document.querySelector('[data-teacher-byline]');
const renderByline = byline && bindByline(byline);
const bar = document.createElement('span');
bar.className = 'p4d-account';
bar.lang = 'zh-CN';
// The homepage link and guide use the same display state as the account bar.
// A template keeps their links out of the page until teacher mode is active.
const teacherSlots = Array.from(document.querySelectorAll('template[data-teacher-only]'),
  slot => [slot, slot.content.firstElementChild]);
const loginHint = document.querySelector('[data-teacher-login-hint]');
let expiry;
function render() {
  clearTimeout(expiry);
  const user = teacher();
  for (const [slot, view] of teacherSlots) {
    if (user && !view.isConnected) slot.after(view);
    if (!user && view.isConnected) slot.content.append(view);
  }
  if (loginHint) loginHint.hidden = !!user;
  if (user) expiry = setTimeout(render, Math.min(user.exp*1000-Date.now()+100, 28801000));
  if (renderByline) return renderByline(user);
  bar.replaceChildren();
  if (user) {
    const label = document.createElement('span');
    label.textContent = '教师模式 · ' + user.login;
    bar.append(label);
  }
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = user ? '退出' : '教师登录';
  button.title = user ? '退出教师模式' : '学生无需登录，教师可使用 GitHub 授权';
  button.onclick = user ? logout : login;
  bar.append(button);
}
function mount() {
  const host = document.querySelector('[data-teacher-menu],#jp-top-panel,#jp-menu-panel');
  if (host) {
    bar.classList.remove('p4d-floating');
    if (bar.parentElement !== host) host.append(bar);
    return true;
  }
  return false;
}
render();
if (!renderByline && !mount()) {
  bar.classList.add('p4d-floating');
  document.body.append(bar);
  const observer = new MutationObserver(()=>{ if(mount())observer.disconnect(); });
  observer.observe(document.body,{subtree:true,childList:true});
  setTimeout(()=>observer.disconnect(), 60000);
}
window.addEventListener('storage',event=>{if(event.key===key || event.key===null)render();});
window.addEventListener('pageshow',render);
