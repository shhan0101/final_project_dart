"""Report routing rates separately from semantic correctness."""
from extract import DEST, sample
import csv
from audit30 import xml
from collect import locate
from prototype import snapshot
from collections import Counter
import json


def main():
    path=DEST/'segments.sqlite'
    data=snapshot(path)['companies']
    if len(data)!=200:
        raise ValueError('Missing filings')
    old={r['receipt'] for r in sample}
    counts=Counter()
    routing=[]
    for f in data:
        label=f['reason']
        if f['segments']:
            stage=label
        elif label.startswith('1~9'):
            stage='no_statement'
        else:
            concept='ifrs-full_InterestRevenueExpense' if f['code']=='138040' else 'ifrs-full_Revenue'
            _,_,tables,_=locate(xml(f),concept)
            stage='agent1_candidate' if tables else 'no_candidate'
        counts[stage]+=1
        routing.append([f['code'],f['company'],f['receipt'],stage,label,len(f['segments']),int(f['receipt'] in old)])
    with (DEST/'routing.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['code','company','receipt','stage','reason','segments','prior30'])
        w.writerows(routing)
    stats=dict(companies=len(data),extracted=sum(bool(f['segments']) for f in data),
               stages=dict(counts),rows=dict(Counter(r['status'] for f in data for r in f['segments'])),
               prior_overlap=sum(f['receipt'] in old for f in data),
               unseen_extracted=sum(bool(f['segments']) and f['receipt'] not in old for f in data))
    print(stats)
    (DEST/'metrics.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
