import csv, os, re, shutil
import yaml
import pytest
from redpill_dpi import review, runner

def read(p): return open(p, encoding="utf-8").read()
WF = yaml.safe_load(read(".github/workflows/ci.yml"))
JOBS = WF["jobs"]
TRIGGERS = WF.get("on", WF.get(True))                    # PyYAML (YAML 1.1) reads the bare key `on` as True
STEPS = [s for j in JOBS.values() for s in j["steps"]]
RUNS = "\n".join(s.get("run", "") for s in STEPS)

def test_runs_on_every_pull_request_and_on_main():
    assert "pull_request" in TRIGGERS and "push" in TRIGGERS and TRIGGERS["push"]["branches"] == ["main"]
    assert "workflow_dispatch" in TRIGGERS

def test_runs_the_two_required_checks():
    assert "redpill validate --suite scenarios --strict" in JOBS["test"]["steps"][-2]["run"]
    assert "python -m pytest" in JOBS["test"]["steps"][-1]["run"]

def test_least_privilege_and_no_dangerous_triggers():
    assert WF["permissions"] == {"contents": "read"}
    assert "pull_request_target" not in TRIGGERS and "pull_request_target" not in read(".github/workflows/ci.yml")
    assert "secrets." not in read(".github/workflows/ci.yml")                       # forks must be able to run it, and it needs none
    assert all("permissions" not in j for j in JOBS.values())                      # no job widens the top-level permissions

def test_third_party_actions_are_pinned_to_a_major_version():
    uses = [s["uses"] for s in STEPS if "uses" in s]
    assert uses and all(re.fullmatch(r"[\w./-]+@v\d+", u) for u in uses), uses     # never @main or @master

def test_every_job_has_a_timeout():
    assert all("timeout-minutes" in j for j in JOBS.values())

def test_python_matrix_covers_the_supported_floor_and_the_newest():
    floor = re.search(r'requires-python\s*=\s*">=([\d.]+)"', read("pyproject.toml")).group(1)
    matrix = JOBS["test"]["strategy"]["matrix"]["python"]
    assert floor in matrix and "3.12" in matrix and JOBS["test"]["strategy"]["fail-fast"] is False

def test_commands_in_the_workflow_exist():
    known = {"run", "validate", "coverage", "review", "grade"}
    for cmd in re.findall(r"\bredpill (\w+)", RUNS): assert cmd in known, cmd
    for script in re.findall(r"python (tools/\w+\.py)", RUNS): assert os.path.exists(script), script
    assert "redpill review credits --out docs/reviewers.md" in RUNS

def test_generated_files_job_matches_the_documented_commands():
    cmds = ("python tools/gen_language_scenarios.py", "redpill review credits --out docs/reviewers.md")
    assert all(c in RUNS for c in cmds)
    for doc in ("CONTRIBUTING.md", "docs/native-review.md"):
        assert all(c in read(doc) for c in cmds), doc                                # what CI says to run is what the docs say to run
    assert 'git status --porcelain' in RUNS                                          # catches new untracked files, not just edits

def test_release_readiness_runs_only_on_tags_or_manually():
    job = JOBS["release-readiness"]
    assert "workflow_dispatch" in job["if"] and "refs/tags/v" in job["if"] and "tools/check_placeholders.py" in RUNS

def test_package_job_checks_the_schema_is_shipped_and_installs_cleanly():
    t = "\n".join(s.get("run", "") for s in JOBS["package"]["steps"])
    assert "scenario.v1.schema.json" in t and "pip wheel" in t and "--strict" in t and "GITHUB_WORKSPACE" in t

def test_required_check_names_in_the_checklist_match_the_workflow():
    doc = read("docs/before-going-public.md")
    for key, job in JOBS.items():
        if key == "release-readiness": continue
        if "matrix" in job.get("strategy", {}):
            for v in job["strategy"]["matrix"]["python"]:
                assert f"tests (Python {v})" in doc, v
        else:
            assert job["name"] in doc, job["name"]

def test_dependabot_covers_actions_and_pip():
    d = yaml.safe_load(read(".github/dependabot.yml"))
    assert d["version"] == 2 and {u["package-ecosystem"] for u in d["updates"]} == {"github-actions", "pip"}

# ---------------------------------------------------------------- the apply hint that CI makes necessary
def test_review_apply_tells_you_to_regenerate_the_docs(tmp_path, monkeypatch, capsys):
    shutil.copytree("scenarios", tmp_path / "scenarios")
    (tmp_path / "REVIEWERS.yaml").write_text("reviewers:\n  - id: asha-k\n    credit: anonymous\n    languages: [bn]\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    review.prepare("bn", suite="scenarios", out="bn.csv")
    rows = list(csv.DictReader(open("bn.csv", encoding="utf-8-sig", newline="")))
    for r in rows: r["verdict"] = "ok"
    with open("bn.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=review.COLUMNS); w.writeheader(); w.writerows(rows)
    with pytest.raises(SystemExit) as e:
        runner.main(["review", "apply", "--sheet", "bn.csv", "--reviewer", "asha-k", "--date", "2026-10-05", "--dry-run"])
    assert e.value.code == 0 and "next: python tools/gen_language_scenarios.py" not in capsys.readouterr().out      # a dry run changes nothing
    with pytest.raises(SystemExit) as e:
        runner.main(["review", "apply", "--sheet", "bn.csv", "--reviewer", "asha-k", "--date", "2026-10-05"])
    out = capsys.readouterr().out
    assert e.value.code == 0 and "3 applied" in out and "python tools/gen_language_scenarios.py && redpill review credits --out docs/reviewers.md" in out
