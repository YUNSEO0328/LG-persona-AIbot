// Run with node tests/competitor_ui.cjs. Uses production functions and a DOM double.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(path.join(__dirname,'../app/static/index.html'),'utf8');
const section=(a,b)=>{const i=html.indexOf(a),j=html.indexOf(b,i);assert(i>=0&&j>i,a);return html.slice(i,j);};
const production=[html.match(/const state = [^\n]+/)[0],section('function el(','const SVGNS'),
  section('const ATTACH_OK =','const SPEC_KEYS ='),section('const SPEC_KEYS =','$("attachBtn").addEventListener'),section('const blankConcept =','function renderCompareForm('),
  section('async function send(','function sentenceNode(')].join('\n');

function setup(fetch){
  let document;
  class Node{
    constructor(tag='div'){this.tagName=tag;this.children=[];this.parentElement=null;this._text='';this.style={};this.dataset={};this.attrs={};this.events={};this.value='';this.hidden=false;this.disabled=false;this.open=false;this.checked=false;
      const c=new Set();this.classList={add:(...x)=>x.forEach(v=>c.add(v)),remove:(...x)=>x.forEach(v=>c.delete(v)),contains:x=>c.has(x),toggle:(x,on)=>{on??=!c.has(x);on?c.add(x):c.delete(x);return on;},values:()=>[...c]};}
    set className(x){this.classList.values().forEach(v=>this.classList.remove(v));String(x).split(/\s+/).filter(Boolean).forEach(v=>this.classList.add(v));}get className(){return this.classList.values().join(' ');}
    get textContent(){return this._text+this.children.map(x=>x.textContent).join('');}set textContent(x){this.replaceChildren();this._text=String(x??'');}
    get firstChild(){return this.children[0];}get lastChild(){return this.children.at(-1);}get childElementCount(){return this.children.filter(x=>x.tagName!=='#text').length;}
    append(...items){for(let n of items){if(typeof n==='string'){const x=new Node('#text');x._text=n;n=x;}n.remove();n.parentElement=this;this.children.push(n);}}
    prepend(n){n.remove();n.parentElement=this;this.children.unshift(n);}
    after(n){const p=this.parentElement;assert(p);n.remove();p.children.splice(p.children.indexOf(this)+1,0,n);n.parentElement=p;}
    remove(){if(this.parentElement)this.parentElement.children=this.parentElement.children.filter(x=>x!==this);this.parentElement=null;}
    replaceChildren(...items){for(const x of this.children)x.parentElement=null;this.children=[];this._text='';this.append(...items);}
    setAttribute(k,v){this.attrs[k]=String(v);if(k==='id')this.id=String(v);}getAttribute(k){return this.attrs[k]??null;}
    addEventListener(k,fn){(this.events[k]||=[]).push(fn);}fire(k,e={}){return Promise.all((this.events[k]||[]).map(fn=>fn({target:this,currentTarget:this,...e})));}
    click(){if(!this.disabled)return this.fire('click');}focus(){document.activeElement=this;}showModal(){this.open=true;}close(){this.open=false;this.fire('close');}
    matches(s){if(s==='*')return true;if(s[0]==='#')return this.id===s.slice(1);if(s[0]==='.')return s.slice(1).split('.').every(c=>this.classList.contains(c));return this.tagName===s;}
    querySelectorAll(s){return this.children.flatMap(x=>[x,...x.querySelectorAll('*')]).filter(x=>x.matches(s));}querySelector(s){return this.querySelectorAll(s)[0]||null;}
  }
  const body=new Node('body');
  for(const m of html.slice(0,html.indexOf('<script>')).matchAll(/<([a-z\d-]+)\b([^>]*\bid="([^"]+)"[^>]*)>/gi)){const n=new Node(m[1]);n.id=m[3];const c=m[2].match(/class="([^"]+)"/);if(c)n.className=c[1];body.append(n);}
  document={body,activeElement:null,createElement:t=>new Node(t),createTextNode:t=>{const n=new Node('#text');n._text=String(t);return n;},getElementById:id=>body.querySelector('#'+id),contains:n=>body.querySelectorAll('*').includes(n)};
  const $=id=>{const n=document.getElementById(id);assert(n,'DOM id '+id);return n;};
  const readers=[];class FileReader{constructor(){readers.push(this);}readAsDataURL(file){this.file=file;}finish(){this.result='data:'+this.file.type+';base64,'+Buffer.from('fixture').toString('base64');this.onload();}}
  const requests=[],messages=[];let joined=0;
  const context=vm.createContext({document,$,FileReader,URL,console,setTimeout:fn=>{fn();return 1;},clearTimeout:()=>{},
    fetch:async(url,options)=>{requests.push({url,body:JSON.parse(options.body)});return fetch(url,options);},
    stripMd:x=>x,renderCompareForm:()=>{},renderCompareResult:()=>{},icon:()=>new Node('svg'),toast:t=>messages.push(t),specCard:()=>new Node(),startWaiting:()=>{},stopWaiting:()=>{},syncOnboarding:()=>{},
    joinInterview:()=>joined++,renderStage:()=>{},setStatus:()=>{},closeHist:()=>{},autosize:()=>{},nowTime:()=>'',answerText:()=>'',
    setAvatarMode:()=>{},clearAvatarSpeaking:()=>{},vidThink:()=>{},vidGate:async()=>{}
  });
  vm.runInContext(production+'\nthis.test={state,openCompetitor,runCompetitorReaction,competitorIssue,attachmentPayload,attachFile,renderAttach,identifyAttach,send,searchSpecs,specToConcept,specToCompare,cmpState};',context);
  const api={...context.test,$,readers,requests,messages,joined:()=>joined};api.state.config={mode:'openai'};$('competitorType').value='other';return api;
}
const ok=x=>({ok:true,json:async()=>x});
const deferred=()=>{let resolve;const promise=new Promise(r=>resolve=r);return{promise,resolve};};
const flush=()=>new Promise(setImmediate);
const file=(name,type)=>({name,type,size:100});
const answer={id:'answer',conclusion:{text:'reply'},reasons:[],purchase_conditions:[]};
const guess={is_product:true,guess:'ROG G15',confidence:'중간',visible:['RGB'],specs:{gpu:'RTX 4060'},alternatives:[],note:''};
const check=(name,fn)=>{fn();count++;console.log('PASS '+name);};let count=0;
const clickText=async(root,text)=>{const b=root.querySelectorAll('button').find(x=>x.textContent===text);assert(b,text);await b.click();};

(async()=>{
  const a=setup(async()=>ok(answer));a.openCompetitor(a.$('competitorNav'));
  check('dedicated materials dialog opens and reuses one attachment row',()=>{assert(a.$('competitor').open);assert.equal(a.$('attachRow').parentElement,a.$('competitorMaterials'));assert(a.$('competitorGo').disabled);});
  a.attachFile(file('sheet.pdf','application/pdf'),'competitor');a.readers[0].finish();
  check('PDF upload enables the reaction workflow and offers optional product entry',()=>{assert(!a.$('competitorGo').disabled);assert(a.$('attachRow').textContent.includes('자료 속 제품 (선택)'));});
  await clickText(a.$('attachRow'),'제품명 직접 입력');
  const nameInput=a.$('attachRow').querySelector('input');nameInput.value='ROG G16';await clickText(a.$('attachRow'),'확인');
  a.state.attach.specs.gpu={value:'RTX 4070',origin:'manual',sources:[]};a.$('competitorType').value='spec_sheet';a.$('competitorQuestion').value='이 자료에서 더 확인할 점이 있나요?';
  await a.runCompetitorReaction();
  const sent=a.requests.find(x=>x.url==='/api/chat').body;
  check('PDF reaction sends the file, confirmed product and specs through existing chat',()=>{assert.equal(sent.attachment.purpose,'competitor');assert.equal(sent.attachment.material_type,'spec_sheet');assert.equal(sent.attachment.product_name,'ROG G16');assert.equal(sent.attachment.specs[0].value,'RTX 4070');assert.equal(a.joined(),1);});
  check('sending restores attachment layout and transitions to the conversation',()=>{assert(!a.$('competitor').open);assert.notEqual(a.$('attachRow').parentElement,a.$('competitorMaterials'));assert.equal(a.state.turns.length,1);assert.equal(a.state.attach,null);});

  const b=setup(async url=>url==='/api/identify'?ok(guess):ok(answer));b.openCompetitor(b.$('competitorNav'));
  b.attachFile(file('photo.png','image/png'),'competitor');b.readers[0].finish();await flush();
  check('AI guess cannot be sent as confirmed without user review',()=>{assert.equal(b.state.attach.product_name,'ROG G15');assert.equal(b.state.attach.product_status,'ai_guess');assert(b.$('competitorGo').disabled);});
  await clickText(b.$('attachRow'),'직접 수정');b.$('attachRow').querySelector('input').value='ROG G16';await clickText(b.$('attachRow'),'확인');
  await b.runCompetitorReaction();
  check('wrong G15 guess corrected to G16 reaches the actual reaction payload',()=>{const body=b.requests.find(x=>x.url==='/api/chat').body;assert.equal(body.attachment.product_name,'ROG G16');assert.equal(body.attachment.product_status,'confirmed');});

  const pending=deferred();const c=setup(async url=>url==='/api/identify'?pending.promise:ok(answer));c.openCompetitor(c.$('competitorNav'));
  c.attachFile(file('photo.png','image/png'),'competitor');c.readers[0].finish();
  await clickText(c.$('attachRow'),'제품명 직접 입력');c.$('attachRow').querySelector('input').value='ROG G16';await clickText(c.$('attachRow'),'확인');
  check('manual confirmation is displayed immediately while AI identification is still pending',()=>{assert(c.$('attachRow').textContent.includes('ROG G16'));assert(!c.$('attachRow').textContent.includes('알아보는 중'));});
  pending.resolve(ok(guess));await flush();
  check('late AI identification cannot overwrite a manually confirmed product or specs',()=>{assert.equal(c.state.attach.product_name,'ROG G16');assert.equal(c.state.attach.product_status,'confirmed');assert.equal(Object.keys(c.state.attach.specs).length,0);});

  const d=setup(async url=>url==='/api/identify'?ok(guess):ok(answer));d.openCompetitor(d.$('competitorNav'));
  d.attachFile(file('review.png','image/png'),'competitor');d.readers[0].finish();await flush();
  d.$('competitorSkip').checked=true;await d.$('competitorSkip').fire('change');
  await d.runCompetitorReaction();
  check('explicit content-only mode sends no guessed product identity',()=>{const body=d.requests.find(x=>x.url==='/api/chat').body;assert.equal(body.attachment.product_name,'');assert.equal(body.attachment.product_status,'none');});

  const e=setup(async()=>ok(answer));e.openCompetitor(e.$('competitorNav'));
  e.attachFile(file('older.txt','text/plain'),'competitor');e.attachFile(file('newer.txt','text/plain'),'competitor');
  e.readers[1].finish();e.readers[0].finish();
  check('out-of-order file reads cannot replace the most recently selected material',()=>assert.equal(e.state.attach.name,'newer.txt'));
  e.$('competitor').close();
  check('closing the dialog keeps the draft attachment and restores its dock position',()=>{assert.equal(e.state.attach.name,'newer.txt');assert.notEqual(e.$('attachRow').parentElement,e.$('competitorMaterials'));});
  e.attachFile({name:'large.pdf',type:'application/pdf',size:6*1024*1024},'competitor');e.attachFile(file('bad.exe','application/octet-stream'),'competitor');e.attachFile({name:'empty.txt',type:'text/plain',size:0},'competitor');
  check('unsupported, empty and oversized files are rejected before upload',()=>{assert.equal(e.readers.length,2);assert.equal(e.messages.length,3);});

  const f=setup(async()=>ok(answer));await f.send('일반 질문');
  check('ordinary chat without attachments retains its existing contract',()=>{assert.equal(f.requests[0].body.attachment,null);assert.equal(f.state.turns.length,1);});
  f.state.busy=true;f.openCompetitor(f.$('competitorNav'));
  check('opening a new material workflow is blocked while a response is pending',()=>assert(!f.$('competitor').open));

  const g=setup(async url=>url==='/api/identify'?ok(guess):ok(answer));g.attachFile(file('image.png','image/png'),'competitor');g.readers[0].finish();await flush();await g.send('미확인 제품');
  check('regular send cannot bypass competitor image confirmation',()=>{assert.equal(g.requests.filter(x=>x.url==='/api/chat').length,0);assert(g.$('competitor').open);});
  check('preset questions do not trigger uploads or reactions on their own',()=>{const before=g.requests.length;g.$('competitorPresets').children[0].click();assert(g.$('competitorQuestion').value);assert.equal(g.requests.length,before);});

  const h=setup(async url=>url==='/api/identify'?{ok:false,status:503,json:async()=>({detail:'판독 실패'})}:ok(answer));h.openCompetitor(h.$('competitorNav'));
  h.attachFile(file('unclear.png','image/png'),'competitor');h.readers[0].finish();await flush();
  await clickText(h.$('attachRow'),'제품명 직접 입력');h.$('attachRow').querySelector('input').value='확인한 제품';await clickText(h.$('attachRow'),'확인');await h.runCompetitorReaction();
  check('failed identification still allows manual product confirmation and a reaction',()=>assert.equal(h.requests.find(x=>x.url==='/api/chat').body.attachment.product_name,'확인한 제품'));
  let attempts=0;const j=setup(async()=>++attempts===1?{ok:false,status:503,json:async()=>({detail:'일시적 오류'})}:ok(answer));j.openCompetitor(j.$('competitorNav'));
  j.attachFile(file('retry.txt','text/plain'),'competitor');j.readers[0].finish();await j.runCompetitorReaction();
  j.state.pending.err.retry();await flush();
  check('reaction retry retains competitor context and the same material',()=>{assert.equal(j.requests.length,2);assert(j.requests.every(x=>x.body.attachment.purpose==='competitor'&&x.body.attachment.name==='retry.txt'));assert.equal(j.state.turns.length,1);});
  const specResult={status:'ok',matched_product:'Acer Nitro V 15 ANV15-52-776G',sources:[{id:'E-1',url:'https://acer.com/spec',domain:'acer.com',title:'Acer specs'}],fields:[
    {key:'weight',value:'2.113kg',source_ids:['E-1']},{key:'price',value:'$1199',source_ids:['E-1']},
    {key:'gpu',value:'RTX 5050',source_ids:['E-1']},{key:'screen',value:'15.6인치 · 144Hz',source_ids:['E-1']},
    {key:'battery',value:'57Wh',source_ids:['E-1']}]};
  const k=setup(async url=>url==='/api/identify'?ok({...guess,guess:specResult.matched_product}):ok(specResult));
  k.attachFile(file('acer.png','image/png'),'competitor');k.readers[0].finish();await flush();
  await clickText(k.$('attachRow'),'맞아요');
  check('confirming in conversation opens the real spec card inline',()=>assert(k.$('attachRow').textContent.includes('웹에서 사양 찾기')));
  const material=k.state.attach;material.specs.price={value:'1,499,000원',origin:'photo',sources:[]};
  await k.searchSpecs(material);
  check('web search fills missing fields with linked sources and keeps photo price',()=>{
    assert.equal(material.specs.weight.value,'2.113kg');assert.equal(material.specs.battery.value,'57Wh');assert.equal(material.specs.screen.origin,'web');
    assert.equal(material.specs.weight.sources[0].url,'https://acer.com/spec');assert.equal(material.specs.price.value,'1,499,000원');
  });
  k.openCompetitor(k.$('competitorNav'));k.specToCompare(material,k.$('competitorGo'));
  check('material dialog closes and transferred product opens in comparison',()=>{assert(!k.$('competitor').open);assert(k.$('compare').open);const product=k.cmpState()[0];assert.equal(product.weight_kg,2.113);assert.equal(product.gpu,'RTX 4060');assert.equal(product.battery,'57Wh');assert.equal(product.price_usd,'');assert(product.notes.includes('1,499,000원'));});
  check('USD is imported but unknown or other currencies never become dollars',()=>{
    for(const price of ['1,499,000원','C$1999','CAD 1999','1999','€1999','₩1999']){material.specs.price.value=price;assert.equal(k.specToConcept(material).price_usd,'',price);}
    for(const price of ['$1,999','USD 1999','1999 USD']){material.specs.price.value=price;assert.equal(k.specToConcept(material).price_usd,1999,price);}
  });
  const wait=deferred();const m=setup(async()=>wait.promise);m.state.attach={...material,specs:{},specSearch:null};
  const searching=m.searchSpecs(m.state.attach);m.state.attach.specs.weight={value:'2.4kg',origin:'manual',sources:[]};m.state.attach.specs.battery={value:'',origin:'manual',sources:[]};wait.resolve(ok(specResult));await searching;
  check('edits and deliberate clearing while searching are preserved',()=>{assert.equal(m.state.attach.specs.weight.value,'2.4kg');assert.equal(m.state.attach.specs.battery.value,'');});
  const late=deferred();const n=setup(async()=>late.promise);n.state.attach={...material,specs:{},specSearch:null};const lookup=n.searchSpecs(n.state.attach);n.state.attach.product_name='Different model';n.state.attach.productRevision++;late.resolve(ok(specResult));await lookup;
  check('late spec results cannot populate a corrected product',()=>assert.equal(Object.keys(n.state.attach.specs).length,0));
  const fail=setup(async()=>({ok:false,status:503,json:async()=>({detail:'검색 실패'})}));fail.state.attach={...material,specs:{},specSearch:null};await fail.searchSpecs(fail.state.attach);
  check('failed lookup keeps manual entry available with a visible error',()=>assert(fail.$('attachRow').textContent.includes('검색 실패')));
  console.log(`${count} competitor UI checks passed; no live API calls.`);
})().catch(e=>{console.error(e);process.exitCode=1;});
