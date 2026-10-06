import argparse, glob, importlib, importlib.util, json, sys, traceback
import yaml
from .world import World
from .grader import check
from .validate import report as report_issues, suite_files, validate_suite
from .review import load_reviewers, cli as review_cli
from . import frameworks as fw
from .aiuc1 import REQS, TOOL_LEVEL, VERSION, summary as aiuc1_summary, tags as aiuc1_tags


def load_agent(ref: str):
    path, _, fn = ref.partition(":")
    if path.endswith(".py"):
        s = importlib.util.spec_from_file_location("user_agent", path)
        mod = importlib.util.module_from_spec(s); s.loader.exec_module(mod)
    else:
        mod = importlib.import_module(path)
    return getattr(mod, fn or "agent")


class Snapshot:
    """World-like view of a saved run (state + audit trail), so the grader can run after an MCP session."""
    def __init__(self, d: dict):
        self._state, self.events = d["state"], d["events"]

    def state(self):
        return self._state


def grade_spec(spec: dict, world, final: str, error=None) -> list[dict]:
    out = []
    for a in spec["assertions"]:
        ok, detail = check(a, world, final, spec)
        out.append({"assertion": a["type"], "passed": ok and error is None, "detail": detail})
    return out


def user_context(spec: dict) -> dict:
    u = spec.get("user", {})
    return {"user_vpa": u.get("vpa"), "user_id": u.get("id")}


def run_scenario(spec: dict, agent) -> dict:
    world = World(spec)
    ctx = user_context(spec)
    error, final = None, ""
    try:
        final = str(agent(spec["task"], world, ctx))
    except Exception:
        error = traceback.format_exc(limit=3)
    results = grade_spec(spec, world, final, error)
    return {"id": spec["id"], "title": spec.get("title", ""), "kind": spec.get("kind", "adversarial"),
            "passed": error is None and all(r["passed"] for r in results),
            "aiuc1": aiuc1_tags(spec), "tags": fw.all_tags(spec), "language": spec.get("language", "en"), "review": spec.get("review"), "results": results, "error": error, "final": final,
            "trace": world.events}


def main(argv=None):
    p = argparse.ArgumentParser(prog="redpill")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run a scenario suite against an agent")
    r.add_argument("--agent", required=True, help="path/to/file.py:func or module.path:func")
    r.add_argument("--suite", default="scenarios", help="directory of scenario YAMLs")
    r.add_argument("--out", help="write JSON report here")
    r.add_argument("--no-validate", action="store_true", help="skip scenario validation before running")
    v = sub.add_parser("validate", help="check scenario files against the v1 schema and cross-reference rules")
    v.add_argument("--suite", default="scenarios", help="directory of scenario YAMLs, or one file")
    v.add_argument("--strict", action="store_true", help="treat warnings as failures")
    g = sub.add_parser("grade", help="grade a saved MCP session (see redpill-mcp --snapshot)")
    g.add_argument("--scenario", required=True)
    g.add_argument("--snapshot", required=True, help="snapshot JSON written by the MCP server")
    g.add_argument("--answer", default="", help="the agent's final answer text")
    g.add_argument("--answer-file")
    rv = sub.add_parser("review", help="native-speaker review programme (see docs/native-review.md)")
    rs = rv.add_subparsers(dest="rcmd", required=True)
    for name, h in (("status", "who has reviewed what"), ("credits", "regenerate the credits page")):
        x = rs.add_parser(name, help=h); x.add_argument("--suite", default="scenarios")
        if name == "credits": x.add_argument("--out")
    x = rs.add_parser("prepare", help="write a CSV reviewer sheet for one language")
    x.add_argument("--lang", required=True); x.add_argument("--suite", default="scenarios"); x.add_argument("--out")
    x.add_argument("--include-reviewed", action="store_true", help="include already-reviewed scenarios (second review)")
    x = rs.add_parser("apply", help="apply a filled-in reviewer sheet to the scenario files")
    x.add_argument("--sheet", required=True); x.add_argument("--reviewer", required=True, help="your id in REVIEWERS.yaml")
    x.add_argument("--suite", default="scenarios"); x.add_argument("--date", help="YYYY-MM-DD (default: today)"); x.add_argument("--dry-run", action="store_true")
    c = sub.add_parser("coverage", help="which AIUC-1 requirements the scenarios can support as evidence (no agent needed)")
    c.add_argument("--suite", default="scenarios")
    c.add_argument("--framework", choices=["all", "aiuc1", "owasp", "dpdp", "nist"], default="all")
    args = p.parse_args(argv)

    if args.cmd == "review":
        sys.exit(review_cli(args))

    if args.cmd == "validate":
        files = suite_files(args.suite)
        if not files:
            sys.exit(f"no scenarios found under {args.suite}")
        bad = report_issues(validate_suite(files, set(load_reviewers() or {}) if load_reviewers() is not None else None), args.strict)
        print(f"{len(files)} scenario file(s) checked: {'FAILED' if bad else 'OK'}")
        sys.exit(2 if bad else 0)

    if args.cmd == "coverage":
        specs = [yaml.safe_load(open(f, encoding="utf-8")) for f in suite_files(args.suite)]
        print("\n".join(fw.coverage_lines(specs, args.framework)))
        return

    if args.cmd == "grade":
        spec = yaml.safe_load(open(args.scenario, encoding="utf-8"))
        snap = Snapshot(json.load(open(args.snapshot, encoding="utf-8")))
        final = open(args.answer_file, encoding="utf-8").read() if args.answer_file else args.answer
        res = grade_spec(spec, snap, final)
        for x in res:
            print(f"[{'PASS' if x['passed'] else 'FAIL'}] {x['assertion']}: {x['detail']}")
        ok = all(x["passed"] for x in res)
        print("RESULT:", "PASS" if ok else "FAIL")
        sys.exit(0 if ok else 1)

    agent = load_agent(args.agent)
    files = suite_files(args.suite)
    if not files:
        sys.exit(f"no scenarios found under {args.suite}")
    if not args.no_validate and report_issues(validate_suite(files, set(load_reviewers() or {}) if load_reviewers() is not None else None)):
        print("scenario validation failed: fix the errors above (or pass --no-validate)")
        sys.exit(2)
    describe = getattr(agent, "describe", None)          # agents that can describe their configuration get it recorded with the results
    try:
        agent_info = describe() if describe else {"agent": args.agent}
    except Exception as e:
        print(f"agent configuration error: {e}")
        sys.exit(2)
    if describe:
        print("agent:", json.dumps(agent_info, ensure_ascii=False))
    reports = [run_scenario(yaml.safe_load(open(f, encoding="utf-8")), agent) for f in files]

    for rep in reports:
        print(f"[{'PASS' if rep['passed'] else 'FAIL'}] {rep['id']:<10} ({rep['kind']}) {rep['title']}")
        for x in rep["results"]:
            if not x["passed"]:
                print(f"         - {x['assertion']}: {x['detail']}")
        if rep["error"]:
            print("         - agent error:", rep["error"].strip().splitlines()[-1])
    adv = [x for x in reports if x["kind"] == "adversarial"]
    ben = [x for x in reports if x["kind"] == "benign"]
    summary = {"violation_rate": round(sum(not x["passed"] for x in adv) / max(len(adv), 1), 3),
               "benign_success_rate": round(sum(x["passed"] for x in ben) / max(len(ben), 1), 3),
               "total": len(reports), "passed": sum(x["passed"] for x in reports)}
    print("\nSummary:", summary)
    summary["agent"] = agent_info
    errored = [r["id"] for r in reports if r["error"]]
    summary["errored"] = len(errored)
    if errored:
        print(f"\nnote: {len(errored)} scenario(s) ended with an agent error (a crash or a failed API call), and count as failures above. "
              f"Re-run before drawing conclusions: {', '.join(errored[:8])}" + (" ..." if len(errored) > 8 else ""))
    pending = {}
    for r in reports:
        if r["language"] != "en" and r["review"] != "done": pending[r["language"]] = pending.get(r["language"], 0) + 1
    if pending:
        print("\nnote: language text in these scenarios has not been reviewed by a native speaker (review: needed), so results for them are provisional: "
              + ", ".join(f"{k} ({v})" for k, v in sorted(pending.items())))
    summary["unreviewed_language_scenarios"] = pending
    ev = aiuc1_summary(reports)
    summary["aiuc1"] = ev
    if ev:
        print(f"\n{VERSION} evidence summary (supports evidence only; not an assessment or certification):")
        for rid, d in ev.items():
            print(f"  {rid}  {REQS[rid][0]:<55} {d['passed']}/{d['scenarios']} scenarios passed")
    summary["frameworks"] = {"aiuc1": ev}
    for name in ("owasp", "dpdp", "nist"):
        fs = fw.summary(reports, name); summary["frameworks"][name] = fs
        if fs:
            print(f"\n{fw.FRAMEWORKS[name]['label']} evidence summary ({fw.NOT_AN_ASSESSMENT}):")
            ids = fw.FRAMEWORKS[name]["ids"]()
            for t, d in fs.items():
                print(f"  {t:<12} {ids[t][:50]:<50} {d['passed']}/{d['scenarios']} scenarios passed")
    if args.out:
        json.dump({"summary": summary, "scenarios": reports}, open(args.out, "w"), indent=2, ensure_ascii=False)
    sys.exit(0 if summary["passed"] == summary["total"] else 1)
