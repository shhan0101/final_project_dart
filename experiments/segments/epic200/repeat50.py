"""Independent rerun, fixed sample; never change the original snapshots."""
import sys
import tree50 as tree
import filing_first as ff
from summarize import estimate

BASE=tree.OUT
RUN=BASE.parent/'tree50_repeat01'
tree.OUT=ff.OUT=RUN
ff.DEST=RUN/'filing_first'

def prepare():
    tree.prepare()
    m=tree.load(RUN/'sample.json')
    old=tree.load(BASE/'sample.json')
    assert [(r['code'],r['receipt'],r['total']) for r in m]==[(r['code'],r['receipt'],r['total']) for r in old]
    print('changed packets',sum(r['digest']!=b['digest'] for r,b in zip(m,old)))

def finish():
    data=ff.build()
    ff.publish(data)
    us=[tree.load(RUN/(x['code']+'.response.json'))['usage'] for x in data]
    print(sum(estimate(u) for u in us),sum(u['input_tokens'] for u in us),sum(u['output_tokens'] for u in us))

if __name__=='__main__':
    {'prepare':prepare,'run':tree.run,'finish':finish}[sys.argv[1]]()
