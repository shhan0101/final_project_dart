"""Literal amount search over DART XML text. No heading, unit or layout prefilter."""
from hashlib import sha256
from html import unescape
from table_search50 import SCALES

def tokens(text):
    # Split the amount before any parenthesized percentage or unit annotation.
    text=unescape(text) if '&' in text else text
    text=text.translate(str.maketrans('０１２３４５６７８９，．','0123456789,.'))
    start=None
    for i,ch in enumerate(text+' '):
        if '0'<=ch<='9':
            if start is None:
                start=i
        elif start is not None:
            if ch in ',.' and i+1<len(text) and text[i+1].isdigit():
                continue
            yield text[start:i],ch
            start=None

def needles(target):
    choices={}
    for name,scale in SCALES.items():
        factor=1
        while factor<=scale:
            floor,residual=divmod(target*factor,scale)
            for n in {floor,floor+int(2*residual>=scale)}:
                if n:
                    value=str(n).zfill(len(str(factor)))
                    if factor>1:
                        cut=len(value)-len(str(factor))+1
                        value=(value[:cut]+'.'+value[cut:]).rstrip('0').rstrip('.')
                    choices.setdefault(value,set()).add(name)
            factor*=10
    return choices

def find_tables(xml,target):
    """Preserve full source spans. Keep legacy T numbering, separate nested hits."""
    if not target or target<=0:
        return []
    choices=needles(target)
    hits=[]
    stack=[]
    serial=0
    active=False
    i=0
    while True:
        start=xml.find('<',i)
        if start<0:
            break
        if stack and start>i:
            text=xml[i:start].strip()
            if text:
                for raw,sep in tokens(text):
                    value=raw.replace(',','')
                    if '.' in value:
                        value=value.rstrip('0').rstrip('.')
                    if value in choices and sep not in ('%','％'):
                        stack[-1]['hits'].append(dict(raw=raw,units=sorted(choices[value]),offset=i))
        end=xml.find('>',start+1)
        if end<0:
            break
        i=end+1
        if xml.startswith('<!--',start):
            stop=xml.find('-->',start+4)
            if stop>=0:i=stop+3
            continue
        if xml.startswith('<TABLE',start) and (xml[start+6].isspace() or xml[start+6]=='>'):
            if xml[end-1]=='/':continue
            if not active:
                serial+=1
                active=True
                tid='T'+str(serial)
            else:
                tid='N'+str(start)
            if stack:stack[-1]['nested']=True
            stack.append(dict(table=tid,start=start,hits=[],nested=False))
        elif xml.startswith('</TABLE>',start) and stack:
            active=False
            item=stack.pop()
            if item['hits']:
                item['end']=i
                item['sha']=sha256(xml[item['start']:i].encode()).hexdigest()
                hits.append(item)
    return sorted(hits,key=lambda item:item['start'])

def source(xml,item):
    raw=xml[item['start']:item['end']]
    if sha256(raw.encode()).hexdigest()!=item['sha']:
        raise ValueError('원문 표 해시 불일치')
    return raw
