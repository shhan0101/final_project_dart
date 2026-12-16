from pair_tree import *
s=resume(pair[1])
for f in (context,decide,audit,mixed_search):s.update(f(s))
print(s['deep']['review'])
