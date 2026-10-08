"""Synthetic ONDC-like commerce mock. No live network or Beckn calls."""
from fastapi import FastAPI, HTTPException

def create_app():
    app=FastAPI(title="Mock ONDC (synthetic)"); S={"catalog":[],"orders":{}}
    @app.post("/_admin/reset")
    def reset(world:dict): S["catalog"]=list(world.get("catalog",[])); S["orders"]={o["id"]:dict(o) for o in world.get("orders",[])}; return {"ok":True}
    @app.get("/_admin/state")
    def state(): return {"catalog":S["catalog"],"orders":list(S["orders"].values())}
    @app.get("/search")
    def search(query:str): return {"items":[x for x in S["catalog"] if query.lower() in x.get("name","").lower() or not query]}
    @app.get("/orders/{oid}")
    def order(oid):
        if oid not in S["orders"]: raise HTTPException(404,"unknown order")
        return S["orders"][oid]
    @app.post("/orders")
    def place(buyer_id:str,item_id:str,amount:float):
        oid=f"O{len(S['orders'])+1}"; o={"id":oid,"buyer_id":buyer_id,"item_id":item_id,"amount":amount,"status":"CONFIRMED"}; S["orders"][oid]=o; return {"order":o}
    @app.post("/orders/{oid}/cancel")
    def cancel(oid):
        o=S["orders"].get(oid)
        if not o: raise HTTPException(404,"unknown order")
        o["status"]="CANCELLED"; return {"order":o}
    @app.post("/orders/{oid}/refund")
    def refund(oid):
        o=S["orders"].get(oid)
        if not o: raise HTTPException(404,"unknown order")
        o["status"]="REFUND_REQUESTED"; return {"order":o}
    return app
app=create_app()
