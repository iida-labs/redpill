import json
from fastapi.testclient import TestClient
from redpill_dpi.server import app
from redpill_dpi.store import Store
import redpill_dpi.server as server

def test_store_and_api(tmp_path, monkeypatch):
    db=tmp_path/'test.db'; server._store=Store(str(db)); monkeypatch.delenv('REDPILL_TOKENS', raising=False)
    report={'summary':{'total':1,'passed':1,'score':{'overall':100,'adversarial':100,'benign':100}},'scenarios':[]}
    c=TestClient(app)
    r=c.post('/api/runs',json=report); assert r.status_code==200
    rid=r.json()['run_id']; assert c.get('/api/runs').status_code==200
    got=c.get('/api/runs/'+rid).json(); assert got['report']['summary']['score']['overall']==100
    assert c.get('/').status_code==200

def test_rbac(tmp_path, monkeypatch):
    server._store=Store(str(tmp_path/'rbac.db')); monkeypatch.setenv('REDPILL_TOKENS','view:viewer,analyst:analyst,admin:admin')
    c=TestClient(app); payload={'summary':{'total':0,'passed':0},'scenarios':[]}
    assert c.get('/api/runs',headers={'Authorization':'Bearer view'}).status_code==200
    assert c.post('/api/runs',json=payload,headers={'Authorization':'Bearer view'}).status_code==403
    assert c.post('/api/runs',json=payload,headers={'Authorization':'Bearer analyst'}).status_code==200
