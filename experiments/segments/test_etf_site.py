from playwright.sync_api import sync_playwright
def test_etf_site():
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel='msedge',headless=True)
  p=b.new_page(viewport={'width':1350,'height':900})
  p.set_default_timeout(4000)
  errors=[]
  p.on('pageerror',lambda exception:errors.append(str(exception)))
  p.goto('http://127.0.0.1:8766/')
  assert p.locator('.stock').count()==415
  assert p.locator('.num').inner_text()=='25.71%'
  print(p.evaluate("""()=>{let n=0;for(const f of funds){fund=f;if(f.missing){draw();if(!$("detail").hidden)throw Error(f.code);continue}for(stockView of [true,false]){draw();if(document.querySelectorAll('button.tr').length<1||$('rows').textContent.includes('NaN'))throw Error(f.code);n++}}start();return n}"""))
  p.locator('#query').fill('228810')
  p.locator('.stock').click()
  p.wait_for_selector('h1:text("TIGER 미디어컨텐츠")')
  assert p.locator('.num').inner_text()=='75.64%'
  p.locator('button.tr').filter(has_text='기타').first.click()
  p.locator('.sub:visible summary').first.click()
  assert p.locator('.reason:visible').count()
  p.locator('#byStock').click()
  assert p.locator('button.tr').count()==11
  p.locator('#query').fill('')
  p.locator('#theme').select_option(label='로봇')
  p.locator('#sort').select_option(label='순도 높은 순')
  p.locator('#theme').select_option('')
  p.locator('#mode').select_option(label='패시브')
  assert p.locator('.stock').count()==324
  p.locator('#status').select_option(label='순도 계산 가능')
  assert p.locator('.stock').count()==148
  for width in (360,390,820,1024,1440):
   p.set_viewport_size({'width':width,'height':850})
   assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
  assert not errors,errors
  b.close()
if __name__=='__main__':test_etf_site()
