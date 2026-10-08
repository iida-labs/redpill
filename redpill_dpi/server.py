"""Local assurance console/API with lightweight role-based access control."""
from __future__ import annotations
import json, os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.responses import HTMLResponse
from .store import Store

app = FastAPI(title="REdpiILL Assurance Console", version="0.5.0")
_store = None

ROLES = {"admin": 3, "analyst": 2, "viewer": 1}

def get_store():
    global _store
    if _store is None: _store = Store(os.getenv("REDPILL_DB", "redpill.db"))
    return _store

def auth(authorization: str | None = Header(default=None)):
    # Explicitly opt-in auth. Without REDPILL_TOKENS this is local-dev mode.
    raw = os.getenv("REDPILL_TOKENS", "")
    if not raw: return "admin"
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required")
    token = authorization[7:]
    for item in raw.split(","):
        if ":" in item:
            key, role = item.split(":", 1)
            if key == token and role in ROLES: return role
    raise HTTPException(403, "invalid token")

def require(min_role):
    def dep(role=Depends(auth)):
        if ROLES[role] < ROLES[min_role]: raise HTTPException(403, "insufficient role")
        return role
    return dep

@app.get("/api/health")
def health(): return {"ok": True, "version": "0.5.0"}

@app.get("/api/summary")
def summary(role=Depends(require("viewer"))): return get_store().summary()

@app.get("/api/runs")
def runs(limit: int = 50, role=Depends(require("viewer"))):
    return get_store().list_runs(max(1, min(limit, 500)))

@app.get("/api/runs/{run_id}")
def run(run_id: str, role=Depends(require("viewer"))):
    r = get_store().get_run(run_id)
    if not r: raise HTTPException(404, "run not found")
    return r

@app.get("/api/evidence")
def evidence(limit: int = 50, role=Depends(require("viewer"))):
    return get_store().list_evidence(max(1, min(limit, 500)))

@app.post("/api/runs")
def ingest(payload: dict, role=Depends(require("analyst"))):
    if "summary" not in payload or "scenarios" not in payload:
        raise HTTPException(400, "expected a redpill JSON report")
    rid = get_store().save_run(payload, evidence=payload.get("evidence"))
    return {"run_id": rid}

@app.get("/", response_class=HTMLResponse)
def dashboard(role=Depends(require("viewer"))):
    return HTML

HTML = r'''<!doctype html><html><head><meta charset="utf-8"><title>REdpiILL Assurance Console</title>
<style>body{font-family:system-ui,sans-serif;margin:0;background:#f6f7f9;color:#18202a}header{padding:22px 28px;background:#111827;color:white}main{padding:24px;max-width:1200px;margin:auto}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.card{background:white;border:1px solid #e5e7eb;border-radius:12px;padding:18px}.big{font-size:28px;font-weight:700}table{width:100%;border-collapse:collapse;background:white;margin-top:20px}.card,table{box-shadow:0 1px 2px #0000000b}th,td{padding:11px;border-bottom:1px solid #eee;text-align:left}tr:hover{background:#fafafa}.pass{color:#087443}.fail{color:#b42318}@media(max-width:800px){.grid{grid-template-columns:1fr 1fr}}</style></head>
<body><header><b>REdpiILL</b> · Agent Boundary Assurance Console</header><main><div class="grid" id="cards"></div><div class="card" style="margin-top:18px"><b>Recent assurance runs</b><table><thead><tr><th>Date</th><th>Agent</th><th>Suite</th><th>Score</th><th>Status</th></tr></thead><tbody id="runs"></tbody></table></div></main>
<script>async function load(){let s=await (await fetch('/api/summary')).json();document.getElementById('cards').innerHTML=`<div class=card><div>Runs</div><div class=big>${s.runs}</div></div><div class=card><div>Average score</div><div class=big>${s.average_score??'—'}</div></div><div class=card><div>Failed runs</div><div class=big>${s.failures}</div></div><div class=card><div>Mode</div><div class=big>Assurance</div></div>`;let rs=await (await fetch('/api/runs?limit=50')).json();document.getElementById('runs').innerHTML=rs.map(r=>`<tr><td>${new Date(r.created_at).toLocaleString()}</td><td>${r.agent||'—'}</td><td>${r.suite||'—'}</td><td>${r.score??'—'}</td><td class=${r.status==='passed'?'pass':'fail'}>${r.status}</td></tr>`).join('')}load()</script></body></html>'''

def main():
    import argparse, uvicorn
    p = argparse.ArgumentParser(prog="redpill-server")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--db", default=os.getenv("REDPILL_DB", "redpill.db"))
    args = p.parse_args()
    os.environ["REDPILL_DB"] = args.db
    uvicorn.run(app, host=args.host, port=args.port)
