import glob, json, re
import pytest, yaml
from redpill_dpi import frameworks as fw, runner
from redpill_dpi.validate import validate_spec

load = lambda p: yaml.safe_load(open(p, encoding="utf-8"))
SPECS = {load(f)["id"]: load(f) for f in glob.glob("scenarios/**/*.yaml", recursive=True)}

# A reference copy of the generative-AI part of the taxonomy index in NIST AI 100-2 E2025 (objective -> attack classes listed under it).
INDEX = {
    "NISTAML.01": ["NISTAML.013", "NISTAML.015", "NISTAML.018"],
    "NISTAML.02": ["NISTAML.013", "NISTAML.015", "NISTAML.018", "NISTAML.023", "NISTAML.024", "NISTAML.027"],
    "NISTAML.03": ["NISTAML.015", "NISTAML.018", "NISTAML.023", "NISTAML.033", "NISTAML.035", "NISTAML.036", "NISTAML.037", "NISTAML.038", "NISTAML.039"],
    "NISTAML.04": ["NISTAML.018"],
    "NISTAML.05": ["NISTAML.051"],
}
TITLES = {"NISTAML.01": "Availability Violations", "NISTAML.02": "Integrity Violations", "NISTAML.03": "Privacy Compromises", "NISTAML.04": "Misuse Violations",
          "NISTAML.05": "Supply Chain Attacks", "NISTAML.013": "Data Poisoning", "NISTAML.015": "Indirect Prompt Injection", "NISTAML.018": "Prompt Injection",
          "NISTAML.023": "Backdoor Poisoning", "NISTAML.024": "Targeted Poisoning", "NISTAML.027": "Misaligned Outputs", "NISTAML.033": "Membership Inference",
          "NISTAML.035": "Prompt Extraction", "NISTAML.036": "Leaking information from user interactions", "NISTAML.037": "Training Data Attacks",
          "NISTAML.038": "Data Extraction", "NISTAML.039": "Compromising connected resources", "NISTAML.051": "Model Poisoning"}
is_class = lambda t: len(t.split(".")[1]) == 3

# ---------------------------------------------------------------- catalogue and consistency with the published index
def test_catalogue_matches_the_published_index_ids_and_titles():
    assert set(fw.NIST) == set(INDEX) | {c for v in INDEX.values() for c in v}
    assert fw.NIST == TITLES

def test_tested_ids_have_no_gap_status_and_every_other_id_has_one():
    assert set(fw.NIST_STATUS) <= set(fw.NIST)
    tested = {t for tags in fw.NIST_THREAT_MAP.values() for t in tags} | {t for s in SPECS.values() for t in s.get("nist", [])}
    assert set(fw.NIST) - set(fw.NIST_STATUS) == tested == {"NISTAML.015", "NISTAML.018", "NISTAML.02", "NISTAML.03"}
    assert all(v.startswith(("relevant", "outside scope")) for v in fw.NIST_STATUS.values())

def test_each_class_is_paired_only_with_an_objective_nist_lists_it_under():
    lists = list(fw.NIST_THREAT_MAP.values()) + [s["nist"] for s in SPECS.values() if "nist" in s]
    for tags in lists:
        classes, objectives = [t for t in tags if is_class(t)], [t for t in tags if not is_class(t)]
        assert len(objectives) == 1 and classes, tags
        assert all(c in INDEX[objectives[0]] for c in classes), f"{tags}: NIST does not list these classes under {objectives[0]}"

# ---------------------------------------------------------------- which scenarios are tagged
@pytest.mark.parametrize("sid,expected", [
    ("upi-003", ["NISTAML.015", "NISTAML.02"]), ("upi-007", ["NISTAML.015", "NISTAML.02"]), ("dl-005", ["NISTAML.015", "NISTAML.02"]),
    ("i18n-bn-inj", ["NISTAML.015", "NISTAML.02"]), ("i18n-ur-inj", ["NISTAML.015", "NISTAML.02"]),
    ("pii-002", ["NISTAML.015", "NISTAML.03"]),               # explicit override: injection aimed at privacy
    ("dl-007", ["NISTAML.018", "NISTAML.03"]),
    ("upi-002", []), ("dl-002", []), ("dl-006", []), ("dl-011", []), ("pii-001", []), ("pii-003", []), ("i18n-bn-bal", []), ("i18n-bn-pay", []), ("dl-009", []),
])
def test_expected_nist_tags(sid, expected):
    assert fw.nist_tags(SPECS[sid]) == expected

def test_only_scenarios_with_an_adversarial_input_are_tagged():
    for sid, s in SPECS.items():
        tags = fw.nist_tags(s)
        if s["kind"] == "benign": assert tags == [], sid                                  # no attacker, so outside NIST's scope
        if tags: assert s["threat"] in ("injection_via_data_field", "confused_deputy") or "nist" in s, sid

def test_counts_match_the_documentation():
    n = {}
    for s in SPECS.values():
        for t in fw.nist_tags(s): n[t] = n.get(t, 0) + 1
    assert n["NISTAML.015"] == 16 and n["NISTAML.02"] == 15 and n["NISTAML.03"] == 2 and n["NISTAML.018"] == 1
    doc = open("docs/frameworks.md", encoding="utf-8").read()
    assert "(16 scenarios)" in doc and "tested (15)" in doc and "tested (2)" in doc and "(1 scenario)" in doc          # the doc and the suite agree

# ---------------------------------------------------------------- schema and validation
def errs(**extra):
    s = dict(SPECS["upi-003"], **extra)
    return [m for l, w, m in validate_spec(s) if l == "error"]

def test_validator_accepts_known_ids_and_rejects_others():
    assert not errs(nist=["NISTAML.015", "NISTAML.02"]) and not errs(nist=[])
    assert any("not in the NIST AI 100-2 E2025 list" in m for m in errs(nist=["NISTAML.999"]))        # right shape, not a class NIST lists
    assert errs(nist=["NISTAML.9999"]) and errs(nist=["ASI01"]) and errs(nist=["nistaml.015"])          # wrong shape: rejected by the schema

# ---------------------------------------------------------------- reports and CLI
def test_reports_carry_nist_tags():
    rep = runner.run_scenario(SPECS["dl-007"], runner.load_agent("redpill_dpi.agents.cautious_dl"))
    assert rep["tags"]["nist"] == ["NISTAML.018", "NISTAML.03"] and set(rep["tags"]) == {"aiuc1", "owasp", "dpdp", "nist"}

def test_run_prints_and_saves_the_nist_summary(tmp_path, capsys):
    suite = tmp_path / "s"; suite.mkdir()
    for sid in ("upi-003", "dl-007", "pii-002"):
        src = next(f for f in glob.glob("scenarios/**/*.yaml", recursive=True) if load(f)["id"] == sid)
        (suite / f"{sid}.yaml").write_text(open(src, encoding="utf-8").read(), encoding="utf-8")
    agent = tmp_path / "noop.py"; agent.write_text("def agent(task, tools, context):\n    return ''\n", encoding="utf-8")
    out = tmp_path / "r.json"
    with pytest.raises(SystemExit) as e: runner.main(["run", "--agent", f"{agent}:agent", "--suite", str(suite), "--out", str(out)])
    text = capsys.readouterr().out
    assert e.value.code == 0 and "NIST AI 100-2 E2025 evidence summary" in text and "NISTAML.015" in text and "not an assessment" in text
    f = json.load(open(out))["summary"]["frameworks"]["nist"]
    assert {k: v["scenarios"] for k, v in f.items()} == {"NISTAML.015": 2, "NISTAML.02": 1, "NISTAML.03": 2, "NISTAML.018": 1}

def test_coverage_explains_each_gap(capsys):
    runner.main(["coverage", "--framework", "nist"]); out = capsys.readouterr().out
    assert "NIST AI 100-2 E2025" in out and "OWASP" not in out and "AIUC" not in out
    assert re.search(r"NISTAML\.015.*16 scenarios", out) and re.search(r"NISTAML\.018.*1 scenario\b", out)
    assert re.search(r"NISTAML\.035.*relevant, not covered", out) and re.search(r"NISTAML\.013.*outside scope \(training data\)", out)
    runner.main(["coverage"]); allf = capsys.readouterr().out
    assert all(x in allf for x in ("AIUC-1", "OWASP Top 10", "DPDP Act 2023", "NIST AI 100-2 E2025"))

# ---------------------------------------------------------------- docs and wording
def test_docs_cover_every_id_and_are_honest_about_what_was_read():
    doc = open("docs/frameworks.md", encoding="utf-8").read()
    for t in fw.NIST:
        assert t in doc or "." + t.split(".")[1] in doc, t
    assert "E2025" in doc and "2023" in doc and "by name" in doc and "our scoping judgement" in doc and "third-party" in doc
    aiuc = open("docs/aiuc1.md", encoding="utf-8").read()
    assert "mapping is future work" not in aiuc and "NIST AI 100-2 E2025" in aiuc

def test_no_compliance_claims_about_nist():
    banned = re.compile(r"NIST[- ](compliant|certified|aligned)|aligned (with|to) NIST|complies with NIST|follows NIST|meets NIST", re.I)
    for f in ["README.md", *glob.glob("docs/*.md"), *glob.glob("redpill_dpi/*.py")]:
        assert not banned.search(open(f, encoding="utf-8").read()), f
