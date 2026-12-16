import json,re
from pathlib import Path

def matrix(model,old,folder,strict):
    def parse(s):
        return json.loads(s.strip().strip(chr(96)).removeprefix('json'))
    def read(p):
        return (folder/p).read_text(encoding='utf8')
    blind=parse(read('luna_blind/answer.txt'))['사업부목록']
    # Each list gives the corresponding B index for every C row in report order.
    links=[[0,4,5,6,13,14,15,16,None,None],[0,None],[0,1,2,4,5,6],[0,1,2,4,5,6,7,8]]
    for i,p in enumerate(model['p']):
        a=strict['parts'][i]
        b=blind[i]
        c=parse(json.loads(read(f'cd/c{i}.json'))['text'])
        assert a['name'].replace(' ','')==b['사업부'].replace(' ','')==p['사업부'].replace(' ','')
        assert len(c['rows'])==len(p['items'])==len(links[i])
        for r,d in zip(c['rows'],p['items']):
            assert r['amount']==d['백만원'] and r['business']==d['하위사업']
        subtotal=int(re.search(r'([\d,]+)백만원',c['check'])[1].replace(',',''))
        p.update(a=a,b=b,c=c,subtotal=subtotal,links=links[i],hk=[12,14,15,19][i])
    payload=json.dumps(dict(**model,old=old),ensure_ascii=False).replace('<',r'\u003c')
    from cj_company import report
    from cj_trial_view import trial
    return Path('cj_matrix.html').read_text(encoding='utf8').replace('<!--COMPANY-->',report(model['p'])+trial(folder,model['p'])).replace('/*PAYLOAD*/',payload)
