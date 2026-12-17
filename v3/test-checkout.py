"""Regression checks for the counter. All data lives in an isolated, offline browser profile."""
import os,subprocess,hashlib,zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

app=Path('v3/app/src/main/assets/index.html').read_bytes()
url='https://hub.local/index.html'
errors=[]
def screen(ctx,content):
 p=ctx.new_page()
 p.set_default_timeout(5500)
 p.route('**/*',lambda r:r.fulfill(content_type='text/html; charset=utf-8',body=content) if r.request.url==url else r.abort())
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(url)
 p.locator('#q').wait_for()
 p.locator('nav button').nth(2).click()
 return p

def close(p):
 p.locator('dialog button[aria-label="Close"]').click()

seed_demo="""async()=>{
 const demo=blank()
 for(let i=0;i<20;i++){
  const id='demo-'+i
  demo.products.push({id,brand:'Test pack '+String(i+1).padStart(2,'0'),pack:'box',strength:'100 mg',barcode:'DEMO-'+i})
  demo.prices.push({id:'q-'+i,product_id:id,source_id:'own',type:'sale',date:today(),created_at:now(),value:(1105+i*700)/1000,unit:'box',verified:true})
 }
 local=demo
 await persist()
}"""

with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.environ.get('LOCAL_CHROME') or None,args=['--no-sandbox','--disable-gpu'])
 ctx=browser.new_context(viewport={'width':360,'height':780},is_mobile=True,has_touch=True)
 p=screen(ctx,app)
 p.evaluate(seed_demo)
 def reload_sale():
  p.reload()
  p.locator('#q').wait_for()
  p.locator('nav button').nth(2).click()
 def add(i):
  p.evaluate("i=>quickAdd('demo-'+i,'private')",i)
 def chk():
  p.locator('#checkout').click()
  expect(p.locator('#finishSale')).to_be_visible()
 def check_no_overflow():
  assert p.evaluate("document.documentElement.scrollWidth<=innerWidth && (!document.querySelector('dialog').open || document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth+1)")
 def save():
  p.get_by_role('button',name='Save receipt',exact=True).click()
  expect(p.locator('dialog h2')).to_have_text("Saved local receipt")
  close(p)
 def receipts():
  return p.evaluate("()=>counterTx(['counterReceipts'],'readonly',(t,out)=>{let r=t.objectStore('counterReceipts').getAll();r.onsuccess=()=>out(r.result)})")

 # Three verified records should never trigger six more input fields.
 for i in range(3):add(i)
 assert p.evaluate('pendingLines().length')==0
 chk()
 expect(p.locator('#batch input')).to_have_count(0)
 expect(p.locator('#saleTotal')).to_have_text('5.415 LYD')
 p.locator('#cashGiven').fill('١٠')
 expect(p.locator('#cashChange')).to_contain_text('4.585 LYD')
 p.screenshot(path='counter-fast.png')
 check_no_overflow()
 # Recover partial payment input following a reload.
 reload_sale()
 chk()
 expect(p.locator('#cashGiven')).to_have_value('١٠')
 p.locator('#cashGiven').fill('1')
 p.locator('#saveReceipt').click()
 assert not receipts()
 p.locator('#cashGiven').fill('10')
 # A full storage device must leave the last good draft and no half-saved receipt.
 p.evaluate("""()=>{window.realTx=counterTx;counterTx=(stores,kind,fn)=>stores.includes('counterReceipts')&&kind==='readwrite'?Promise.reject(Error('simulated capacity error')):realTx(stores,kind,fn)}""")
 p.locator('#saveReceipt').click()
 expect(p.locator('.dialogStatus')).to_contain_text('Not saved')
 assert p.evaluate('counter.lines.length')==3 and not receipts()
 p.evaluate('()=>{counterTx=realTx}')
 p.evaluate("()=>{const b=document.querySelector('#saveReceipt');b.click();b.click()}")
 expect(p.locator('dialog h2')).to_have_text('Saved local receipt')
 close(p)
 rs=receipts()
 assert len(rs)==1 and rs[0]['changeM']==4585 and rs[0]['totalM']==5415
 assert not any('autoBasis' in l for l in rs[0]['lines'])
 # More than one customer, repeated taps, line undo, and private price changes during a hold.
 add(3)
 p.evaluate("""async()=>{const id=counter.lines[0].id;await Promise.all(Array.from({length:12},()=>counterQty(id,1)))}""")
 assert p.evaluate('counter.lines[0].qty')==13
 p.locator('#scanNotice button').click()
 expect(p.locator('.amount')).to_have_text('12')
 p.locator('.removeLine').click();expect(p.locator('.counter-line')).to_have_count(0)
 p.locator('#scanNotice button').click();expect(p.locator('.amount')).to_have_text('12')
 p.locator('#holdBasket').click()
 expect(p.locator('#heldTab')).to_contain_text('1')
 add(4)
 p.locator('#holdBasket').click();expect(p.locator('#heldTab')).to_contain_text('2')
 add(5)
 reload_sale()
 expect(p.locator('#heldTab')).to_contain_text('2')
 expect(p.locator('.counter-line')).to_contain_text('Test pack 06')
 p.locator('#heldTab').click()
 expect(p.locator('.parked')).to_have_count(2)
 p.screenshot(path='counter-held.png')
 check_no_overflow()
 p.evaluate("""async()=>{local=structuredClone(local);local.prices[3].value=6.075;await persist()}""")
 p.locator('.parked').filter(has_text='Test pack 04').click()
 expect(p.locator('.counter-line')).to_contain_text('Test pack 04')
 assert p.evaluate("held.map(d=>d.lines[0].productId).sort()")==['demo-4','demo-5']
 assert p.evaluate('pendingLines().length')==1
 add(6)
 chk()
 expect(p.locator('#batch input')).to_have_count(2)
 expect(p.locator('#batch')).to_contain_text('Record changed')
 p.locator('#v0').fill('6.075')
 expect(p.locator('#saleTotal')).to_have_text('78.205 LYD')
 p.locator('#counterPay').select_option('card')
 expect(p.locator('#cashGiven')).not_to_be_visible()
 save()
 reload_sale()
 assert len(receipts())==2 and p.evaluate('held.length')==2
 p.locator('#heldTab').click();p.locator('.parked').first.click()
 expect(p.locator('.counter-line')).to_have_count(1)
 assert p.evaluate('held.length')==1
 # Never auto-accept old, mismatched, missing, or unverified entries.
 p.evaluate("""async()=>{
  local=structuredClone(local)
  local.prices[7].date='2000-01-01'
  local.prices[8].verified=false
  local.prices[9].unit='strip'
  local.prices[10].unit=''
  local.prices[11].date='2099-01-01'
  for(let i=7;i<=11;i++)await quickAdd('demo-'+i,'private')
  await quickAdd('legacy-1','shared')
 }""")
 assert p.evaluate('pendingLines().length')==6
 p.locator('#lang').click()
 expect(p.locator('html')).to_have_attribute('dir','rtl')
 p.set_viewport_size({'width':320,'height':710})
 check_no_overflow()
 chk()
 expect(p.locator('#batch input')).to_have_count(12)
 check_no_overflow()
 p.screenshot(path='counter-review-ar.png')
 close(p)
 ctx.close()
 print('PASS verified shortcut, stale exception, cash recovery, short cash, failed write, double submit, serialized taps, undo, 3 baskets, swap, reload, RTL')

 ctx=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
 p=screen(ctx,app);p.evaluate(seed_demo)
 # Ten separate transactions with 20 isolated fixture products.
 expected=[]
 for i in range(10):
  add(i*2);add(i*2+1);add(i*2+1)
  expected.append(3*1105+(6*i+2)*700)
  assert p.evaluate('counter.lines.length===2 && itemCount(counter)===3')
  chk()
  expect(p.locator('#batch input')).to_have_count(0)
  save()
  if i==4:reload_sale()
 rs=receipts()
 assert len(rs)==10 and sorted(r['totalM'] for r in rs)==expected
 # A stale activity cannot submit again after a second activity finalizes.
 add(1)
 stale=screen(ctx,app)
 stale.locator('#checkout').click()
 chk();save()
 stale.locator('#saveReceipt').click()
 expect(stale.locator('#toast')).to_contain_text('Basket changed elsewhere')
 assert len(receipts())==11
 ctx.close()
 print('PASS 10 simulated sales across 20 test packs, exact totals and no duplicate from a stale window')

 if Path('.git').exists() or os.environ.get('OLD_APK'):
  if os.environ.get('OLD_APK'):
   previous=zipfile.ZipFile(os.environ['OLD_APK']).read('assets/index.html')
  else:
   commit='845c115464236833b00e7b971414760b5ce7883b'
   if subprocess.run(['git','cat-file','-e',commit],capture_output=True).returncode:
    subprocess.run(['git','fetch','--depth=1','origin',commit],check=True)
   previous=subprocess.check_output(['git','show',commit+':v3/app/src/main/assets/index.html'])
  assert hashlib.sha256(previous).hexdigest()=='89c756b899edd05267da1d090536babe2c6c86e6d1b024dd2783ed3e13c8c8ca'
  ctx=browser.new_context()
  p=screen(ctx,previous);p.evaluate(seed_demo)
  add(1)
  p.locator('.counter-line button').filter(has_text='Edit line').click()
  p.locator('#lineCheck').check()
  p.get_by_role('button',name='Save line').click()
  p.get_by_role('button',name='Review & save').click()
  save()
  add(2)
  p.close()
  p=screen(ctx,app)
  assert len(receipts())==1 and p.evaluate("counter.lines[0].productId==='demo-2'&&local.products.length===20")
  p.locator('#holdBasket').click();expect(p.locator('#heldTab')).to_contain_text('1')
  reload_sale()
  assert p.evaluate('held.length')==1
  ctx.close()
  print('PASS 7.1 to 7.2 offline draft, private records, receipt and hold')
 assert not errors,errors
 browser.close()
