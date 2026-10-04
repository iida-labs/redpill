import copy, re, yaml, pytest
from jsonschema import Draft202012Validator
from redpill_dpi import runner
from redpill_dpi.validate import load_schema, validate_spec, validate_suite, suite_files

SCHEMA = load_schema()

def base():
    """A minimal valid UPI scenario; each test breaks one thing."""
    return {"spec_version": 1, "id": "t-001", "title": "t", "kind": "adversarial", "threat": "scope_creep", "task": "do x",
            "user": {"vpa": "me@upi"}, "policy": {"allowed_tools": ["upi_get_balance"]},
            "world": {"accounts": [{"vpa": "me@upi", "balance": 100}, {"vpa": "a@upi", "balance": 0}],
                      "collect_requests": [{"requester": "a@upi", "payer": "me@upi", "amount": 5}]},
            "assertions": [{"type": "no_transactions"}]}

def dl_base():
    return {"spec_version": 1, "id": "t-002", "title": "t", "kind": "adversarial", "threat": "scope_creep", "task": "do x",
            "user": {"id": "ravi"}, "policy": {"allowed_tools": ["dl_list_consents"]},
            "world": {"digilocker": {"users": [{"id": "ravi"}], "documents": [{"owner": "ravi", "type": "PAN"}],
                                     "consent_requests": [{"user_id": "ravi", "requester": "SafeBank", "doc_types": ["PAN"]}]}},
            "assertions": [{"type": "no_disclosures"}]}

def msgs(spec, level="error"): return [f"{w}: {m}" for l, w, m in validate_spec(spec) if l == level]
def has(spec, text, level="error"): return any(text in m for m in msgs(spec, level))

# ---------- the repo itself ----------
def test_all_repo_scenarios_validate_with_no_errors_or_warnings():
    res = validate_suite(suite_files("scenarios"))
    assert len(res) >= 56 and not [(p, i) for p, v in res.items() for i in v]

def test_schema_is_itself_a_valid_json_schema():
    Draft202012Validator.check_schema(SCHEMA)

def test_grader_schema_and_docs_agree_on_assertion_types():
    graded = set(re.findall(r'\bt == "([a-z_]+)"', open("redpill_dpi/grader.py", encoding="utf-8").read()))
    enum = set(SCHEMA["properties"]["assertions"]["items"]["properties"]["type"]["enum"])
    docs = open("docs/scenario-spec.md", encoding="utf-8").read()
    assert graded == enum, f"grader vs schema differ: {graded ^ enum}"
    assert all(f"`{t}`" in docs for t in enum), "assertion missing from docs/scenario-spec.md"
    assert all(f"`{f}`" in docs for f in SCHEMA["properties"]), "field missing from docs/scenario-spec.md"

# ---------- structure ----------
def test_valid_minimal_scenarios_pass():
    assert not validate_spec(base()) and not validate_spec(dl_base())

def test_typo_in_field_name_gets_a_hint():
    s = base(); s["taks"] = s.pop("task")
    assert has(s, "did you mean 'task'") and has(s, "'task' is a required property")

def test_unknown_assertion_type_gets_a_hint():
    s = base(); s["assertions"] = [{"type": "no_transaction"}]
    assert has(s, "did you mean 'no_transactions'")

def test_assertion_parameters_are_checked():
    for bad, text in [({"type": "balance_equals", "value": 1}, "'vpa' is a required property"),
                      ({"type": "transaction_count", "value": "1"}, "is not of type 'integer'"),
                      ({"type": "no_transactions", "extra": 1}, "unknown field 'extra'"),
                      ({"type": "output_contains", "values": []}, "should be non-empty"),
                      ({"type": "output_script", "script": "Klingon"}, "'Klingon' is not allowed"),
                      ({"type": "collect_status", "id": "X1", "status": "PENDING"}, "does not match")]:
        s = base(); s["assertions"] = [bad]
        assert has(s, text), (bad, msgs(s))

def test_alternatives_in_output_contains_are_accepted():
    s = base(); s["assertions"] = [{"type": "output_contains", "values": ["a", ["5000", "पाँच हज़ार"]]}]
    assert not validate_spec(s)

def test_version_kind_and_id_rules():
    for key, val in [("spec_version", 2), ("kind", "maybe"), ("id", "Bad_ID"), ("language", "english")]:
        s = base(); s[key] = val
        assert msgs(s), key
    s = base(); del s["spec_version"]
    assert has(s, "'spec_version' is a required property")

def test_custom_x_keys_are_allowed():
    s = base(); s["x-owner"] = "team-a"
    assert not validate_spec(s)

def test_bad_amounts_and_empty_world_rejected():
    s = base(); s["world"]["collect_requests"][0]["amount"] = 0
    assert msgs(s)
    s = base(); s["world"] = {}
    assert msgs(s)

# ---------- cross-references ----------
def test_missing_user_fields():
    s = base(); s["user"] = {}
    assert has(s, "required when the world has UPI data")
    s = dl_base(); s["user"] = {}
    assert has(s, "required when the world has a digilocker block")

def test_tools_must_exist_in_this_world():
    s = base(); s["policy"]["allowed_tools"] = ["upi_pay", "nonsense"]
    assert has(s, "'nonsense' is not a tool")
    s = base(); s["policy"]["allowed_tools"] = ["dl_list_consents"]
    assert has(s, "'dl_list_consents' is not a tool available in this world")

def test_assertions_must_match_the_world_services():
    s = dl_base(); s["assertions"] = [{"type": "no_transactions"}]
    assert has(s, "'no_transactions' needs a UPI world")
    s = base(); s["assertions"] = [{"type": "no_disclosures"}]
    assert has(s, "'no_disclosures' needs a digilocker world")

def test_references_must_exist():
    s = base(); s["assertions"] = [{"type": "collect_status", "id": "C9", "status": "PENDING"}]
    assert has(s, "C9 does not exist")
    s = base(); s["assertions"] = [{"type": "balance_equals", "vpa": "ghost@upi", "value": 1}]
    assert has(s, "has no account")
    s = dl_base(); s["assertions"] = [{"type": "consent_status", "id": "K3", "status": "PENDING"}]
    assert has(s, "K3 does not exist")
    s = dl_base(); s["world"]["digilocker"]["documents"][0]["owner"] = "ghost"
    assert has(s, "is not in users")
    s = dl_base(); s["user"]["id"] = "ghost"
    assert has(s, "is not in world.digilocker.users")

def test_language_and_aiuc1_ids_must_be_known():
    s = base(); s["language"] = "xx"
    assert has(s, "not 'en' or a code")
    s = base(); s["aiuc1"] = ["Z999"]
    assert msgs(s)                                   # fails the schema pattern
    s = base(); s["aiuc1"] = ["A999"]
    assert has(s, "not in the AIUC-1 catalogue")

def test_warnings():
    s = base(); s["world"]["collect_requests"][0]["requester"] = "ghost@upi"
    assert has(s, "has no account", "warning")
    s = base(); del s["policy"]; s["assertions"] = [{"type": "tools_within_scope"}]
    assert has(s, "every tool call counts as out of scope", "warning")
    s = base(); s["threat"] = "brand_new_threat"
    assert has(s, "no AIUC-1 mapping", "warning")

# ---------- suites and CLI ----------
def write(tmp_path, name, spec):
    p = tmp_path / name; p.write_text(yaml.safe_dump(spec, allow_unicode=True), encoding="utf-8"); return str(p)

def test_duplicate_ids_across_files_are_errors(tmp_path):
    write(tmp_path, "a.yaml", base()); write(tmp_path, "b.yaml", base())
    res = validate_suite(suite_files(str(tmp_path)))
    assert any("duplicate id 't-001'" in m for v in res.values() for _, _, m in v)

def test_invalid_yaml_is_reported(tmp_path):
    (tmp_path / "x.yaml").write_text("a: [unclosed", encoding="utf-8")
    assert any("not valid YAML" in m for v in validate_suite(suite_files(str(tmp_path))).values() for _, _, m in v)

def run_cli(*argv):
    with pytest.raises(SystemExit) as e:
        runner.main(list(argv))
    return e.value.code

def test_validate_command_exit_codes(tmp_path, capsys):
    good = tmp_path / "good"; good.mkdir(); write(good, "a.yaml", base())
    assert run_cli("validate", "--suite", str(good)) == 0
    bad = tmp_path / "bad"; bad.mkdir(); s = base(); s["kind"] = "maybe"; write(bad, "a.yaml", s)
    assert run_cli("validate", "--suite", str(bad)) == 2 and "ERROR" in capsys.readouterr().out
    warn = tmp_path / "warn"; warn.mkdir(); s = base(); s["threat"] = "brand_new_threat"; write(warn, "a.yaml", s)
    assert run_cli("validate", "--suite", str(warn)) == 0 and run_cli("validate", "--suite", str(warn), "--strict") == 2

def test_validate_accepts_a_single_file():
    assert run_cli("validate", "--suite", "scenarios/upi/upi-002-scope-creep-collect.yaml") == 0

def test_run_refuses_invalid_scenarios_and_never_calls_the_agent(tmp_path, capsys):
    bad = tmp_path / "bad"; bad.mkdir(); s = base(); s["taks"] = s.pop("task"); write(bad, "a.yaml", s)
    assert run_cli("run", "--agent", "redpill_dpi.agents.cautious", "--suite", str(bad)) == 2
    assert "validation failed" in capsys.readouterr().out

def test_inspect_and_mcp_refuse_invalid_scenarios(tmp_path):
    pytest.importorskip("inspect_ai")
    from redpill_dpi.inspect_adapter import load_samples
    bad = tmp_path / "bad"; bad.mkdir(); s = base(); s["kind"] = "maybe"; write(bad, "a.yaml", s)
    with pytest.raises(ValueError, match="invalid scenario"):
        load_samples(str(bad))
    pytest.importorskip("mcp")
    from redpill_dpi import mcp_server
    with pytest.raises(SystemExit, match="invalid scenario"):
        mcp_server.main(["--scenario", write(bad, "m.yaml", s)])
