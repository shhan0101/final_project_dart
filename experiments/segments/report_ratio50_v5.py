from ratio50_v5 import OUT,read,csv,U
from statistics import mean
files=[read(f) for f in OUT.glob('??????.json')]
errors=[]
with (OUT/'checks.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f)
    w.writerow('회사 코드 사업부 회차 외부원 조정전원 상위선택원 하위표 하위합원 외부대비 조정전대비 지역합계대비 판정 오차 근거셀 근거'.split())
    for s in files:
        for i,h in enumerate(s['history'],1):
            for e in h['checks']:
                n=s['tree'][e['id']]
                if e['status']=='5% 미만':errors.append(abs(e['gap'])/e['target'])
                why=e.get('candidate',{}).get('why') or next((item[1] for item in h['answer'].get('missing',[]) if item[0]==e['id']),'')
                w.writerow([U[s['code']]['name'],s['code'],n['name'],i,n['net'],n['gross'],n['won'],e.get('table'),e.get('sum'),e.get('net_delta'),e.get('gross_delta'),e.get('region_delta'),e['status'],e.get('error'),' '.join(e.get('cells',[])),why])
        print(s['code'],len(s['history']),len(s['passed']),len(s['tree']),[x.get('region_delta') for x in s['history'][0]['checks']])
us=[read(p)['usage'] for p in (OUT/'cache').glob('*/*.json')]
print('calls',len(us),'in',sum(u['input_tokens'] for u in us),'out',sum(u['output_tokens'] for u in us))
if errors:print('passed only',len(errors),mean(errors)*100,max(errors)*100)
