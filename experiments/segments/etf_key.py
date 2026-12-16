"""Read independent FS-Q workbooks. Never imported during inference."""
from hk100_source import lines,won,load_workbook,closing,sha,get_column_letter
from etf_universe import ROOT,s,Path,Counter
def source(c,months=(3,6,9)):
    files=list(Path('results').glob('epic_excel*/'+c+'.xlsx'))
    if len(files)!=1:return dict(reason='엑셀 없음' if not files else '파일 중복')
    p=files[0]
    with closing(load_workbook(p,read_only=True,data_only=True)) as w:
        assert w['Cover']['D9'].value=='A'+c
        q=list(w['FS-Q'].values)
    assert '백만원' in q[6][1]
    cols={d.month:j for j,d in enumerate(q[6]) if getattr(d,'year',0)==2026 and d.month in months}
    if months[-1] not in cols:return dict(reason=f'{months[-1]}월 미제공')
    if len(cols)!=len(months):return dict(reason='이전 분기 누락')
    items=lines(c,q) if '사업부별 매출액' in [r[1] for r in q] or q[8][1]!='매출액' else [(9,'매출액','전사','metric',None,'KRW_million','sales')]
    rows=[];metrics={}
    for i,label,section,role,parent,unit,metric in items:
        vals=[q[i-1][cols[m]] for m in months]
        total=sum(won(x) for x in vals) if all(type(x) in (int,float) for x in vals) else None
        if role=='metric' and metric in ('sales','operating_revenue','insurance_revenue'):metrics[metric]=[label,total,i]
        if role in ('segment','mixed','adjustment') and any(x is not None for x in vals):rows.append([label,total,i])
    label,target,i=metrics.get('sales',['',None,None])
    return dict(path=str(p),sha=sha(p),cols=[get_column_letter(cols[m]+1) for m in months],metrics=metrics,rows=rows,target=target,reason='' if target!=None else f'매출액 {len(months)}개 분기 미확보' if label else '매출액 지표 없음')
if __name__=='__main__':
    dest=ROOT/'hk';dest.mkdir(exist_ok=True)
    for c in s.read(ROOT/'universe.json'):
        p=dest/(c+'.json')
        if p.exists():continue
        try:s.save(p,source(c))
        except Exception as e:print(c,type(e).__name__,str(e)[:55],flush=True)
    print(Counter(s.read(p)['reason'] for p in dest.glob('*.json')))

