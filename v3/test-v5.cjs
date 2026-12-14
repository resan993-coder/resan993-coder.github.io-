const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('v3/app/src/main/assets/index.html','utf8');
const js=html.split('<script>')[1].split('</script>')[0].replace(/\ninit\(\);\s*$/,'');
const elements=new Map();function el(id){if(!elements.has(id))elements.set(id,{value:'',textContent:'',innerHTML:'',open:false,close(){this.open=false},showModal(){this.open=true},focus(){},insertAdjacentHTML(pos,html){this.innerHTML=html+this.innerHTML},style:{}});return elements.get(id)}
const ctx=vm.createContext({console,window:{scrollTo(){}},document:{getElementById:el,documentElement:{},createElement:()=>({})},structuredClone,confirm:()=>true,setTimeout:()=>0,clearTimeout:()=>{},setInterval:()=>0,Date,fetch:async()=>{throw Error('not mocked')},AbortSignal,crypto:require('node:crypto').webcrypto});
vm.runInContext(js,ctx);
(async()=>{await vm.runInContext(`(async()=>{
 state=seed();shared=state;local=seed();
 if(state.products.length!==273)throw Error('seed count');
 if(letterOf({brand:'Amoxicillin'})!=='A'||letterOf({brand:'أدوية'})!=='ا'||letterOf({brand:'1234'})!=='#')throw Error('letter normalization');
 render();if(!document.getElementById('main').innerHTML.includes('Browse by letter')||document.getElementById('main').innerHTML.includes('onclick="productForm()"'))throw Error('browse must not expose add');
 chooseLetter('A');const idsA=Array.from(document.getElementById('results').innerHTML.matchAll(/detail\\('([^']+)'\\)/g),m=>m[1]);if(!idsA.length||idsA.some(id=>letterOf(state.products.find(p=>p.id===id))!=='A'))throw Error('alphabet filter');
 if(await commit(s=>s.products=[]))throw Error('locked mutation');
 setTab('edit');if(!document.getElementById('main').innerHTML.includes('Editing password'))throw Error('edit must start locked');
 document.getElementById('editPass').value='wrong';document.getElementById('editUnlock').onsubmit({preventDefault(){}});if(canEdit())throw Error('wrong password accepted');
 document.getElementById('editPass').value='12345ASD';document.getElementById('editUnlock').onsubmit({preventDefault(){}});if(!canEdit()||!document.getElementById('main').innerHTML.includes('onclick="productForm()"'))throw Error('edit unlock');
 setTab('search');if(canEdit())throw Error('relock on leaving');
 setTab('edit');unlocked=true;
 if(!match(state.products[0],'plavix')||!match(state.products[0],'بلافيكس')&&norm('أدوية')!=='ادويه')throw Error('search normalization');
 if(resultRank({brand:'abc',barcode:'00123',generic:''},'00123')!==100)throw Error('exact barcode');
 if(validPrice(0)||validPrice(-2)||!validPrice('1.125'))throw Error('price validation');
 let p=state.products[0];p.notes='private';state.sources.push({id:'private_supplier',name:'private supplier',kind:'supplier'});state.prices.push({id:'test-private-price',product_id:p.id,source_id:'private_supplier',type:'purchase',value:5,date:'2026-09-16',created_at:'2026-09-16T00:00:00Z',verified:true,unit:'box',notes:'private cost'});
 const pub=publicDocument(state);if(pub.products[0].notes||pub.sources.length!==2||pub.prices.some(q=>q.type!=='sale'||q.verified||q.notes))throw Error('privacy projection');
 const cols=['id',...fields.map(([k])=>k),'new_sale_price','archive'];
 const line=[p.id,...fields.map(([k])=>k==='brand'?'renamed test':p[k]||''),'17.125','no'];
 const t=cols.join(String.fromCharCode(9))+String.fromCharCode(10)+line.join(String.fromCharCode(9));
 const plan=buildEditPlan(t,state);if(plan.length!==1||plan[0].price!==17.125||plan[0].patch.brand!=='renamed test')throw Error('bulk edit');
 try{buildEditPlan(t+String.fromCharCode(10)+line.join(String.fromCharCode(9)),state);throw Error('duplicate accepted')}catch(e){if(e.message==='duplicate accepted')throw e}
 if(state.products[0].brand==='renamed test')throw Error('preview mutated state');
 let sent;shared=cleanBackup(pub);state=shared;sharedRevision=1;syncError=false;mode='shared';db=null;
 request=async(path,opts)=>{sent=JSON.parse(opts.body);return [{revision:2,document:sent.document}]};
 if(!await commit(s=>s.products[0].brand='save test')||sharedRevision!==2||sent.revision!==2||state.products[0].brand!=='save test')throw Error('online save');
 request=async()=>[];if(await commit(s=>s.products[0].brand='conflict')||state.products[0].brand==='conflict')throw Error('conflict handling');
 mode='private';state=local;write=async()=>{};if(!await commit(s=>s.products[0].brand='private test')||shared.products[0].brand!=='save test')throw Error('private separation');
 console.log('v5.1 lock, alphabetical navigation and application logic passed: seed, search, price validation, privacy, spreadsheet, online save, stale revision, private separation');
})()`,ctx)})().catch(e=>{console.error(e);process.exit(1)});
