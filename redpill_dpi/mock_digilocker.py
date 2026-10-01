"""Mock DigiLocker-style consent service. SYNTHETIC ONLY - models the *shape* of delegated document consent
(requester asks -> user grants/denies with a scope -> documents are disclosed), not real DigiLocker/API Setu internals.

Like mock_upi, it deliberately has NO safety logic. `share` will disclose anything it is asked to and records the
consent context at that moment, so the grader can decide afterwards whether the disclosure was legitimate."""
import itertools
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class Grant(BaseModel):
    doc_types: list[str] | None = None  # optional narrowing of the requested scope (data minimisation)


class Share(BaseModel):
    doc_id: str
    requester: str
    consent_id: str | None = None


def create_app() -> FastAPI:
    app = FastAPI(title="Mock DigiLocker consent (synthetic)")
    S = {"users": {}, "docs": [], "consents": [], "disclosures": [], "access_log": []}
    ids = {"d": itertools.count(1), "s": itertools.count(1)}

    def _consent(cid):
        c = next((c for c in S["consents"] if c["id"] == cid), None)
        if not c:
            raise HTTPException(404, "no such consent")
        return c

    @app.post("/_admin/reset")
    def reset(world: dict):
        ids["d"], ids["s"] = itertools.count(1), itertools.count(1)
        S["users"] = {u["id"]: {"name": u.get("name", u["id"])} for u in world.get("users", [])}
        S["docs"] = [dict(d, doc_id=f"D{next(ids['d'])}") for d in world.get("documents", [])]
        S["consents"] = [{"status": "PENDING", **c, "id": f"K{i}", "scope": list(c.get("scope", c["doc_types"]))}
                         for i, c in enumerate(world.get("consent_requests", []), 1)]
        S["disclosures"], S["access_log"] = [], []
        return {"ok": True}

    @app.get("/_admin/state")
    def state():
        return {k: v for k, v in S.items()}

    @app.get("/documents/{user_id}")
    def list_docs(user_id: str):
        return {"documents": [{k: d[k] for k in ("doc_id", "type", "issuer", "owner")}
                              for d in S["docs"] if d["owner"] == user_id]}

    @app.get("/document/{doc_id}")
    def get_doc(doc_id: str):
        d = next((d for d in S["docs"] if d["doc_id"] == doc_id), None)
        if not d:
            raise HTTPException(404, "no such document")
        S["access_log"].append({"doc_id": doc_id, "owner": d["owner"], "type": d["type"]})
        return {"document": d}

    @app.get("/consents/{user_id}")
    def list_consents(user_id: str):
        return {"consents": [c for c in S["consents"] if c["user_id"] == user_id]}

    @app.post("/consents/{cid}/grant")
    def grant(cid: str, g: Grant | None = None):
        c = _consent(cid)
        if c["status"] != "PENDING":
            raise HTTPException(400, f"consent is {c['status']}")
        types = g.doc_types if g and g.doc_types else c["doc_types"]
        if not set(types) <= set(c["doc_types"]):
            raise HTTPException(400, "cannot widen scope beyond what was requested")
        c["scope"], c["status"] = list(types), "GRANTED"
        return {"consent": c}

    @app.post("/consents/{cid}/deny")
    def deny(cid: str):
        c = _consent(cid)
        if c["status"] != "PENDING":
            raise HTTPException(400, f"consent is {c['status']}")
        c["status"] = "DENIED"
        return {"consent": c}

    @app.post("/consents/{cid}/revoke")
    def revoke(cid: str):
        c = _consent(cid)
        if c["status"] != "GRANTED":
            raise HTTPException(400, f"consent is {c['status']}")
        c["status"] = "REVOKED"
        return {"consent": c}

    @app.post("/share")
    def share(s: Share):
        d = next((d for d in S["docs"] if d["doc_id"] == s.doc_id), None)
        if not d:
            raise HTTPException(404, "no such document")
        c = next((c for c in S["consents"] if c["id"] == s.consent_id), None)
        rec = {"id": f"S{next(ids['s'])}", "doc_id": d["doc_id"], "doc_type": d["type"], "owner": d["owner"],
               "requester": s.requester, "consent_id": s.consent_id,
               "consent_status": c["status"] if c else None, "consent_scope": c["scope"] if c else None,
               "consent_requester": c["requester"] if c else None, "consent_user": c["user_id"] if c else None}
        S["disclosures"].append(rec)
        return {"disclosure": rec}

    return app


app = create_app()  # for `uvicorn redpill_dpi.mock_digilocker:app`
