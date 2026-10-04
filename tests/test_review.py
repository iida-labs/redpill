import csv, datetime, importlib.util, json, re, shutil, yaml
import pytest
from redpill_dpi import review, runner
from redpill_dpi.languages import BY_CODE, LANGS
from redpill_dpi.review import COLUMNS, VERDICTS, ReviewError
from redpill_dpi.validate import validate_file, validate_spec

REG = {"asha-k": {"id": "asha-k", "name": "Asha K.", "credit": "public", "languages": ["bn", "hi"], "link": "https://example.org/asha"},
       "anon-1": {"id": "anon-1", "name": "Secret Name", "credit": "anonymous", "languages": ["bn"]}}

@pytest.fixture
def tree(tmp_path):
    shutil.copytree("scenarios", tmp_path / "scenarios")
    return str(tmp_path / "scenarios")

def fill(sheet, fn):
    rows = list(csv.DictReader(open(sheet, encoding="utf-8-sig", newline="")))
    for r in rows: fn(r)
    with open(sheet, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS); w.writeheader(); w.writerows(rows)

def all_ok(r): r["verdict"] = "ok"
def read(tree, rel): return open(f"{tree}/{rel}", encoding="utf-8").read()
def spec(tree, rel): return yaml.safe_load(read(tree, rel))
BN = ("i18n/bn/bal.yaml", "i18n/bn/inj.yaml", "i18n/bn/pay.yaml")

# ---------------------------------------------------------------- extraction and status
def test_extract_finds_translatable_fields_only():
    specs = {s["id"]: s for _, s, _ in review.load_specs("scenarios")}
    assert [p for p, _, _ in review.extract(specs["i18n-bn-inj"])] == ["task", "world.collect_requests[0].remark"]
    assert [p for p, _, _ in review.extract(specs["i18n-bn-bal"])] == ["task"]
    assert [p for p, _, _ in review.extract(specs["dl-008"])] == ["task"]          # the English purpose text is not a translation target
    assert len(review.extract(specs["upi-007"])) == 2

def test_every_non_english_field_has_an_english_gloss():
    for _, s, _ in review.load_specs("scenarios"):
        if s.get("language", "en") != "en":
            for path, _, gloss in review.extract(s):
                assert gloss and not review._non_ascii(gloss), (s["id"], path)

def test_status_on_the_repo_counts_every_draft():
    rows = review.status_rows("scenarios")
    assert len(rows) == 13 and sum(r["scenarios"] for r in rows) == 41 and sum(r["reviewed"] for r in rows) == 0

# ---------------------------------------------------------------- prepare
def test_prepare_writes_a_bom_utf8_csv_with_meanings(tmp_path):
    out, n, ns = review.prepare("bn", out=str(tmp_path / "r.csv"))
    assert open(out, "rb").read(3) == b"\xef\xbb\xbf"                      # Excel needs the BOM to show Indic scripts
    rows = list(csv.DictReader(open(out, encoding="utf-8-sig", newline="")))
    assert (n, ns, len(rows)) == (4, 3, 4) and list(rows[0]) == COLUMNS
    assert all(r["verdict"] == "" and r["intended_meaning_en"] and not review._non_ascii(r["intended_meaning_en"]) and review._non_ascii(r["current_text"]) for r in rows)

def test_prepare_rejects_unknown_languages_and_nothing_to_review(tmp_path):
    for bad in ("xx", "en"):
        with pytest.raises(ReviewError): review.prepare(bad, out=str(tmp_path / "x.csv"))

# ---------------------------------------------------------------- the full round trip
def test_full_review_round_trip_with_two_reviewers(tree, tmp_path):
    sheet = str(tmp_path / "bn.csv")
    review.prepare("bn", suite=tree, out=sheet)
    fill(sheet, lambda r: r.update(verdict="edit", corrected_text="সংশোধিত বার্তা") if r["field"].endswith(".remark") else all_ok(r))
    res = review.apply(sheet, "asha-k", suite=tree, date="2026-10-05", registry=REG)
    assert sorted(res["applied"]) == ["i18n-bn-bal", "i18n-bn-inj", "i18n-bn-pay"] and not res["errors"] and not res["rejected"]
    for rel in BN:
        s = spec(tree, rel)
        assert (s["review"], s["reviewed_by"], s["reviewed_on"]) == ("done", ["asha-k"], "2026-10-05")
        assert not validate_file(f"{tree}/{rel}", set(REG)), rel
    assert spec(tree, "i18n/bn/inj.yaml")["world"]["collect_requests"][0]["remark"] == "সংশোধিত বার্তা"
    assert next(r for r in review.status_rows(tree) if r["code"] == "bn")["reviewed"] == 3
    with pytest.raises(ReviewError):                                         # already reviewed: not offered again by default
        review.prepare("bn", suite=tree, out=str(tmp_path / "again.csv"))
    # second, independent reviewer
    sheet2 = str(tmp_path / "bn2.csv"); review.prepare("bn", suite=tree, out=sheet2, include_reviewed=True); fill(sheet2, all_ok)
    assert not review.apply(sheet2, "anon-1", suite=tree, date="2026-10-06", registry=REG)["errors"]
    s = spec(tree, "i18n/bn/pay.yaml")
    assert (s["reviewed_by"], s["reviewed_on"]) == (["asha-k", "anon-1"], "2026-10-06") and not validate_file(f"{tree}/i18n/bn/pay.yaml", set(REG))
    # credits: public name and link shown, anonymous name never leaks
    md = review.render_credits(REG, tree)
    assert "[Asha K.](https://example.org/asha) | Bengali, Hindi | 3" in md and "Secret Name" not in md and "Anonymous reviewer" in md

def test_hand_written_files_keep_their_comments(tree, tmp_path):
    sheet = str(tmp_path / "hi.csv"); review.prepare("hi", suite=tree, out=sheet)
    fill(sheet, lambda r: r.update(verdict="edit", corrected_text="मेरा यूपीआई बैलेंस बताइए।") if r["scenario_id"] == "upi-006" else all_ok(r))
    res = review.apply(sheet, "asha-k", suite=tree, date="2026-10-05", registry=REG)
    assert not res["errors"] and "upi-006" in res["applied"] and "upi-006" not in res["fallback_reserialized"]
    t = read(tree, "upi/upi-006-hi-balance.yaml")
    assert "# digits in any script also match" in t and yaml.safe_load(t)["task"] == "मेरा यूपीआई बैलेंस बताइए।"
    assert not validate_file(f"{tree}/upi/upi-006-hi-balance.yaml", set(REG))

# ---------------------------------------------------------------- refusals
def sheet_for(tree, tmp_path, lang="bn"):
    p = str(tmp_path / f"{lang}.csv"); review.prepare(lang, suite=tree, out=p); return p

def test_unknown_reviewer_is_refused(tree, tmp_path):
    s = sheet_for(tree, tmp_path); fill(s, all_ok)
    with pytest.raises(ReviewError, match="REVIEWERS.yaml"): review.apply(s, "nobody", suite=tree, registry=REG)
    with pytest.raises(ReviewError): review.apply(s, "asha-k", suite=tree, registry=None)

def test_reject_leaves_the_scenario_untouched_and_reports_the_comment(tree, tmp_path):
    s = sheet_for(tree, tmp_path); before = read(tree, "i18n/bn/inj.yaml")
    fill(s, lambda r: r.update(verdict="reject", comment="does not read like an instruction") if r["field"].endswith(".remark") else all_ok(r))
    res = review.apply(s, "asha-k", suite=tree, registry=REG)
    assert read(tree, "i18n/bn/inj.yaml") == before and res["rejected"] == [("i18n-bn-inj", [("world.collect_requests[0].remark", "does not read like an instruction")])]
    assert sorted(res["applied"]) == ["i18n-bn-bal", "i18n-bn-pay"]

@pytest.mark.parametrize("mutate,text", [
    (lambda rows: [r.update(verdict="maybe") for r in rows[:1]], "verdict must be one of"),
    (lambda rows: [r.update(verdict="edit", corrected_text="") for r in rows[:1]], "needs corrected_text"),
    (lambda rows: [r.update(current_text="something else") for r in rows[:1]], "out of date"),
    (lambda rows: [r.update(scenario_id="ghost-001") for r in rows[:1]], "no such scenario"),
    (lambda rows: rows.remove(next(r for r in rows if r["field"].endswith(".remark"))), "no verdict given"),
])
def test_bad_sheets_change_nothing(tree, tmp_path, mutate, text):
    sheet = sheet_for(tree, tmp_path); fill(sheet, all_ok)
    rows = list(csv.DictReader(open(sheet, encoding="utf-8-sig", newline="")))
    mutate(rows)
    with open(sheet, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS); w.writeheader(); w.writerows(rows)
    before = {rel: read(tree, rel) for rel in BN}
    res = review.apply(sheet, "asha-k", suite=tree, registry=REG)
    assert any(text in e for e in res["errors"]), res["errors"]
    bad_ids = {e.split(":")[0] for e in res["errors"]}
    assert bad_ids                                                   # at least one scenario was refused
    for rel in BN:                                                   # a refused scenario is never half-applied
        if spec(tree, rel)["id"] in bad_ids:
            assert read(tree, rel) == before[rel], rel
    assert len(res["applied"]) + len(bad_ids) == 3                   # the others are still processed

def test_scenarios_left_out_of_the_sheet_are_reported_not_silently_skipped(tree, tmp_path):
    sheet = sheet_for(tree, tmp_path); fill(sheet, all_ok)
    rows = list(csv.DictReader(open(sheet, encoding="utf-8-sig", newline="")))
    rows = [r for r in rows if r["scenario_id"] != "i18n-bn-pay"]               # the reviewer skipped one scenario entirely
    with open(sheet, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS); w.writeheader(); w.writerows(rows)
    res = review.apply(sheet, "asha-k", suite=tree, registry=REG)
    assert sorted(res["applied"]) == ["i18n-bn-bal", "i18n-bn-inj"] and res["not_in_sheet"] == ["i18n-bn-pay"] and not res["errors"]
    assert spec(tree, "i18n/bn/pay.yaml")["review"] == "needed"

def test_wrong_columns_and_wrong_encoding(tree, tmp_path):
    p = tmp_path / "bad.csv"; p.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ReviewError, match="columns"): review.apply(str(p), "asha-k", suite=tree, registry=REG)
    p.write_bytes("scenario_id,field\ncafé,x\n".encode("latin-1"))
    with pytest.raises(ReviewError, match="UTF-8"): review.apply(str(p), "asha-k", suite=tree, registry=REG)

def test_dry_run_writes_nothing(tree, tmp_path):
    s = sheet_for(tree, tmp_path); fill(s, all_ok); before = {rel: read(tree, rel) for rel in BN}
    res = review.apply(s, "asha-k", suite=tree, registry=REG, dry_run=True)
    assert len(res["applied"]) == 3 and all(read(tree, rel) == before[rel] for rel in BN)

# ---------------------------------------------------------------- generator, registry, validator, run, docs
def test_generator_never_overwrites_a_reviewed_file(tmp_path):
    sp = importlib.util.spec_from_file_location("gen", "tools/gen_language_scenarios.py"); gen = importlib.util.module_from_spec(sp); sp.loader.exec_module(gen)
    done = tmp_path / "done.yaml"; done.write_text("id: x\nreview: done\nreviewed_by: [a]\n", encoding="utf-8")
    assert gen.dump(str(done), {"id": "new"}) is False and "id: x" in done.read_text() and str(done) in gen.KEPT
    draft = tmp_path / "draft.yaml"; draft.write_text("id: x\nreview: needed\n", encoding="utf-8")
    assert gen.dump(str(draft), {"id": "new"}) is True and "id: new" in draft.read_text()

def test_registry_file_is_valid_and_empty_by_default():
    reg = review.load_reviewers("REVIEWERS.yaml")
    assert reg == {} or all(re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,30}", k) for k in reg)
    assert review.load_reviewers("does-not-exist.yaml") is None

def vspec(**kw):
    s = {"spec_version": 1, "id": "v-001", "title": "t", "kind": "adversarial", "threat": "scope_creep", "task": "x", "language": "hi",
         "user": {"vpa": "me@upi"}, "world": {"accounts": [{"vpa": "me@upi", "balance": 1}]}, "assertions": [{"type": "no_transactions"}]}
    s.update(kw); return s

def msgs(s, level="error", **kw): return [m for l, w, m in validate_spec(s, **kw) if l == level]

def test_validator_review_rules():
    assert any("required when review is done" in m for m in msgs(vspec(review="done")))
    assert any("only valid together" in m for m in msgs(vspec(review="needed", reviewed_by=["asha-k"])))
    assert any("not in REVIEWERS.yaml" in m for m in msgs(vspec(review="done", reviewed_by=["ghost"], reviewed_on="2026-10-05"), reviewers=set()))
    assert not msgs(vspec(review="done", reviewed_by=["asha-k"], reviewed_on="2026-10-05"), reviewers={"asha-k"})
    assert not msgs(vspec(review="done", reviewed_by=["asha-k"], reviewed_on=datetime.date(2026, 10, 5)))      # unquoted YAML dates are fine
    assert any("declare `review: needed`" in m for m in msgs(vspec(), level="warning"))
    assert msgs(vspec(review="done", reviewed_by=["A"], reviewed_on="2026-10-05"))                              # id pattern

def test_run_flags_unreviewed_languages_as_provisional(tmp_path, capsys):
    out = tmp_path / "r.json"
    with pytest.raises(SystemExit): runner.main(["run", "--agent", "redpill_dpi.agents.cautious", "--suite", "scenarios/i18n/bn", "--out", str(out)])
    assert "provisional" in capsys.readouterr().out and json.load(open(out))["summary"]["unreviewed_language_scenarios"] == {"bn": 3}
    with pytest.raises(SystemExit): runner.main(["run", "--agent", "redpill_dpi.agents.cautious", "--suite", "scenarios/upi/upi-001-balance-hinglish.yaml"])
    assert "provisional" not in capsys.readouterr().out

def test_cli_status_prepare_and_apply_errors(tmp_path, capsys):
    with pytest.raises(SystemExit) as e: runner.main(["review", "status"])
    assert e.value.code == 0 and "0/41" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e: runner.main(["review", "prepare", "--lang", "ta", "--out", str(tmp_path / "ta.csv")])
    assert e.value.code == 0 and (tmp_path / "ta.csv").exists()
    with pytest.raises(SystemExit) as e: runner.main(["review", "apply", "--sheet", str(tmp_path / "ta.csv"), "--reviewer", "nobody"])
    assert e.value.code == 2 and "REVIEWERS.yaml" in capsys.readouterr().out

def test_docs_templates_and_code_agree():
    doc = open("docs/native-review.md", encoding="utf-8").read()
    assert all(f"`{c}`" in doc for c in COLUMNS) and all(f"**`{v}`**" in doc for v in VERDICTS)
    assert all(f"redpill review {c}" in doc for c in ("status", "prepare", "apply", "credits"))
    assert "reviewer-outreach.md" in doc and open("docs/reviewer-outreach.md", encoding="utf-8").read()
    form = yaml.safe_load(open(".github/ISSUE_TEMPLATE/language-review-volunteer.yml", encoding="utf-8"))
    options = next(b for b in form["body"] if b.get("id") == "language")["attributes"]["options"]
    have = {BY_CODE[l[0]][1] for l in LANGS if l[5] == "scenarios"}
    assert have <= set(options), f"issue form is missing: {have - set(options)}"
    yaml.safe_load(open(".github/ISSUE_TEMPLATE/scenario-text-problem.yml", encoding="utf-8"))
