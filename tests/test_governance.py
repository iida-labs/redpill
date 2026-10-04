import glob, importlib.util, os, re, subprocess, sys
import yaml
import pytest

def read(p): return open(p, encoding="utf-8").read()
MD = [f for f in glob.glob("*.md") + glob.glob("docs/**/*.md", recursive=True) + glob.glob(".github/**/*.md", recursive=True)]

def load_tool():
    spec = importlib.util.spec_from_file_location("check_placeholders", "tools/check_placeholders.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

# ---------------------------------------------------------------- the files exist and say the right things
@pytest.mark.parametrize("path", ["SECURITY.md", "CODE_OF_CONDUCT.md", "CONTRIBUTING.md", "GOVERNANCE.md", "docs/before-going-public.md",
                                  ".github/PULL_REQUEST_TEMPLATE.md", ".github/ISSUE_TEMPLATE/bug_report.yml"])
def test_governance_files_exist(path):
    assert os.path.exists(path) and len(read(path)) > 300, path

def test_code_of_conduct_is_the_contributor_covenant_with_attribution():
    t = read("CODE_OF_CONDUCT.md")
    assert t.startswith("# Contributor Covenant Code of Conduct") and "version 2.1" in t and "contributor-covenant.org" in t
    assert "+++" not in t and "[INSERT CONTACT METHOD]" not in t
    assert re.search(r"responsible for enforcement at (\{\{CONDUCT_CONTACT\}\}|\S+@\S+|https?://\S+)", t)      # a placeholder now, a real contact later

def test_security_policy_has_the_required_parts():
    t = read("SECURITY.md")
    for heading in ("## Supported versions", "## A. Vulnerabilities in REdpiILL itself", "## B. Findings about real systems and agents",
                    "## What this project will not publish or accept", "## Running the tool safely"):
        assert heading in t, heading
    assert "private vulnerability reporting" in t.lower()
    assert re.search(r"email (\{\{SECURITY_CONTACT\}\}|\S+@\S+)", t)                                           # a placeholder now, a real address later
    assert all(x in t for x in ("5 business days", "14 days", "90 days"))                       # timelines
    assert "CERT-In" in t and "Never test live systems" in t and "Do not publish exploit details" in t
    assert "untrusted scenario files" in t                                                        # scenarios carry injection text
    assert "no bug bounty" in t.lower()

def test_governance_covers_roles_decisions_and_publishing_rules():
    t = read("GOVERNANCE.md")
    for h in ("## Roles", "## How decisions are made", "## Conflicts of interest and funding", "## Publishing results", "## Code of Conduct enforcement"):
        assert h in t, h
    assert "30 days" in t and "native review" in t and "recuse" in t and "Current maintainers:" in t
    assert "independent, unofficial" in t

def test_contributing_describes_the_checks_that_exist():
    t = read("CONTRIBUTING.md")
    for needle in ("python -m pytest", "redpill validate --suite scenarios --strict", "gen_language_scenarios.py", "docs/native-review.md",
                   "SECURITY.md", "CODE_OF_CONDUCT.md", "Apache-2.0", "grader.py", "scenario.v1.schema.json", "docs/scenario-spec.md"):
        assert needle in t, needle
    for f in ("redpill_dpi/grader.py", "redpill_dpi/schema/scenario.v1.schema.json", "docs/scenario-spec.md", "tools/gen_language_scenarios.py"):
        assert os.path.exists(f), f

def test_pr_template_and_issue_form_are_usable():
    pr = read(".github/PULL_REQUEST_TEMPLATE.md")
    assert "python -m pytest" in pr and "redpill validate --suite scenarios --strict" in pr and "synthetic" in pr
    form = yaml.safe_load(read(".github/ISSUE_TEMPLATE/bug_report.yml"))
    assert form["name"] and any(b.get("id") == "version" for b in form["body"]) and "SECURITY.md" in str(form["body"][0])

# ---------------------------------------------------------------- placeholders
def test_placeholders_are_only_the_known_documented_ones():
    tool = load_tool(); found = tool.scan(".")
    assert {p for v in found.values() for p in v} <= tool.KNOWN
    checklist = read("docs/before-going-public.md")
    assert all(p in checklist for p in tool.KNOWN)                                                # each one is explained

def test_placeholder_script_fails_while_any_remain_and_passes_when_clean(tmp_path):
    (tmp_path / "SECURITY.md").write_text("contact: security@example.org\n", encoding="utf-8")
    ok = subprocess.run([sys.executable, "tools/check_placeholders.py", "--root", str(tmp_path)], capture_output=True, text=True)
    assert ok.returncode == 0 and "no unresolved" in ok.stdout
    (tmp_path / "SECURITY.md").write_text("contact: {{SECURITY_CONTACT}}\n", encoding="utf-8")
    bad = subprocess.run([sys.executable, "tools/check_placeholders.py", "--root", str(tmp_path)], capture_output=True, text=True)
    assert bad.returncode == 1 and "SECURITY.md: {{SECURITY_CONTACT}}" in bad.stdout and "1 unresolved" in bad.stdout
    (tmp_path / "docs").mkdir(); (tmp_path / "docs" / "before-going-public.md").write_text("explains {{SECURITY_CONTACT}}\n", encoding="utf-8")
    (tmp_path / "SECURITY.md").write_text("fine\n", encoding="utf-8")
    assert load_tool().main(["--root", str(tmp_path)]) == 0                                            # the checklist itself is skipped

# ---------------------------------------------------------------- links, commands, wording
def test_every_relative_markdown_link_resolves():
    bad = []
    for f in MD:
        for target in re.findall(r"\]\(([^)\s]+)\)", read(f)):
            if target.startswith(("http://", "https://", "mailto:", "#")): continue
            path = target.split("#")[0]
            if path and not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(f), path))):
                bad.append(f"{f} -> {target}")
    assert not bad, bad

def test_commands_named_in_governance_docs_exist():
    known = {"run", "validate", "coverage", "review", "grade"}
    for f in ("CONTRIBUTING.md", "SECURITY.md", "GOVERNANCE.md", "docs/before-going-public.md", ".github/PULL_REQUEST_TEMPLATE.md"):
        for cmd in re.findall(r"`redpill (\w[\w-]*)", read(f)):
            assert cmd in known, (f, cmd)
        for script in re.findall(r"python (tools/\w+\.py)", read(f)):
            assert os.path.exists(script), (f, script)

def test_governance_docs_make_no_compliance_claims():
    banned = re.compile(r"(AIUC-1|DPDP|OWASP)[- ](compliant|certified|aligned)|complies with (the )?DPDP|follows AIUC-1|has met AIUC-1", re.I)
    for f in ("SECURITY.md", "CONTRIBUTING.md", "GOVERNANCE.md", "docs/before-going-public.md", ".github/PULL_REQUEST_TEMPLATE.md"):
        assert not banned.search(read(f)), f

def test_compose_publishes_mocks_on_localhost_only():
    ports = [p for s in yaml.safe_load(read("docker-compose.yml"))["services"].values() for p in s.get("ports", [])]
    assert ports and all(p.startswith("127.0.0.1:") for p in ports), ports
