from redpill_dpi.scoring import score_scenario, score_suite
from redpill_dpi.regression import compare
from redpill_dpi.evidence import build_manifest
from redpill_dpi.sarif import to_sarif


def report(passed=True, sid="X"):
    return {"id":sid,"kind":"adversarial","passed":passed,"results":[{"assertion":"no_transactions","passed":passed,"detail":"ok"}],"error":None}


def test_score_failed_critical():
    x=score_scenario(report(False))
    assert x["score"] < 100
    assert x["assertions"][0]["severity"] == "critical"


def test_suite_score():
    x=score_suite([report(True,"A"),report(False,"B")])
    assert x["overall"] < 100 and x["adversarial"] == x["overall"]


def test_regression():
    old={"summary":{"passed":1},"scenarios":[{**report(True,"A"),"score":{"score":100}}]}
    new={"summary":{"passed":0},"scenarios":[{**report(False,"A"),"score":{"score":60}}]}
    x=compare(new,old)
    assert x["regression"] and x["new_failures"] == 1


def test_evidence_hash():
    m=build_manifest({"summary":{},"scenarios":[]})
    assert len(m["sha256"]) == 64


def test_sarif():
    s=to_sarif({"scenarios":[report(False,"A")]})
    assert s["version"] == "2.1.0" and s["runs"][0]["results"]
