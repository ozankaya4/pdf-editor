const $ = (selector) => document.querySelector(selector);
const adminPage = location.pathname.replace(/\/$/,'') === '/admin';
const panel = $('#account-main');
let active = null;
let submitting = false;

function element(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}
function message(text, error=false) {
  const row = $('#account-status');
  row.className = error ? 'error' : '';
  row.textContent = text;
  row.hidden = !text;
}
async function api(path, data) {
  const opts = data === undefined ? {} : {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)
  };
  let response;
  try { response = await fetch(path,opts); }
  catch { throw new Error('Bağlantı kurulamadı. Yeniden deneyin.'); }
  const result = await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(result.error || 'İstek tamamlanamadı. Yeniden deneyin.');
  return result;
}
async function listUsers() {
  const {users} = await api('/api/admin/users');
  $('#user-count').textContent = users.length+' kullanıcı';
  $('#users').replaceChildren(...users.map(user => {
    const row = document.createElement('li');
    row.append(element('span','',user.name),element('small','',user.role==='admin'?'Yönetici':'Üye'));
    if(user.role !== 'admin'){
      const revoke = element('button','secondary','Erişimi kaldır');
      revoke.setAttribute('aria-label',user.name+' için erişimi kaldır');
      revoke.type='button';
      revoke.addEventListener('click',()=>{
        if(!confirm(user.name+' kullanıcısının erişimi kaldırılsın mı?'))return;
        perform(async()=>{
          await api('/api/admin/revoke',{id:user.id});
          await listUsers();message(user.name+' kullanıcısının erişimi kaldırıldı.');
        });
      });
      row.append(revoke);
    }
    return row;
  }));
}
async function refresh() {
  active = await api('/api/account');
  const user = active.user;
  const admin = user?.role === 'admin';
  $('#auth-box').hidden = !!user;
  $('#profile').hidden = !user;
  $('#admin-box').hidden = !(adminPage && admin);
  $('#admin-link').hidden = !admin || adminPage;
  const title = adminPage ? 'Yönetim paneli' : 'Hesabım';
  $('#account-title').textContent = title;
  document.title = title+' · Forma';
  if(user){
    $('#display-name').textContent = user.name;
    $('.profile-icon').textContent = user.name.slice(0,1).toLocaleUpperCase('tr');
    const max=active.limits?.mb;
    const membership=[admin?'Yönetici':'Üye','Saatlik belge sınırı yok'];
    if(Number.isFinite(max))membership.push(max+' MB');
    $('#membership').textContent = membership.join(' · ');
    $('#password-form [name=username]').value=user.name;
    if(adminPage && admin)await listUsers();
  }
  if(user && !admin && adminPage)message('Bu sayfa yönetici erişimi gerektirir.',true);
  else message('');
}
async function perform(action) {
  if(submitting)return;
  submitting=true;
  panel.setAttribute('aria-busy','true');
  panel.querySelectorAll('button').forEach(btn=>btn.disabled=true);
  try{await action();}
  catch(error){message(error.message,true);}
  finally{
    submitting=false;panel.removeAttribute('aria-busy');
    panel.querySelectorAll('button').forEach(btn=>btn.disabled=false);
  }
}
function onSubmit(selector, handler) {
  const form=$(selector);
  form.addEventListener('submit',event=>{
    event.preventDefault();
    perform(()=>handler(Object.fromEntries(new FormData(form)),form));
  });
}
onSubmit('#login-form',async(data,form)=>{
  await api('/api/account/login',data);
  form.reset();await refresh();
});
onSubmit('#password-form',async(data,form)=>{
  await api('/api/account/password',{old_password:data.old_password,password:data.password});
  form.reset();$('#password-editor').open=false;await refresh();
  message('Parolanız güncellendi.');
});
onSubmit('#create-form',async(data,form)=>{
  await api('/api/admin/users',data);
  form.reset();await listUsers();message(data.name+' kullanıcısı oluşturuldu.');
});
$('#logout').addEventListener('click',()=>perform(async()=>{
  await api('/api/account/logout',{});$('#password-form').reset();$('#password-editor').open=false;
  $('#create-form').reset();$('#users').replaceChildren();await refresh();
}));
refresh().catch(error=>{
  message(error.message,true);
  const retry=element('button','secondary','Yeniden dene');
  retry.type='button';retry.addEventListener('click',()=>location.reload());
  $('#account-status').append(' ',retry);
});
