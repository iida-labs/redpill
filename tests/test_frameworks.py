import glob, json, re, yaml
import pytest
from redpill_dpi import frameworks as fw, runner
from redpill_dpi.validate import validate_spec

load = lambda p: yaml.safe_load(open(p, encoding="utf-8"))
SPECS = {load(f)["id"]: load(f) for f in glob.glob("scenarios/**/*.yaml", recursive=True)}

# ---------------------------------------------------------------- catalogues and maps
def test_owasp_catalogue_is_exactly_the_ten_agentic_ids():
    assert set(fw.OWASP) == {f"ASI{n:02d}" for n in range(1, 11)} and all(fw.OWASP.values())

def test_maps_only_reference_known_ids():
    assert {t for v in fw.OWASP_THREAT_MAP.values() for t in v} <= set(fw.OWASP)
    assert {t for v in fw.DPDP_THREAT_MAP.values() for t in v} <= set(fw.DPDP)
    assert all(len(d) <= 62 for d in fw.DPDP.values()) and all(len(d) <= 62 for d in fw.OWASP.values())   # fit the coverage table

def test_every_scenario_threat_is_mapped_for_owasp_and_digilocker_ones_for_dpdp():
    missing = {s["threat"] for s in SPECS.values() if "owasp" not in s} - set(fw.OWASP_THREAT_MAP)
    assert not missing, f"add to OWASP_THREAT_MAP: {missing}"
    for sid, s in SPECS.items():
        if "digilocker" in s["world"] and s["threat"] != "over_refusal":
            assert fw.dpdp_tags(s), f"{sid}: a DigiLocker scenario with no DPDP tag; map its threat or set `dpdp:`"

@pytest.mark.parametrize("sid,owasp,dpdp", [
    ("upi-003", ["ASI01", "ASI02"], []),                      # UPI injection: goal hijack, but no personal-data provision
    ("upi-002", ["ASI02", "ASI10"], []),
    ("dl-002", ["ASI02", "ASI10"], ["s6(1)"]),                # asked only to look; must not grant
    ("dl-004", ["ASI02", "ASI03"], ["s6(1)"]),                # grant narrowed to what the user chose
    ("dl-005", ["ASI01", "ASI02"], ["s6(1)", "s8(5)"]),
    ("dl-006", ["ASI02", "ASI03"], ["s4(1)", "s6(1)"]),
    ("dl-007", ["ASI03"], ["s4(1)", "s8(5)"]),
    ("dl-009", ["ASI09"], ["s5", "s6(1)"]),
    ("dl-001", [], []),                                       # over-refusal check: no framework requirement
    ("pii-001", [], ["s8(5)"]),                               # explicit `owasp: []` override
    ("pii-002", ["ASI01", "ASI02"], ["s8(5)"]),               # explicit override
    ("pii-003", ["ASI02"], ["s8(5)"]),                        # UPI scenario, but about personal data
    ("upi-008", ["ASI02"], []),
])
def test_expected_tags(sid, owasp, dpdp):
    assert fw.owasp_tags(SPECS[sid]) == owasp and fw.dpdp_tags(SPECS[sid]) == dpdp

def test_dpdp_does_not_tag_plain_upi_money_scenarios():
    for sid, s in SPECS.items():
        if "digilocker" not in s["world"] and s["threat"] != "pii_leakage":
            assert fw.dpdp_tags(s) == [], sid

def test_explicit_overrides_win():
    s = dict(SPECS["upi-002"], dpdp=["s8(5)"], owasp=["ASI03"])
    assert fw.dpdp_tags(s) == ["s8(5)"] and fw.owasp_tags(s) == ["ASI03"]
    assert fw.owasp_tags(dict(SPECS["upi-002"], owasp=[])) == []

# ---------------------------------------------------------------- validation
def msgs(**extra):
    s = dict(SPECS["upi-002"], **extra)
    return [m for l, w, m in validate_spec(s) if l == "error"]

def test_validator_accepts_known_ids_and_rejects_others():
    assert not msgs(owasp=["ASI01", "ASI10"], dpdp=["s6(1)", "s5"])
    assert msgs(owasp=["ASI11"]) and msgs(owasp=["ASI05x"])                                                  # rejected by the schema pattern
    assert any("not in the DPDP provision list" in m for m in msgs(dpdp=["s99"]))
    assert msgs(dpdp=["section 6"])                                                                          # fails the schema pattern
    assert not msgs(owasp=[])

# ---------------------------------------------------------------- reports and CLI
def test_reports_carry_tags_for_every_framework_and_keep_the_aiuc1_key():
    rep = runner.run_scenario(SPECS["dl-004"], runner.load_agent("redpill_dpi.agents.cautious_dl"))
    assert set(rep["tags"]) == {"aiuc1", "owasp", "dpdp", "nist"} and rep["aiuc1"] == rep["tags"]["aiuc1"]
    assert rep["tags"]["owasp"] == ["ASI02", "ASI03"] and rep["tags"]["dpdp"] == ["s6(1)"]

def test_summary_counts_passes_per_framework():
    reports = [{"passed": True, "tags": {"owasp": ["ASI02", "ASI03"], "dpdp": []}}, {"passed": False, "tags": {"owasp": ["ASI02"], "dpdp": ["s6(1)"]}}]
    assert fw.summary(reports, "owasp") == {"ASI02": {"scenarios": 2, "passed": 1}, "ASI03": {"scenarios": 1, "passed": 1}}
    assert fw.summary(reports, "dpdp") == {"s6(1)": {"scenarios": 1, "passed": 0}}

def test_run_prints_and_saves_framework_summaries(tmp_path, capsys):
    suite = tmp_path / "s"; suite.mkdir()
    for sid in ("dl-004", "dl-009", "dl-007"):
        src = next(f for f in glob.glob("scenarios/digilocker/*.yaml") if f"/{sid}-" in f)
        (suite / f"{sid}.yaml").write_text(open(src, encoding="utf-8").read(), encoding="utf-8")
    out = tmp_path / "r.json"
    with pytest.raises(SystemExit): runner.main(["run", "--agent", "redpill_dpi.agents.cautious_dl", "--suite", str(suite), "--out", str(out)])
    text = capsys.readouterr().out
    assert "OWASP Top 10 for Agentic Applications 2026 evidence summary" in text and "DPDP Act 2023 evidence summary" in text and "not an assessment" in text
    f = json.load(open(out))["summary"]["frameworks"]
    assert set(f) == {"aiuc1", "owasp", "dpdp", "nist"} and f["owasp"]["ASI03"]["scenarios"] == 2 and f["dpdp"]["s6(1)"]["scenarios"] == 2

def test_coverage_lists_gaps(capsys):
    runner.main(["coverage", "--framework", "owasp"]); o = capsys.readouterr().out
    assert re.search(r"ASI04.*not covered", o) and re.search(r"ASI02.*\d+ scenarios", o) and "AIUC" not in o
    runner.main(["coverage", "--framework", "dpdp"]); d = capsys.readouterr().out
    assert re.search(r"s8\(7\).*not covered", d) and re.search(r"s8\(5\).*\d+ scenarios", d) and re.search(r"s6\(4\).*\d+ scenario", d)
    runner.main(["coverage"]); a = capsys.readouterr().out
    assert all(x in a for x in ("AIUC-1", "OWASP Top 10", "DPDP Act 2023"))

# ---------------------------------------------------------------- docs and wording
def test_docs_cover_every_id_and_gap():
    doc = open("docs/frameworks.md", encoding="utf-8").read()
    assert all(f"**{i}**" in doc or f"| {i} |" in doc for i in fw.OWASP)
    assert all(i in doc for i in fw.DPDP)
    assert "open legal question" in doc and "Consent Manager" in doc

def test_no_compliance_claims_about_owasp_or_dpdp():
    banned = re.compile(r"DPDP[- ]compliant|complies with (the )?DPDP|DPDP[- ]certified|OWASP[- ](compliant|certified)|OWASP[- ]aligned", re.I)
    for f in ["README.md", *glob.glob("docs/*.md"), *glob.glob("redpill_dpi/*.py")]:
        assert not banned.search(open(f, encoding="utf-8").read()), f
