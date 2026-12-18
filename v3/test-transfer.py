"""Exercise offline Android UI, the actual desktop HTML file, and reply reimport."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from zipfile import ZipFile
import hashlib,io,os,json,csv,subprocess
URL='https://hub.local/index.html'
APP=Path('v3/app/src/main/assets/index.html').read_bytes()
DESK=Path('v3/PharmacyPriceHub-Desk-v8.0.html').resolve()
errors=[]
def mobile(ctx,source):
 p=ctx.new_page()
 p.set_default_timeout(6000)
 p.route('**/*',lambda r:r.fulfill(body=source,content_type='text/html; charset=utf-8') if r.request.url==URL else r.abort())
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(URL);p.locator('#q').wait_for()
 p.locator('nav button').nth(2).click()
 return p
def desk(ctx):
 d=ctx.new_page()
 d.on('pageerror',lambda e:errors.append(str(e)))
 d.set_default_timeout(6000)
 d.goto(DESK.as_uri());d.locator('body[data-ready=yes]').wait_for()
 return d
def click(p,selector):p.locator(selector).first.click()
def save(p,selector):
 with p.expect_download(timeout=6000) as item:click(p,selector)
 return item.value.path().read_bytes()
def send(p,sel,data):
 p.locator(sel).set_input_files({'name':'Transfer.json','mimeType':'application/json','buffer':data})
def sell(p,name,mixed):
 click(p,'button[onclick="counterManual()"]');p.locator('#lineBrand').fill(name)
 if mixed:
  click(p,'#splitPricing')
  for k,v in zip(['boxPrice','stripsInBox','tabsInStrip','amount1','amount2'],['10','3','10','1','2']):p.locator('#'+k).fill(v)
 else:
  p.locator('#lineUnit').fill('Box');p.locator('#linePrice').fill('3.125')
 click(p,'#saveLine');click(p,'#checkout');p.locator('#cashGiven').fill('10');click(p,'#saveReceipt')
 p.locator('.soldLine').first.wait_for();click(p,'#modal button[aria-label=Close]')
def fit(p):
 assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
def old_html():
 if os.environ.get('PRIOR73'):return ZipFile(os.environ['PRIOR73']).read('assets/index.html')
 if not Path('.git').exists():return APP
 rev='d223ca3e82b8ca82765d0f7f9631f050f96498cc'
 if subprocess.run(['git','cat-file','-e',rev],capture_output=True).returncode:subprocess.run(['git','fetch','--depth=1','origin',rev],check=True)
 html=subprocess.check_output(['git','show',rev+':v3/app/src/main/assets/index.html'])
 assert hashlib.sha256(html).hexdigest()=='3c951f31b9eb1070c1b0e5c93645ff6d1b743eb91ee2ded23958dc9d3555c013'
 return html
def rehash(data):
 obj={k:v for k,v in data.items() if k!='digest'}
 return json.dumps(dict(obj,digest=hashlib.sha256(json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()),ensure_ascii=False,separators=(',',':')).encode()

with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('LOCAL_CHROME') or None,args=['--no-sandbox','--disable-gpu'])
 ctx=b.new_context(viewport={'width':360,'height':780},is_mobile=True,has_touch=True,accept_downloads=True)
 before=mobile(ctx,old_html())
 sell(before,'Test from old phone',True)
 before.close()
 p=mobile(ctx,APP);sell(p,'=demo',False)
 click(p,'#saleTabs button:last-child')
 expect(p.locator('#pendingCount')).to_contain_text('2 pending')
 click(p,'#deskHelp summary')
 assert save(p,'#saveDesk')==DESK.read_bytes()
 click(p,'#deskHelp summary')
 fit(p);p.screenshot(path='counter-transfer.png')
 packet=save(p,'#sendPending')
 rows=json.loads(packet)['receipts']
 assert len(rows)==2 and sum(r['totalM'] for r in rows)==7125
 assert b'notes' not in packet and b'autoBasis' not in packet
 expect(p.locator('#pendingCount')).to_contain_text('2 pending')
 click(p,'#saleTabs button:first-child');sell(p,'Later',False)
 click(p,'#saleTabs button:last-child');expect(p.locator('#pendingCount')).to_contain_text('3 pending')
 desktop=b.new_context(viewport={'width':1200,'height':860},accept_downloads=True,offline=True)
 d=desk(desktop);fit(d)
 damaged=json.loads(packet);damaged['receipts'][0]['totalM']=1
 send(d,'#file',json.dumps(damaged).encode());expect(d.locator('#notice')).to_contain_text('validation')
 send(d,'#file',rehash(damaged));expect(d.locator('#notice')).to_contain_text('validation')
 assert d.evaluate('ledger.length===0')
 send(d,'#file',packet)
 expect(d.locator('#commit')).to_be_visible()
 assert d.evaluate('ledger.length===0')
 d.screenshot(path='counter-desk-preview.png')
 reply=save(d,'#commit')
 expect(d.locator('.receipt')).to_have_count(2);fit(d)
 assert json.loads(reply)['source']==json.loads(packet)['digest']
 d.screenshot(path='counter-desk.png')
 # Same receipt ID with different content must abort the whole import.
 conflict=json.loads(packet);conflict['receipts'][0]['lines'][0]['brand']='replaced'
 send(d,'#file',rehash(conflict));expect(d.locator('#notice')).to_contain_text('different')
 expect(d.locator('.receipt')).to_have_count(2)
 click(d,'.receipt');d.locator('#tillRef').fill('T-001');click(d,'#post')
 expect(d.locator('.pill.done')).to_have_count(1)
 d.reload();d.locator('body[data-ready=yes]').wait_for()
 send(d,'#file',packet)
 expect(d.locator('#modal')).to_contain_text('2 already saved')
 again=save(d,'#commit')
 expect(d.locator('#notice')).to_contain_text('2 duplicates')
 assert d.evaluate("ledger.length===2&&ledger.some(x=>x.reference==='T-001')")
 table=list(csv.DictReader(io.StringIO(save(d,'#csv').decode('utf-8-sig'))))
 assert sorted(r['line_total_lyd'] for r in table)==['3.125','4.000']
 assert any(r['strips']=='1' and r['tablets']=='2' for r in table)
 assert any(r['name']=="'=demo" for r in table)
 backup=save(d,'#backup')
 wrong=json.loads(reply);wrong['source']='some other batch'
 send(p,'#replyFile',rehash(wrong));expect(p.locator('#toast')).to_contain_text('No receipts changed')
 expect(p.locator('#pendingCount')).to_contain_text('3 pending')
 send(p,'#replyFile',reply);expect(p.locator('#pendingCount')).to_contain_text('1 pending')
 send(p,'#replyFile',again);expect(p.locator('#toast')).to_contain_text('Already received')
 p.reload();p.locator('#q').wait_for();p.locator('nav button').nth(2).click();click(p,'#saleTabs button:last-child')
 expect(p.locator('#pendingCount')).to_contain_text('1 pending')
 pending=json.loads(save(p,'#sendPending'))['receipts']
 assert len(pending)==1 and pending[0]['lines'][0]['brand']=='Later'
 assert p.evaluate("receiptRows.length===3")
 p.set_viewport_size({'width':320,'height':700});click(p,'#lang');fit(p)
 d2=desk(b.new_context(offline=True,viewport={'width':820,'height':690}))
 send(d2,'#file',backup);click(d2,'#commit');expect(d2.locator('.receipt')).to_have_count(2)
 assert d2.evaluate("ledger.some(x=>x.reference==='T-001')")
 click(d2,'#lang');fit(d2);d2.screenshot(path='counter-desk-ar.png')
 d2.locator('#filter').select_option('pending');expect(d2.locator('.receipt')).to_have_count(1)
 click(d2,'.receipt');expect(d2.locator('dialog')).to_contain_text('شريط')
 assert not errors,errors
 print('PASS phone upgrade → real offline desktop import → reply; exact mixed sale, tamper rejection, duplicates, manual till reference, backup recovery, CSV, Arabic and newer sales pending')
 b.close()

