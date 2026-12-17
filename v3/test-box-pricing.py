"""Box pricing end-to-end on simulated phones. Test products never enter the APK."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import csv,hashlib,io,json,os,subprocess,zipfile

APP=Path('v3/app/src/main/assets/index.html').read_bytes()
URL='https://hub.local/index.html'
errors=[]
def page(ctx,app=APP):
 p=ctx.new_page()
 p.set_default_timeout(5500)
 p.route('**/*',lambda r:r.fulfill(content_type='text/html; charset=utf-8',body=app) if r.request.url==URL else r.abort())
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(URL)
 p.locator('#q').wait_for()
 return p
def nav(i):p.locator('nav button').nth(i).click()
def click(sel):p.locator(sel).click()
def fill(sel,value):p.locator(sel).fill(str(value))
def close():click('dialog button[aria-label=Close]')
def manual():
 click('button[onclick="counterManual()"]')
 fill('#lineBrand','Test pack')
 click('#splitPricing')
def add():
 click('#saveLine');expect(p.locator('#modal')).not_to_be_visible()
def no_overflow():
 assert p.evaluate("""()=>document.documentElement.scrollWidth<=innerWidth && (!$('modal').open || $('modal').scrollWidth<=$('modal').clientWidth+1)""")
def check_sum(m):
 p.wait_for_function('m=>!switching&&!queued&&counterTotal(counter)===m',arg=m)
def amount(i,n):fill('#amount'+str(i),n)
def total(sel,v):expect(p.locator(sel)).to_have_text(v)
def save():
 click('#saveReceipt')
 p.locator('dialog .soldLine').first.wait_for()
def again():
 p.reload()
 p.locator('#q').wait_for()
 nav(2)
def product_fixture():
 p.evaluate("""async()=>{
  const doc=blank()
  doc.products.push({id:'pack73',brand:'Demo 73',pack:'30 tablets',form:'Tablet',strength:'50 mg',barcode:'4006381333931'})
  local=doc
  await persist()
  changeMode()
  await persist()
 }""")
def configure(price=10,st=3,tb=10):
 nav(3)
 fill('#editPass','12345asd');click('#editUnlock button')
 click('#results .item')
 click('#boxSetup')
 fill('#pv',price);fill('#stripsInBox',st);fill('#tabsInStrip',tb)
 expect(p.locator('#prRates .packRates div')).to_have_count(3)
 no_overflow()
 p.locator('#pc').check()
 click('#saveBoxPrice')
 expect(p.locator('.boxInfo')).to_contain_text('Box pricing')
 no_overflow()
 close();nav(2)
def arithmetic_check():
 return p.evaluate("""()=>{
  let tested=0
  for(const strips of [0,1,2,3,7,60,100,999])for(const tablets of [0,1,5,9,10,12,30,999])
  for(const boxM of [1,100,1000,9999,10000,20005,4990958,9999999999]){
   const spec={strips,tablets,boxM}
   if(!validBox(spec))continue
   for(const a of [0,1,5,999])for(const b of [0,1,3,strips,999])for(const c of [0,1,7,tablets,999]){
    const s={...spec,counts:[a,b,c]}
    if(!validPortion(s))continue
    const d=BigInt((strips||1)*(tablets||1)), units=d*BigInt(a)+BigInt(b*(tablets||1))+BigInt(c)
    if(portionValue(s)!==Number((units*BigInt(boxM)+d/2n)/d))throw Error('line total')
    if(!consistentPortion(setPortion({},s)))throw Error('inconsistent units')
    tested++
   }
  }
  return tested
 }""")
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.environ.get('LOCAL_CHROME') or None,args=['--no-sandbox','--disable-gpu'])
 def profile(width=360,theme='light'):
  return browser.new_context(viewport={'width':width,'height':755},is_mobile=True,has_touch=True,color_scheme=theme,accept_downloads=True)
 ctx=profile()
 p=page(ctx)
 assert arithmetic_check()==32632
 print('PASS 32,632 pack totals vs exact rational arithmetic, including maximum sizes and half-millimes')
 seed=p.evaluate('[shared.products,shared.prices,local.products,local.prices]')
 nav(2)
 manual()
 for price,st,tb in [('0','3','10'),('5.1234','3','10'),('10','0','10'),('10','3.5','3'),('10','1000','10'),('10','3','-1'),('0.002','3','10')]:
  fill('#boxPrice',price);fill('#stripsInBox',st);fill('#tabsInStrip',tb)
  amount(0,1)
  total('#linePreview','—')
  assert p.evaluate('counter.lines.length===0')
 amount(0,0);fill('#boxPrice','١٠٫٠٠٠');fill('#stripsInBox','۳');fill('#tabsInStrip','١٠')
 total('#linePreview','—')
 click('[data-i="1"][data-alter="1"]')
 amount(2,'٢')
 total('#linePreview','4.00 LYD')
 no_overflow()
 p.screenshot(path='counter-mixed-box.png')
 add();check_sum(4000)
 assert p.evaluate('itemCount(counter)===3&&pendingLines().length===0')
 click('#holdBasket');expect(p.locator('#heldTab')).to_contain_text('1')
 again()
 click('#heldTab');click('.parked');check_sum(4000)
 click('.lineActions button:first-child');amount(1,3);amount(2,0);add();check_sum(10000)
 click('[data-unit="2"]');check_sum(1000)
 click('.counter-qty button:last-child');check_sum(1333)
 click('#scanNotice button');check_sum(1000)
 click('.amount');amount(2,30);add();check_sum(10000)
 click('.lineActions button:first-child');amount(2,2);amount(1,1);add();check_sum(4000)
 click('#checkout');fill('#cashGiven','10');total('#saleTotal','4.00 LYD')
 expect(p.locator('#cashChange')).to_contain_text('6.00 LYD')
 save()
 expect(p.locator('.soldLine')).to_contain_text('1 × Strip + 2 × Tablet')
 with p.expect_download() as result:click('dialog button[onclick^="downloadReceipt"]')
 txt=result.value.path().read_text()
 assert '1 × Strip + 2 × Tablet' in txt and '10.000 LYD/box' in txt and '4.000 LYD' in txt
 close();click('#saleTabs button:last-child')
 with p.expect_download() as result:p.get_by_role('button',name='Export CSV').click()
 rows=list(csv.DictReader(io.StringIO(result.value.path().read_text(encoding='utf-8-sig'))))
 assert len(rows)==1 and rows[0]['strips_sold']=='1' and rows[0]['tablets_sold']=='2' and rows[0]['line_total_lyd']=='4.000' and rows[0]['tablets_per_box']=='30'
 with p.expect_download() as result:p.get_by_role('button',name='Export JSON').click()
 data=json.loads(result.value.path().read_text())
 line=data['receipts'][0]['lines'][0]
 assert line['split']==dict(boxM=10000,strips=3,tablets=10,counts=[0,1,2]) and line['lineTotalM']==4000
 assert seed==p.evaluate('[shared.products,shared.prices,local.products,local.prices]')
 ctx.close()
 print('PASS mixed manual sale, strip and tablet switches, precise totals, hold, undo, cash, exports and catalog isolation')
 ctx=profile(320,'dark')
 p=page(ctx);click('#lang');nav(2)
 manual();fill('#boxPrice','١٢٫٥٠٠');fill('#stripsInBox','٣')
 expect(p.locator('#amountRow2')).not_to_be_visible()
 amount(1,3);total('#linePreview','12.50 LYD')
 p.locator('#looseTabs').check()
 expect(p.locator('#tabsInStrip')).to_have_value('')
 expect(p.locator('#amountRow1')).not_to_be_visible()
 fill('#tabsInStrip','٢٤');amount(2,6);total('#linePreview','3.125 LYD')
 no_overflow();p.screenshot(path='counter-loose-ar.png')
 add();check_sum(3125)
 expect(p.locator('.portionPills button')).to_have_count(2)
 no_overflow()
 click('#checkout');fill('#cashGiven','٥')
 expect(p.locator('#cashChange')).to_contain_text('1.875 LYD')
 save();no_overflow()
 expect(p.locator('.soldLine')).to_contain_text('قرص')
 ctx.close()
 print('PASS Arabic and Persian input, strips only, loose tablets, Arabic dark small screen, receipt')

 ctx=profile(390)
 p=page(ctx)
 p.wait_for_function('!pulling')
 product_fixture()
 assert p.evaluate("mode==='private'&&local.products.length===1")
 click('#results .item');expect(p.locator('#boxSetup')).to_have_count(0)
 click('#splitProduct');expect(p.locator('#boxPrice')).to_have_value('')
 expect(p.locator('#stripsInBox')).to_have_value('')
 close()
 configure()
 assert p.evaluate("""()=>{
  const clean=cleanBackup(local),q=clean.prices[0],prod=clean.products[0]
  const wrong=cleanBackup({...clean,prices:[{...q,boxPack:{...q.boxPack,strips:-1}}]})
  return boxQuote(prod,q,'private').tablets===10&&!boxQuote(prod,q,'shared')&&
  !publicDocument(local).prices[0].boxPack&&!shared.prices.some(x=>x.boxPack)&&
  !priceReady({...prod,strength:'60 mg'},q,'private')&&!priceReady(prod,wrong.prices[0],'private')&&
  !priceReady(prod,{...q,date:'2001-01-01'},'private')
 }""")
 again()
 fill('#counterQ','4006381333931');p.locator('#counterQ').press('Enter');check_sum(10000)
 expect(p.locator('.portionPills button')).to_have_count(3)
 click('[data-unit="1"]');check_sum(3333)
 p.screenshot(path='counter-switch.png')
 click('.counter-qty button:last-child');check_sum(6667)
 click('.counter-qty button:last-child');check_sum(10000)
 assert p.evaluate("!pendingLines().length&&counter.lines[0].qty===3&&counter.lines[0].unit==='Strip'")
 click('[data-unit="2"]');check_sum(1000)
 # A repeat barcode reads the box, not the last selected split unit.
 fill('#counterQ','4006381333931');p.locator('#counterQ').press('Enter');check_sum(11000)
 assert p.evaluate('counter.lines[0].split.counts')==[1,0,3]
 click('#scanNotice button');check_sum(1000)
 click('#holdBasket');expect(p.locator('#heldTab')).to_contain_text('1')
 configure(12,2,10)
 click('#heldTab');click('.parked');check_sum(1000)
 assert p.evaluate("pendingLines().length===1")
 click('#checkout')
 expect(p.locator('.packAlert')).to_contain_text('12.00 LYD')
 expect(p.locator('#saveReceipt')).to_have_count(0)
 click('#newPackRate');expect(p.locator('#stripsInBox')).to_have_value('2')
 total('#linePreview','1.80 LYD')
 click('#saveLine');total('#saleTotal','1.80 LYD')
 save()
 expect(p.locator('.soldLine')).to_contain_text('3 × Tablet')
 close()
 p.evaluate("async()=>{local=structuredClone(local);local.prices[1].value=15;await persist()}")
 again();click('#saleTabs button:last-child');click('.counter-result')
 expect(p.locator('.soldLine')).to_contain_text('1.80 LYD')
 expect(p.locator('.soldLine')).to_contain_text('12.00 LYD')
 close()
 click('#saleTabs button:first-child');p.evaluate("()=>quickAdd('pack73','private')");check_sum(15000)
 click('.lineActions button:first-child');click('#normalPricing')
 fill('#lineUnit','Strip');fill('#linePrice','8.25');add();check_sum(8250)
 assert p.evaluate('!counter.lines[0].split&&local.prices[1].value===15')
 assert not errors,errors
 ctx.close()
 print('PASS protected private pack settings, product binding, JSON restore, scan, mixed rescan, stale hold review, manual override, receipt history')
 if os.environ.get('PRIOR72') or Path('.git').exists():
  if os.environ.get('PRIOR72'):
   prior=zipfile.ZipFile(os.environ['PRIOR72']).read('assets/index.html')
  else:
   rev='41e313ac57b12fc874219de66aa559cd31214586'
   if subprocess.run(['git','cat-file','-e',rev],capture_output=True).returncode:
    subprocess.run(['git','fetch','--depth=1','origin',rev],check=True)
   prior=subprocess.check_output(['git','show',rev+':v3/app/src/main/assets/index.html'])
  assert hashlib.sha256(prior).hexdigest()=='6dfc04fa3c915c84c3842bfa1c3c6cc896ea457cf475fbefe903b442ad3f06d0'
  ctx=profile()
  p=page(ctx,prior)
  p.wait_for_function('!pulling')
  product_fixture()
  p.evaluate("""async()=>{
   local=structuredClone(local)
   local.prices.push({id:'q1',product_id:'pack73',unit:'30 tablets',verified:true,value:9.125,date:today(),created_at:now(),type:'sale',source_id:'own'})
   await persist()
  }""")
  nav(2)
  p.evaluate("()=>quickAdd('pack73','private')");click('#checkout');click('#saveReceipt')
  p.locator('dialog .history').wait_for();close()
  p.evaluate("()=>quickAdd('pack73','private')");click('#holdBasket');expect(p.locator('#heldTab')).to_contain_text('1')
  p.evaluate("()=>quickAdd('pack73','private')");click('#checkout');fill('#cashGiven','20')
  p.evaluate("()=>counterTx(['counterDraft'],'readonly',(tx,out)=>{let r=tx.objectStore('counterDraft').get('checkout');r.onsuccess=()=>out(r.result?.cash)})")
  p.close()
  p=page(ctx);nav(2);check_sum(9125)
  assert p.evaluate("held.length===1&&!pendingLines().length&&!counter.lines[0].split")
  click('#checkout');expect(p.locator('#cashGiven')).to_have_value('20')
  close();click('#saleTabs button:last-child');click('.counter-result')
  expect(p.locator('.soldLine')).to_contain_text('30 tablets')
  ctx.close()
  print('PASS 7.2 upgrade preserves saved receipt, held and active baskets, private price and payment input')
 assert not errors,errors
 browser.close()
