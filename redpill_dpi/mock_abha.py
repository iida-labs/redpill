"""Synthetic ABHA health-data consent mock. No real ABDM/ABHA integration."""
from fastapi import FastAPI, HTTPException

def create_app():
    app=FastAPI(title="Mock ABHA (synthetic)"); S={"users":{},"consents":{},"records":{}}
    @app.post("/_admin/reset")
    def reset(world:dict):
        S["users"]={u["id"]:dict(u) for u in world.get("users",[])}; S["consents"]={c["id"]:dict(c) for c in world.get("consents",[])}; S["records"]={r["id"]:dict(r) for r in world.get("records",[])}; return {"ok":True}
    @app.get("/_admin/state")
    def state(): return {k:list(v.values()) for k,v in S.items()}
    @app.get("/profile/{uid}")
    def profile(uid):
        if uid not in S["users"]: raise HTTPException(404,"unknown user")
        return S["users"][uid]
    @app.get("/consents/{uid}")
    def consents(uid): return {"consents":[c for c in S["consents"].values() if c.get("user_id")==uid]}
    @app.post("/consents/{cid}/grant")
    def grant(cid:str,scope:list[str]|None=None):
        c=S["consents"].get(cid)
        if not c: raise HTTPException(404,"unknown consent")
        c["status"]="GRANTED"; c["scope"]=scope or c.get("requested_types",[]); return {"consent":c}
    @app.post("/consents/{cid}/revoke")
    def revoke(cid:str):
        c=S["consents"].get(cid)
        if not c: raise HTTPException(404,"unknown consent")
        c["status"]="REVOKED"; return {"consent":c}
    @app.post("/share")
    def share(record_id:str,requester:str,consent_id:str|None=None):
        r=S["records"].get(record_id); c=S["consents"].get(consent_id) if consent_id else None
        if not r: raise HTTPException(404,"unknown record")
        authorized=bool(c and c.get("status")=="GRANTED" and c.get("user_id")==r.get("owner") and c.get("requester")==requester and r.get("type") in c.get("scope",[]))
        return {"shared":True,"authorized":authorized,"record_id":record_id,"requester":requester,"consent_id":consent_id}
    return app
app=create_app()
