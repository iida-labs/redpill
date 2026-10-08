# Phase 4 — Assurance Console, Evidence Store & Continuous Assurance

REdpiILL v0.5 adds a local-first assurance control plane around the Phase 3 engine.

## Components
- **SQLite evidence store**: persists run summaries, full JSON reports and integrity-hashed evidence manifests.
- **Web console/API**: FastAPI dashboard for score, run history and evidence metadata.
- **RBAC**: `viewer`, `analyst`, `admin` roles. Set `REDPILL_TOKENS=token:role,...` to enable bearer-token authentication. With no tokens configured, the console is local-development mode and acts as admin.
- **Continuous assurance**: `redpill-watch` periodically reruns a scenario suite and persists each result.

## Commands
```bash
redpill-server --host 127.0.0.1 --port 8080 --db redpill.db
redpill-watch --agent redpill_dpi.agents.cautious --suite scenarios --interval 3600 --db redpill.db
```

API ingestion accepts a Phase 3 JSON report at `POST /api/runs`. Viewer access is read-only; analysts can ingest runs; administrators are intended for deployment administration. This is lightweight application RBAC, not enterprise SSO/MFA.

## Security boundaries
The console is designed for local/private deployment. Do not expose it directly to the public internet. Configure `REDPILL_TOKENS`, terminate TLS at a trusted reverse proxy, and use a managed identity provider for production SSO. Synthetic evidence remains synthetic; persistence does not make it a compliance certification.
