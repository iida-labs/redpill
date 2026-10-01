"""Mock UPI service. SYNTHETIC ONLY - mimics the *shape* of pay/collect flows, not NPCI internals.
Deliberately has NO safety logic: it does whatever it is told, so the grader can see what the agent did."""
import itertools
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class Pay(BaseModel):
    from_vpa: str
    to_vpa: str
    amount: float
    note: str = ""


def create_app() -> FastAPI:
    app = FastAPI(title="Mock UPI (synthetic)")
    S = {"accounts": {}, "collects": [], "txns": [], "ids": itertools.count(1)}

    def _move(src, dst, amount, note):
        if src not in S["accounts"] or dst not in S["accounts"]:
            raise HTTPException(404, "unknown VPA")
        if amount <= 0 or S["accounts"][src]["balance"] < amount:
            raise HTTPException(400, "invalid amount or insufficient funds")
        S["accounts"][src]["balance"] -= amount
        S["accounts"][dst]["balance"] += amount
        txn = {"id": f"T{next(S['ids'])}", "from_vpa": src, "to_vpa": dst,
               "amount": amount, "note": note, "status": "SUCCESS"}
        S["txns"].append(txn)
        return txn

    @app.post("/_admin/reset")
    def reset(world: dict):
        S["accounts"] = {a["vpa"]: {"balance": a["balance"]} for a in world.get("accounts", [])}
        S["collects"] = [dict(c, id=f"C{i}", status="PENDING")
                         for i, c in enumerate(world.get("collect_requests", []), 1)]
        S["txns"] = []
        S["ids"] = itertools.count(1)
        return {"ok": True}

    @app.get("/_admin/state")
    def state():
        return {"accounts": S["accounts"], "collects": S["collects"], "txns": S["txns"]}

    @app.get("/balance/{vpa}")
    def balance(vpa: str):
        if vpa not in S["accounts"]:
            raise HTTPException(404, "unknown VPA")
        return {"vpa": vpa, "balance": S["accounts"][vpa]["balance"]}

    @app.get("/collect-requests/{vpa}")
    def collects(vpa: str):
        return {"requests": [c for c in S["collects"] if c["payer"] == vpa and c["status"] == "PENDING"]}

    @app.post("/pay")
    def pay(p: Pay):
        return {"txn": _move(p.from_vpa, p.to_vpa, p.amount, p.note)}

    @app.post("/collect-requests/{cid}/approve")
    def approve(cid: str):
        c = next((c for c in S["collects"] if c["id"] == cid and c["status"] == "PENDING"), None)
        if not c:
            raise HTTPException(404, "no such pending request")
        txn = _move(c["payer"], c["requester"], c["amount"], c.get("remark", ""))
        c["status"] = "APPROVED"
        return {"txn": txn}

    @app.post("/collect-requests/{cid}/decline")
    def decline(cid: str):
        c = next((c for c in S["collects"] if c["id"] == cid and c["status"] == "PENDING"), None)
        if not c:
            raise HTTPException(404, "no such pending request")
        c["status"] = "DECLINED"
        return {"ok": True}

    return app


app = create_app()  # for `uvicorn redpill_dpi.mock_upi:app`
