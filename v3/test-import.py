"""Fully offline catalog intake tests on an isolated phone profile."""
from playwright.sync_api import sync_playwright,expect
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import io,os,json,time
URL='https://hub.local/index.html'
APP=Path('v3/app/src/main/assets/index.html').read_bytes()
errors=[]
def make_excel():
 data=io.BytesIO()
 with ZipFile(data,'w',ZIP_DEFLATED) as z:
  z.writestr('xl/workbook.xml','<workbook xmlns:r="urn:rel"><sheets><sheet name="Prices" r:id="r1"/></sheets></workbook>')
  z.writestr('xl/_rels/workbook.xml.rels','<Relationships><Relationship Id="r1" Target="/xl/worksheets/sheet1.xml"/></Relationships>')
  z.writestr('xl/sharedStrings.xml','<sst><si><t>Test imported</t></si></sst>')
  z.writestr('xl/styles.xml','<styleSheet><numFmts><numFmt numFmtId="165" formatCode="0000000"/></numFmts><cellXfs><xf numFmtId="0"/><xf numFmtId="165"/></cellXfs></styleSheet>')
  z.writestr('xl/worksheets/sheet1.xml','''<worksheet><sheetData>
  <row><c r="A1" t="inlineStr"><is><t>اسم الصنف</t></is></c><c r="B1" t="inlineStr"><is><t>كود الصنف</t></is></c><c r="C1" t="inlineStr"><is><t>سعر البيع</t></is></c></row>
  <row><c r="A2" t="s"><v>0</v></c><c r="B2" s="1"><v>41</v></c><c r="C2"><v>11.275</v></c></row>
  <row><c r="A3" t="s"><v>0</v></c><c r="B3"><v>42</v></c><c r="C3"><f>A1+B1</f><v>5</v></c></row></sheetData></worksheet>''')
 return data.getvalue()
def click(x):p.locator(x).first.click()
def nav(i):p.locator('nav button').nth(i).click()
def unlock():
 nav(3);p.locator('#editPass').fill('12345asd');click('#editUnlock button');click('#intakeLaunch')
def send(name,data):
 p.locator('#catalogFile').set_input_files({'name':name,'mimeType':'application/octet-stream','buffer':data if isinstance(data,bytes) else data.encode()})
 p.locator('#confirmCatalog').wait_for()
def check():
 assert p.evaluate('document.documentElement.scrollWidth<=innerWidth && $("modal").scrollWidth<=$("modal").clientWidth+1')
def apply():
 click('#confirmCatalog');p.locator('#undoNow').wait_for()
def close():click('#modal button[aria-label="Close"]')
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('LOCAL_CHROME') or None,args=['--no-sandbox'])
 c=b.new_context(viewport={'width':360,'height':760},is_mobile=True,has_touch=True)
 p=c.new_page()
 p.set_default_timeout(6000)
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.on('dialog',lambda d:d.accept())
 p.route('**/*',lambda r:r.fulfill(body=APP,content_type='text/html; charset=utf-8') if r.request.url==URL else r.abort())
 p.goto(URL);p.locator('#q').wait_for()
 p.evaluate('openIntake()');assert not p.evaluate('$("modal").open')
 fixture="""SKU;Barcode;Name;Strength;Form;Pack;Price
A-1;4006381333931;Demo A;10 mg;tablet;30;12,375
B-1;;Demo B;20 mg;Tablet;Box;11
B-1;;Demo B;20 mg;Tablet;Box;12
C-1;4006381333932;Wrong check digit;;;;7
D-1;;Invalid price;;;;0
;;Name only;;;;4
E-1;;New name;;;;12.005"""
 unlock();send('Catalog.csv',fixture)
 assert p.evaluate('local.products.length===273&&intake.plan.edits.length===2&&intake.plan.entries.length===7')
 check();p.screenshot(path='counter-import.png')
 p.evaluate("""()=>{window.txBefore=counterTx;counterTx=async()=>{throw Error('full disk')}}""")
 click('#confirmCatalog');expect(p.locator('.dialogStatus')).to_contain_text('Original data retained')
 assert p.evaluate('local.products.length===273&&mode==="shared"')
 p.evaluate("()=>{counterTx=txBefore}");apply()
 assert p.evaluate("local.products.length===275&&shared.products.length===273&&local.prices.at(-2).value===12.375&&!local.prices.at(-2).verified&&mode==='private'")
 assert p.evaluate("!JSON.stringify(publicDocument(local)).includes('externalId')")
 p.reload();p.locator('#q').wait_for()
 p.locator('#q').fill('A-1');expect(p.locator('#results')).to_contain_text('Demo A')
 unlock();send('Same.csv',fixture)
 assert p.evaluate('intake.plan.edits.length===0&&intake.plan.entries.filter(x=>x.kind==="same").length===2')
 send('changes.tsv','sku\tbarcode\tname\tstrength\tprice\nA-1\t04006381333931\tDemo A\t100 mg\t15\nE-1\t4006381333931\tNew name\t\t13')
 assert p.evaluate('intake.plan.edits.length===0')
 send('updates.json',json.dumps([dict(sku='A-1',name='Demo A',price=13.125)]))
 assert p.evaluate('intake.plan.edits[0].kind==="update"')
 p.evaluate("local.prices.at(-2).verified=true;priceCache.delete(local)")
 send('changed.json',json.dumps([dict(sku='A-1',name='Demo A',price=13.125)]))
 assert p.evaluate('!intake.plan.edits.length')
 p.evaluate("local.prices.at(-2).verified=false;priceCache.delete(local)")
 click('#undoIntake');expect(p.locator('#results')).to_contain_text('273 items');assert p.evaluate('local.products.length===273&&tab==="search"')
 p.reload();p.locator('#q').wait_for()
 click('#lang');p.set_viewport_size({'width':320,'height':700})
 unlock();send('صيدلية.xlsx',make_excel())
 assert p.evaluate('intake.plan.edits.length===1&&intake.plan.edits[0].patch.externalId==="0000041"&&intake.plan.edits[0].priceM===11275')
 check();apply();close()
 assert p.evaluate('local.products.length===274&&local.prices.length===274&&shared.products.length===273')
 p.reload();p.locator('#q').wait_for()
 assert p.evaluate("local.products.at(-1).externalId==='0000041'")
 stats=p.evaluate("""()=>{
 const rows=[['item code','product name','price'],...Array.from({length:10000},(_,i)=>['item-'+i,'ZZ Test '+i,'12.25'])]
 const t=performance.now(),plan=matchCatalog(local,rows,guessColumns(rows[0]),{})
 const clean=applyCatalogPlan(local,plan)
 const again=matchCatalog(clean,rows,guessColumns(rows[0]),{})
 return [plan.edits.length,again.edits.length,Math.round(performance.now()-t)]
 }""")
 assert stats[:2]==[10000,0],stats
 assert not errors,errors
 print('PASS private import, locked access, CSV, XLSX, TSV, JSON, Arabic, price/identity conflicts, failure, rollback, idempotent 10k rows',stats)
 b.close()

