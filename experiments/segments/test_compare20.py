from playwright.sync_api import sync_playwright
from pathlib import Path
p=Path('results/theme_random20').resolve()
with sync_playwright() as api:
 b=api.chromium.launch(channel='chrome',headless=True)
 t=b.new_page(viewport={'width':1366,'height':850});t.on('pageerror',lambda e:print(e));t.goto((p/'report.html').as_uri())
 assert t.locator('#list button').count()==20
 assert t.locator('.part').count()==10
 t.click('#showall');assert not t.locator('.part').count()
 t.click('#showall');assert t.locator('.part').count()==10
 t.locator('.parts').nth(2).screenshot(path=str(p/'breakdown.png'))
 t.screenshot(path=str(p/'preview.png'))
 t.click('#src');t.select_option('#unit','1')
 count=0
 for i in range(20):
  count+=t.locator(".part").count()
  assert all(t.locator(".why").all_text_contents())
  assert t.locator('#panel .grid').count()>=2
  if i<19:t.click('#next')
 assert count==79
 t.fill('#q','한독');assert '318,014,000,000' in t.locator('#panel').inner_text()
 t.fill('#q','체시스');assert 'AXLE' in t.locator('#panel').inner_text()
 t.fill('#q','');t.click('#filters button:nth-child(2)');assert t.locator('#list button').count()==15; t.click('#filters button:nth-child(4)');assert t.locator('#list button').count()==5
 t.set_viewport_size({'width':390,'height':844});assert t.locator('#picker option').count()==5
 t.click('#filters button:nth-child(3)');assert t.locator('#empty').is_visible() and not t.locator('#results').is_visible()
 t.click('#filters button:nth-child(1)');t.select_option('#picker','001040')
 assert t.locator('#picker option').count()==20
 print(t.locator('#filters').inner_text())
 print(t.evaluate('document.body.scrollWidth'),t.locator('#name').inner_text())
 b.close()
