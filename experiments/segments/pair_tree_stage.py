from pair_tree import *
def start(c):
    s=resume(c);s.update(context(s));print(c,s['context']['leaves'].keys());decide(s)
with cf.ThreadPoolExecutor(2) as pool:list(pool.map(start,pair))
