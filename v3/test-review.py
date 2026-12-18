"""Regression tests for private batches and comparable price changes."""
from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import os,json
APP=Path('v3/app/src/main/assets/index.html').read_bytes()
URL='https://hub.local/index.html'
errors=[]
def nav(i):p.locator('nav button').nth(i).click()
def tap(sel):p.locator(sel).first.click()
def close():tap('#modal button[aria-label=Close]')
def unlock():
 p.locator('#editPass').fill('12345asd');tap('#editUnlock button')
def fit():
 assert p.evaluate('document.documentElement.scrollWidth<=innerWidth&&$("modal").scrollWidth<=$("modal").clientWidth+1')
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.environ.get('LOCAL_CHROME') or None,args=['--no-sandbox'])
 ctx=browser.new_context(viewport={'width':360,'height':780},is_mobile=True,has_touch=True)
 p=ctx.new_page();p.set_default_timeout(5200)
 p.route('**/*',lambda r:r.fulfill(body=APP,content_type='text/html; charset=utf-8') if r.request.url==URL else r.abort())
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(URL);p.locator('#q').wait_for();p.evaluate('async()=>{while(pulling)await new Promise(r=>setTimeout(r,20))}')
 assert p.evaluate("""()=>{
 const exp=(n)=>new Date(Date.parse(today())+86400000*n).toISOString().slice(0,10)
 return fileDate('02/2028',null,true)==='2028-02-29'&&fileDate('31/02/2026')===null&&fileDate('١٢/٢٠٢٨',null,true)==='2028-12-31'&&[-1,0,30,31,90,91].map(n=>expiryGroup(dayGap(exp(n)))).join()==='past,soon,soon,watch,watch,later'
 }""")
 p.evaluate("""async()=>{
 const exp=(n)=>new Date(Date.parse(today())+86400000*n).toISOString().slice(0,10)
 const h=['item code','name','pack','price','lot','expiry']
 const rows=[h,...[-1,0,21,90,91].map((d,i)=>['ABC','Offline sample','Box','10','LOT'+i,exp(d)])]
 const plan=matchCatalog(local,rows,guessColumns(h),{})
 if(plan.edits.length!==1||plan.edits[0].lots.length!==5)throw Error('lot merge')
 local=applyCatalogPlan(local,plan)
 if(matchCatalog(local,rows,guessColumns(h),{}).edits.length)throw Error('duplicate batch')
 const clash=matchCatalog(local,[h,['ABC','Offline sample','Box','10','LOT0',exp(9)]],guessColumns(h),{})
 if(clash.edits.length)throw Error('conflicting date')
 const p=local.products.at(-1)
 if(publicDocument(local).products.at(-1).batches)throw Error('batch leak')
 const q=local.prices.at(-1)
 for(const [i,value,unit] of [[1,12,'Box'],[2,15,'Box'],[3,1,'Strip'],[4,1,'Strip'],[5,0.75,'Strip']]){
  local.prices.push({...q,id:'price-'+i,created_at:new Date(Date.now()+i*1000).toISOString(),value,unit})
 }
 if(changedPrices(local).length!==3)throw Error('wrong comparison')
 await persist();render()
 }""")
 p.reload();p.locator('#q').wait_for()
 expect(p.locator('#alertCount')).to_have_text('3')
 nav(1);tap('#expiryWatch')
 expect(p.locator('.watchItem')).to_have_count(5)
 expect(p.locator('.watchItem').first).to_contain_text('Expired')
 fit();p.screenshot(path='counter-expiry.png')
 tap('[data-slice="soon"]');expect(p.locator('.watchItem')).to_have_count(2)
 p.locator('#watchQuery').fill('LOT1')
 expect(p.locator('.watchItem')).to_have_count(1)
 tap('.linkLike')
 expect(p.locator('#editPass')).to_be_visible()
 p.evaluate("manageLots(local.products.at(-1).id)")
 assert not p.evaluate('$("modal").open')
 unlock()
 expect(p.locator('#lotList .flowItem')).to_have_count(5)
 p.locator('#lotCode').fill('Fresh');p.locator('#lotDate').fill('02/2028')
 tap('#batchForm .primary');expect(p.locator('#lotList .flowItem')).to_have_count(6)
 assert p.evaluate("local.products.at(-1).batches.at(-1).expires==='2028-02-29'")
 tap('[data-archive="0"]');expect(p.locator('#alertCount')).to_have_text('2')
 close();nav(1);tap('#priceWatch')
 expect(p.locator('.watchItem')).to_have_count(3)
 expect(p.locator('.watchItem').first).to_contain_text('25.0%')
 tap('[data-slice="up"]');expect(p.locator('.watchItem')).to_have_count(2)
 fit();close()
 nav(2);p.evaluate("()=>quickAdd(local.products.at(-1).id,'private')")
 expect(p.locator('.lotCall')).to_contain_text('LOT1')
 tap('#checkout');expect(p.locator('dialog .lotCall')).to_be_visible()
 close();p.reload();p.locator('#q').wait_for()
 assert p.evaluate("local.products.at(-1).batches.length===6&&local.products.at(-1).batches[0].closed")
 p.set_viewport_size({'width':320,'height':680});tap('#lang');nav(1);tap('#priceWatch');fit()
 p.screenshot(path='counter-price-ar.png')
 assert not errors,errors
 print('PASS import 5 batches, conflicts, expiry boundary dates, reminder, locked update, archives, reload, counter warning, comparable price changes, Arabic')
 browser.close()

