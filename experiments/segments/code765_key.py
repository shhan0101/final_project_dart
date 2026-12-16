"""Post-freeze evaluation data only."""
from code765 import *
from etf_key import source
def verify(w):
    manifest=read(w/'manifest.json')
    assert sha(w/'manifest.json')==read(w/'isolation.json')['manifest_sha256']
    assert len(manifest)==read(w/'isolation.json')['universe'] and all(sha(w/'output'/(c+'.json'))==v for c,v in manifest.items())
    return manifest
if __name__=='__main__':
    w=root/sys.argv[1]
    man=verify(w)
    months=(3,6) if 'half' in read(w/'isolation.json') else (3,6,9)
    key={c:source(c,months) for c in man}
    save(w/'fsq.json',key)
    print(len(key),sum(x.get('target')!=None for x in key.values()))
