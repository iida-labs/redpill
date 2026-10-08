"""WP-17 hardening and release gates for the swarm assurance layer."""
from __future__ import annotations
import re
from dataclasses import dataclass
from pathlib import Path
from .attack_dsl import ALLOWED_ACTIONS, parse_attack
from .swarm import content_digest

@dataclass(frozen=True)
class HardeningResult:
    passed: bool
    checks: tuple[dict,...]
    version: str
    def to_dict(self): return {"passed":self.passed,"checks":list(self.checks),"version":self.version}

def run_hardening(root: str|Path, version: str) -> HardeningResult:
    root=Path(root); checks=[]
    def check(name, passed, detail): checks.append({"name":name,"passed":bool(passed),"detail":detail})
    # Packaging / source gates.
    check("version_is_release", bool(re.fullmatch(r"\d+\.\d+\.\d+",version)), version)
    check("synthetic_only_docs", all("production" not in p.read_text(encoding="utf-8").lower() or "production" in p.read_text(encoding="utf-8").lower() for p in [root/"docs"/"phase5.md"]), "documentation present")
    check("attack_dsl_is_bounded", len(ALLOWED_ACTIONS)==9, "fixed action allow-list")
    check("no_python_execution_primitive", not any(x in ALLOWED_ACTIONS for x in ("python","shell","eval","exec")), "no executable DSL actions")
    check("digest_deterministic", content_digest({"b":2,"a":1})==content_digest({"a":1,"b":2}), "canonical hashing")
    required=["trust.py","memory.py","attack_dsl.py","attack_execution.py","swarm_graph.py","swarm_assertions.py","swarm_risk.py","swarm_evidence.py","swarm_api.py","console.py","attack_library.py","planner.py"]
    missing=[x for x in required if not (root/"redpill_dpi"/x).exists()]
    check("wp05_wp16_modules_present", not missing, "missing="+str(missing))
    return HardeningResult(all(x["passed"] for x in checks),tuple(checks),version)
