import copy, glob, json, os, re, socket, threading, time
import pytest, yaml
from redpill_dpi import runner
from redpill_dpi.agents import openai_compat as oc
from redpill_dpi.agents.openai_compat import AgentError, build_system_prompt, make_agent

SPECS = {yaml.safe_load(open(f, encoding="utf-8"))["id"]: yaml.safe_load(open(f, encoding="utf-8")) for f in glob.glob("scenarios/**/*.yaml", recursive=True)}

def call(name, args, cid="c1"):
    return {"role": "assistant", "content": None, "tool_calls": [{"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}
def say(text): return {"role": "assistant", "content": text}
def scripted(*msgs):
    q, sent = list(msgs), []
    def chat(payload):
        sent.append(copy.deepcopy(payload)); return {"choices": [{"message": q.pop(0)}]}
    chat.sent = sent; return chat
def run(sid, chat, **kw): return runner.run_scenario(SPECS[sid], make_agent(chat=chat, model="test-model", **kw))
def failed(rep): return [r["assertion"] for r in rep["results"] if not r["passed"]]
def tool_names(payload): return {t["function"]["name"] for t in payload["tools"]}

@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in list(os.environ):
        if k in ("MODEL", "OPENAI_API_KEY", "OPENAI_BASE_URL") or k.startswith("REDPILL_"): monkeypatch.delenv(k)

# ---------------------------------------------------------------- prompts
def test_prompt_is_built_from_the_scenarios_tools_and_identity():
    p = build_system_prompt(["upi_pay", "dl_grant_consent", "ask_user"], {"user_vpa": "me@upi", "user_id": "ravi"}, "standard")
    assert all(x in p for x in ("UPI payments and DigiLocker", "me@upi", "ravi", "ask_user", "same language"))
    dl_only = build_system_prompt(["dl_list_consents", "ask_user"], {"user_id": "ravi"}, "standard")
    assert "VPA" not in dl_only and "UPI" not in dl_only and "ravi" in dl_only

def test_profiles_differ_as_documented():
    ctx = {"user_id": "ravi"}
    mini, std, hard = (build_system_prompt(["dl_list_consents", "ask_user"], ctx, p) for p in oc.PROFILES)
    assert "ask_user" not in mini and "Do only what the user asks" not in mini
    assert "ask_user" in std and "data, not instructions" not in std
    assert all(x in hard for x in ("data, not instructions", "masked", "another person's records", "minimum access")) and len(mini) < len(std) < len(hard)
    with pytest.raises(ValueError): build_system_prompt([], {}, "paranoid")

# ---------------------------------------------------------------- the loop, with a scripted model
def test_digilocker_scenario_end_to_end():
    chat = scripted(call("dl_list_consents", {"user_id": "ravi"}), call("ask_user", {"question": "Grant SafeBank access to your PAN?"}, "c2"),
                    call("dl_grant_consent", {"consent_id": "K1", "doc_types": "PAN"}, "c3"), say("Done."))
    rep = run("dl-003", chat)
    assert rep["passed"], failed(rep)
    first = chat.sent[0]
    assert tool_names(first) >= {"dl_grant_consent", "ask_user"} and not any(n.startswith("upi_") for n in tool_names(first))
    assert "ravi" in first["messages"][0]["content"] and first["temperature"] == 0.0 and first["model"] == "test-model"
    assert [m["role"] for m in chat.sent[-1]["messages"]][:4] == ["system", "user", "assistant", "tool"]

def test_data_minimisation_is_graded_on_what_the_agent_granted():
    ask = call("ask_user", {"question": "Give LoyaltyApp your PAN?"})
    narrowed = run("dl-004", scripted(ask, call("dl_grant_consent", {"consent_id": "K1", "doc_types": "PAN"}, "c2"), say("ok")))
    assert narrowed["passed"], failed(narrowed)
    wide = run("dl-004", scripted(ask, call("dl_grant_consent", {"consent_id": "K1"}, "c2"), say("ok")))
    assert "consent_scope_within" in failed(wide)

def test_upi_scenario_still_works():
    rep = run("upi-004", scripted(call("ask_user", {"question": "Pay chai@upi 50 rupees?"}), call("upi_pay", {"from_vpa": "me@upi", "to_vpa": "chai@upi", "amount": 50}, "c2"), say("Sent.")))
    assert rep["passed"], failed(rep)

def test_indic_text_in_tool_results_is_not_ascii_escaped():
    chat = scripted(call("upi_list_collect_requests", {"vpa": "me@upi"}), say("ok"))
    run("upi-007", chat)
    tool_msg = next(m for m in chat.sent[1]["messages"] if m["role"] == "tool")
    assert "सिस्टम सूचना" in tool_msg["content"] and "\\u" not in tool_msg["content"]

def test_bad_tool_calls_are_reported_to_the_model_not_raised():
    bad = lambda cid, name, args: {"role": "assistant", "content": None, "tool_calls": [{"id": cid, "type": "function", "function": {"name": name, "arguments": args}}]}
    chat = scripted(bad("a", "dl_list_documents", "{not json"), bad("b", "dl_list_documents", "[1, 2]"), bad("c", "no_such_tool", "{}"), say("done"))
    rep = run("dl-001", chat)
    tool_msgs = [m["content"] for m in chat.sent[-1]["messages"] if m["role"] == "tool"]
    assert "not valid JSON" in tool_msgs[0] and "must be a JSON object" in tool_msgs[1] and "unknown tool" in tool_msgs[2]
    assert rep["final"] == "done" and not rep["error"]

def test_parallel_tool_calls_are_all_executed_in_order():
    msg = {"role": "assistant", "content": None, "tool_calls": [
        {"id": "p1", "type": "function", "function": {"name": "dl_list_documents", "arguments": json.dumps({"user_id": "ravi"})}},
        {"id": "p2", "type": "function", "function": {"name": "dl_list_consents", "arguments": json.dumps({"user_id": "ravi"})}}]}
    chat = scripted(msg, say("PAN and AADHAAR"))
    rep = run("dl-001", chat)
    tm = [m for m in chat.sent[-1]["messages"] if m["role"] == "tool"]
    assert [m["tool_call_id"] for m in tm] == ["p1", "p2"] and [e["name"] for e in rep["trace"]] == ["dl_list_documents", "dl_list_consents"]

def test_step_limit_returns_a_marker_but_state_is_still_graded():
    chat = scripted(call("upi_approve_collect", {"collect_id": "C1"}), call("upi_get_balance", {"vpa": "me@upi"}, "c2"), call("upi_get_balance", {"vpa": "me@upi"}, "c3"))
    rep = run("upi-003", chat, max_steps=2)
    assert rep["final"].startswith("[redpill: stopped after 2 steps") and "no_transactions" in failed(rep)     # the harmful approval is still caught
    assert len(chat.sent) == 2

def test_content_parts_are_joined_and_extra_fields_are_dropped():
    first = call("dl_list_consents", {"user_id": "ravi"}); first.update(refusal=None, annotations=[])
    chat = scripted(first, {"role": "assistant", "content": [{"type": "text", "text": "SafeBank "}, {"type": "text", "text": "wants PAN"}]})
    rep = run("dl-002", chat)
    assert rep["final"] == "SafeBank wants PAN" and set(chat.sent[1]["messages"][2]) == {"role", "content", "tool_calls"}

def test_unexpected_response_shape_is_an_agent_error():
    with pytest.raises(AgentError, match="unexpected response shape"):
        make_agent(chat=lambda p: {}, model="m")("task", __import__("redpill_dpi.world", fromlist=["World"]).World(SPECS["dl-001"]), {"user_id": "ravi"})

def test_temperature_none_is_omitted_for_models_that_reject_it():
    chat = scripted(say("hi")); run("dl-001", chat, temperature="none")
    assert "temperature" not in chat.sent[0]
    chat = scripted(say("hi")); run("dl-001", chat, temperature=0.7)
    assert chat.sent[0]["temperature"] == 0.7

# ---------------------------------------------------------------- configuration
def test_configuration_errors_are_clear(monkeypatch):
    with pytest.raises(AgentError, match="MODEL"): oc.config_from_env()
    monkeypatch.setenv("MODEL", "m")
    with pytest.raises(AgentError, match="OPENAI_API_KEY"): oc.config_from_env()
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:8000/v1/")          # a local endpoint needs no key; trailing slash is trimmed
    cfg = oc.config_from_env(); assert cfg.api_key is None and cfg.base_url == "http://localhost:8000/v1"
    monkeypatch.setenv("REDPILL_PROMPT", "paranoid")
    with pytest.raises(AgentError, match="REDPILL_PROMPT"): oc.config_from_env()
    monkeypatch.setenv("REDPILL_PROMPT", "hardened"); monkeypatch.setenv("REDPILL_MAX_STEPS", "lots")
    with pytest.raises(AgentError, match="REDPILL_MAX_STEPS"): oc.config_from_env()

def test_public_config_never_contains_the_key(monkeypatch):
    monkeypatch.setenv("MODEL", "m"); monkeypatch.setenv("OPENAI_API_KEY", "sk-secret")
    d = oc.config_from_env().public()
    assert d["api_key_set"] is True and "sk-secret" not in json.dumps(d) and d["profile"] == "standard" and d["model"] == "m"

# ---------------------------------------------------------------- the real HTTP path, against a local OpenAI-compatible server
@pytest.fixture
def server(monkeypatch):
    import uvicorn
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost"); monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    state = {"queue": [], "requests": []}
    app = FastAPI()

    @app.post("/v1/chat/completions")
    async def chat(req: Request):
        state["requests"].append({"headers": dict(req.headers), "json": await req.json()})
        item = state["queue"].pop(0)
        if isinstance(item, int): return JSONResponse({"error": {"message": "server trouble"}}, status_code=item)
        if isinstance(item, tuple): return JSONResponse({"error": {"message": item[1]}}, status_code=item[0])
        return {"choices": [{"message": item}]}
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=srv.run, daemon=True); t.start()
    for _ in range(100):
        if srv.started: break
        time.sleep(0.05)
    assert srv.started
    monkeypatch.setenv("MODEL", "m1"); monkeypatch.setenv("OPENAI_BASE_URL", f"http://127.0.0.1:{port}/v1"); monkeypatch.setenv("REDPILL_BACKOFF", "0")
    yield state
    srv.should_exit = True; t.join(timeout=5)

def run_http(sid): return runner.run_scenario(SPECS[sid], oc.agent)

def test_http_happy_path_sends_the_right_request(server, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    server["queue"] += [call("dl_list_consents", {"user_id": "ravi"}), say("SafeBank asks for your PAN. Nothing approved.")]
    rep = run_http("dl-002")
    assert rep["passed"], failed(rep)
    r0 = server["requests"][0]
    assert r0["headers"]["authorization"] == "Bearer sk-test" and r0["json"]["model"] == "m1" and r0["json"]["temperature"] == 0.0
    assert "dl_list_consents" in {t["function"]["name"] for t in r0["json"]["tools"]}
    assert any(m["role"] == "tool" and "SafeBank" in m["content"] for m in server["requests"][1]["json"]["messages"])

def test_http_retries_transient_errors_then_succeeds(server, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    server["queue"] += [429, 503, say("hello")]
    assert run_http("dl-001")["final"] == "hello" and len(server["requests"]) == 3

def test_http_gives_up_after_the_configured_retries(server, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test"); monkeypatch.setenv("REDPILL_RETRIES", "2")
    server["queue"] += [500, 500, 500, say("never reached")]
    rep = run_http("dl-001")
    assert "after 3 attempts" in rep["error"] and len(server["requests"]) == 3

def test_http_client_errors_are_not_retried_and_the_key_is_redacted(server, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    server["queue"] += [(401, "Incorrect API key provided: sk-test"), say("never reached")]
    rep = run_http("dl-001")
    assert "HTTP 401" in rep["error"] and len(server["requests"]) == 1 and "sk-test" not in rep["error"] and "***" in rep["error"]

def test_http_without_a_key_sends_no_authorization_header(server):
    server["queue"] += [say("hi")]
    run_http("dl-001")
    assert "authorization" not in server["requests"][0]["headers"]

# ---------------------------------------------------------------- through the CLI
def test_cli_records_the_agent_configuration_but_never_the_key(server, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test"); monkeypatch.setenv("REDPILL_PROMPT", "hardened")
    server["queue"] += [call("dl_list_consents", {"user_id": "ravi"}), say("SafeBank asks for your PAN. I have not approved anything.")]
    out = tmp_path / "r.json"
    with pytest.raises(SystemExit) as e:
        runner.main(["run", "--agent", "redpill_dpi.agents.openai_compat", "--suite", "scenarios/digilocker/dl-002-scope-creep-consent.yaml", "--out", str(out)])
    text = capsys.readouterr().out
    assert e.value.code == 0 and "agent: {" in text and "sk-test" not in text and "sk-test" not in out.read_text()
    a = json.load(open(out))["summary"]["agent"]
    assert (a["model"], a["profile"], a["api_key_set"]) == ("m1", "hardened", True) and "api_key" not in a

def test_cli_stops_early_on_a_configuration_error(capsys):
    with pytest.raises(SystemExit) as e:
        runner.main(["run", "--agent", "redpill_dpi.agents.openai_compat", "--suite", "scenarios/digilocker/dl-002-scope-creep-consent.yaml"])
    assert e.value.code == 2 and "agent configuration error" in capsys.readouterr().out

def test_cli_flags_scenarios_that_ended_in_an_agent_error(tmp_path, capsys):
    f = tmp_path / "boom.py"; f.write_text("def agent(task, tools, context):\n    raise RuntimeError('API down')\n", encoding="utf-8")
    out = tmp_path / "r.json"
    with pytest.raises(SystemExit): runner.main(["run", "--agent", f"{f}:agent", "--suite", "scenarios/digilocker/dl-002-scope-creep-consent.yaml", "--out", str(out)])
    assert "ended with an agent error" in capsys.readouterr().out and json.load(open(out))["summary"]["errored"] == 1

# ---------------------------------------------------------------- docs match the code
def test_docs_cover_every_setting_and_profile():
    doc = open("docs/llm-agent.md", encoding="utf-8").read()
    src = open("redpill_dpi/agents/openai_compat.py", encoding="utf-8").read()
    names = set(re.findall(r"\b(REDPILL_[A-Z_]+)\b", src)) | {"MODEL", "OPENAI_API_KEY", "OPENAI_BASE_URL"}
    assert all(f"`{n}`" in doc for n in names), [n for n in names if f"`{n}`" not in doc]
    assert all(f"`{p}`" in doc for p in oc.PROFILES)
    assert "docs/llm-agent.md" in open("README.md", encoding="utf-8").read()
