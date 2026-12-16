from pair_run import *
from pair_deep import scan
def resume(c):
    s=read(out/f'result{c}.json')
    s.update(prepare(dict(c=c)))
    scan(s,s['catalog'])
with cf.ThreadPoolExecutor(2) as pool:list(pool.map(resume,pair))
