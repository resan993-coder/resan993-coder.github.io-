from playwright.sync_api import sync_playwright, expect
from pathlib import Path
import json, threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
root=Path('v3/app/src/main/assets').resolve()
class H(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(root),**kw)
 def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',8765),H)
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
 browser=p.chromium.launch(args=['--no-sandbox'])
 ctx=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,accept_downloads=True)
 page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 # simulate prolonged loss of connectivity, without letting local asset fail
 page.route('https://nitbotlsdbfsqpfvjziv.supabase.co/**',lambda r:r.abort())
 page.goto('http://127.0.0.1:8765/')
 expect(page.get_by_role('heading',name='Find a price')).to_be_visible()
 expect(page.locator('#results')).to_contain_text('273 items')
 page.get_by_role('button',name='A',exact=True).click()
 expect(page.locator('#results')).to_contain_text('Adol')
 page.locator('nav button').filter(has_text='Edit').click()
 expect(page.locator('#editPass')).to_be_visible()
 page.locator('#editPass').fill('wrong');page.get_by_role('button',name='Unlock editing').click()
 expect(page.locator('#unlockError')).to_contain_text('Incorrect')
 page.locator('#editPass').fill('12345asd');page.get_by_role('button',name='Unlock editing').click()
 expect(page.get_by_text('Editing unlocked')).to_be_visible()
 page.get_by_role('button',name='Lock & exit').click()
 page.locator('nav button').filter(has_text='Counter').click()
 expect(page.get_by_role('heading',name='Counter',exact=True)).to_be_visible()
 page.locator('#counterQ').fill('Adol')
 page.locator('#counterResults button').filter(has_text='Adol').first.click()
 expect(page.locator('#lineCheck')).to_be_visible()
 page.locator('#lineUnit').fill('bottle');page.locator('#linePrice').fill('13.275');page.locator('#lineQty').fill('2');page.locator('#lineCheck').check()
 page.get_by_role('button',name='Add item').click()
 expect(page.locator('#main .counter-hero')).to_contain_text('26.55 LYD')
 page.get_by_role('button',name='Manual item').click()
 page.locator('#lineBrand').fill('Bandage');page.locator('#lineUnit').fill('pack');page.locator('#linePrice').fill('2.005');page.locator('#lineQty').fill('3');page.locator('#lineCheck').check()
 page.get_by_role('button',name='Add item').click()
 expect(page.locator('#main .counter-hero')).to_contain_text('32.565 LYD')
 page.screenshot(path='counter-draft.png',full_page=True)
 page.reload();page.locator('nav button').filter(has_text='Counter').click()
 expect(page.locator('#main .counter-hero')).to_contain_text('32.565 LYD')
 page.get_by_role('button',name='Review & save').click()
 page.locator('#cashGiven').fill('40');expect(page.locator('#cashChange')).to_contain_text('7.435 LYD')
 page.get_by_role('button',name='Save receipt').click()
 expect(page.get_by_role('heading',name='Saved local receipt')).to_be_visible()
 expect(page.locator('dialog')).to_contain_text('32.565 LYD')
 page.get_by_role('button',name='Close').click()
 expect(page.locator('#main .counter-hero')).to_contain_text('0.00 LYD')
 page.get_by_role('button',name='Receipts',exact=True).click()
 expect(page.locator('#main .counter-hero')).to_contain_text('32.565 LYD')
 with page.expect_download() as download:
  page.get_by_role('button',name='Export JSON').click()
 file=download.value.path();data=json.loads(file.read_text())
 assert len(data['receipts'])==1 and data['receipts'][0]['totalM']==32565
 assert len(data['receipts'][0]['lines'])==2
 page.reload();page.locator('nav button').filter(has_text='Counter').click();page.get_by_role('button',name='Receipts',exact=True).click()
 expect(page.locator('#main .counter-hero')).to_contain_text('32.565 LYD')
 page.get_by_role('button',name='العربية').click();expect(page.get_by_role('heading',name='نقطة البيع')).to_be_visible()
 page.screenshot(path='counter-arabic.png',full_page=True)
 assert not errors,errors
 print('PASS: offline 273-item catalog, alphabetical navigation, lock, two-line receipt, exact arithmetic, reload, cash change, receipt export, Arabic.')
 browser.close()
