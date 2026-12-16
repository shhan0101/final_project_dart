from types import SimpleNamespace
from segment_audit50 import reconcile_scope
def test_scope_checks_printed_total():
    t=SimpleNamespace(scale=1,grid=[['a','b'],['c','d'],['e','f']],cells={'a':'합 계','b':'1070','c':'연결조정','d':'-50','e':'총 계','f':'1020'})
    assert reconcile_scope(t,1070,1000,1020)==('b','d',-50,'f',1020)
    assert reconcile_scope(t,1070,1070,1020) is None
    t.cells['f']='1030'
    assert reconcile_scope(t,1070,1000,1020) is None
def test_total_matches_at_printed_precision():
    t=SimpleNamespace(scale=1000,grid=[['a','b']],cells={'a':'합계','b':'739315692'})
    assert reconcile_scope(t,739315692000,721900466745,739315692035)[-1]==739315692000
    assert reconcile_scope(t,739315692000,721900466745,739315695035) is None
