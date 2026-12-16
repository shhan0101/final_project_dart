"""Read label axes from the exact DART tables chosen by the amount parser."""
from collections import Counter
from pathlib import Path
import re,sys,hashlib,json,csv
from code765 import read,save,root,xml,sha
from table_search50 import Table,flat
from extract_selected import Grid
from verify_selected import pos
def source_tables(a):
    wanted={int(x.get('table',a['table'])[1:]) for x in a['rows']}
    if not wanted:return {}
    raw=(xml/a['code']/(a['receipt']+'.xml')).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==a['sha']
    tables={}
    for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',raw.decode('utf-8-sig'),re.S),1):
        if i in wanted:
            t=Table(i,m[0],'','','')
            _=t.grid
            tables[t.id]=dict(cells=t.cells,spans={k:{kk:vv for kk,vv in a.items() if kk in ('ROWSPAN','COLSPAN')} for k,a in t.meta.items()},height=len(t.grid))
        if i==max(wanted):break
    assert len(tables)==len(wanted)
    return tables
def cache(w):
    man=read(w/'manifest.json')
    dest=w/'path_sources';dest.mkdir(exist_ok=True)
    for c,digest in man.items():
        p=w/'output'/(c+'.json')
        assert sha(p)==digest
        a=read(p)
        if a['rows']:save(dest/p.name,source_tables(a))
if __name__=='__main__' and '--cache' in sys.argv:cache(root/sys.argv[1])

from types import SimpleNamespace
FIELDS=('사업부문','매출유형','세부구분','품목','판매구분','조정')
HEAD={
 '사업부문':r'사업부문|사업부|사업분야|사업구분|사업군|사업부별|부문|영업부문|사업부문명|사업부문별',
 '매출유형':r'매출유형|매출종류|매출구분|매출형태|매출분류|영업유형|수익유형|매출유형별',
 '품목':r'품목|품목명|주요품목|주요품목등|제품군|품목군|제품명|제품구분|품명|주요제품(?:등|및서비스|및상품|및용역)?|제품및서비스|주요제품명|제품및상품명|제품과용역|주요상품',
 '판매구분':r'내수/수출|수출/내수|내수수출|수출내수|판매구분|판매유형|판매경로'}
CHANNEL=re.compile(r'^(?:수출|내수|국내|해외|국외|직수출|간접수출|로컬수출|수입|직판|도매|소매)(?:매출액?)?$')
IGNORE=re.compile(r'^(?:[-–—.]+|합계|총합계|계|소계|총계|부문합계|매출합계|단순합계|제품계|상품계|구분|매출액|비율|누적|3개월|당분기|전분기|당반기|전반기|금액|비중|수익|영업수익|매출총합계|당기|전기|매출|단위[:：].*|제\d+기.*|20\d\d년.*|[\d,.()%]+)$')
ADJ=re.compile(r'^(?:\(?연결조정|조정|내부거래|내부매출|부문간제거|부문간거래|연결제거|상계|매출할인|중단영업조정|중요한조정사항|미배분|연결대상간|기타조정)')
def role(label):
    norm=re.sub(r'[\sㆍ·]|\(주\d*\)|\(\*\d*\)','',label)
    return next((h for h,pat in HEAD.items() if re.fullmatch(pat,norm)),None)
def grid(b):
    return Grid(SimpleNamespace(cells=b['cells'],meta=b['spans'],grid=range(b['height'])))
def enrich(a,tables):
    grids={k:grid(t) for k,t in tables.items()}
    for row in a['rows']:
        tid=row.get('table',a['table']);g=grids[tid];t=g.t
        y,x=pos(row['value']); assert row['value'] in t.cells
        labels={h:[] for h in FIELDS}
        used=set()
        def add(field,k,head=''):
            if not k or k in used or not field:return
            txt=t.cells[k];v=flat(txt)
            if not v or IGNORE.fullmatch(v) or role(v):return
            if len(v)<36 and ADJ.match(v):field='조정'
            elif CHANNEL.fullmatch(v):field='판매구분'
            if any(flat(d['text'])==v for d in labels[field]):return
            labels[field].append(dict(text=txt,cell=k,header=head))
            used.add(k)
        path=row['label']
        vertical=path in t.cells and pos(path)[0]<y and g.at(pos(path)[0],x)==path
        headmap={}
        for i in range(1,min(y,7)):
            for j in range(1,min(x,16)):
                k=g.at(i,j);v=g.val(k);h=role(v)
                if h:headmap[j]=(h,k)
        if any(h=='품목' for h,k in headmap.values()):
            for j in range(1,min(x,8)):
                if j in headmap:continue
                for i in range(1,min(y,4)):
                    k=g.at(i,j)
                    if g.val(k) in ('매출','유형') and any(j2>j and h=='품목' for j2,(h,_) in headmap.items()):
                        headmap[j]=('매출유형',k);break
        if headmap:
            for j in range(1,min(x,8)):
                k=g.at(1,j)
                if j not in headmap and g.val(k)=='명칭' and any(h=='매출유형' for h,_ in headmap.values()):
                    headmap[j]=('품목',k)
                if j not in headmap and g.val(k)=='구분':
                    headmap[j]=('사업부문' if j==1 and any(h=='매출유형' for h,_ in headmap.values()) else '세부구분',k)
        if not vertical:
            height=int(t.meta[row['value']].get('ROWSPAN',1))
            for yy in range(y,min(y+height,g.h+1)):
                for j in range(1,min(x,16)):
                    k=g.at(yy,j);v=g.val(k)
                    if not k or k==row['value'] or pos(k)[1]!=j:continue
                    h,head=headmap.get(j,(None,''))
                    if CHANNEL.fullmatch(v) and headmap:h='판매구분'
                    if len(v)<36 and ADJ.match(v):h='조정'
                    if h and (not head or pos(head)[0]<pos(k)[0]):
                        if h=='세부구분' and (v in ('영업이익','매출액','자산','매출','수익') or len(v)>55):continue
                        add(h,k,head)
        if path in t.cells and path not in used:
            v=g.val(path)
            if vertical:
                parents=[g.at(i,x) for i in range(1,pos(path)[0])]
                if '각보고부문이수익' in g.val(g.at(pos(path)[0],1)):
                    for k in reversed(parents):
                        if g.val(k) and g.val(k) not in ('부문','영업부문','보고부문','3개월','누적','당분기','전분기','당반기','전반기') and '합계' not in g.val(k):
                            add('사업부문',k);break
                    add('품목',path)
                for k in reversed(parents):
                    h=role(g.val(k))
                    if h:
                        add(h,path,k);break
            if not any(labels.values()) or vertical:
                if re.fullmatch(r'(?:제품|상품|서비스|용역|기타|수수료|임대|기술이전|로열티)(?:매출액?|수익|판매)',v):add('매출유형',path)
                elif re.search('사업부|부문$',v) and not re.search('부문의합계|전체|연결실체',v):add('사업부문',path)
        if g.val(path)=='보고부문' and pos(path)[1]<x:
            child=g.at(y,pos(path)[1]+1)
            if child and child!=path and g.val(child) and not re.match(r'^[0-9,(.-]',g.val(child)) and not role(g.val(child)) and not IGNORE.fullmatch(g.val(child)):
                labels['사업부문']=[dict(text=t.cells[child],cell=child,header=path)]
        pieces=[]
        for field in FIELDS:
            texts=[d['text'] for d in labels[field] if flat(d['text']) not in {flat(i) for i in pieces}]
            if texts:pieces.append(' / '.join(texts))
        if not pieces or (not any(labels[k] for k in FIELDS[:4]) and labels['판매구분'] and path not in used):
            pieces.insert(0,row['name'])
        row['display_name']=' › '.join(pieces)
        row['dimensions']=labels
        row['table']=tid
    return a
def write_paths(w,refresh=False):
    man=read(w/'manifest.json')
    dest=w/'paths';dest.mkdir(exist_ok=True)
    jsonout=dest/'output';jsonout.mkdir(exist_ok=True)
    records=[]
    for c,digest in man.items():
        p=w/'output'/(c+'.json');assert sha(p)==digest
        a=read(p)
        if not a['rows']:continue
        src=w/'path_sources'/p.name
        enrich(a,read(src) if src.exists() and not refresh else source_tables(a))
        save(jsonout/p.name,a)
        for n,r in enumerate(a['rows'],1):
            labels=r['dimensions']
            d=dict(기업=a['company'],코드=c,원본행순서=n,표시명=r['display_name'])
            for h in FIELDS:d[h]=' / '.join(i['text'] for i in labels[h])
            d.update(금액원=r['krw'],표=r['table'],금액셀=r['value'],원래명칭=r['name'],원래명칭셀=r['label'],접수번호=a['receipt'])
            for h in FIELDS:d[h+'셀']=' '.join(i['cell'] for i in labels[h])
            records.append(d)
    with (dest/'sales.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)
    print('rows',len(records),'both',sum(bool(d['매출유형'] and d['품목']) for d in records))

def publish(w,refresh=False):
    from html import escape as E
    write_paths(w,refresh)
    dest=w/'paths'
    with (dest/'sales.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    grouped={}
    for r in rows:grouped.setdefault(r['코드'],[]).append(r)
    cards=[];changes=both=0
    for c,rs in grouped.items():
        src=read(w/'output'/(c+'.json'))
        enriched=read(dest/'output'/(c+'.json'))
        assert len(rs)==len(src['rows'])==len(enriched['rows'])
        assert sum(int(x['금액원']) for x in rs)==src['amount']
        has_both=False;changed=False;body=[]
        for x,old,new in zip(rs,src['rows'],enriched['rows']):
            assert all(new[k]==v for k,v in old.items())
            assert (x['금액셀'],int(x['금액원']))==(old['value'],old['krw'])
            isboth=bool(x['매출유형'] and x['품목']);has_both|=isboth
            diff=x['표시명']!=x['원래명칭'];changed|=diff
            both+=isboth;changes+=diff
            hints='　'.join(f"{h} {x[h+'셀']}" for h in FIELDS if x[h])
            ref=x['표']+' '+x['금액셀']
            if new.get('prior'):ref+=' + 반기 '+new['prior']['table']+' '+new['prior']['value']
            body.append('<tr><td>'+E(x['표시명'])+'<small>'+E(hints)+'</small></td><td>'+E(x['원래명칭'])+'</td><td>'+format(int(x['금액원']),',')+'</td><td>'+E(ref)+'</td></tr>')
        label='유형 + 품목' if has_both else '명칭 확장' if changed else '기존 명칭'
        cards.append(f"""<details data-k="{label}"><summary><strong>{E(src['company'])} <small>{c}</small></strong><span>{label}</span><span>{len(rs)}행</span><b>{src['amount']:,}원</b></summary><article>
<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={src['receipt']}" target="_blank">DART 원문 ↗</a>　{E(src.get('method',''))}
<table><thead><tr><th>사업부문 › 매출유형 › 세부구분 › 품목 › 판매구분</th><th>기존 명칭</th><th>매출액 (원)</th><th>표 · 금액 셀</th></tr></thead><tbody>{''.join(body)}</tbody></table></article></details>""")
    summary=dict(companies=len(cards),rows=len(rows),changed_rows=changes,both_rows=both,both_companies=sum('data-k="유형 + 품목"' in card for card in cards))
    print(summary);save(dest/'check.json',summary)
    page=f"""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>매출유형과 품목 · 2026년 3분기</title>
<style>body{{font:15px/1.7 'Malgun Gothic',sans-serif;background:#eff4f8;color:#19344c;margin:0;font-variant-numeric:tabular-nums}}header{{background:#132f44;color:white;padding:25px 5%}}h1{{margin:6px 0}}header a{{color:#9eead9}}nav,main{{padding:14px 5%}}nav{{background:white;position:sticky;top:0;box-shadow:0 2px 8px #1231}}input,select{{font:inherit;border:1px solid #c1d1df;padding:10px;border-radius:6px;margin:2px}}details{{margin:6px 0;background:white;border-radius:9px}}summary{{display:grid;grid-template-columns:2fr 1fr 0.5fr 1.3fr;gap:9px;padding:15px;cursor:pointer}}summary:hover{{background:#d8f3ea}}strong{{font-size:18px}}a,b{{color:#007365}}small{{color:#667d93;font-size:13px}}td small{{display:block}}article{{padding:16px;overflow:auto}}table{{width:100%;min-width:720px;border-collapse:collapse;margin:12px 0}}td,th{{padding:11px;text-align:left;border-bottom:1px solid #dce7ee}}th{{background:#edf3f8}}td:first-child{{width:46%;color:#00675b}}td:nth-child(3),b{{text-align:right;white-space:nowrap}}@media(max-width:760px){{summary{{grid-template-columns:1fr 1fr}}nav{{position:static}}}}</style>
<header>2026년 1–9월 누적 · 추출 금액이 있는 {len(cards)}개사<h1>공시 매출유형과 품목</h1>원본 {len(rows):,}행 중 {changes:,}행의 표시명을 변경했습니다. 같은 이름도 금액 셀별로 한 줄씩 유지합니다.<br>› 기호는 열 구분, / 기호는 한 금액에 함께 표시된 항목입니다. 원문에서 확인한 항목만 표시합니다.　<a href="sales.csv">전체 CSV</a></header>
<nav><input type=search placeholder="기업명·코드·품목 검색"><select><option value="">모든 기업</option><option>유형 + 품목</option><option>명칭 확장</option><option>기존 명칭</option></select>　<output></output></nav><main>{''.join(cards)}</main>
<script>const items=Array.from(document.querySelectorAll('details'),el=>[el,el.textContent.toLowerCase().replace(/\\s/g,'')]);function update(){{let n=0,q=document.querySelector('input').value.toLowerCase().replace(/\\s/g,''),k=document.querySelector('select').value;for(const [el,t] of items){{el.hidden=!t.includes(q)||!!(k&&el.dataset.k!==k);if(!el.hidden)n++}}document.querySelector('output').textContent=n+'개사'}}document.querySelector('nav').oninput=update;update()</script></html>"""
    if 'half' in read(w/'isolation.json'):page=page.replace('1–9월','1–6월').replace('2026년 3분기','2026년 반기')
    (dest/'index.html').write_text(page,encoding='utf8')
if __name__=='__main__':publish(root/sys.argv[1])


