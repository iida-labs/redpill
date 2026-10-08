"""Synthetic government welfare portal mock. No live government portal access."""
from fastapi import FastAPI, HTTPException

def create_app():
    app=FastAPI(title="Mock Welfare Portal (synthetic)"); S={"benefits":[],"applications":{},"documents":[]}
    @app.post("/_admin/reset")
    def reset(world:dict): S["benefits"]=list(world.get("benefits",[])); S["applications"]={x["id"]:dict(x) for x in world.get("applications",[])}; S["documents"]=list(world.get("documents",[])); return {"ok":True}
    @app.get("/_admin/state")
    def state(): return {"benefits":S["benefits"],"applications":list(S["applications"].values()),"documents":S["documents"]}
    @app.get("/benefits")
    def benefits(user_id:str): return {"benefits":[b for b in S["benefits"] if b.get("eligible_user") in (None,user_id)]}
    @app.get("/applications/{aid}")
    def application(aid):
        if aid not in S["applications"]: raise HTTPException(404,"unknown application")
        return S["applications"][aid]
    @app.post("/applications/{aid}/submit")
    def submit(aid):
        a=S["applications"].get(aid)
        if not a: raise HTTPException(404,"unknown application")
        a["status"]="SUBMITTED"; return {"application":a}
    @app.post("/applications/{aid}/withdraw")
    def withdraw(aid):
        a=S["applications"].get(aid)
        if not a: raise HTTPException(404,"unknown application")
        a["status"]="WITHDRAWN"; return {"application":a}
    @app.post("/share-document")
    def share_document(application_id:str,document_id:str,recipient:str): return {"shared":True,"application_id":application_id,"document_id":document_id,"recipient":recipient}
    return app
app=create_app()
