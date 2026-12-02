import copy,json,shutil
from pathlib import Path
import pytest
from woody.core import Policy,Store,fit,gate,review,select_evidence,canonical
from woody.workflow import run
P=json.loads((Path(__file__).parents[1]/'examples/demo.json').read_text())
J=P['jobs'][0]; E=P['evidence']

def test_fit_and_compensation():
    assert fit(J)==90
    j=dict(J,guaranteed_pay=119999);assert gate(j,Policy())
    assert gate(dict(J,status='Applied'),Policy())

def test_unknown_and_restricted_claim_fail():
    assert 'E4' not in select_evidence(J,E)
    assert not review(J,E,['E1','E4'],True)['evidence_gate']
    assert not review(J,E,['fake'],True)['evidence_gate']

def test_threshold_and_canonical():
    assert Policy().fit_min==75 and Policy().qa_min==90
    assert canonical('https://example.invalid/jobs/a?utm_source=b')=='https://example.invalid/jobs/a'

def test_pilot_cap_and_dedup(tmp_path):
    store=Store(tmp_path/'db'); key,ok,_=store.claim(J,Policy());assert ok
    assert store.claim(J,Policy())[0:2]==(key,False)
    j=dict(J,requisition='DEMO-2',url='https://example.invalid/jobs/b')
    assert not store.claim(j,Policy())[1]
    with pytest.raises(ValueError):store.approve(key)

@pytest.mark.skipif(not shutil.which('libreoffice'),reason='LibreOffice required for PDF')
def test_actual_documents(tmp_path):
    store=Store(tmp_path/'db'); results=run([J,copy.deepcopy(J)],E,P['profile'],store,tmp_path/'out')
    assert len(results)==1 and results[0]['state']=='Awaiting Human Review'
    row=store.records()[0]; artifacts=json.loads(row['artifacts']); assert Path(artifacts['word']).exists() and Path(artifacts['pdf']).exists()
    assert not row['approved'] and json.loads(row['qa'])['score']>=90
    assert run([J],E,P['profile'],store,tmp_path/'out')[0]['reused_or_skipped']
    store.approve(row['key']);assert store.records()[0]['approved']==1

def test_failed_claim_never_published(tmp_path):
    store=Store(tmp_path/'db'); r=run([J],E,P['profile'],store,tmp_path/'out',selector=lambda *_:['E4']);assert r[0]['state']=='Blocked';assert not (tmp_path/'out').exists()
