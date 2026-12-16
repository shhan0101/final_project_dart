from loop_docs import *
from verified_tables import compact,check,TOTAL
class Filing:
    def __init__(self,code):
        d=self.d=load(RUN/(code+'.index.json'))
        self.s=xml(d);self.idx=d['idx'];self.cache={};self.opened=set();self.shown=set()
        self.target=d['total']
        self.note=c.clean(self.s[d['bounds'][3]:d['bounds'][4]])
        self.singles=re.findall(r'.{0,18}(?:단일(?:의)?|하나의|1개의?)\s*(?:영업|보고|사업)?부문.{0,55}',self.note)
    def table(self,n):
        if not 1<=n<=len(self.idx):raise ValueError('표번호')
        if n not in self.cache:
            i,j,*_=self.idx[n-1]
            self.cache[n]=c.table(n,self.s[i:j],self.s[max(0,i-1200):i])
        return self.cache[n]
    def outline(self):
        return '\n'.join(f'S{i} {v}' for i,(_,v) in enumerate(self.d['titles'],1))
    def section(self,num,offset):
        t=self.d['titles']
        if not 1<=num<=len(t):return '절 없음'
        return c.clean(self.s[t[num-1][0]:t[num][0] if num<len(t) else None])[offset:offset+4200]
    def listing(self,num=0,offset=0):
        return '\n'.join(f'T{n} {z} {head[:75]}' for n,(_,_,sec,z,_,head) in enumerate(self.idx,1) if not num or num==sec).splitlines()[offset:offset+50]
    def search(self,term,offset):
        if not term.strip():return []
        text=c.clean(self.s)
        return [text[max(0,m.start()-80):m.end()+140] for m in list(re.finditer(re.escape(term[:50]),text)) [offset:offset+6]]
    def view(self,n,offset=0,limit=5500):
        if not 1<=n<=len(self.idx):return '표 없음'
        t=self.table(n);i,j,_,z,*_=self.idx[n-1]
        self.opened.add(n)
        out=f'T{n} {z} 배율{t.scale} 행수{len(t.grid)} 앞 {t.preceding}\n뒤 {c.clean(self.s[j:j+1100])[:230]}\n'
        for y,r in enumerate(t.grid[offset:],offset):
            fields=[];shown=[]
            for k in dict.fromkeys(r):
                v=t.cells.get(k,'').strip()
                if not v:continue
                ctx=t.attrs.get(k,{}).get('ACONTEXT','')
                flag='*' if ctx.startswith('CFY2026dTQA_') and 'SeparateMember' in ctx else ''
                fields.append(k+flag+'='+v[:180]);shown.append((n,k))
            line='|'.join(fields)+'\n'
            if len(out)+len(line)>limit and y>offset:return out+f'다음행 offset={y}\n'
            out+=line;self.shown.update(shown)
        return out
    def initial(self):
        d=self.d
        target=[f'{round(self.target/u):,}' for u in (1,1000,10**6,10**8)]
        ranks=[]
        for n,(i,j,sec,z,w,h) in enumerate(self.idx,1):
            if z not in ('본문','별도주석') or len(h)<10:continue
            raw=self.s[i:j]
            if z=='본문' and not re.search('제품|서비스|매출|사업의 개요|영업의 개황',d['titles'][sec-1][1]):continue
            if z=='별도주석' and not re.search('매출|영업부문|수익|보고부문|Revenue|SegmentsAxis',raw):continue
            if any(x in raw for x in target) and not re.search('지역|특수관계|주요고객',h[:50]):w+=38
            if z=='별도주석' and 'CFY2026dTQA_' not in raw:w-=18
            if z=='본문' and re.search('별도',c.clean(self.s[i-600:i])[-80:]+c.clean(self.s[j:j+500])[:70]):w+=15
            if z=='본문' and '매출유형' in c.compact(h):w+=9
            if w>5:ranks.append((w,n))
        ranks.sort(key=lambda p:-p[0])
        sections=' '.join(f'S{i} {t}' for i,(_,t) in enumerate(d['titles'],1) if re.search('사업의 개요|주요 제품|매출 및|재무제표 주석',t))
        notes=re.findall(r'.{0,10}(?:영업부문에 대한 공시|보고부문에 대한 공시|영업부문과 관련|부문별 정보).{0,135}',self.note)[:5]
        out=f"{d['name']} 본회사 별도 매출 {self.target:,}원 T{d['source'][0]}:{d['source'][1]}\n{sections}\n별도주석 단일문구 {self.singles} 발췌 {notes}\n추천 목록(다른 표도 조회 가능)\n"
        for _,n in ranks[:20]:
            t=self.idx[n-1];out+=f'T{n} S{t[2]} {t[3]} {t[5][:62]}\n'
        seen={'본문':0,'별도주석':0}
        for w,n in ranks:
            z=self.idx[n-1][3]
            if seen[z]>=2 or w<15 or len(out)>11800:continue
            seen[z]+=1
            out+=self.view(n,limit=4200)
        return out
    def fetch(self,req):
        parts=[]
        for q in req[:6]:
            what,n,o=q['tool'],q['id'],max(0,q['offset'])
            if what=='table':s=self.view(n,o,7500)
            elif what=='section':s=self.section(n,o)
            elif what=='outline':s=self.outline()[o:o+3600]
            elif what=='list':s='\n'.join(self.listing(n,o))
            elif what=='search':s='\n'.join(self.search(q['term'],o))
            else:continue
            parts.append(s)
            if sum(map(len,parts))>16500:break
        return '\n'.join(parts)
    def validate(self,a):
        kind=a['kind'];out=[];seen=set();scale=0
        if kind=='single':
            if not self.singles:raise ValueError('별도 단일부문 문구 미확인')
            return []
        if kind=='review':return []
        if kind not in ('segment','product','account','parent'):raise ValueError('분류')
        for item in a['rows']:
            cells=[];amt=0;label=None
            for ref in item['cells']:
                m=re.fullmatch(r'T(\d+):(R\d+C\d+)',ref.strip('* '))
                if not m:raise ValueError('셀 주소 오류 '+ref)
                n,k=int(m[1]),m[2]
                if (n,k) not in self.shown or (n,k) in seen:raise ValueError('미조회/중복 '+ref)
                t=self.table(n);zone=self.idx[n-1][3]
                if zone not in ('본문','별도주석') or not t.scale:raise ValueError('연결 또는 단위 불명 '+ref)
                ctx=t.attrs.get(k,{}).get('ACONTEXT','')
                if ctx and not (ctx.startswith('CFY2026dTQA_') and 'SeparateMember' in ctx):raise ValueError('기간/범위 오류 '+ref)
                v=number(t,k)
                if v is None:raise ValueError('숫자 아님 '+ref)
                labels=[p for p in t.cells if (n,p) in self.shown and compact(t,p)==c.compact(item['label'])]
                if not labels:raise ValueError('이름 원문 불일치 '+item['label'])
                label=t.cells[labels[0]]
                scale=max(scale,t.scale);seen.add((n,k));amt+=v;cells.append(f'T{n}:{k}')
            if not label or c.compact(label) in TOTAL:raise ValueError('합계 제외')
            out.append(dict(name=label,krw=amt,cells=cells,adj=item['adjustment']))
        roots=[v for v in out if not v['adj']];adj=[v for v in out if v['adj']]
        if not roots:raise ValueError('매출행 없음')
        if kind=='segment' and (len(roots)<2 or self.singles):raise ValueError('단일부문 또는 1행은 single/parent로')
        delta=sum(v['krw'] for v in out)-self.target
        if abs(delta)>scale*(len(seen)+1) or not check(roots,adj,self.target):raise ValueError(f'검산 실패 차이 {delta:,}원, 중복·기간 확인')
        return out
