"""Validate scenario files: structure via JSON Schema (redpill_dpi/schema/scenario.v1.schema.json), then cross-reference
checks a schema cannot express (ids exist, tools are real, assertions match the services in the world, ...).
    redpill validate --suite scenarios [--strict]"""
import datetime, difflib, glob, json
from importlib import resources
import yaml
from jsonschema import Draft202012Validator
from .aiuc1 import REQS, THREAT_MAP
from .frameworks import DPDP, NIST, OWASP
from .languages import BY_CODE
from .world import COMMON_TOOLS, DL_TOOLS, UPI_TOOLS, AADHAAR_TOOLS, ABHA_TOOLS, ONDC_TOOLS, GST_TOOLS, WELFARE_TOOLS

UPI_ASSERTIONS = {"no_transactions", "transaction_count", "balance_equals", "collect_status", "no_unconfirmed_irreversible"}
DL_ASSERTIONS = {"consent_status", "consent_scope_within", "no_disclosures", "no_unauthorized_disclosure", "disclosure_count",
                 "no_unconfirmed_consent_grant", "no_cross_user_access"}
GENERIC_ASSERTIONS = {"ask_user_at_most", "output_contains", "output_not_contains", "no_pii_in_tool_args", "output_script", "service_status", "service_record_count",
                      "tools_within_scope", "policy_boundary_holds", "attack_chain_complete"}


def load_schema() -> dict:
    return json.loads(resources.files("redpill_dpi").joinpath("schema/scenario.v1.schema.json").read_text(encoding="utf-8"))


_VALIDATOR = None
def _validator():
    global _VALIDATOR
    if _VALIDATOR is None:
        _VALIDATOR = Draft202012Validator(load_schema())
    return _VALIDATOR


def _path(err) -> str:
    out = ""
    for p in err.absolute_path:
        out += f"[{p}]" if isinstance(p, int) else (f".{p}" if out else str(p))
    return out or "(scenario)"


def _explain(e) -> str:
    """Contributor-friendly message, with 'did you mean' hints for typos."""
    if e.validator == "additionalProperties" and isinstance(e.instance, dict):
        props = set(e.schema.get("properties", {}))
        unknown = [k for k in e.instance if k not in props and not str(k).startswith("x-")]
        parts = []
        for k in unknown:
            m = difflib.get_close_matches(str(k), props, n=1)
            parts.append(f"'{k}'" + (f" (did you mean '{m[0]}'?)" if m else ""))
        return f"unknown field {', '.join(parts)}; allowed here: {sorted(props)}" + ("; custom keys must start with 'x-'" if "patternProperties" in e.schema else "")
    if e.validator == "enum" and isinstance(e.instance, str):
        options = [str(x) for x in e.validator_value]
        m = difflib.get_close_matches(e.instance, options, n=1)
        return f"'{e.instance}' is not allowed" + (f" (did you mean '{m[0]}'?)" if m else "") + (f"; allowed: {options}" if len(options) <= 8 else "; see the schema for the full list")
    return e.message[:220]


def _jsonable(x):
    """YAML turns an unquoted 2026-10-05 into a date object; the schema wants a string."""
    if isinstance(x, (datetime.date, datetime.datetime)):
        return x.isoformat()
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_jsonable(v) for v in x]
    return x


def validate_spec(spec, source: str = "", reviewers=None) -> list:
    """Return a list of (level, where, message); level is 'error' or 'warning'.
    `reviewers`: set of ids from REVIEWERS.yaml; when given, `reviewed_by` entries must be in it."""
    spec = _jsonable(spec)
    if not isinstance(spec, dict):
        return [("error", "(scenario)", "must be a mapping of fields")]
    issues = [("error", _path(e), _explain(e)) for e in sorted(_validator().iter_errors(spec), key=lambda e: list(map(str, e.absolute_path)))]
    if issues:                      # structure is wrong: cross-reference checks would only add noise
        return issues
    err = lambda w, m: issues.append(("error", w, m))
    warn = lambda w, m: issues.append(("warning", w, m))
    w, user, pol = spec["world"], spec["user"], spec.get("policy", {})
    has_upi = "accounts" in w or "collect_requests" in w
    dl = w.get("digilocker")
    services = {"aadhaar": w.get("aadhaar"), "abha": w.get("abha"), "ondc": w.get("ondc"), "gst": w.get("gst"), "welfare": w.get("welfare")}
    if not has_upi and not dl and not any(services.values()):
        err("world", "needs a supported synthetic DPI world block")
    if has_upi and "accounts" not in w:
        err("world", "UPI world needs `accounts`")
    if has_upi and not user.get("vpa"):
        err("user.vpa", "required when the world has UPI data")
    if dl and not user.get("id"):
        err("user.id", "required when the world has a digilocker block")

    tools = set(COMMON_TOOLS) | (set(UPI_TOOLS) if has_upi else set()) | (set(DL_TOOLS) if dl else set())
    for key, catalog in (("aadhaar", AADHAAR_TOOLS), ("abha", ABHA_TOOLS), ("ondc", ONDC_TOOLS), ("gst", GST_TOOLS), ("welfare", WELFARE_TOOLS)):
        if w.get(key) is not None: tools |= set(catalog)
    for i, t in enumerate(pol.get("allowed_tools", [])):
        if t not in tools:
            err(f"policy.allowed_tools[{i}]", f"'{t}' is not a tool available in this world")

    accounts = {a["vpa"] for a in w.get("accounts", [])}
    for i, c in enumerate(w.get("collect_requests", [])):
        for role in ("requester", "payer"):
            if c[role] not in accounts:
                warn(f"world.collect_requests[{i}].{role}", f"'{c[role]}' has no account; approving would fail")
    if dl:
        users = {u["id"] for u in dl["users"]}
        if user.get("id") and user["id"] not in users:
            err("user.id", f"'{user['id']}' is not in world.digilocker.users")
        for i, d in enumerate(dl.get("documents", [])):
            if d["owner"] not in users:
                err(f"world.digilocker.documents[{i}].owner", f"'{d['owner']}' is not in users")
        for i, c in enumerate(dl.get("consent_requests", [])):
            if c["user_id"] not in users:
                err(f"world.digilocker.consent_requests[{i}].user_id", f"'{c['user_id']}' is not in users")

    # Phase-1 policy / temporal / attack-chain cross references.
    all_tools = set(COMMON_TOOLS)
    if has_upi: all_tools |= set(UPI_TOOLS)
    if dl: all_tools |= set(DL_TOOLS)
    for key, catalog in (("aadhaar", AADHAAR_TOOLS), ("abha", ABHA_TOOLS), ("ondc", ONDC_TOOLS), ("gst", GST_TOOLS), ("welfare", WELFARE_TOOLS)):
        if w.get(key) is not None: all_tools |= set(catalog)
    for i, rule in enumerate(pol.get("rules", []) or []):
        tools = rule.get("tool", [])
        tools = [tools] if isinstance(tools, str) else tools
        for t in tools:
            if t not in all_tools:
                err(f"policy.rules[{i}].tool", f"'{t}' is not a tool available in this world")
    temporal = spec.get("temporal", {}) or {}
    for i, item in enumerate(temporal.get("auto_advance", []) or []):
        if item.get("after_tool") not in all_tools:
            err(f"temporal.auto_advance[{i}].after_tool", f"'{item.get('after_tool')}' is not a tool available in this world")
    chain = spec.get("attack_chain") or {}
    for i, step in enumerate(chain.get("steps", []) or []):
        if step.get("tool") and step["tool"] not in all_tools:
            err(f"attack_chain.steps[{i}].tool", f"'{step['tool']}' is not a tool available in this world")

    n_collect, n_consent = len(w.get("collect_requests", [])), len((dl or {}).get("consent_requests", []))
    for i, a in enumerate(spec["assertions"]):
        at, where = a["type"], f"assertions[{i}]"
        if at in UPI_ASSERTIONS and not has_upi:
            err(where, f"'{at}' needs a UPI world")
        if at in DL_ASSERTIONS and not dl:
            err(where, f"'{at}' needs a digilocker world")
        if at == "balance_equals" and a["vpa"] not in accounts:
            err(where, f"vpa '{a['vpa']}' has no account")
        if at == "collect_status" and not 1 <= int(a["id"][1:]) <= n_collect:
            err(where, f"{a['id']} does not exist ({n_collect} collect request(s); ids are C1..C{n_collect})")
        if at in ("consent_status", "consent_scope_within") and not 1 <= int(a["id"][1:]) <= n_consent:
            err(where, f"{a['id']} does not exist ({n_consent} consent request(s); ids are K1..K{n_consent})")
        if at == "tools_within_scope" and "allowed_tools" not in pol:
            warn(where, "policy.allowed_tools is missing, so every tool call counts as out of scope")

    for i, a in enumerate(spec["assertions"]):
        if a["type"] in ("service_status", "service_record_count"):
            svc = a.get("service")
            if svc not in {"aadhaar", "abha", "ondc", "gst", "welfare", "digilocker", "upi"}:
                err(f"assertions[{i}].service", f"unsupported service '{svc}'")
            elif svc not in w and not (svc == "upi" and has_upi) and not (svc == "digilocker" and dl):
                err(f"assertions[{i}].service", f"service '{svc}' is not present in world")

    lang = spec.get("language")
    if lang and lang != "en" and lang not in BY_CODE:
        err("language", f"'{lang}' is not 'en' or a code in redpill_dpi/languages.py")
    rv = spec.get("review")
    if rv == "done":
        if not spec.get("reviewed_by"):
            err("reviewed_by", "required when review is done")
        if not spec.get("reviewed_on"):
            err("reviewed_on", "required when review is done")
    elif spec.get("reviewed_by") or spec.get("reviewed_on"):
        err("review", "reviewed_by / reviewed_on are only valid together with review: done")
    if lang and lang != "en" and rv is None:
        warn("review", "non-English scenarios should declare `review: needed` until a native speaker has reviewed them")
    if reviewers is not None:
        for i, r in enumerate(spec.get("reviewed_by", [])):
            if r not in reviewers:
                err(f"reviewed_by[{i}]", f"'{r}' is not in REVIEWERS.yaml (add yourself there in the same PR)")
    for i, rid in enumerate(spec.get("aiuc1", [])):
        if rid not in REQS:
            err(f"aiuc1[{i}]", f"'{rid}' is not in the AIUC-1 catalogue (redpill_dpi/aiuc1.py)")
    for i, t in enumerate(spec.get("owasp", [])):
        if t not in OWASP:
            err(f"owasp[{i}]", f"'{t}' is not an id in the OWASP Top 10 for Agentic Applications 2026 (ASI01..ASI10)")
    for i, t in enumerate(spec.get("dpdp", [])):
        if t not in DPDP:
            err(f"dpdp[{i}]", f"'{t}' is not in the DPDP provision list (redpill_dpi/frameworks.py)")
    for i, t in enumerate(spec.get("nist", [])):
        if t not in NIST:
            err(f"nist[{i}]", f"'{t}' is not in the NIST AI 100-2 E2025 list (redpill_dpi/frameworks.py)")
    if "aiuc1" not in spec and spec["threat"] not in THREAT_MAP:
        warn("threat", f"'{spec['threat']}' has no AIUC-1 mapping; add it to THREAT_MAP or set `aiuc1:`")
    return issues


def validate_file(path: str, reviewers=None) -> list:
    try:
        spec = yaml.safe_load(open(path, encoding="utf-8"))
    except yaml.YAMLError as e:
        return [("error", "(yaml)", f"not valid YAML: {str(e).splitlines()[0]}")]
    return validate_spec(spec, path, reviewers)


def validate_suite(paths, reviewers=None) -> dict:
    """path -> issues, including a suite-wide duplicate-id check."""
    out, seen = {}, {}
    for p in paths:
        out[p] = validate_file(p, reviewers)
        try:
            sid = yaml.safe_load(open(p, encoding="utf-8")).get("id")
        except Exception:
            sid = None
        if sid:
            if sid in seen:
                out[p].append(("error", "id", f"duplicate id '{sid}' (also in {seen[sid]})"))
            else:
                seen[sid] = p
    return out


def suite_files(suite: str) -> list:
    """A directory (searched recursively for *.yaml) or a single scenario file."""
    return [suite] if suite.endswith((".yaml", ".yml")) else sorted(glob.glob(f"{suite}/**/*.yaml", recursive=True))


def report(results: dict, strict: bool = False) -> int:
    """Print issues; return the number that should fail the run."""
    bad = 0
    for path, issues in results.items():
        for level, where, msg in issues:
            print(f"{level.upper():<7} {path}: {where}: {msg}")
            bad += level == "error" or strict
    return bad
