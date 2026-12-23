"""Offline entry for the frozen 2026-09 DART population, including exceptions."""
from positive_krw_batch import BASE, BASE_HASH, AUDIT, read, sha, ROOT, scan, hold_reason, csv_bytes, encode
from etf_tag_scan import TABLES, PERIOD
from revenue_route import plan, check_handoff
from table_search50 import currency_of
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path


def population():
    if sha(BASE.read_bytes()) != BASE_HASH:
        raise ValueError('DART audit snapshot changed')
    return read(BASE)


def group(a):
    if a['원인']=='금융 손익형':return 'finance'
    if a['원인']=='영업수익에 GrossProfit':return 'operating'
    if a['원인']=='외화' or a['기존 통화'] in ('USD','CNY'):return 'fx'
    return 'held' if hold_reason(a) else 'original'


def route(a):
    kind=group(a)
    code,n=a['종목코드'],a['접수번호']
    head=dict(code=code,company=a['회사'],receipt=n,scope=a['범위'])
    if kind=='held':
        return dict(head,route='unavailable',reason=hold_reason(a))
    f=scan(dict(stock=code,name=a['회사'],receipt=n,kind=a['보고서'],
                index_sha=a['본문 SHA256'],facts=[],errors=[]))
    if not f.get('sha'):
        return dict(head,route='unavailable',reason='기간 확인 필요')
    xml=(ROOT/'main'/code/(n+'.xml')).read_bytes()
    if sha(xml)!=f['sha']:raise ValueError(code)
    xml=xml.decode('utf-8-sig')
    if kind=='finance':
        # Only the pinned financial income-statement cohort is eligible.
        refs=[v for v in f['facts'] if v['stmt'] and v['scope']==a['범위']
              and v['code']==a['근거 태그'] and v['ctx'].startswith(PERIOD+'_')
              and v['table']+':'+v['cell']==a['근거 위치']]
        if len(refs)!=1:
            return dict(head,route='unavailable',reason='금융 손익계산서 근거 미확인')
        tid=refs[0]['table']
        raw=next(m[0] for i,m in enumerate(TABLES.finditer(xml),1) if 'T'+str(i)==tid)
        return dict(head,route='finance',table=tid,raw=raw,filing_sha=f['sha'],
                    period='2026-09',total=None,source_cell=a['근거 위치'],
                    theme=[dict(item_name='금융',revenue_ratio=1,weight_basis='업종 고정')])
    r=plan(f)
    ref=r.get('total_source',{})
    expected=int(a['기존 전사금액'] or a['추가 매출 후보'])
    currency=a['기존 통화'] or currency_of(a['후보 단위'])
    if (r['scope']!=a['범위'] or r['currency']!=currency or r['total']!=expected
        or ref.get('code')!=a['근거 태그']
        or f"{ref.get('table')}:{ref.get('cell')}"!=a['근거 위치']
        or (kind=='operating' and not ref.get('operating_check'))):
        return dict(head,route='unavailable',reason='전사매출 근거 불일치')
    if expected<=0:
        return dict(r,route='unavailable',reason='전사 매출 0 이하',parents=[])
    if r['route']=='stage2':check_handoff(r,dict(revenue=r),xml)
    return r


def main():
    rows=[a for a in population() if group(a) in ('finance','operating','fx')
          or (a['ETF']=='Y' and group(a)=='original')]
    previous={a['종목코드']:a for a in read(AUDIT/'positive_krw_5c4f9ff9c341'/'checked.csv')}
    report=[]
    finance=[]
    with ProcessPoolExecutor(8) as pool:
        for a,r in zip(rows,pool.map(route,rows),strict=True):
            kind=group(a)
            if kind=='original':
                old=previous[r['code']]
                if (r['route']!= {'1차 대기':'stage1','2차 대기':'stage2'}[old['다음경로']]
                    or (r.get('table') or '')!=old['사업부표']
                    or str(r.get('gap',''))!=old['차이원']):
                    raise ValueError(('regression',r['code'],old['다음경로'],r['route']))
            if kind=='finance' and r['route']=='finance':finance.append(r)
            report.append(dict(종목코드=r['code'],회사=r['company'],ETF=a['ETF'],유형=kind,
                경로=r['route'],통화=r.get('currency'),전사금액=r.get('total'),근거=a['근거 위치'],
                표=r.get('table'),테마='금융' if r['route']=='finance' else '',
                비중=1 if r['route']=='finance' else '',사유=r.get('reason'),접수번호=r['receipt']))
            if len(report)%100==0:print(len(report),flush=True)
    print(Counter((v['유형'],v['경로']) for v in report))
    files={'routes.csv':csv_bytes(report),'finance.json':encode(finance),
           'exceptions.csv':csv_bytes([v for v in report if v['유형']!='original'])}
    manifest=encode(dict(source=BASE_HASH,period=PERIOD,model_calls=0,
                         files={k:sha(v) for k,v in files.items()},
                         scripts={p.name:sha(p.read_bytes()) for p in Path('.').glob('*.py')
                                  if p.stem in ('reporting_routes','revenue_route','etf_tag_scan','etf_tag_report')}))
    dest=AUDIT/('routes_'+sha(manifest)[:12])
    dest.mkdir(exist_ok=True)
    for name,data in dict(files,**{'manifest.json':manifest}).items():
        path=dest/name
        if not path.exists():path.write_bytes(data)
        if path.read_bytes()!=data:raise ValueError(path)
    print(dest)


if __name__=='__main__':
    main()
