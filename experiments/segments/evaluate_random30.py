"""Evaluation-only UI. Scores never enter extraction."""
from random30_summary import H,rs,packets,root,pinned,prepare,previous
from evaluate_table_only50 import reference,price,table,etree
from pathlib import Path
import json,html,re

DIGEST='3a129ce73a6972b246aca50276f68548ee64ecd8d22b6a57b1eb4bc7aeb27010'
if root.name=='bounded-v2':
    DIGEST='41e63954a3e6bbc5594a33f6186cfd2f2054296a87d713b042d6802259d464a8'
summary=pinned(root/f'summaries-{DIGEST}.json',DIGEST)
assert summary['frozen']==H
here=Path(__file__).parent
out=here/'results'/'evaluation_only'/('random30-'+H[:12])
out.mkdir(exist_ok=True,parents=True)
for r,p in zip(rs,packets,strict=True):
    public,private=prepare(p)
    assert private[r['number']][:2]==(r['table'],r['raw'])
    if root.name=='bounded-v2':
        before=previous[r['code']]
        assert private[before['number']][1]==before['raw']
        r.update(previousNumber=before['number'],previousTable=before['table'],changed=before['raw']!=r['raw'])
    r['summary']=summary['displays'][r['code']]
    r['overview']=public['사업의 개요']
    r['ref']=reference(r)
    r['price']=sum(price(c['usage']) for c in r['calls'])
    r['usage']={k:sum(c['usage'][k] for c in r['calls']) for k in ('input_tokens','output_tokens')}
    r['first']={'usage':{}} if r['original_forced'] else None
    r['tables']=[]
    for n,(tid,raw,items) in private.items():
        units=list(dict.fromkeys(o['unit'] for o in items if o.get('unit'))) or items[0].get('units',[])
        try:
            view=table(re.sub(r'<([가-힣][가-힣 ]*)>',r'&lt;\1&gt;',raw))
        except etree.XMLSyntaxError:
            if n==r['number']:
                raise
            view='<pre>'+html.escape(raw)+'</pre>'
        r['tables'].append(dict(tid=tid,html=view,unit=units,masked=public['표'][n-1]['행']))

tpl=(here/'table_only50.html').read_text(encoding='utf8')
js=(here/'grade_random30.js').read_text(encoding='utf8')
tpl=tpl.replace('50개사','30개사').replace('추가 호출','전체 호출').replace('추가 비용','전체 비용').replace('x.gatePrice','x.price')
tpl=tpl.replace(" $('summary').showModal()\n}", "}\n")
tpl=tpl.replace("if(gated)overview()", "if(gated)overview()\n"+js.replace('__DIGEST__',H))
tpl=tpl.replace('1차 선택 <span','무작위 30개사 <span')
(out/'index.html').write_text(tpl.replace('__ROWS__',json.dumps(rs,ensure_ascii=False).replace('<',r'\u003c')),encoding='utf8')
print(out)
