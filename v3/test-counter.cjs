const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('v3/app/src/main/assets/index.html','utf8');
const js=html.split('<script>')[1].split('</script>')[0].replace(/\ninit\(\);\s*$/,'');
const elements=new Map();function el(id){if(!elements.has(id))elements.set(id,{value:'',textContent:'',innerHTML:'',open:false,close(){this.open=false},showModal(){this.open=true},focus(){},insertAdjacentHTML(pos,html){this.innerHTML+=html},style:{}});return elements.get(id)}
const ctx=vm.createContext({console,window:{scrollTo(){}},document:{getElementById:el,documentElement:{},createElement:()=>({})},structuredClone,queueMicrotask,confirm:()=>true,setTimeout:()=>0,clearTimeout:()=>{},setInterval:()=>0,Date,fetch:async()=>{throw Error('offline')},AbortSignal,crypto:require('node:crypto').webcrypto});
vm.runInContext(js,ctx);
(async()=>{await vm.runInContext(`(async()=>{
 const check=(t,m)=>{if(!t)throw Error(m)};
 state=seed();local=seed();shared=state;counterReady=true;
 check(millimes('13.275')===13275&&millimes('2.005')===2005&&millimes('0.001')===1,'integer conversion');
 check(millimes('1.0001')===null&&millimes('-1')===null&&millimes('1e3')===null&&millimes('Infinity')===null,'invalid price rejection');
 const p={id:'line-1',brand:'Adol',unit:'bottle',qty:2,unitM:13275,checked:true,scope:'shared'};
 const b={id:'line-2',brand:'Bandage',unit:'box',qty:3,unitM:2005,checked:true,scope:'manual'};
 check(saleLineValid(p)&&!saleLineValid({...p,checked:false})&&!saleLineValid({...p,unit:''})&&!saleLineValid({...p,qty:1.5}),'explicit unit and price confirmation');
 check(counterTotal({lines:[p,b]})===32565,'exact total');
 check(!counterValid({lines:[],payment:'cash'})&&counterValid({lines:[p,b],payment:'cash'}),'valid receipt');
 check(counterCandidates('Adol').some(r=>r.p.brand.includes('Adol')),'medicine lookup');
 let persisted,receipts=[],fail=false;
 counterTx=async(stores,kind,fn)=>{
  if(fail)throw Error('simulated storage failure');
  let draft=structuredClone(persisted),saved=structuredClone(receipts),result,aborted=false;
  const store={put:x=>draft=structuredClone(x),delete:()=>{},add:x=>saved.push(structuredClone(x)),get:()=>{let r={result:persisted};queueMicrotask(()=>r.onsuccess());return r}};
  fn({objectStore:n=>store,abort:()=>aborted=true},x=>result=x);
  await Promise.resolve();
  if(aborted)throw Error('Write conflict');
  persisted=draft;receipts=saved;
  return result;
 };
 counter=emptyCounter();check(await counterChange(d=>d.lines.push(p,b)),'draft save');check(persisted.lines.length===2&&counterTotal(counter)===32565,'durable draft payload');
 fail=true;check(!await counterChange(d=>d.lines=[]),'failure rejected');check(counter.lines.length===2,'failed draft save keeps lines');fail=false;
 tab='sales';renderCounter();check($('main').innerHTML.includes('32.565 LYD'),'counter total rendered');
 $('cashGiven').value='40';await finalizeCounter();
 check(receipts.length===1&&receipts[0].totalM===32565&&receipts[0].changeM===7435,'receipt and change');
 check(counter.lines.length===0&&persisted.lines.length===0,'receipt clears draft');
 check(receipts[0].reconciliation==='local-only'&&!publicDocument(shared).receipts,'private receipt separation');
 await finalizeCounter();check(receipts.length===1,'no duplicate receipt on repeat tap');
 receiptRows=receipts;let exported;download=(name,content,mime)=>exported={name,content,mime};exportReceipts('json');check(JSON.parse(exported.content).receipts[0].totalM===32565,'JSON export');exportReceipts('csv');check(exported.content.includes('32.565')&&exported.content.includes('local-only'),'CSV export');
 console.log('Counter tests passed: exact LYD millimes, validation, lookup, draft persistence contract, failure retention, finalized receipt, no repeat save, private data separation, export');
})()`,ctx)})().catch(e=>{console.error(e);process.exit(1)});
