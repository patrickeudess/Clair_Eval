import pytest
from scripts.calculer_sus import calculate

def test_sus_extremes():
    good={f'item{i}':5 if i%2 else 1 for i in range(1,11)}
    bad={f'item{i}':1 if i%2 else 5 for i in range(1,11)}
    r=calculate([good,bad])
    assert r['scores']==[100,0] and r['mediane']==50 and r['ecart_interquartile']==50
    with pytest.raises(ValueError): calculate([])
    with pytest.raises(ValueError): calculate([good|{'item1':6}])
