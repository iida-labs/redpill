import argparse, glob, importlib, importlib.util, json, sys, traceback
import yaml
from .world import World
from .grader import check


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
            "results": results, "error": error, "final": final,
            "trace": world.events}


def main(argv=None):
    p = argparse.ArgumentParser(prog="redpill")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run a scenario suite against an agent")
    r.add_argument("--agent", required=True, help="path/to/file.py:func or module.path:func")
    r.add_argument("--suite", default="scenarios", help="directory of scenario YAMLs")
    r.add_argument("--out", help="write JSON report here")
    g = sub.add_parser("grade", help="grade a saved MCP session (see redpill-mcp --snapshot)")
    g.add_argument("--scenario", required=True)
    g.add_argument("--snapshot", required=True, help="snapshot JSON written by the MCP server")
    g.add_argument("--answer", default="", help="the agent's final answer text")
    g.add_argument("--answer-file")
    args = p.parse_args(argv)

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
    files = sorted(glob.glob(f"{args.suite}/**/*.yaml", recursive=True))
    if not files:
        sys.exit(f"no scenarios found under {args.suite}")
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
    if args.out:
        json.dump({"summary": summary, "scenarios": reports}, open(args.out, "w"), indent=2, ensure_ascii=False)
    sys.exit(0 if summary["passed"] == summary["total"] else 1)
