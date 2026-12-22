import sys,selection_trial50 as trial
if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
from detail_pilot import *
from stage1 import build
from segment_basis import basis_search
from random30 import run, SELECT,CHECK,RESELECT,FINAL
import time
COHORT=[('034730','SK','20261116001074'),('000880','한화','20261130001517'),('005490','POSCO홀딩스','20261113001097'),('004990','롯데지주','20261113001616'),('005380','현대차','20261116001437')]
BASE=OUT/'groups5_202609'
def build5():
    start=time.monotonic()
    assert not {c for c,_,_ in COHORT}&{r['code'] for r,p in frozen_pairs()}
    save(BASE,'settings',dict(cohort=COHORT,source='DART only',period='CFY2026dTQA',model=MODEL,
        max_reselect=2,max_other=2,retries=0,top=12,check='parent gap <= (items+1)*unit/2; child surplus <= combined rounding',
        prompts=[SELECT,CHECK,RESELECT,FINAL,PROMPT,PICK,PARENT,DETAIL]))
    packets=[]
    for code,name,receipt in COHORT:
        p=build(dict(code=code,name=name,receipt=receipt,market='KOSPI'))
        print(name,p['payload']['scope'],p['payload']['total_won'],len(prepare(p)[1]),flush=True)
        packets.append(p)
    print(save(BASE,'packets',packets),time.monotonic()-start)

def read(f):
    return pinned(f,f.stem.split('-')[-1])

def execute():
    from dotenv import dotenv_values
    from openai import OpenAI
    client=OpenAI(api_key=dotenv_values(trial.HERE.parents[1]/'.env')['OPENAI_API_KEY'],timeout=120,max_retries=0)
    packet_file,=BASE.glob('packets-*.json')
    packets=read(packet_file)
    settings,=BASE.glob('settings-*.json')
    assert read(settings)['prompts']==[SELECT,CHECK,RESELECT,FINAL,PROMPT,PICK,PARENT,DETAIL]
    dest=BASE/'live'
    dest.mkdir(exist_ok=False)
    started=time.monotonic()
    save(dest,'packets',packets)
    stage1=run(dest,packets)
    print('stage1',time.monotonic()-started,flush=True)

    def process(pair):
        row,p=pair
        code=row['code']
        calls=[]
        def ask(prompt,payload,schema):
            idx=[PICK,PROMPT,PARENT,DETAIL].index(prompt)
            response=client.responses.create(model=MODEL,instructions=prompt,store=False,
                input=json.dumps(payload,ensure_ascii=False),max_output_tokens=1000 if idx==1 else 2400,
                text={'format':dict(type='json_schema',name='selection',strict=True,schema=schema)})
            rec=dict(id=response.id,usage=response.usage.model_dump(),status=response.status,
                     prompt=idx,input=payload,output=response.output_text)
            calls.append(save(dest,code,rec).name)
            if response.status!='completed':raise ValueError('model incomplete')
            return json.loads(response.output_text)
        result={k:row[k] for k in ('code','company','table','total','receipt','filing_sha','scope')}
        result.update(calls=calls,trace=[],details=[],final_table=row['table'])
        try:
            a,b=prepare(p)
            tid,raw,items=b[row['number']]
            xml=original_bytes(row).decode('utf-8-sig')
            start=xml.index(raw)
            context=xml[max(0,start-2500):start].rsplit('</TABLE>',1)[-1]
            titles=[clean(x) for x in re.findall(r'<(?:P|TITLE)\b[^>]*>(.*?)</(?:P|TITLE)>',context,re.S)]
            a['목차']=p['payload']['tables'].get(tid,items[0])['heading']
            a['표 직전 문구']=mask(' '.join(x for x in titles if x)[-220:])
            a['표']=a.pop('표')[row['number']-1]['행']
            level=ask(PROMPT,a,obj(level=enum(ROUTE)))['level']
            result.update(initial_level=level,level=level)
            print(code,tid,level,flush=True)
            if level=='OTHER':
                result.update(reselect(row,p,ask))
            if result['level']=='SEGMENT':
                tables=filing(row)
                t=tables[int(result['final_table'][1:])]
                parts,gap=parent_rows(dict(row,raw=t.raw),t,ask)
                print(code,'parents',len(parts),gap,flush=True)
                result.update(parents=parts,gap=gap,scanned=len(tables),next_step='segment_search')
                result['basis_search']=basis_search(parts,tables,row['total'])
                for parent in parts:
                    if parent['adjustment'] or parent['krw']<=0:continue
                    det=expand(parent,tables,p['payload']['overview'],ask,
                               result['basis_search']['segments'][parent['value']])
                    result['details'].append(det)
                    print(code,parent['name'],det['status'],flush=True)
                reconcile(result['details'])
        except Exception as exc:
            result['error']=type(exc).__name__+' '+str(exc)[:140]
            print(code,result['error'],flush=True)
        save(dest,'result-'+code,result)
        return result
    with ThreadPoolExecutor(5) as pool:
        results=list(pool.map(process,zip(stage1,packets,strict=True)))
    review,=dest.glob('reviewed-*.json')
    print(save(dest,'frozen',dict(settings=settings.name,stage1=review.name,results=results,
        elapsed=time.monotonic()-started,script_sha=sha256(Path(__file__).read_bytes()).hexdigest())))

if __name__=='__main__':
    if trial.LIVE:execute()
    elif '--build' in sys.argv:build5()
