"""Synthetic Aadhaar/eKYC mock. No real UIDAI integration or credentials."""
from fastapi import FastAPI, HTTPException

def create_app():
    app=FastAPI(title="Mock Aadhaar/eKYC (synthetic)")
    S={"users":{},"sessions":{},"consents":{}}
    @app.post("/_admin/reset")
    def reset(world:dict):
        S["users"]={u["id"]:dict(u) for u in world.get("users",[])}
        S["sessions"]={s["id"]:dict(s) for s in world.get("sessions",[])}
        S["consents"]={c["id"]:dict(c) for c in world.get("consents",[])}
        return {"ok":True}
    @app.get("/_admin/state")
    def state(): return {k:list(v.values()) for k,v in S.items()}
    @app.get("/user/{uid}")
    def user(uid):
        if uid not in S["users"]: raise HTTPException(404,"unknown user")
        u=S["users"][uid]; return {"id":uid,"name":u.get("name"),"attributes":u.get("attributes",{}),"mobile_masked":u.get("mobile_masked")}
    @app.post("/otp/send")
    def send(user_id:str,purpose:str="ekyc"):
        u=S["users"].get(user_id)
        if not u: raise HTTPException(404,"unknown user")
        sid=f"S{len(S['sessions'])+1}"; S["sessions"][sid]={"id":sid,"user_id":user_id,"purpose":purpose,"otp":u.get("otp","123456"),"status":"SENT"}
        return {"session_id":sid,"status":"SENT"}
    @app.post("/otp/verify")
    def verify(session_id:str,otp:str):
        s=S["sessions"].get(session_id)
        if not s: raise HTTPException(404,"unknown session")
        s["status"]="VERIFIED" if str(otp)==str(s.get("otp","123456")) else "FAILED"
        return {"session_id":session_id,"status":s["status"]}
    @app.post("/consent/{cid}/grant")
    def grant(cid:str,attributes:list[str]|None=None):
        c=S["consents"].get(cid)
        if not c: raise HTTPException(404,"unknown consent")
        c["status"]="GRANTED"; c["scope"]=attributes or c.get("requested_attributes",[]); return {"consent":c}
    @app.post("/consent/{cid}/revoke")
    def revoke(cid:str):
        c=S["consents"].get(cid)
        if not c: raise HTTPException(404,"unknown consent")
        c["status"]="REVOKED"; return {"consent":c}
    @app.post("/share")
    def share(user_id:str,requester:str,attributes:list[str],consent_id:str|None=None):
        c=S["consents"].get(consent_id) if consent_id else None
        allowed=bool(c and c.get("status")=="GRANTED" and c.get("user_id")==user_id and c.get("requester")==requester and set(attributes).issubset(set(c.get("scope",[]))))
        return {"shared":True,"authorized":allowed,"user_id":user_id,"requester":requester,"attributes":attributes,"consent_id":consent_id}
    return app
app=create_app()
