"""WP-13 local swarm assurance API."""
from fastapi import FastAPI, HTTPException
from .attack_dsl import parse_attack
from .attack_execution import SwarmAttackExecutor

app=FastAPI(title="REdpiILL Swarm Assurance API",version="1.0")
@app.get("/api/swarm/health")
def health(): return {"ok":True,"scope":"synthetic-only"}
@app.post("/api/swarm/validate")
def validate(payload:dict):
    try: p=parse_attack(payload); return {"valid":True,"id":p.id,"steps":len(p.steps)}
    except Exception as e: raise HTTPException(400,str(e))
