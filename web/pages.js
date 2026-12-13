// The page boxes stay in the scroll flow. Only visible and nearby pages own pixels.
const readerRoot = new URL('./pdfjs/',import.meta.url);
const pixelLimit = 12_000_000;

export class PageStack {
  constructor(viewport,file,password,initial,editor) {
    this.viewport=viewport;
    this.editor=editor;
    this.index=0;
    this.mounted=new Set();
    this.metadata=new Map();
    this.continuous=true;
    this.controller=new AbortController();
    this.slots=initial.layout.map(([width,height],index)=>{
      const sheet=document.createElement('div');
      sheet.className='pe-sheet';
      sheet.style.aspectRatio=width+'/'+height;
      sheet.dataset.page=index;
      sheet.setAttribute('role','group');
      sheet.setAttribute('aria-label','Sayfa '+(index+1));
      sheet.tabIndex=-1;
      return {sheet,index,width,height};
    });
    viewport.replaceChildren(...this.slots.map(slot=>slot.sheet));
    this.remember({0:initial.objects,...initial.group});
    this.mount(this.slots[0],initial.image);
    if(this.slots.length>1) this.reader=this.openReader(file,password);
    viewport.addEventListener('scroll',()=>this.schedule(),{passive:true,signal:this.controller.signal});
    this.schedule();
  }

  async openReader(file,password) {
    try {
      const pdf=await import('./pdfjs/build/pdf.min.mjs');
      pdf.GlobalWorkerOptions.workerSrc=new URL('build/pdf.worker.min.mjs',readerRoot).href;
      const data=await file.arrayBuffer();
      if(this.disposed) return;
      this.task=pdf.getDocument({
        data,password,useWasm:false,
        cMapUrl:new URL('cmaps/',readerRoot).href,
        standardFontDataUrl:new URL('standard_fonts/',readerRoot).href,
        wasmUrl:new URL('wasm/',readerRoot).href,
        iccUrl:new URL('iccs/',readerRoot).href
      });
      return await this.task.promise;
    } catch {
      // Older browsers and PDFs this renderer cannot open use the existing server renderer.
      return null;
    }
  }

  dispose() {
    this.disposed=true;
    this.controller.abort();
    cancelAnimationFrame(this.frame);
    this.renderTask?.cancel();
    this.task?.destroy();
    this.viewport.replaceChildren();
    this.metadata.clear();
    this.mounted.clear();
  }

  schedule() {
    if(this.disposed || this.frame) return;
    this.frame=requestAnimationFrame(()=>{
      this.frame=0;
      this.refresh();
    });
  }

  // Binary search avoids measuring every page on each scroll event.
  at(y) {
    let lo=0, hi=this.slots.length-1;
    while(lo<hi) {
      const mid=(lo+hi)>>1;
      const sheet=this.slots[mid].sheet;
      if(sheet.offsetTop+sheet.offsetHeight+8<y) lo=mid+1;
      else hi=mid;
    }
    return lo;
  }

  activate(index) {
    if(index===this.index) return;
    this.index=index;
    this.pinnedTop=this.viewport.scrollTop;
    this.editor.activate(index,this.slots[index].view);
  }

  goTo(index) {
    if(!this.slots[index]) return;
    const old=this.slots[this.index];
    if(!this.continuous) {
      old.sheet.hidden=true;
      this.slots[index].sheet.hidden=false;
    }
    this.activate(index);
    const sheet=this.slots[index].sheet;
    this.viewport.scrollTop=sheet.offsetTop-12;
    this.pinnedTop=this.viewport.scrollTop;
    this.schedule();
  }

  setMode(continuous) {
    const sheet=this.slots[this.index].sheet;
    const offset=this.viewport.scrollTop-sheet.offsetTop;
    this.continuous=continuous;
    for(const slot of this.slots) slot.sheet.hidden=!continuous && slot.index!==this.index;
    this.viewport.scrollTop=sheet.offsetTop+Math.max(-12,offset);
    this.pinnedTop=this.viewport.scrollTop;
    this.schedule();
  }

  resize(width) {
    const sheet=this.slots[this.index].sheet;
    const top=this.viewport.scrollTop;
    const fraction=(top-sheet.offsetTop)/Math.max(1,sheet.offsetHeight);
    this.viewport.style.setProperty('--sheet-width',width+'px');
    if(top>0) this.viewport.scrollTop=sheet.offsetTop+fraction*sheet.offsetHeight;
    this.pinnedTop=this.viewport.scrollTop;
    this.schedule();
  }

  refresh() {
    const top=this.viewport.scrollTop, height=this.viewport.clientHeight;
    const first=this.continuous ? this.at(top) : this.index;
    const last=this.continuous ? this.at(top+height) : this.index;
    if(this.continuous && top!==this.pinnedTop && this.editor.canSwitch()) {
      const middle=this.at(top+height/2);
      const index=top<=1 ? 0 : top+height>=this.viewport.scrollHeight-1 ? last : middle;
      this.activate(index);
      this.pinnedTop=top;
    }
    const wanted=new Set([this.index]);
    for(let i=first;i<=last;i++) wanted.add(i);
    for(const i of [last+1,first-1,last+2]) if(this.slots[i]) wanted.add(i);
    this.wanted=wanted;
    for(const slot of this.mounted) {
      if(!wanted.has(slot.index)) {
        slot.sheet.replaceChildren();
        slot.view=null;
        slot.failed=false;
        this.mounted.delete(slot);
      }
    }
    if(this.rendering && !wanted.has(this.rendering.index)) this.renderTask?.cancel();
    if(!this.rendering) {
      const pending=Array.from(wanted,i=>this.slots[i]).find(slot=>!slot.view && !slot.failed);
      if(pending) this.render(pending);
    }
    if(!this.loadingGroup && this.reader) {
      for(const i of wanted) {
        const slot=this.slots[i];
        if(slot.view && !slot.view.originals && !slot.failed) {
          this.fetchMetadata(i);
          break;
        }
      }
    }
  }

  remember(group) {
    for(const [key,objects] of Object.entries(group)) {
      const index=Number(key);
      this.metadata.set(index,objects);
      const slot=this.slots[index];
      if(slot.view && !slot.view.originals) this.attach(slot);
    }
    while(this.metadata.size>64) this.metadata.delete(this.metadata.keys().next().value);
  }

  async fetchMetadata(index) {
    this.loadingGroup=true;
    try {
      const group=await this.editor.fetchGroup(index,this.controller.signal);
      if(!this.disposed) this.remember(group);
    } catch(error) {
      if(!this.disposed) this.retry(this.slots[index],error);
    } finally {
      this.loadingGroup=false;
      this.schedule();
    }
  }

  async render(slot) {
    this.rendering=slot;
    try {
      const pdf=await this.reader;
      if(this.disposed || !this.wanted.has(slot.index)) return;
      let image;
      if(pdf) {
        let page;
        try {
          page=await pdf.getPage(slot.index+1);
          if(this.disposed || !this.wanted.has(slot.index)) return;
          const natural=page.getViewport({scale:1});
          const scale=Math.min(2,1650/Math.max(natural.width,natural.height),
            Math.sqrt(pixelLimit/Math.max(6,this.wanted.size)/(natural.width*natural.height)));
          const viewport=page.getViewport({scale});
          const canvas=document.createElement('canvas');
          canvas.width=Math.ceil(viewport.width);
          canvas.height=Math.ceil(viewport.height);
          this.renderTask=page.render({canvas,viewport});
          await this.renderTask.promise;
          image=canvas;
        } catch(error) {
          if(error.name==='RenderingCancelledException') return;
        } finally {
          page?.cleanup();
        }
      }
      if(!image && !this.disposed && this.wanted.has(slot.index)) {
        const data=await this.editor.fetchPage(slot.index,this.controller.signal);
        image=data.image;
        this.remember({[slot.index]:data.objects});
      }
      if(!this.disposed && this.wanted.has(slot.index)) this.mount(slot,image);
    } catch(error) {
      if(!this.disposed) this.retry(slot,error);
    } finally {
      this.renderTask=null;
      this.rendering=null;
      this.schedule();
    }
  }

  retry(slot,error) {
    slot.failed=true;
    const button=document.createElement('button');
    button.className='pe-btn pe-retry';
    button.type='button';
    button.textContent='Sayfayı yeniden dene';
    button.title=error.message;
    button.onclick=()=>{
      button.remove();
      slot.failed=false;
      this.schedule();
    };
    slot.sheet.append(button);
  }

  mount(slot,image) {
    const overlays=document.createElement('div');
    overlays.className='pe-overlays';
    image.className='pe-bitmap';
    image.setAttribute('aria-label','PDF sayfası '+(slot.index+1));
    slot.sheet.replaceChildren(image,overlays);
    slot.view={index:slot.index,sheet:slot.sheet,width:slot.width,height:slot.height,
      image,bitmap:image,overlays,targets:new Map(),covers:new Map(),baked:new Map()};
    this.mounted.add(slot);
    if(this.metadata.has(slot.index)) this.attach(slot);
  }

  attach(slot) {
    const objects=this.metadata.get(slot.index);
    if(slot.failed) {
      slot.failed=false;
      slot.sheet.querySelector('.pe-retry')?.remove();
    }
    slot.view.originals=new Map(objects.map(o=>['original:'+slot.index+':'+o.id,o]));
    this.editor.paint(slot.view);
    if(slot.index===this.index) this.editor.activate(slot.index,slot.view);
  }
}
