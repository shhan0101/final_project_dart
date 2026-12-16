from epic200.build import lines,won,load_workbook,closing,get_column_letter
from pathlib import Path
import csv,hashlib,json
base=Path('results/holdout100')
out=base/'hankyung'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def collect():
    out.mkdir(exist_ok=True)
    frozen=read(base/'routing/manifest.json')
    assert len(frozen)==100 and all(sha(base/'routing'/(c+'.json'))==v for c,v in frozen.items())
    data={}
    for c,name,n in csv.reader((base/'sample.csv').read_text(encoding='utf-8-sig').splitlines()):
        paths=list(Path('results').glob('epic_excel*/'+c+'.xlsx'))
        a=data[c]=dict(name=name,rows=[],receipt=n)
        if not paths:print('missing',c,name);continue
        assert len(paths)==1
        path=paths[0]
        with closing(load_workbook(path,read_only=True,data_only=True)) as w:
            assert w['Cover']['D9'].value=='A'+c
            q=list(w['FS-Q'].values)
        a.update(path=str(path),sha=sha(path),unit=q[6][1])
        assert '백만원' in a['unit']
        cols={d.month:j for j,d in enumerate(q[6]) if getattr(d,'year',0)==2026 and d.month in (3,6,9)}
        a['cols']=[get_column_letter(cols[m]+1) if m in cols else '' for m in (3,6,9)]
        items=lines(c,q) if '사업부별 매출액' in [r[1] for r in q] or q[8][1]!='매출액' else [(9,'매출액','전사','metric',None,'KRW_million','sales')]
        for i,label,section,role,parent,unit,metric in items:
            if role=='metric' and metric not in ('sales','operating_revenue','insurance_revenue'):continue
            vals=[q[i-1][cols[m]] if m in cols else None for m in (3,6,9)]
            if all(x is None for x in vals) and role!='metric':continue
            vs=[won(x) if type(x) in (int,float) else None for x in vals]
            a['rows'].append(dict(i=i,label=label,role=role,section=section,metric=metric,values=vs,total=sum(vs) if None not in vs else None))
        if len(cols)!=3:print('period',name,cols)
    (out/'source.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
if __name__=='__main__':collect()
