import threading,tempfile,json,csv,io
from pathlib import Path
from playwright.sync_api import sync_playwright
def test_answer_key():
 import theme50_server as app
 old=app.db
 with tempfile.TemporaryDirectory() as td:
  app.db=Path(td)/'test.sqlite'
  app.query('CREATE TABLE answers(id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated TEXT NOT NULL)')
  server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
  threading.Thread(target=server.serve_forever,daemon=True).start()
  try:
   with sync_playwright() as pw:
    b=pw.chromium.launch(channel='msedge',headless=True)
    p=b.new_page()
    p.set_default_timeout(4000)
    p.on('pageerror',lambda e: print(e))
    p.goto(f'http://127.0.0.1:{server.server_port}/',wait_until='networkidle')
    assert p.locator('#results tbody tr').count()==177
    assert p.locator('#editor').is_visible()
    assert p.inner_text('#who').startswith('CJ')
    assert p.locator('#who strong').evaluate('(el)=>parseFloat(getComputedStyle(el).fontSize)')>=26
    p.select_option('#jumpRow',index=4)
    assert '199,144' in p.inner_text('#evidence .basisNote')
    p.select_option('#jumpRow',index=1)
    assert p.locator('#choices [aria-pressed=true]').count()==1
    assert not app.answers()
    p.click('#closeEdit')
    p.fill('#search','066570')
    assert p.locator('#results tbody tr').count()==6
    p.locator('[data-edit]').first.click()
    p.wait_for_selector('#report .focusRow')
    assert p.locator('#report article').count()==7
    p.click('#productDoc')
    assert '210,632' in p.inner_text('#report')
    p.select_option('#periodDoc',value='20260706000276')
    p.locator('#report td').filter(has_text='261,259').first.wait_for()
    assert '892,009' in p.inner_text('#report')
    assert p.locator('#report th[colspan="2"]').count()>0
    p.locator('#choices [aria-pressed=true]').first.click()
    assert p.locator('#choices [aria-pressed=true]').count()==0
    p.fill('#labels','가전')
    p.press('#labels','Enter')
    p.locator('#choices button').filter(has_text='AI').first.click()
    assert p.locator('#selectedTags button').all_text_contents()==['AI ×']
    p.fill('#labels','임시')
    p.click('#addTag')
    p.click('[aria-label="임시 삭제"]')
    p.locator('#choices button').filter(has_text='AI').first.click()
    p.fill('#noteInput','검증')
    p.click('#next')
    p.wait_for_function("document.getElementById('who').textContent.endsWith('MS')")
    p.click('#closeEdit')
    p.reload(wait_until='networkidle')
    p.click('#closeEdit')
    p.select_option('#completion',label='입력 완료')
    assert p.locator('#results tbody tr').count()==1
    assert p.request.get(f'http://127.0.0.1:{server.server_port}/key.json').json()[0]['labels']==['AI']
    assert list(csv.reader(io.StringIO(p.request.get(f'http://127.0.0.1:{server.server_port}/key.csv').body().decode('utf8'))))[1][7]=='검증'
    p.click('#cardsView')
    p.locator('#panel [data-edit]').first.click()
    assert p.locator('#selectedTags button').all_text_contents()==['AI ×']
    p.click('#closeEdit')
    p.select_option('#completion',index=0)
    p.fill('#search','066570')
    es=p.locator('#panel article').nth(3)
    es.locator('summary').click()
    es.locator('[data-accept]').click()
    es.locator('[data-edit]').filter(has_text='수정').wait_for()
    assert es.locator('details[open]').count()==1 and not p.locator('dialog').is_visible()
    p.click('#tableView')
    p.locator('#results [data-accept]').first.click()
    p.wait_for_function("document.getElementById('progress').textContent.includes('3 /')")
    p.reload(wait_until='networkidle')
    key=p.request.get(f'http://127.0.0.1:{server.server_port}/key.json').json()
    assert len(key)==3
    assert next(x for x in key if x['segment']=='ES')['labels']==['기계']
    assert next(x for x in key if x['segment']=='HS')['note']=='검증'
    b.close()
    print('PASS')
  finally:
   server.shutdown()
   server.server_close()
   app.db=old
if __name__=='__main__':test_answer_key()




