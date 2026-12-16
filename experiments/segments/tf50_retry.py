from tf50_split import *
reviews={'035420':['T123','T565'],'036580':['T353','T40','T60'],'055490':['T28','T40','T252','T447'],'011930':['T9','T17','T72','T206'],'093370':['T34','T62'],'100090':['T30','T38','T509']}
def retry(c):
    ns=primary(c);ts=index(dict(code=c))['tables']
    prev=read(base/(c+'_2.json'))['answer']
    data=dict(company=U[c]['name'],previous=prev.get('items',prev.get('parents')),parents=[dict(id=x['id'],tags=x['tags'],**ns[x['id']]) for x in targets(c)],tables={})
    for k in reviews[c]:
        t=ts[k];data['tables'][k]=[t.unit,t.pre[-240:],t.grid,t.post[:200]]
    z=call(c,43,prompt2+"""
이전 누락 재검토. 상위 합계만 반복하지 말 것. 반드시 items 배열. 별도표는 연결과 범위가 다르므로 제외 사유만. 품목 소계 우선. 기타 행은 태그 30. 분리 불가능하면 parts=[] 및 why에 사유. 부분 범위는 추정에만 사용.""",data)
    save(base/(c+'_3.json'),z)
if __name__=='__main__':
    from tf50_graph import main
    main()
