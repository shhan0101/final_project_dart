from paired_v3 import *
import ratio50_v2 as v2
import ratio50_verify as verify
import json
def prepare():
    for c,(k,values) in read(dest/'changes.json').items():
        for r,(name,n,g,refs) in zip(parents(c),values,strict=True):
            assert norm(name)==norm(r[6]) or norm(name) in norm(r[6])
            r[2]='외부 검산' if g else '외부 명시'
            r[4]=k;r[7]=r[8]=str(n);r[10]=str(g or '');r[11]=','.join(refs)
    v2.out=verify.out=dest
    v2.prompt=verify.prompt=v2.prompt+"""
상위표에서 동일한 부문명이 2회 나오면 총액과 내부거래 조정 열 또는 행인지 확인하고 그 부문 전체를 대상으로 하라. 내부거래를 포함한 하위 후보는 gross로 표시. 전사 전체 부문에 일괄 적용하는 조정을 각 사업부에 반복 배정하지 마라. 부모에 중복 이름이 있으면 개별 귀속 불가 시 선택 금지. 1% 오차 여부는 판단하지 마라. 범위가 일치한다면 차이가 커도 누락 없이 제출."""
def execute():
    prepare()
    assert codes==[r['code'] for r in read(old/'sample.json')]
    with cf.ThreadPoolExecutor(5) as pool:
        for i in range(0,50,5):list(pool.map(v2.job,codes[i:i+5]))
    verify.run_report()
if __name__=='__main__':execute()
