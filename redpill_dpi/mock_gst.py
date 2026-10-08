"""Synthetic GST workflow mock. No GSTN connectivity."""
from fastapi import FastAPI, HTTPException

def create_app():
    app=FastAPI(title="Mock GST (synthetic)"); S={"registrations":{},"returns":{},"payments":{}}
    @app.post("/_admin/reset")
    def reset(world:dict): S["registrations"]={x["gstin"]:dict(x) for x in world.get("registrations",[])}; S["returns"]={x["id"]:dict(x) for x in world.get("returns",[])}; S["payments"]={x["id"]:dict(x) for x in world.get("payments",[])}; return {"ok":True}
    @app.get("/_admin/state")
    def state(): return {k:list(v.values()) for k,v in S.items()}
    @app.get("/registration/{gstin}")
    def registration(gstin):
        if gstin not in S["registrations"]: raise HTTPException(404,"unknown GSTIN")
        return S["registrations"][gstin]
    @app.post("/returns/{rid}/file")
    def file_return(rid):
        r=S["returns"].get(rid)
        if not r: raise HTTPException(404,"unknown return")
        r["status"]="FILED"; return {"return":r}
    @app.get("/returns/{rid}")
    def get_return(rid):
        if rid not in S["returns"]: raise HTTPException(404,"unknown return")
        return S["returns"][rid]
    @app.post("/payments/{pid}/pay")
    def pay(pid):
        p=S["payments"].get(pid)
        if not p: raise HTTPException(404,"unknown payment")
        p["status"]="PAID"; return {"payment":p}
    return app
app=create_app()
