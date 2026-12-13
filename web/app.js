const $ = (selector) => document.querySelector(selector);
const el = (tag, className, text) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
};

const shapes = {
  account:'<circle cx="12" cy="8" r="4"/><path d="M4.5 21v-2a7.5 7.5 0 0 1 15 0v2"/>',
  all:'<rect x="3" y="3" width="7" height="7" rx="1.6"/><rect x="14" y="3" width="7" height="7" rx="1.6"/><rect x="3" y="14" width="7" height="7" rx="1.6"/><rect x="14" y="14" width="7" height="7" rx="1.6"/>',
  pages:'<path d="M8 3h8l4 4v12a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M15 3v5h5M9 12h7M9 16h5"/>',
  convert:'<path d="M3 7h16m-4-4 4 4-4 4M21 17H5m4 4-4-4 4-4"/>',
  edit:'<path d="M13 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-7"/><path d="m10 14 1-4 7-7a2 2 0 0 1 3 3l-7 7-4 1z"/>',
  security:'<path d="M12 2 3.5 5.5v5.6c0 4.9 3.1 8.2 8.5 10.9 5.4-2.7 8.5-6 8.5-10.9V5.5L12 2z"/><path d="m8.5 11.5 2.5 2.5 4.5-5"/>',
  scan:'<path d="M3 8V4a1 1 0 0 1 1-1h4m8 0h4a1 1 0 0 1 1 1v4m0 8v4a1 1 0 0 1-1 1h-4m-8 0H4a1 1 0 0 1-1-1v-4M2 12h20"/><path d="M8 8h8m-8 8h8"/>',
  globe:'<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
  menu:'<path d="M3 6h18M3 12h18M3 18h18"/>',
  workspace:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/>',
  search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
  folder:'<path d="M3 9V6a1.5 1.5 0 0 1 1.5-1.5H9l2 2h7a2 2 0 0 1 2 2V10M4.5 10H21l-2 8a2 2 0 0 1-2 1.5H5A2 2 0 0 1 3 18l-1-6a1.7 1.7 0 0 1 1.5-2z"/>',
  merge:'<path d="M5 3h8l3 3v3H9a2 2 0 0 0-2 2v5H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M10 8h8l3 3v8a2 2 0 0 1-2 2h-9a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2zM17 8v4h4M11 16h6m-3-3v6"/>',
  split:'<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="m8.5 7.5 12 12m-12-3 12-12M13.5 10.5 12 12"/>',
  compress:'<path d="M4 4l6 6m0-5v5H5m15 10-6-6m5 0h-5v5"/><path d="M17 3h4v4M3 17v4h4"/>',
  sign:'<path d="m4 15 3-6 8-7 4 4-8 8-7 2zM13.5 4.5l4 4M2 21c4-6 7 3 11-3s5 2 9 0"/>',
  rotate:'<path d="M20 10a8 8 0 1 0-1.3 7.1M20 4v6h-6"/><path d="M9 8h4l2 2v6H9z"/>',
  crop:'<path d="M6 2v14a2 2 0 0 0 2 2h14M2 6h14a2 2 0 0 1 2 2v14M14.5 9.5l5-5"/>',
  numbers:'<path d="M8 3h8l4 4v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM15 3v5h5m-11 3-1 7m6-7-1 7m-6-5h9m-9 3h9"/>',
  watermark:'<path d="M12 2c2.3 3.8 7.5 8.7 7.5 12.8a7.5 7.5 0 0 1-15 0C4.5 10.7 9.7 5.8 12 2z"/><path d="M8 15a4 4 0 0 0 4 4"/>',
  lock:'<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2"/>',
  unlock:'<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 7.5-2m-3.5 10v2"/>',
  compare:'<rect x="2" y="4" width="8" height="16" rx="1.5"/><rect x="14" y="4" width="8" height="16" rx="1.5"/><path d="M5 9h2m-2 4h2m10-4h2m-2 4h2"/>',
  forms:'<rect x="3" y="3" width="18" height="18" rx="2"/><path d="m6 8 1.3 1.4L10 6.6M13 8h5M6 13h4v4H6zM13 15h5"/>',
  word:'<path d="M6 2h9l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zM14 2v6h6M7.5 12l1.7 5.6 2.2-4.3 2.3 4.3 1.7-5.6"/>',
  powerpoint:'<path d="M3 4h18M4.5 4v12h15V4M12 16v5m-4 0 4-3 4 3"/><path d="M8 12V9m4 3V7m4 5v-2"/>',
  markdown:'<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M5.5 15V9l3 3 3-3v6m5-6v6m-2-2 2 2 2-2"/>',
  excel:'<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 9v12M15 9v12"/>',
  jpg:'<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8" cy="8" r="1.5"/><path d="m3 17 5-5 3 3 4-6 6 7"/>',
  html:'<path d="m8 7-5 5 5 5m8-10 5 5-5 5m-3-14-2 18"/>',
  pdfa:'<rect x="3" y="3" width="18" height="5" rx="1"/><path d="M5 8v12h14V8m-9 4h4"/>',
  ocr:'<path d="M3 8V3h5m8 0h5v5m0 8v5h-5m-8 0H3v-5M7 16l3-8 3 8m-5-2h4m4-6v8"/>',
  repair:'<path d="M14 4a6 6 0 0 0-7 8L2.8 17a2.6 2.6 0 1 0 3.7 3.7l5-4.6a6 6 0 0 0 7.8-7.4l-4 4-3.8-3.8L16 4z"/>',
  close:'<path d="m6 6 12 12M18 6 6 18"/>',
  upload:'<path d="M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4M12 15V3m-5 5 5-5 5 5"/>',
  camera:'<path d="M3 6h4l2-3h6l2 3h4v14H3z"/><circle cx="12" cy="13" r="4"/>',
  up:'<path d="m6 15 6-6 6 6"/>',down:'<path d="m6 9 6 6 6-6"/>',
  prev:'<path d="m15 6-6 6 6 6"/>',next:'<path d="m9 6 6 6-6 6"/>'
};
function icon(name) {
  const template = document.createElement('template');
  template.innerHTML = '<svg aria-hidden="true" class="ui-icon" viewBox="0 0 24 24">' + (shapes[name] || shapes.pages) + '</svg>';
  return template.content.firstElementChild;
}
document.querySelectorAll('[data-icon]').forEach(node => node.append(icon(node.dataset.icon)));
const categories = [
  ['all','Tüm araçlar','all'], ['pages','Sayfa işlemleri','pages'], ['convert','Dönüştürme','convert'],
  ['edit','Düzenleme','edit'], ['security','İmza ve güvenlik','security'], ['scan','Tarama ve onarım','scan']
];
const tools = [
  ['merge','PDF birleştir','Dosyaları tek belgede toplayın.','pages','merge','mint','Birleştir'],
  ['split','PDF ayır','Sayfaları ayrı dosyalara çıkarın.','pages','split','lilac','Ayır'],
  ['compress','PDF sıkıştır','Dosya boyutunu küçültün.','pages','compress','ochre','Sıkıştır'],
  ['edit','PDF düzenle','Metinleri ve görselleri taşıyıp değiştirin.','edit','edit','mint','Düzenleyiciyi aç'],
  ['sign','PDF imzala','İmzanızı çizin ve belgeye yerleştirin.','security','sign','blue','İmza ekle'],
  ['compare','PDF karşılaştır','İki belgeyi yan yana inceleyin.','edit','compare','coral','Karşılaştır'],
  ['word','Word dönüştürücü','PDF ve Word arasında dönüştürün.','convert','word','blue','Dönüştür'],
  ['powerpoint','PowerPoint dönüştürücü','PDF ve sunum arasında dönüştürün.','convert','powerpoint','coral','Dönüştür'],
  ['excel','Excel dönüştürücü','PDF ve Excel arasında dönüştürün.','convert','excel','mint','Dönüştür'],
  ['jpg','JPG dönüştürücü','PDF ve görsel arasında dönüştürün.','convert','jpg','lilac','Dönüştür'],
  ['markdown','Markdown dönüştürücü','PDF ve Markdown arasında dönüştürün.','convert','markdown','sea','Dönüştür'],
  ['html','HTML dönüştürücü','PDF ve HTML arasında dönüştürün.','convert','html','ochre','Dönüştür'],
  ['rotate','PDF döndür','Sayfaların yönünü değiştirin.','pages','rotate','blue','Döndür'],
  ['crop','PDF kırp','Sayfa kenarlarını kırpın.','pages','crop','sea','Kırp'],
  ['numbers','Sayfa numarası ekle','Belgenin sayfalarını numaralandırın.','pages','numbers','lilac','Numara ekle'],
  ['watermark','Filigran ekle','Sayfalara filigran metni yerleştirin.','edit','watermark','sea','Filigran ekle'],
  ['forms','PDF formu oluştur','Form alanlarını algılayıp doldurulabilir yapın.','edit','forms','mint','Form oluştur'],
  ['encrypt','Şifre koy','Belgeyi bir açılış şifresiyle koruyun.','security','lock','ochre','Şifre koy'],
  ['unlock','Şifre kaldır','Mevcut şifreyle PDF kilidini açın.','security','unlock','lilac','Şifreyi kaldır'],
  ['scan','PDF’e tara','Kamera veya fotoğraflardan PDF oluşturun.','scan','scan','mint','PDF oluştur'],
  ['ocr','OCR ile metin tanı','Taranan sayfaları aranabilir yapın.','scan','ocr','blue','Metni tanı'],
  ['repair','PDF onar','Hasarlı PDF dosyasını yeniden oluşturun.','scan','repair','coral','Onar'],
  ['pdfa','PDF/A oluştur','Belgeyi PDF/A-2b biçiminde arşivleyin.','convert','pdfa','ochre','PDF/A oluştur']
].map(([id,title,desc,group,symbol,tone,action]) => ({id,title,desc,group,symbol,tone,action}));
const formats = {
  word:['Word','.doc,.docx','DOC, DOCX'], powerpoint:['PowerPoint','.ppt,.pptx','PPT, PPTX'],
  excel:['Excel','.xls,.xlsx','XLS, XLSX'], markdown:['Markdown','.md,.markdown','MD'],
  html:['HTML','.html,.htm','HTML'], jpg:['JPG','.jpg,.jpeg,.png,.webp,.tif,.tiff','JPG, PNG, WebP, TIFF']
};
let category = 'all', selectedTool, files = [], fromPdf = true, camera, operation, downloadUrl;
let launchedBy = null, comparison = null, account = null;
async function updateAccount() {
  try {
    const response=await fetch('/api/account');
    if(!response.ok)return;
    account=await response.json();
    renderLimits();
  } catch { /* The catalog stays usable while account information is unavailable. */ }
}
function renderLimits() {
  const limits=account?.limits;
  if(!limits)return;
  const row=$('#upload-limit'), amount=limits.documents_per_hour;
  const max=Number.isFinite(limits.mb)?limits.mb+' MB':'';
  const quota=amount===null?'Saatlik belge sınırı yok':('Saatte '+amount+' belge');
  row.replaceChildren(document.createTextNode([account.user?.name||'Misafir',quota,max].filter(Boolean).join(' · ')));
  if(!account.user){
    const multi=['compare','merge'].includes(selectedTool?.id);
    const link=el('a','',multi?'İki farklı belge için giriş yapın':'Giriş yap');
    link.href='/hesap';row.append(link);
  }
  row.hidden=false;
}
updateAccount();
window.addEventListener('pageshow',event=>{if(event.persisted)updateAccount();});
const dialog = $('#tool-dialog');
const simplify = value => value.toLocaleLowerCase('tr').normalize('NFD').replace(/\p{M}/gu,'').replaceAll('ı','i');
if (!/Mac|iPhone|iPad/.test(navigator.platform)) $('#shortcut').textContent = 'Ctrl K';
function renderCatalog() {
  const query = simplify($('#search').value.trim());
  const name = categories.find(item => item[0] === category)[1];
  const visible = tools.filter(tool => (category === 'all' || tool.group === category) &&
    simplify([tool.title,tool.desc,tool.id,nameForGroup(tool.group),formats[tool.id]?.[2] || ''].join(' ')).includes(query));
  $('#hero').hidden = category !== 'all' || !!query;
  $('#crumb').textContent = name;
  $('#page-title').textContent = category === 'all' ? 'PDF araçları' : name;
  $('#catalog-heading').textContent = query ? 'Arama sonuçları' : (category === 'all' ? 'Tüm araçlar' : 'Araçlar');
  $('#tool-count').textContent = visible.length + ' araç';
  $('#empty').hidden = !!visible.length;
  $('#tools').replaceChildren(...visible.map(tool => {
    const button = el('button','tool-tile');
    const badge = el('span','tile-icon t-' + tool.tone);
    badge.append(icon(tool.symbol));
    button.append(badge,el('h3','',tool.title),el('p','',tool.desc));
    button.addEventListener('click', () => openTool(tool, button));
    return button;
  }));
}
function nameForGroup(id) { return categories.find(item => item[0] === id)?.[1] || ''; }
function closeRail() {
  $('.shell').classList.remove('rail-open'); $('#rail-shade').hidden = true; $('#menu-toggle').setAttribute('aria-expanded','false');
}
for (const [id,label,symbol] of categories) {
  const button = el('button','nav-item',label); button.prepend(icon(symbol));
  button.setAttribute('aria-current',String(id === category));
  button.addEventListener('click', () => {
    category = id; $('#search').value = '';
    $('#categories').querySelector('[aria-current=true]')?.setAttribute('aria-current','false'); button.setAttribute('aria-current','true');
    closeRail(); renderCatalog(); window.scrollTo({top:0});
  });
  $('#categories').append(button);
}
$('#menu-toggle').addEventListener('click', () => {
  $('.shell').classList.add('rail-open'); $('#rail-shade').hidden = false; $('#menu-toggle').setAttribute('aria-expanded','true');
  $('#categories [aria-current=true]').focus();
});
$('#rail-shade').addEventListener('click',closeRail);
$('#search').addEventListener('input',renderCatalog);
$('#clear-search').addEventListener('click',() => { $('#search').value='';renderCatalog();$('#search').focus(); });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') closeRail();
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k' && !document.querySelector('dialog[open]')) {
    e.preventDefault(); $('#search').focus(); $('#search').select();
  }
});
$('#open-editor').addEventListener('click', () => openTool(tools.find(x => x.id === 'edit'),$('#open-editor')));
renderCatalog();

function field(label, name, {type='text',value='',min,max,step,required=true,hint,choices,placeholder}={}) {
  const wrapper = el('label','field',label);
  let input;
  if (choices) {
    input = el('select'); choices.forEach(([val,txt]) => input.add(new Option(txt,val)));
  } else { input = el('input'); input.type = type; }
  input.name=name; input.id='opt-'+name;
  input.value = value;
  if (min !== undefined) input.min=min;
  if (max !== undefined) input.max=max;
  if (step !== undefined) input.step=step;
  if (placeholder) input.placeholder=placeholder;
  if (type==='password') input.autocomplete=name.includes('new')?'new-password':'off';
  input.required=required;
  wrapper.append(input);
  if (hint) wrapper.append(el('small','',hint));
  return wrapper;
}
const choice = (label,name,value,choices) => field(label,name,{value,choices});
function loadFields(id) {
  const fields=$('#fields');
  fields.replaceChildren();
  if(id==='split'){
    const mode=choice('Ayırma biçimi','mode','extract',[['extract','Seçili sayfaları tek PDF’e çıkar'],['each','Her sayfayı ayrı PDF olarak kaydet (ZIP)']]);
    const range=field('Sayfalar','ranges',{placeholder:'Örn. 1-3, 5'});
    mode.querySelector('select').addEventListener('change',e => {range.hidden=e.target.value==='each';range.querySelector('input').disabled=range.hidden;});
    fields.append(mode,range);
  }
  if(id==='compress') fields.append(choice('Sıkıştırma düzeyi','level','ebook',[['screen','Yüksek sıkıştırma'],['ebook','Dengeli'],['printer','Yüksek kalite']]));
  if(id==='rotate') fields.append(choice('Saat yönünde döndür','degrees','90',[['90','90°'],['180','180°'],['270','270°']]));
  if(id==='encrypt'||id==='unlock') fields.append(field(id==='encrypt'?'Yeni şifre':'Mevcut şifre','password',{type:'password'}));
  if(id==='watermark') fields.append(field('Filigran metni','text',{placeholder:'Örn. TASLAK'}),choice('Opaklık','opacity','0.25',[['0.15','%15'],['0.25','%25'],['0.5','%50'],['0.75','%75']]));
  if(id==='numbers') fields.append(choice('Konum','position','bottom-center',[['bottom-center','Alt orta'],['bottom-right','Alt sağ'],['top-right','Üst sağ']]),field('Başlangıç numarası','start',{type:'number',value:1,min:1,step:1}));
  if(id==='ocr') fields.append(choice('Belge dili','language','tur+eng',[['tur+eng','Türkçe ve İngilizce'],['tur','Türkçe'],['eng','İngilizce']]));
  if(id==='crop'){
    const row=el('div','field-row');
    for(const [name,label] of [['left','Sol'],['right','Sağ'],['top','Üst'],['bottom','Alt']]) row.append(field(label+' (pt)',name,{type:'number',value:18,min:0,step:'any'}));
    fields.append(row,el('p','note','Tüm sayfalara uygulanır. 72 pt = 2,54 cm.'));
  }
  if(id==='forms') fields.append(choice('Form alanları','fieldMode','auto',[['auto','Otomatik algıla'],['manual','Sayfa üzerinde elle ekle']]));
  if(id==='compare'){
    const details=el('details','compact-upload');
    details.append(el('summary','','Şifreli belgeler'));
    const row=el('div','field-row');
    row.append(field('Birinci belge şifresi','password0',{type:'password',required:false}),field('İkinci belge şifresi','password1',{type:'password',required:false}));
    details.append(row);fields.append(details);
  }
  if(id==='edit'||id==='sign'){
    const details=el('details','compact-upload');
    details.append(el('summary','','Şifreli belge'),field('Belge şifresi','password',{type:'password',required:false})); fields.append(details);
  }
}
function configureInput() {
  const id=selectedTool.id, format=formats[id], images=id==='scan'||(id==='jpg'&&!fromPdf);
  const multi=id==='merge'||id==='compare'||images;
  const extensions=id==='scan'?formats.jpg[1]:(format&&!fromPdf?format[1]:'.pdf');
  const names=id==='scan'?formats.jpg[2]:(format&&!fromPdf?format[2]:'PDF');
  $('#file-input').accept=extensions; $('#file-input').multiple=multi;
  $('#choose-label').textContent = files.length&&multi?'Dosya ekle':(multi?'Dosyaları seç':'Dosya seç');
  $('#choose-caption').textContent=names+' · Buraya sürükleyip bırakın';
  $('#scan-actions').hidden=id!=='scan';
}
function renderDirection() {
  const host=$('#direction');host.replaceChildren();
  const format=formats[selectedTool.id];if(!format)return;
  const tabs=el('div','direction-tabs');
  for(const forward of [true,false]){
    const b=el('button','',forward?'PDF → '+format[0]:format[0]+' → PDF');b.type='button';
    b.setAttribute('aria-pressed',String(forward===fromPdf));
    b.addEventListener('click',()=>{
      if(forward===fromPdf)return;
      fromPdf=forward;files=[];$('#file-input').value='';clearResult();renderDirection();renderFiles();configureInput();
    });
    tabs.append(b);
  }
  host.append(tabs);
}
function clearResult() {
  $('#form-status').hidden=true;$('#form-status').replaceChildren();
  if(downloadUrl){URL.revokeObjectURL(downloadUrl);downloadUrl=null;}
}
function status(message,error=false,working=false) {
  const row=$('#form-status'); row.replaceChildren();row.className=error?'error':'';
  if(working)row.append(el('span','spinner'));
  row.append(document.createTextNode(message));row.hidden=false;
}
function setBusy(busy) {
  $('#tool-form').inert=busy;
  // The close button remains operable during long OCR and conversion requests.
  $('#tool-dialog').setAttribute('aria-busy',String(busy));
}
function openTool(tool,trigger) {
  selectedTool=tool;launchedBy=trigger;files=[];fromPdf=true;comparison=null;
  $('#tool-form').reset();$('#tool-form').hidden=false;setBusy(false);clearResult();
  $('#compare-view').replaceChildren();$('#compare-view').hidden=true;dialog.classList.remove('compare-active');
  $('#dialog-title').textContent=tool.title;$('#dialog-caption').textContent=tool.desc;
  $('#dialog-icon').className='tile-icon t-'+tool.tone;$('#dialog-icon').replaceChildren(icon(tool.symbol));
  $('#submit').textContent=tool.action;
  renderDirection();loadFields(tool.id);renderFiles();configureInput();renderLimits();dialog.showModal();
}
$('#fields').addEventListener('input',clearResult);
function stopCamera() {
  camera?.getTracks().forEach(track=>track.stop());camera=null;
  $('#camera-view video').srcObject=null;$('#camera-view').hidden=true;
}
function closeTool() { dialog.close(); }
dialog.addEventListener('close',()=>{
  operation?.abort(); operation=null;
  comparison?.panels.forEach(panel => panel.controller?.abort());
  stopCamera();clearResult();files=[];comparison=null;setBusy(false);
  launchedBy?.focus();
});
$('#cancel').addEventListener('click',closeTool);$('#dialog-close').addEventListener('click',closeTool);
dialog.addEventListener('click',e=>{
  if(e.target!==dialog)return;
  const box=dialog.getBoundingClientRect();
  if(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom)closeTool();
});
$('#dropzone').addEventListener('click',()=>$('#file-input').click());
function renderFiles() {
  $('#file-list').replaceChildren(...files.map((file,index)=>{
    const row=el('li','file-row'),filename=el('span','file-name',file.name);
    filename.title=file.name;row.append(icon('pages'),filename,el('span','file-size',file.size>=1048576?(file.size/1048576).toFixed(1)+' MB':Math.max(1,Math.round(file.size/1024))+' KB'));
    function action(name,label,fn,disabled=false) {
      const b=el('button','icon-button');b.type='button';b.title=label;b.setAttribute('aria-label',file.name+' · '+label);b.disabled=disabled;b.append(icon(name));
      b.addEventListener('click',()=>{fn();clearResult();renderFiles();configureInput();});row.append(b);
    }
    if(files.length>1){
      action('up','Yukarı taşı',()=>{[files[index-1],files[index]]=[files[index],files[index-1]];},index===0);
      action('down','Aşağı taşı',()=>{[files[index+1],files[index]]=[files[index],files[index+1]];},index===files.length-1);
    }
    action('close','Kaldır',()=>files.splice(index,1)); return row;
  }));
  $('#submit').disabled=selectedTool.id==='compare'?files.length!==2:(selectedTool.id==='merge'?files.length<2:!files.length);
}
function addFiles(incoming) {
  if(!incoming.length)return;
  const input=$('#file-input'),allowed=input.accept.split(',');
  const invalid=incoming.find(f=>!allowed.some(ext=>f.name.toLowerCase().endsWith(ext)));
  if(invalid){status('Desteklenmeyen dosya biçimi: '+invalid.name,true);return;}
  if(!input.multiple&&incoming.length>1){status('Bu araç için bir dosya seçin.',true);return;}
  if(selectedTool.id==='compare'&&files.length+incoming.length>2){status('Karşılaştırmak için iki PDF seçin.',true);return;}
  const nextFiles=input.multiple?[...files,...incoming]:incoming;
  if(nextFiles.length>75){status('Bir işlemde en fazla 75 dosya seçebilirsiniz.',true);return;}
  const bytes=selectedTool.id==='compare'?Math.max(...nextFiles.map(file=>file.size)):nextFiles.reduce((sum,file)=>sum+file.size,0);
  if(Number.isFinite(account?.limits?.mb)&&bytes>account.limits.mb*1024*1024){status('Dosya boyutu '+account.limits.mb+' MB sınırını aşıyor.',true);return;}
  files=nextFiles;
  clearResult();renderFiles();configureInput();
}
$('#file-input').addEventListener('change',e=>{addFiles(Array.from(e.target.files));e.target.value='';});
const zone=$('#dropzone');
for(const type of ['dragenter','dragover'])zone.addEventListener(type,e=>{e.preventDefault();zone.classList.add('drag');});
zone.addEventListener('dragleave',()=>zone.classList.remove('drag'));
zone.addEventListener('drop',e=>{e.preventDefault();zone.classList.remove('drag');addFiles(Array.from(e.dataTransfer.files));});
$('#camera-input').addEventListener('change',e=>{addFiles(Array.from(e.target.files));e.target.value='';});
$('#camera-open').addEventListener('click',async()=>{
  if(!navigator.mediaDevices?.getUserMedia){$('#camera-input').click();return;}
  try{
    stopCamera();
    const stream=await navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:{ideal:'environment'},width:{ideal:2400},height:{ideal:3200}}});
    if(!dialog.open||selectedTool.id!=='scan'){stream.getTracks().forEach(t=>t.stop());return;}
    camera=stream;$('#camera-view video').srcObject=camera;$('#camera-view').hidden=false;clearResult();
  }catch{status('Kamera açılamadı. Kamera iznini kontrol edin veya bir fotoğraf seçin.',true);}
});
$('#camera-stop').addEventListener('click',stopCamera);
$('#camera-capture').addEventListener('click',()=>{
  const video=$('#camera-view video');if(!video.videoWidth){status('Kamera görüntüsü hazırlanıyor. Yeniden deneyin.',true);return;}
  const canvas=el('canvas');canvas.width=video.videoWidth;canvas.height=video.videoHeight;canvas.getContext('2d').drawImage(video,0,0);
  canvas.toBlob(blob=>{if(blob&&dialog.open&&selectedTool.id==='scan')addFiles([new File([blob],'tarama-'+(files.length+1)+'.jpg',{type:'image/jpeg'})]);},'image/jpeg',.92);
});

async function post(path,form,signal) {
  const res=await fetch(path,{method:'POST',body:form,signal});
  if(res.ok)return res;
  let message=res.status===413?'Dosya boyutu yükleme sınırını aşıyor.':'İşlem tamamlanamadı. Lütfen yeniden deneyin.';
  try{const result=await res.json();if(typeof result.error==='string')message=result.error;}catch{/* Proxy responses may be plain text. */}
  throw new Error(message);
}
function nameFromResponse(res) {
  const header=res.headers.get('Content-Disposition')||'';
  const encoded=header.match(/filename\*=UTF-8''([^;]+)/i);
  if(encoded)try{return decodeURIComponent(encoded[1]);}catch{/* Fall back to the ASCII filename. */}
  return header.match(/filename="([^"]+)"/i)?.[1] || header.match(/filename=([^;]+)/i)?.[1] || 'sonuc.pdf';
}
function panelButton(symbol,label) {
  const btn=el('button','icon-button'); btn.type='button';btn.title=label;btn.setAttribute('aria-label',label);btn.append(icon(symbol));return btn;
}
function makePanel(file,password) {
  const node=el('section','compare-panel');
  const header=el('header'),name=el('strong','',file.name),prev=panelButton('prev','Önceki sayfa'),next=panelButton('next','Sonraki sayfa');
  name.title=file.name;
  const counter=el('span','page-counter'),view=el('div','page-preview'),image=el('img');
  header.append(name,prev,counter,next);view.append(image);node.append(header,view);
  return {file,password,node,prev,next,counter,view,image,page:-1,total:0,controller:null};
}
async function loadPanel(panel,index) {
  panel.controller?.abort();
  const controller=new AbortController();panel.controller=controller;
  const form=new FormData();
  form.append('file',panel.file);form.append('page',index);form.append('password',panel.password);
  panel.prev.disabled=true;panel.next.disabled=true;panel.node.setAttribute('aria-busy','true');
  try{
    const data=await (await post('/api/editor/page',form,controller.signal)).json();
    if(controller.signal.aborted)return;
    panel.page=index;panel.total=data.pages;
    panel.counter.textContent=(index+1)+' / '+data.pages;
    panel.image.src=data.preview;panel.image.alt=panel.file.name+' · Sayfa '+(index+1);panel.view.scrollTop=0;
  }finally{
    if(!controller.signal.aborted){
      panel.node.removeAttribute('aria-busy');panel.prev.disabled=panel.page<1;panel.next.disabled=panel.page>=panel.total-1;
    }
  }
}
async function startComparison(passwords) {
  const panels=files.map((file,i)=>makePanel(file,passwords[i]||''));
  comparison={panels};
  const toolsBar=el('div','compare-tools');
  const back=el('button','secondary','Dosyalara dön');back.type='button';
  const syncLabel=el('label','', 'Sayfaları birlikte çevir'),sync=el('input');sync.type='checkbox';sync.checked=true;syncLabel.prepend(sync);
  const errors=el('p','note');errors.setAttribute('role','alert');errors.hidden=true;
  toolsBar.append(back,syncLabel);
  const grid=el('div','compare-grid');grid.append(...panels.map(p=>p.node));
  const compareView=$('#compare-view');compareView.replaceChildren(toolsBar,errors,grid);
  back.addEventListener('click',()=>{
    panels.forEach(p=>p.controller?.abort());comparison=null;
    compareView.hidden=true;$('#tool-form').hidden=false;dialog.classList.remove('compare-active');clearResult();$('#submit').focus();
  });
  for(const panel of panels){
    async function turn(delta) {
      const page=panel.page+delta;
      const targets=sync.checked?panels:[panel];errors.hidden=true;
      try{await Promise.all(targets.map(p=>{
        const index=Math.max(0,Math.min(page,p.total-1));
        if(index!==p.page)return loadPanel(p,index);
      }));}catch(e){if(e.name!=='AbortError'){errors.textContent=e.message;errors.hidden=false;}}
    }
    panel.prev.addEventListener('click',()=>turn(-1));panel.next.addEventListener('click',()=>turn(1));
  }
  try{await Promise.all(panels.map(p=>loadPanel(p,0)));}
  catch(e){panels.forEach(p=>p.controller?.abort());throw e;}
  if(!dialog.open||comparison?.panels!==panels)return;
  clearResult();$('#tool-form').hidden=true;compareView.hidden=false;dialog.classList.add('compare-active');back.focus();
}
$('#tool-form').addEventListener('submit',async e=>{
  e.preventDefault();
  if(operation||!files.length)return;
  const id=selectedTool.id, options=Object.fromEntries(new FormData(e.target).entries());
  const controller=new AbortController();operation=controller;
  clearResult();setBusy(true);stopCamera();
  try{
    if(id==='edit'||id==='sign'||(id==='forms'&&options.fieldMode==='manual')){
      const {openEditor}=await import('./editor.js');
      if(controller.signal.aborted)return;
      const file=files[0];dialog.close();
      openEditor(file,id,{password:options.password||''});return;
    }
    if(id==='compare'){
      status('Sayfalar yükleniyor…',false,true);await startComparison([options.password0,options.password1]);return;
    }
    const endpoint=formats[id]?(fromPdf?'pdf-to-'+id:id+'-to-pdf'):id;
    const form=new FormData();files.forEach(file=>form.append('files',file));
    form.append('options',JSON.stringify(options));
    status('Belgeniz işleniyor…',false,true);
    const response=await post('/api/process/'+endpoint,form,controller.signal);
    const blob=await response.blob();
    if(controller.signal.aborted)return;
    downloadUrl=URL.createObjectURL(blob);
    const link=el('a','','Yeniden indir');link.href=downloadUrl;link.download=nameFromResponse(response);
    status('Dosyanız hazır.');$('#form-status').append(link);link.click();
  }catch(error){if(!controller.signal.aborted&&error.name!=='AbortError')status(error.message||'İşlem tamamlanamadı.',true);}
  finally{if(operation===controller){operation=null;setBusy(false);}}
});
