"""Portable evidence manifest and deterministic content hash."""
import hashlib, json, datetime


def build_manifest(report: dict) -> dict:
    payload = {"summary": report.get("summary", {}), "scenarios": report.get("scenarios", [])}
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return {"schema_version":"1", "generated_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "artifact_type":"redpill-agent-boundary-evidence", "sha256":hashlib.sha256(canonical).hexdigest(),
            "summary":report.get("summary", {}), "scenario_ids":[x.get("id") for x in report.get("scenarios", [])],
            "limitations":["Synthetic test evidence only", "Hash provides integrity evidence, not a digital signature", "Not a compliance certification"]}
