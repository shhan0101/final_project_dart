from playwright.sync_api import sync_playwright
from pathlib import Path
import json,zipfile,csv
p=Path('results/theme_random50').resolve()
z=json.loads((p/'data.json').read_text(encoding='utf8'))
assert len(z)==len({x['c'] for x in z})==50
for d in z:
 if d['b'] and d['a'] is not None:assert (d['flag']=='PASS')==(abs(d['a']-d['b'])*100<abs(d['b']))
 else:assert d['flag']=='자료 부족'
assert zipfile.ZipFile(p/'business_compare.zip').testzip() is None
with sync_playwright() as a:
 b=a.chromium.launch(channel='chrome',headless=True);t=b.new_page(viewport={'width':1440,'height':920});t.set_default_timeout(3000)
 errors=[];t.on('pageerror',lambda e:errors.append(e));t.goto((p/'report.html').as_uri());t.screenshot(path=str(p/'preview.png'))
 count=0
 for i in range(50):
  assert z[i]['name'] in t.locator('#name').inner_text()
  count+=t.locator('.part').count()
  assert all(t.locator('.why').all_text_contents())
  if i<49:t.click('#next')
 assert count==191
 for i,m in enumerate([50,40,1,9]):
  t.click(f'#filters button:nth-child({i+1})');assert t.locator('#list button').count()==m
 t.select_option('#cohort',label='신규');assert t.locator('#list button').count()==30
 t.check('#only');assert t.locator('#list button').count()==8
 t.uncheck('#only');t.click('#filters button:nth-child(3)');print(t.locator('#note').inner_text())
 t.set_viewport_size({'width':390,'height':850});assert t.evaluate('document.body.scrollWidth')==390
 assert not errors,errors
 print('verified',count);b.close()
