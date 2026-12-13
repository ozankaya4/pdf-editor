const icons = {
  back: 'M14 5l-7 7 7 7', next: 'M9 5l7 7-7 7', close: 'M6 6l12 12M18 6L6 18',
  save: 'M12 3v12m-5-5 5 5 5-5M4 16v3a2 2 0 002 2h12a2 2 0 002-2v-3',
  text: 'M4 5h16M12 5v15m-4 0h8', image: 'M3 4h18v16H3zM3 16l5-5 4 4 3-3 6 7M16 8h.01',
  pen: 'm3 17-1 5 5-1L20 8l-4-4L3 17ZM13 7l4 4',
  field: 'M3 6h18v12H3zM7 9v6M6 9h2m-2 6h2', undo: 'M9 4 4 9l5 5M4 9h9a6 6 0 010 12',
  redo: 'm15 4 5 5-5 5m5-5h-9a6 6 0 000 12', minus: 'M5 12h14', plus:'M5 12h14M12 5v14',
  trash: 'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
  cursor:'m4 3 15 10-8 1-3 7L4 3z', file:'M5 2h9l5 5v15H5zM14 2v6h5',
  check:'m4 12 5 5L20 6'
};
function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
  const path = document.createElementNS(svg.namespaceURI,'path');
  svg.setAttribute('viewBox','0 0 24 24');
  svg.setAttribute('aria-hidden','true');
  path.setAttribute('d',icons[name]);
  svg.append(path);
  return svg;
}
function el(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value !== undefined) node.textContent = value;
  return node;
}
function button(label, image, fn, compact = false) {
  const btn = el('button','pe-btn');
  btn.type = 'button';
  btn.title = label;
  btn.setAttribute('aria-label',label);
  if (image) btn.append(icon(image));
  if (!compact) btn.append(el('span','',label));
  btn.addEventListener('click',fn);
  return btn;
}
async function post(path, form, signal) {
  const res = await fetch(path,{method:'POST',body:form,signal});
  if (!res.ok) {
    let message = 'İşlem tamamlanamadı. Dosyanızı kontrol edip tekrar deneyin.';
    try {
      const problem = await res.json();
      const detail = problem.detail || problem.error || problem.message;
      if (typeof detail === 'string') message = detail;
    } catch { /* Keep readable fallback for proxy errors. */ }
    throw new Error(message);
  }
  return res;
}
function coords(node,item,doc) {
  Object.assign(node.style,{
    left:100 * item.x / doc.width + '%', top:100 * item.y / doc.height + '%',
    width:100 * item.w / doc.width + '%', height:100 * item.h / doc.height + '%'
  });
}
const clamp = (n,min,max) => Math.min(Math.max(n,min),max);
const round = n => Math.round(n * 100) / 100;
const kinds = {text:'Metin',image:'Görsel',field:'Form alanı',drawing:'Çizim'};
function imageFrom(src) {
  return new Promise((resolve,reject)=>{
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('Görsel açılamadı. JPG veya PNG dosyası seçin.'));
    img.src = src;
  });
}
async function readImage(file) {
  const url = URL.createObjectURL(file);
  try {
    const img = await imageFrom(url);
    const scale = Math.min(1,2300 / Math.max(img.naturalWidth,img.naturalHeight));
    const canvas = el('canvas');
    canvas.width = Math.max(1,Math.round(img.naturalWidth * scale));
    canvas.height = Math.max(1,Math.round(img.naturalHeight * scale));
    canvas.getContext('2d').drawImage(img,0,0,canvas.width,canvas.height);
    return {data:canvas.toDataURL(file.type==='image/jpeg'?'image/jpeg':'image/png',.92),ratio:canvas.width/canvas.height};
  } finally { URL.revokeObjectURL(url); }
}
function signature(host, insert) {
  const dlg = el('dialog','pe-sign');
  dlg.setAttribute('aria-label','İmza çiz');
  const top = el('div','pe-split');
  top.append(el('h3','','İmza çiz'),button('Kapat','close',()=>dlg.close(),true));
  const note = el('p','pe-muted','Fare, kalem veya parmağınızla imzalayın.');
  const canvas = el('canvas');
  canvas.width = 1000;
  canvas.height = 360;
  canvas.setAttribute('aria-label','İmza çizim alanı');
  const ctx = canvas.getContext('2d',{willReadFrequently:true});
  ctx.strokeStyle = ctx.fillStyle = '#172a24';
  ctx.lineCap = ctx.lineJoin = 'round';
  ctx.lineWidth = 4;
  const footer = el('div','pe-split');
  function clear() {
    ctx.clearRect(0,0,canvas.width,canvas.height);
    add.disabled = true;
  }
  const add = button('Sayfaya ekle','check',()=>{
    const pixels = ctx.getImageData(0,0,canvas.width,canvas.height).data;
    let left = canvas.width, top = canvas.height, right = 0, bottom = 0;
    for (let y = 0; y < canvas.height; y++) for (let x = 0; x < canvas.width; x++) {
      if (!pixels[(y*canvas.width+x)*4+3]) continue;
      left = Math.min(left,x); top = Math.min(top,y);
      right = Math.max(right,x); bottom = Math.max(bottom,y);
    }
    const crop = el('canvas');
    crop.width = right-left+9; crop.height = bottom-top+9;
    crop.getContext('2d').drawImage(canvas,-left+4,-top+4);
    insert(crop.toDataURL('image/png'),crop.width/crop.height);
    dlg.close();
  });
  add.classList.add('pe-primary'); add.disabled = true;
  footer.append(button('Temizle','trash',clear),add);
  let active = null;
  function pos(e) {
    const r = canvas.getBoundingClientRect();
    return [(e.clientX-r.left)*canvas.width/r.width,(e.clientY-r.top)*canvas.height/r.height];
  }
  canvas.addEventListener('pointerdown',e=>{
    if (active !== null || e.button !== 0) return;
    active = e.pointerId;
    canvas.setPointerCapture(active);
    const [x,y] = pos(e);
    ctx.beginPath(); ctx.arc(x,y,2,0,Math.PI*2); ctx.fill();
    ctx.beginPath(); ctx.moveTo(x,y);
    add.disabled = false;
  });
  canvas.addEventListener('pointermove',e=>{
    if (active === e.pointerId) {ctx.lineTo(...pos(e)); ctx.stroke(); ctx.beginPath(); ctx.moveTo(...pos(e));}
  });
  canvas.addEventListener('lostpointercapture',()=>{active=null;});
  dlg.append(top,note,canvas,footer);
  host.append(dlg);
  dlg.addEventListener('close',()=>dlg.remove(),{once:true});
  dlg.showModal();
}

/** Mount the editor into an existing element. The caller may dispose it on navigation. */
export function openPdfEditor(container, file, mode='edit', options={}) {
  const root = el('section','pe-root');
  const top = el('header','pe-header');
  const heading = el('div','pe-heading');
  const modeTitle = mode === 'sign' ? 'PDF imzala' : mode === 'forms' ? 'Form alanlarını düzenle' : 'PDF düzenle';
  heading.append(el('strong','',modeTitle),el('span','pe-filename',file.name));
  const status = el('div','pe-status');
  status.setAttribute('role','status');
  let busy = false, disposed = false, page = 0, doc = null, selected = null, zoom = 100;
  let changes = new Map(), baked = new Map(), undoStack = [], redoStack = [], sequence = 0;
  let request, timer, gesture = null, saveRequest;
  let originals = new Map();
  let password = options.password || '';
  let lastDownload = changes;
  const historyLimit = 60;
  function dataForm() {
    const frm = new FormData();
    frm.append('file',file); frm.append('password',password);
    return frm;
  }
  function payload(state, pageIndex) {
    return Array.from(state.values()).filter(v=>pageIndex === undefined || v.page === pageIndex);
  }
  function dispose() {
    disposed = true;
    clearTimeout(timer);
    request?.abort(); saveRequest?.abort();
    resizeObserver.disconnect();
    root.remove();
  }
  function closeEditor() {
    if (changes!==lastDownload && (changes.size || lastDownload.size) && !window.confirm('Kaydedilmemiş değişiklikler var. Düzenleyiciden çıkılsın mı?')) return;
    dispose();
    options.onClose?.();
  }
  const close = button('Düzenleyiciyi kapat','close',closeEditor,true);
  const save = button('PDF indir','save',download);
  save.classList.add('pe-primary');
  const titleSide = el('div','pe-title-side');
  titleSide.append(close,heading); top.append(titleSide,save);
  const tools = el('div','pe-toolbar');
  const toolButtons = el('div','pe-btn-group');
  const textBtn = button('Metin','text',()=>addItem('text',{text:'Yeni metin',size:16,color:'#172a24'}));
  const imageBtn = button('Görsel','image',()=>pickImage(false));
  const signBtn = button('İmza','pen',()=>signature(root,(data,ratio)=>addItem('image',{data},ratio)));
  const fieldBtn = button('Form alanı','field',()=>addItem('field',{name:'Alan '+(sequence+1)}));
  toolButtons.append(textBtn,imageBtn,signBtn,fieldBtn);
  const history = el('div','pe-btn-group pe-history');
  const undo = button('Geri al','undo',()=>revert(false),true);
  const redo = button('Yinele','redo',()=>revert(true),true);
  history.append(undo,redo); tools.append(toolButtons,history);
  const body = el('div','pe-body');
  const stageArea = el('div','pe-area');
  const bar = el('div','pe-page-bar');
  const prev = button('Önceki sayfa','back',()=>loadPage(page-1),true);
  const next = button('Sonraki sayfa','next',()=>loadPage(page+1),true);
  const navigator = el('div','pe-navigator');
  const pageText = el('span','','Sayfa');
  const pageInput = el('input','pe-page-input');
  pageInput.type='number'; pageInput.min='1'; pageInput.value='1';
  pageInput.setAttribute('aria-label','Sayfaya git');
  pageInput.addEventListener('change',()=>{
    const n=Number(pageInput.value);
    if (doc && Number.isInteger(n) && n>=1 && n<=doc.pages) loadPage(n-1);
    else pageInput.value=page+1;
  });
  const total = el('span','', '/ …');
  navigator.append(prev,pageText,pageInput,total,next);
  const zoomer = el('div','pe-navigator');
  const zoomText = el('span','','100%');
  const less = button('Uzaklaştır','minus',()=>scale(-25),true);
  const more = button('Yakınlaştır','plus',()=>scale(25),true);
  zoomer.append(less,zoomText,more);
  bar.append(navigator,zoomer);
  const viewport = el('div','pe-viewport');
  const sheet = el('div','pe-sheet');
  const bitmap = el('img','pe-bitmap');
  bitmap.alt='PDF sayfası'; bitmap.draggable=false;
  const overlays = el('div','pe-overlays');
  sheet.append(bitmap,overlays); viewport.append(sheet);
  stageArea.append(bar,viewport);
  const panel = el('aside','pe-panel');
  const picker = el('input');
  picker.type='file'; picker.accept='image/jpeg,image/png,image/webp'; picker.hidden=true;
  let replacement=null;
  function pickImage(replace) {
    replacement=replace ? selected : null;
    picker.value=''; picker.click();
  }
  picker.addEventListener('change',async()=>{
    const pageAtPick=page, key=replacement, imgFile=picker.files[0];
    if (!imgFile) return;
    try {
      const image=await readImage(imgFile);
      if (disposed || !doc || page!==pageAtPick) return;
      if (key && current(key)) update(key,{data:image.data});
      else addItem('image',{data:image.data},image.ratio);
    } catch(err) { notify(err.message,true); }
  });
  body.append(stageArea,panel);
  root.append(top,tools,status,body,picker);
  container.replaceChildren(root);
  const resizeObserver = new ResizeObserver(fit);
  resizeObserver.observe(viewport);
  function fit(){
    if (!doc || !viewport.clientWidth) return;
    const width = Math.min(850,viewport.clientWidth - (viewport.clientWidth<520 ? 24 : 58));
    sheet.style.width = Math.max(80,width*zoom/100)+'px';
    sheet.style.aspectRatio = doc.width+'/'+doc.height;
  }
  function scale(delta) {
    zoom=clamp(zoom+delta,50,225);
    zoomText.textContent=zoom+'%'; less.disabled=zoom<=50; more.disabled=zoom>=225;
    fit();
  }
  function notify(message,error=false) {
    status.textContent=message;
    status.classList.toggle('pe-error',error);
  }
  function syncButtons() {
    const disabled = !doc || busy;
    panel.inert=busy;
    for(const btn of [textBtn,imageBtn,signBtn,fieldBtn,save,pageInput]) btn.disabled=disabled;
    prev.disabled=disabled || page===0; next.disabled=disabled || page>=doc.pages-1;
    undo.disabled=disabled || !undoStack.length; redo.disabled=disabled || !redoStack.length;
  }
  const keyFor = id => 'original:'+page+':'+id;
  function original(key) { return originals.get(key); }
  function current(key,state=changes) {
    const patch=state.get(key);
    if(patch?.action==='delete') return null;
    const base=original(key);
    return base || patch ? {...base,...patch} : null;
  }
  function keys() {
    const set=new Set(originals.keys());
    for(const [key,patch] of changes) if(patch.page===page) set.add(key);
    for(const [key,patch] of baked) if(patch.page===page) set.add(key);
    return set;
  }
  function commit(key,record,select=key,keepPanel=false) {
    undoStack.push(changes);
    if(undoStack.length>historyLimit) undoStack.shift();
    redoStack=[];
    changes=new Map(changes);
    if(record) changes.set(key,record); else changes.delete(key);
    selected=select;
    redraw();
    if(keepPanel) {
      const item=current(select);
      for(const node of panel.querySelectorAll('[data-property]')) node.value=item[node.dataset.property]??'';
      refreshListLabels();
    } else renderPanel();
    syncButtons(); refreshSoon();
  }
  function revert(forward) {
    const stack=forward?redoStack:undoStack;
    if(!stack.length || busy) return;
    const before=changes;
    (forward?undoStack:redoStack).push(before);
    changes=stack.pop();
    let destination=page;
    for(const k of new Set([...before.keys(),...changes.keys()])) {
      if(before.get(k)!==changes.get(k)) {destination=(changes.get(k)||before.get(k)).page;break;}
    }
    selected=null;
    if(destination!==page){loadPage(destination);return;}
    redraw(); renderPanel(); syncButtons(); refreshSoon();
  }
  function update(key,patch,keepPanel=false) {
    const item=current(key);
    if(!item) return;
    const rec={...item,...patch};
    rec.w=round(clamp(rec.w,1,doc.width)); rec.h=round(clamp(rec.h,1,doc.height));
    rec.x=round(clamp(rec.x,0,doc.width-rec.w)); rec.y=round(clamp(rec.y,0,doc.height-rec.h));
    if(Object.keys(patch).every(k=>rec[k]===item[k])) return;
    commit(key,recordFor(key,rec),key,keepPanel);
  }
  function recordFor(key,item) {
    const {type,x,y,w,h,text,size,color,data,name}=item;
    const record={page,type,x,y,w,h};
    if(type==='text') Object.assign(record,{text,size,color});
    if(type==='image' && data) record.data=data;
    if(type==='field') Object.assign(record,{name,text});
    const base=original(key);
    if(base) return {...record,id:base.id,action:'update'};
    return {...record,action:'add'};
  }
  function remove() {
    if(!selected || !doc) return;
    const item=original(selected);
    commit(selected,item?{page,id:item.id,type:item.type,action:'delete'}:null,null);
  }
  function addItem(type,props,ratio) {
    if(!doc || busy) return;
    const w = type==='image' ? Math.min(doc.width*.38,doc.height*.42*ratio) : doc.width*.36;
    const h = type==='image' ? w/ratio : Math.min(24,doc.height*.1);
    const key='added:'+(++sequence);
    const paper=sheet.getBoundingClientRect(), view=viewport.getBoundingClientRect();
    const middle=(Math.max(paper.top,view.top)+Math.min(paper.bottom,view.bottom))/2;
    const offset=((sequence-1)%5)*Math.min(18,h);
    const x=round(clamp((doc.width-w)/2+offset,0,doc.width-w));
    const y=round(clamp((middle-paper.top)*doc.height/paper.height-h/2+offset,0,doc.height-h));
    commit(key,{action:'add',page,type,x,y,w:round(w),h:round(h),...props});
    if(type==='text') {const area=panel.querySelector('textarea'); area.focus();area.select();}
  }
  async function requestPage(index,state,signal) {
    const form=dataForm(); form.append('page',String(index));
    form.append('changes',JSON.stringify(payload(state,index)));
    const response=await post('/api/editor/page',form,signal);
    const data=await response.json();
    await imageFrom(data.preview); // Decode before swapping the bitmap and its matching overlays.
    return data;
  }
  function refreshSoon() {
    clearTimeout(timer); request?.abort();
    timer=setTimeout(async()=>{
      if(disposed || !doc || gesture) return;
      const ctl=request=new AbortController(), snapshot=changes, idx=page;
      notify('Önizleme güncelleniyor…');
      try{
        const data=await requestPage(idx,snapshot,ctl.signal);
        if(ctl.signal.aborted || disposed || idx!==page) return;
        if(gesture) {notify('');return;}
        baked=snapshot; bitmap.src=data.preview; redraw(); notify('');
      }catch(err){if(!ctl.signal.aborted) notify('Önizleme güncellenemedi. '+err.message,true);}
    },420);
  }
  let firstVisit=true;
  async function loadPage(index) {
    if(index<0 || (doc && index>=doc.pages)) return;
    clearTimeout(timer); request?.abort();
    const ctl=request=new AbortController(), snapshot=changes;
    doc=null; selected=null; gesture=null; page=index; baked=new Map();
    sheet.hidden=true; overlays.replaceChildren(); panel.replaceChildren();
    syncButtons(); notify('Sayfa açılıyor…'); viewport.scrollTo(0,0);
    try {
      const data=await requestPage(index,snapshot,ctl.signal);
      if(ctl.signal.aborted || disposed) return;
      doc=data; originals=new Map((data.objects || []).map(o=>[keyFor(o.id),o])); baked=snapshot;
      bitmap.src=data.preview; sheet.hidden=false;
      pageInput.value=String(index+1);pageInput.max=String(doc.pages);total.textContent='/ '+doc.pages;
      fit(); redraw(); renderPanel(); syncButtons(); notify('');
      if(firstVisit && mode==='sign') signature(root,(data,ratio)=>addItem('image',{data},ratio));
      firstVisit=false;
    } catch(err) {
      if(ctl.signal.aborted || disposed) return;
      notify(err.message,true);
      const label=el('label','pe-label','PDF parolası (varsa)');
      const input=el('input'); input.type='password'; input.autocomplete='off'; input.value=password;
      label.append(input); const retry=button('Yeniden dene',null,()=>{password=input.value;loadPage(index);});
      panel.replaceChildren(label,retry);
    }
  }
  function redraw() {
    if(!doc) return;
    const fragment=document.createDocumentFragment(), targets=[];
    for(const k of keys()) {
      const item = gesture?.key===k ? gesture.live : current(k);
      const prior=current(k,baked);
      const dirty = changes.get(k)!==baked.get(k) || gesture?.key===k;
      if(dirty && prior) {
        const cover=el('div','pe-cover'); coords(cover,prior,doc); fragment.append(cover);
      }
      if(!item) continue;
      const target=el('div','pe-target');
      target.tabIndex=0;
      target.setAttribute('role','button');
      target.setAttribute('aria-label',kinds[item.type]+(item.text ? ' · '+item.text : ''));
      target.dataset.key=k;target.dataset.type=item.type;
      coords(target,item,doc);
      if(selected===k) target.classList.add('pe-selected');
      if(item.type==='field') target.classList.add('pe-form-target');
      if(dirty) {
        if(item.type==='image' && item.data) {
          const pic=el('img','pe-draft-image');pic.src=item.data;pic.alt='';target.append(pic);
        } else if(prior && (['image','drawing'].includes(item.type) || (item.type==='text' && item.text===prior.text && item.size===prior.size && item.color===prior.color))) {
          const tile=el('div','pe-tile');
          tile.style.backgroundImage='url("'+bitmap.src+'")';
          tile.style.backgroundSize=(100*doc.width/prior.w)+'% '+(100*doc.height/prior.h)+'%';
          tile.style.backgroundPosition=(prior.x*100/(doc.width-prior.w||1))+'% '+(prior.y*100/(doc.height-prior.h||1))+'%';
          target.append(tile);
        } else if(item.type==='text') {
          const draft=el('span','pe-draft-text',item.text);
          draft.style.fontSize=(item.size||12)/doc.width*100+'cqw';draft.style.color=item.color||'#182923';
          target.append(draft);
        }
      }
      if(selected===k) {
        const grip=el('span','pe-grip'); grip.title='Boyutlandır';target.append(grip);
      }
      targets.push(target);
    }
    fragment.append(...targets); overlays.replaceChildren(fragment);
  }
  function select(key) {
    selected=key; redraw(); renderPanel();
  }
  // Keep pointer capture on the stable sheet as selected-object overlays are redrawn.
  sheet.addEventListener('pointerdown',e=>{
    if(!doc || busy || e.button!==0 || gesture) return;
    const target=e.target.closest('.pe-target');
    if(!target){ select(null); return;}
    const key=target.dataset.key, item=current(key);
    if(!item) return;
    const resize=e.target.closest('.pe-grip')!==null;
    selected=key;
    gesture={key,resize,start:item,live:{...item},px:e.clientX,py:e.clientY,id:e.pointerId};
    sheet.setPointerCapture(e.pointerId); redraw(); renderPanel(); e.preventDefault();
    sheet.focus({preventScroll:true});
  });
  sheet.tabIndex=-1;
  sheet.addEventListener('pointermove',e=>{
    if(!gesture || gesture.id!==e.pointerId) return;
    const g=gesture, r=sheet.getBoundingClientRect();
    const dx=(e.clientX-g.px)*doc.width/r.width, dy=(e.clientY-g.py)*doc.height/r.height;
    if(Math.abs(e.clientX-g.px)+Math.abs(e.clientY-g.py)<3 && !g.moved) return;
    g.moved=true;
    if(g.resize){
      g.live.w=round(clamp(g.start.w+dx,2,doc.width-g.start.x));
      g.live.h=round(clamp(g.start.h+dy,2,doc.height-g.start.y));
    } else {
      g.live.x=round(clamp(g.start.x+dx,0,doc.width-g.start.w));
      g.live.y=round(clamp(g.start.y+dy,0,doc.height-g.start.h));
    }
    const target=overlays.querySelector('.pe-selected');
    if(target) coords(target,g.live,doc);
  });
  function endGesture(e,canceled) {
    if(!gesture || e.pointerId!==gesture.id) return;
    const g=gesture;gesture=null;
    if(sheet.hasPointerCapture(e.pointerId)) sheet.releasePointerCapture(e.pointerId);
    if(g.moved && !canceled) update(g.key,g.resize?{w:g.live.w,h:g.live.h}:{x:g.live.x,y:g.live.y});
    else {redraw(); if(changes!==baked) refreshSoon();}
  }
  sheet.addEventListener('pointerup',e=>endGesture(e,false));
  sheet.addEventListener('pointercancel',e=>endGesture(e,true));
  function itemLabel(item,index) {
    const name=item.text || item.name;
    return kinds[item.type]+' '+index+(name ? ' · '+name.slice(0,65) : '');
  }
  function refreshListLabels() {
    for(const opt of panel.querySelectorAll('option[data-item]')) {
      const item=current(opt.value);
      if(item) opt.textContent=itemLabel(item,opt.dataset.item);
    }
  }
  function renderPanel() {
    panel.replaceChildren();
    if(!doc) return;
    const title=el('h3','',selected && current(selected) ? kinds[current(selected).type] : 'Özellikler');
    panel.append(title);
    const choice=el('select','pe-objects');
    choice.setAttribute('aria-label','Sayfadaki öğeler');
    const hint=el('option','','Öğe seçin…');hint.value='';choice.append(hint);
    const counts={};
    for(const key of keys()) {
      const object=current(key);
      if(!object) continue;
      const index=counts[object.type]=(counts[object.type]||0)+1;
      const opt=el('option','',itemLabel(object,index));opt.value=key;opt.dataset.item=index;
      choice.append(opt);
    }
    choice.value=selected||'';
    choice.addEventListener('change',()=>{
      select(choice.value||null);
      overlays.querySelector('.pe-selected')?.scrollIntoView({block:'nearest',inline:'nearest'});
    });
    panel.append(choice);
    const item=selected && current(selected);
    if(!item) {
      const empty=el('div','pe-empty');
      empty.append(icon('cursor'),el('p','','Düzenlemek için sayfadan bir öğe seçin.'));
      panel.append(empty);
      if(mode==='forms') panel.append(button('Form alanı ekle','field',()=>fieldBtn.click()));
      return;
    }
    const key=selected;
    function control(caption,kind,property,owner=panel) {
      const label=el('label','pe-label',caption);
      const input=el(kind==='textarea'?'textarea':'input');
      if(kind!=='textarea') input.type=kind;
      input.dataset.property=property;input.value=item[property]??'';
      if(kind==='number') {input.step='any'; input.min=(property==='x'||property==='y')?'0':'1';}
      input.addEventListener('change',()=>{
        let value=input.value;
        if(kind==='number') {
          value=Number(value);
          if(!Number.isFinite(value) || !input.checkValidity() || input.value==='') {input.value=item[property];return;}
        }
        if(property==='size') value=clamp(value,1,300);
        if(property==='name' && !value.trim()) {input.value=item.name;return;}
        update(key,{[property]:value},true);
      });
      label.append(input);owner.append(label);
    }
    if(item.type==='text') {
      control('Metin','textarea','text');
      const row=el('div','pe-grid');
      control('Boyut (pt)','number','size',row);control('Renk','color','color',row);panel.append(row);
    }else if(item.type==='image'){
      panel.append(button('Görseli değiştir','image',()=>pickImage(true)));
    }else if(item.type==='field'){
      control('Alan adı','text','name');
      control('Alan değeri','text','text');
    }
    const geom=el('div','pe-grid');
    for(const [label,key] of [['Sol (pt)','x'],['Üst (pt)','y'],['Genişlik (pt)','w'],['Yükseklik (pt)','h']])
      control(label,'number',key,geom);
    panel.append(geom);
    const del=button('Öğeyi sil','trash',remove);del.classList.add('pe-danger');panel.append(del);
  }
  root.addEventListener('keydown',e=>{
    if(root.querySelector('dialog[open]')) return;
    const typing=e.target.matches('input,textarea,select');
    if(typing || busy || !doc) return;
    if((e.ctrlKey || e.metaKey) && e.key.toLowerCase()==='z') {
      e.preventDefault();revert(e.shiftKey);return;
    }
    const target=e.target.closest('.pe-target');
    if(target && ['Enter',' '].includes(e.key)){
      e.preventDefault();select(target.dataset.key);sheet.focus();return;
    }
    if(!selected) return;
    if(e.key==='Delete'|| e.key==='Backspace'){e.preventDefault();remove();return;}
    const vectors={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};
    const delta=vectors[e.key], item=current(selected);
    if(delta && item) {
      const step=e.shiftKey?10:1;e.preventDefault();
      update(selected,{x:item.x+step*delta[0],y:item.y+step*delta[1]});sheet.focus();
    }
  });
  async function download() {
    if(!doc || busy) return;
    clearTimeout(timer);request?.abort();
    busy=true;syncButtons();notify('PDF hazırlanıyor…');
    saveRequest=new AbortController();
    try {
      const snapshot=changes;
      const form=dataForm();form.append('changes',JSON.stringify(payload(snapshot)));
      const res=await post('/api/editor/save',form,saveRequest.signal);
      const blob=await res.blob();
      if(disposed) return;
      const link=el('a');
      link.href=URL.createObjectURL(blob);
      link.download=file.name.replace(/\.pdf$/i,'')+(mode==='sign'?' - imzalı':' - düzenlendi')+'.pdf';
      root.append(link);link.click();link.remove();
      setTimeout(()=>URL.revokeObjectURL(link.href),120000);
      lastDownload=snapshot;
      notify('PDF hazır. İndirme başlatıldı.');
    }catch(err){if(!disposed) notify(err.message,true);}
    finally{busy=false;if(!disposed) syncButtons();}
  }
  loadPage(0);
  return {dispose,close:closeEditor};
}

export function openEditor(file,mode='edit',options={}) {
  const dialog=el('dialog','pe-dialog');
  dialog.setAttribute('aria-label','PDF düzenleyici');
  document.body.append(dialog);dialog.showModal();
  const instance=openPdfEditor(dialog,file,mode,{...options,onClose:()=>{dialog.close();options.onClose?.();}});
  dialog.addEventListener('cancel',e=>{e.preventDefault();instance.close();});
  dialog.addEventListener('close',()=>{instance.dispose();dialog.remove();},{once:true});
  return instance;
}
window.openPdfEditor=openPdfEditor;
