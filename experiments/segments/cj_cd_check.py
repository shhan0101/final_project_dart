"""Offline D: scan every table using only C response rows with amounts as seeds."""
from cj_cd import *
from all_amounts import scan
from collections import Counter
import shutil
def parse(i):
    v=read(dest/f'c{i}.json')
    assert v['status']=='completed'
    return json.loads(v['text'].strip().strip(chr(96)).removeprefix('json'))
def run():
    a=read(w/'output'/(code+'.json'))
    seeds=[]
    for i in range(4):
        for x in parse(i)['rows']:
            if x['amount'] is not None:
                seeds.append(dict(index=i,parent=x['business'],amount=x['amount']*1000000,unit='백만원',refs=[x['table']]))
    folder=dest/'d';(folder/'output').mkdir(exist_ok=True,parents=True)
    (folder/'anchor/full').mkdir(exist_ok=True,parents=True)
    save(folder/'output'/(code+'.json'),{k:a[k]for k in ['receipt','sha','statement']})
    counts=scan((folder,code,seeds,a['receipt']))
    hits=read(folder/'anchor/full'/(code+'.json'))
    matches=[]
    for t,b in hits.items():
        for j,axis,ks,total in b['matches']:
            if axis!='cell':matches.append(dict(seed=seeds[j]['parent'],tid=t,axis=axis,section=b['section'],cells=ks,total=total))
    print(counts,len(seeds),len(matches),Counter(m['tid'] for m in matches))
    save(folder/'ranges.json',matches)
    save(folder/'seeds.json',seeds)
if __name__=='__main__':run()
