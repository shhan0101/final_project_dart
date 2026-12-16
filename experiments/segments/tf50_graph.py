from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from tf50_retry import (base, codes, parents, primary, U, stage1, second, retry,
    reviews, routed, needs_search, read, save, csv, cf, sha256, json, sys)

class Flow(TypedDict, total=False):
    code:str
    items:list
    todo:list
    answer:dict
    reviewed:bool
    receipt:dict

def classify(s):
    c=s['code']
    # stage1 uses a prompt + filing content keyed cache
    stage1(c)
    items=routed(c)
    if len(items)!=len(primary(c)):raise ValueError('분류 누락')
    return dict(items=items,todo=[x for x in items if needs_search(x)])

def route(s):
    return 'search' if any(needs_search(x) for x in s['items']) else 'finish'

def validate(todo,answer):
    ids=[x['id'] for x in todo]
    found=[x['id'] for x in answer.get('items',answer.get('parents',[]))]
    if sorted(found)!=sorted(ids) or len(set(ids))!=len(ids):
        raise ValueError(f'탐색 대상과 응답 불일치 {ids} / {found}')

def signature(c):
    return sha256(json.dumps([routed(c),primary(c)],sort_keys=True).encode()).hexdigest()

def finish(s):
    todo=[x for x in s['items'] if needs_search(x)]
    if todo:
        validate(todo,s['answer'])
    return dict(receipt=dict(searched=[x['id'] for x in todo],reviewed=s.get('reviewed',False)))

def build(classifier=classify,agent=second,reviewer=retry):
    def search(s):
        answer=agent(s['code'],s['todo'])
        validate(s['todo'],answer)
        return dict(answer=answer)
    def extra(s):
        reviewer(s['code'])
        return dict(reviewed=True)
    graph=StateGraph(Flow)
    for name,fn in [('classify',classifier),('search',search),('extra',extra),('finish',finish)]:
        graph.add_node(name,fn)
    graph.add_edge(START,'classify')
    graph.add_conditional_edges('classify',route,{'search':'search','finish':'finish'})
    graph.add_conditional_edges('search',lambda s:'extra' if s['code'] in reviews else 'finish',{'extra':'extra','finish':'finish'})
    graph.add_edge('extra','finish')
    graph.add_edge('finish',END)
    return graph.compile()

def require_receipt(c):
    receipt=read(base/(c+'_route.json'))
    items=routed(c)
    todo=[x for x in items if needs_search(x)]
    if receipt['signature']!=signature(c) or receipt['searched']!=[x['id'] for x in todo]:
        raise ValueError(f'{c} 분류 변경 후 탐색 필요')
    if todo:
        validate(todo,read(base/(c+'_2.json'))['answer'])
        if c in reviews:validate(todo,read(base/(c+'_3.json')))
    return items

def run(c):
    s=build().invoke({'code':c},config={'recursion_limit':7})
    save(base/(c+'_route.json'),dict(**s['receipt'],signature=signature(c)))
    require_receipt(c)
    return s['receipt']['searched']

def main():
    selected=[c for c in codes if parents(c)]
    if '--code' in sys.argv:
        c=sys.argv[sys.argv.index('--code')+1]
        if c not in selected:raise ValueError('표본 밖')
        print(c,run(c))
        return
    data=[]
    with cf.ThreadPoolExecutor(4) as pool:
        for c,ids in zip(selected,pool.map(run,selected)):
            raw=read(base/(c+'_1.json'))['items']
            for a,b,n in zip(raw,routed(c),primary(c),strict=True):
                data.append([c,U[c]['name'],a['id'],n['name'],str(a['tags']),str(b['tags']),'탐색 완료' if a['id'] in ids else '단일'])
    with (base/'routes.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow('코드 기업 ID 상위항목 최초태그 탐색판정태그 경로'.split());w.writerows(data)
    print(len(selected),len(data),sum(x[-1]=='탐색 완료' for x in data))

if __name__=='__main__':main()
