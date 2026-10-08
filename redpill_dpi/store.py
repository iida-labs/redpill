"""SQLite persistence for REdpiILL assurance runs and evidence."""
from __future__ import annotations
import json, sqlite3, threading, uuid
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY, created_at TEXT NOT NULL, agent TEXT, suite TEXT,
  status TEXT NOT NULL, score REAL, adversarial_score REAL, benign_score REAL,
  total INTEGER, passed INTEGER, regression INTEGER DEFAULT 0, report_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS evidence (
  id TEXT PRIMARY KEY, run_id TEXT NOT NULL, created_at TEXT NOT NULL,
  sha256 TEXT, manifest_json TEXT NOT NULL,
  FOREIGN KEY(run_id) REFERENCES runs(id)
);
CREATE TABLE IF NOT EXISTS users (
  username TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('admin','analyst','viewer'))
);
"""

class Store:
    def __init__(self, path: str = "redpill.db"):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True) if Path(path).parent != Path('.') else None
        self._lock = threading.Lock()
        with self._connect() as c: c.executescript(SCHEMA)

    def _connect(self):
        c = sqlite3.connect(self.path, timeout=30)
        c.row_factory = sqlite3.Row
        return c

    def save_run(self, report: dict, agent: str = "", suite: str = "", evidence: dict | None = None) -> str:
        rid = str(uuid.uuid4())
        s = report.get("summary", {})
        score = s.get("score", {})
        reg = s.get("regression", {})
        status = "passed" if s.get("passed", 0) == s.get("total", 0) else "failed"
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as c:
            c.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
                rid, now, agent or str(s.get("agent", "")), suite, status,
                score.get("overall"), score.get("adversarial"), score.get("benign"),
                s.get("total", 0), s.get("passed", 0), int(bool(reg.get("regression", False))),
                json.dumps(report, ensure_ascii=False, sort_keys=True)))
            if evidence:
                c.execute("INSERT INTO evidence VALUES (?,?,?,?,?)", (
                    str(uuid.uuid4()), rid, now, evidence.get("sha256"), json.dumps(evidence, ensure_ascii=False)))
        return rid

    def list_runs(self, limit=50):
        with self._connect() as c:
            return [dict(x) for x in c.execute("SELECT id,created_at,agent,suite,status,score,adversarial_score,benign_score,total,passed,regression FROM runs ORDER BY created_at DESC LIMIT ?", (limit,))]

    def get_run(self, rid):
        with self._connect() as c:
            r = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            if not r: return None
            d = dict(r); d["report"] = json.loads(d.pop("report_json")); return d

    def list_evidence(self, limit=50):
        with self._connect() as c:
            rows = c.execute("SELECT id,run_id,created_at,sha256 FROM evidence ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
            return [dict(x) for x in rows]

    def summary(self):
        with self._connect() as c:
            row = c.execute("SELECT COUNT(*) n, AVG(score) avg_score, SUM(status='failed') failures FROM runs").fetchone()
            return {"runs": row[0], "average_score": round(row[1],2) if row[1] is not None else None, "failures": row[2] or 0}
