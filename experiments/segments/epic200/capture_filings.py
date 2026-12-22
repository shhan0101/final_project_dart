"""Capture the local XML tables in Edge without a network request."""
import csv,hashlib,html,re
from pathlib import Path
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parent
root=here.parent
out=here/'filing_images'
reports={r['receipt']:r for r in csv.DictReader((root/'results/2026Q3/reports.csv').open(encoding='utf-8-sig'))}
cases=[
('20261112000693',628,'lotte_income',1110,'4-2. 포괄손익계산서 포괄손익계산서 제 60 기 3분기 2026.01.01 부터 2026.09.30 까지 제 59 기 3분기 2025.01.01 부터 2025.09.30 까지 (단위 : 원)'),
('20261116002067',22,'kangwon_facilities',1060,'2) 리조트 영업시설 현황'),
('20261116002067',26,'kangwon_sales',1280,'4. 매출 및 수주상황 가. 사업부문별 매출 (단위 : 원)'),
('20261116001074',6,'sk_assets',1130,'(단위 : 백만원)'),
('20261113001140',14,'naver_sales',970,'(2) 서비스별 영업현황 (누적) (단위: 백만원, %)'),
('20261112000693',7,'lotte_products',1020,'[지배회사] (단위 : 백만원, %)'),
('20261116001265',6,'cj_group',1170,'[사업군별 주요제품 및 매출비중] (단위 : 백만원, %)'),
('20261116001265',716,'cj_parent',1100,'4-2. 손익계산서 손익계산서 제 74 기 3분기 2026.01.01 부터 2026.09.30 까지 제 73 기 3분기 2025.01.01 부터 2025.09.30 까지 (단위 : 천원)'),
('20261116000097',716,'gs_note',960,'4. 영업부문'),
('20261116000097',1007,'gs_revenue',960,'수익원천 당분기 (단위 : 백만원)'),
('20261116002248',22,'sdi',1080,'(1) 공시대상기간 중 매출실적 (단위: 억원)'),
('20261113000792',7,'kpic_group',1020,'(단위 : 백만원)'),
('20261113000792',789,'kpic_parent',940,'고객과의 계약에서 생기는 수익에 대한 공시 당분기 (단위 : 천원)'),
('20261113001455',1053,'hanmi',925,'24. 수익인식 - 별도 당사의 주요 수익은 반도체 장비 제조판매입니다. 고객과의 계약에서 생기는 수익에 대한 공시 당분기 (단위 : 천원)'),
('20261116001074',15,'sk_detail',1290,'(1) 주요 상품 및 매출형태별 실적 (단위: 백만원)'),
('20261116001775',737,'shinsegae',1060,'영업부문에 대한 공시 당분기 (단위 : 백만원)'),
('20261113001106',975,'dl',1410,'영업부문에 대한 공시 당분기 (단위 : 백만원)'),
('20261116001508',46,'kolmar',1380,'◆ 한국콜마㈜ 및 연결대상 종속회사가. 매출실적 (단위 : 백만원)'),
('20261116001437',26,'hyundai',1030,'② 현대자동차 매출현황(별도기준) (단위 : 백만원)'),
('20261112000607',232,'pay_business',1040,'영업부문에 대한 공시 당분기 (단위 : 천원)'),
('20261112000607',239,'pay_service',1270,'제품과 용역에 대한 공시 당분기 (단위 : 천원)'),
('20261112000693',639,'lotte',890,'(2) 당분기 및 전분기 중 보고부문별 수익 및 영업이익의 내용은 다음과 같습니다(단위: 백만원).'),
('20261116002067',924,'kangwon',1120,'고객과의 계약에서 생기는 수익의 구분에 대한 공시 당분기 (단위 : 원)'),
('20261116001074',13,'sk',1550,'4. 매출 및 수주상황 사업 부문별 주요 재무 정보는 아래와 같습니다. (기준일: 2026년 09월 30일) (단위: 백만원)'),
('20261113000671',976,'tire_segments',1880,'고객과의 계약에서 생기는 수익의 구분에 대한 공시 당분기 (단위 : 천원)'),
('20261113000671',969,'tire_total',1230,'수익으로 인식한 금액의 상세내역 당분기 (단위 : 천원)')]
css="""body{margin:0;font:16px/1.5 'Malgun Gothic',sans-serif;color:#111}main{padding:21px;background:white}p{margin:0 0 12px}footer{margin-top:8px}table{border-collapse:collapse;width:100%;font-size:15px;line-height:1.42}td,th{border:1px solid #707780;padding:6px;word-break:keep-all}th,.head{background:#e6eaef;text-align:center;font-weight:500}td.num{text-align:right;white-space:nowrap}"""
def render(n,j,width,title):
    b=(root.parents[1]/'data/legacy_input'/n/(n+'.xml')).read_bytes()
    assert hashlib.sha256(b).hexdigest()==reports[n]['sha256']
    s=b.decode('utf-8-sig')
    start=[m.start() for m in re.finditer('<TABLE ',s)][j-1]
    end=s.index('</TABLE>',start)+8
    clean=lambda x:' '.join(html.unescape(re.sub('<[^>]+>',' ',x)).split())
    assert title.replace(' ','') in clean(s[start-2400:start]).replace(' ','')
    raw=s[start:end]
    header=raw.find('</THEAD>')
    content='<meta charset="utf-8"><style>'+css+'</style><main><p>'+html.escape(title)+'</p><table>'
    values=[]
    for i,row in enumerate(re.finditer('<TR .*?</TR>',raw,re.S)):
        content+='<tr>'
        for cell in re.finditer(r'<(TD|TE|TH)\b([^>]*)>(.*?)</\1>',row[0],re.S):
            typ,attrs,text=cell.groups()
            val=clean(text)
            values.append(val)
            spans=' '.join(re.findall(r'(?:ROWSPAN|COLSPAN)="\d+"',attrs))
            cls='head' if typ=='TH' or (header<0 and i<(1 if j in (6,22,26,7,716) and n!='20261116001265' else 2)) else 'num' if re.fullmatch(r'[-()\d,.\s]+',val) else ''
            align='align="center"' if 'ALIGN="CENTER"' in attrs else ''
            content+=f'<td {align} {spans} class="{cls}">'+html.escape(val)+'</td>'
        content+='</tr>'
    content+='</table>'
    if n=='20261116001074' and j==6:
        intro=clean(s[:start].split('2. 주요 제품 및 서비스</TITLE>')[-1].split('<TABLE ')[0])
        assert intro.startswith('[투자부문]')
        content=content.replace('<main>','<main><p>2. 주요 제품 및 서비스</p><p>'+html.escape(intro)+'</p>')
    if n=='20261112000693' and j==7:
        assert '※ 별도 기준' in clean(s[end:end+200])
        content+='<footer>※ 별도 기준</footer>'
    if n=='20261116002248' and j==22:
        foot=clean(s[end:].split('(2) 판매경로',1)[0])
        content+='<footer>'+html.escape(foot).replace('※','<br>※')+'</footer>'
    if n=='20261116001074' and j==13:
        foot=clean(s[end:].split('<TABLE ',1)[0]).split('(1) 주요 상품')[0].strip()
        assert '별도 재무제표 기준' in foot
        content+='<footer>'+html.escape(foot).replace('[투자부문]','<br>[투자부문]').replace('[사업부문]','<br>[사업부문]')+'</footer>'
    assert ''.join(''.join(values).split())==clean(raw).replace(' ','')
    if n=='20261112000693' and j==628:
        rows=content.split('</tr>')
        content='</tr>'.join(rows[:5])+'</tr></table>'
        values=values[:content.count('<td ')]
        assert '2,015,502,635,012' in values
        content+='<style>tr:nth-child(3) td:nth-child(3),tr:nth-child(2) td:nth-child(2){background:#fff1ae;font-weight:bold}</style>'
    return content+'</main>',values
if __name__=='__main__':
    out.mkdir(exist_ok=True)
    pages=[(name,width,*render(n,j,width,title)) for n,j,name,width,title in cases]
    for n,key,part,stop in [('20261116001265','cj_section','2. 주요 제품 및 서비스',None),
                             ('20261113001140','naver_section','2. 주요 제품 및 서비스','검색은 이용자의'),
                             ('20261113001140','naver_note','4. 매출 및 수주상황',None)]:
        b=(root.parents[1]/'data/legacy_input'/n/(n+'.xml')).read_bytes()
        assert hashlib.sha256(b).hexdigest()==reports[n]['sha256']
        fragment=b.decode('utf-8-sig').split(part+'</TITLE>',1)[1].split('<TABLE ',1)[0]
        excerpt=' '.join(html.unescape(re.sub('<[^>]+>',' ',fragment)).split())
        if stop:excerpt=excerpt.split(stop)[0]
        assert 50<len(excerpt)<600
        excerpt=html.escape(excerpt).replace('[CJ','<br>[CJ').replace('①','<br>①')
        pages.append((key,950,'<meta charset="utf-8"><style>'+css+'</style><main><p><b>'+part+'</b></p>'+excerpt+'</main>',[]))
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(device_scale_factor=1.5,offline=True)
        for name,width,doc,values in pages:
            page.set_viewport_size(dict(width=width,height=1300))
            page.set_content(doc)
            assert page.locator('td').all_text_contents()==values
            assert page.evaluate('document.documentElement.scrollWidth')<=width
            page.locator('main').screenshot(path=str(out/(name+'.png')))
            print(name,len(values))
        browser.close()
