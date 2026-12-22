"""Post-freeze comparison only. The review folder is never read by extraction."""
from pathlib import Path
from hashlib import sha256
from decimal import Decimal
import json, re, io, openpyxl, csv, sys
from evaluate_table_only50 import table

base=Path(__file__).resolve().parent/'results'
digest='2c4817e7e7b72d07b297181a285be6f9117124db5f2132e4040d8e6d1fed03f8'
extended='--groups' in sys.argv
if extended:
    digest='48dc532687cb137843303d0b0976d9a2c4f92aa9b24b96a959fe0f3a8b068460'
    raw=(base/'all_table_candidates/groups5_202609/live'/('display38-'+digest+'.json')).read_bytes()
else:
    raw=(base/'all_table_candidates'/'detail_pilot'/('display33-'+digest+'.json')).read_bytes()
assert sha256(raw).hexdigest()==digest
data=json.loads(raw)['data']
out=base/'evaluation_only'/('all'+str(len(data))+'-'+digest[:12])
out.mkdir(exist_ok=True)
def render(s):
    return table(re.sub(r'<([가-힣][가-힣 ]*)>',r'&lt;\1&gt;',s))

summary=[['기업','종목코드','범위','최초 분류','경로','재선택 라운드','최초 표','최종 표','최종 분류','탐색 사업부','세부 확보 사업부','분류 후 호출','전사 DART 원','전사 한경 원','차이 원','한경 상세 유무','결과']]
for x in data:
    path,=base.glob('epic_excel*/'+x['code']+'.xlsx')
    buf=path.read_bytes()
    wb=openpyxl.load_workbook(io.BytesIO(buf),read_only=True,data_only=True)
    assert str(wb['Cover']['D9'].value).removeprefix('A')==x['code']
    q=list(wb['FS-Q'].iter_rows(max_row=90,max_col=58,values_only=True))
    wb.close()
    assert '백만원' in q[6][1] and [str(a)[:7] for a in q[6][55:58]]==['2026-03','2026-06','2026-09']
    assert q[8][1] in ('매출액','영업수익')
    ref=[]
    for n,row in enumerate(q[8:],9):
        if row[1]=='매출총이익':break
        if n==10 or not row[1]:continue
        a=row[55:58]
        total=round(sum(Decimal(str(k))*1000000 for k in a)) if all(type(k) in (int,float) for k in a) else None
        ref.append([n,row[1],*a,total])
    else:raise ValueError(x['code'])
    diff=x['total']-ref[0][-1] if ref[0][-1] is not None else None
    x.update(book=path.as_uri(),booksha=sha256(buf).hexdigest(),ref=ref,diff=diff,has=len(ref)>2,
             src=(base.parents[2]/'data/dart_xml_20261212'/'main'/x['code']/(x['receipt']+'.xml')).as_uri(),
             original=render(x['original']) if x['initial']!=x['tid'] else '',raw=render(x['raw']))
    final=x['trace'][-1]['level'] if x['trace'] else x['level']
    summary.append([x['company'],x['code'],x['scope'],x['level'],x['mode'],len(x['trace']),x['initial'],x['tid'],final,
                    len(x['details']),x['found'],x['calls'],x['total'],ref[0][-1],diff,'있음' if x['has'] else '없음',x['result']])
    if extended:
        if len(summary)==2:
            summary[0].extend(['신규','후보 수','전체 호출','입력 토큰','출력 토큰','추산 비용 USD'])
        u=x['usage']
        summary[-1].extend([x['new'],x['num'],u['calls'],u['inputs'],u['outputs'],u['usd']])
    print(x['company'],diff,len(ref)-1)
print('available',sum(x['has'] for x in data),'within1',sum(x['diff'] is not None and abs(x['diff'])*100<=x['ref'][0][-1] for x in data))
with (out/'summary.csv').open('w',encoding='utf-8-sig',newline='') as file:
    csv.writer(file).writerows(summary)
tpl=Path(__file__).with_name('all33_review.html').read_text(encoding='utf8')
if extended:
    from review38 import extend
    tpl=extend(tpl,data)
(out/'index.html').write_text(tpl.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('<',r'\u003c')),encoding='utf8')
print(out)
