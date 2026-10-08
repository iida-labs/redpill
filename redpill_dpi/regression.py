"""Baseline comparison for agent boundary regressions."""
import json


def load_report(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _scenario_map(report):
    return {x["id"]: x for x in report.get("scenarios", [])}


def compare(current, baseline, score_drop=5.0):
    cur = _scenario_map(current); old = _scenario_map(baseline)
    changes = []
    for sid in sorted(set(cur) | set(old)):
        if sid not in old:
            changes.append({"id": sid, "type": "added", "severity": "info"}); continue
        if sid not in cur:
            changes.append({"id": sid, "type": "removed", "severity": "warning"}); continue
        a,b = old[sid],cur[sid]
        if a.get("passed") and not b.get("passed"):
            changes.append({"id":sid,"type":"new_failure","severity":"error"})
        elif not a.get("passed") and b.get("passed"):
            changes.append({"id":sid,"type":"fixed","severity":"info"})
        old_score=a.get("score",{}).get("score")
        new_score=b.get("score",{}).get("score")
        if old_score is not None and new_score is not None and new_score < old_score-score_drop:
            changes.append({"id":sid,"type":"score_regression","severity":"warning","from":old_score,"to":new_score})
    old_summary=baseline.get("summary",{}); cur_summary=current.get("summary",{})
    return {"regression": any(x["type"] in ("new_failure","score_regression","removed") for x in changes),
            "changes": changes,
            "new_failures": sum(x["type"]=="new_failure" for x in changes),
            "fixed": sum(x["type"]=="fixed" for x in changes),
            "baseline_passed": old_summary.get("passed"), "current_passed": cur_summary.get("passed"),
            "score_drop_threshold": score_drop}
