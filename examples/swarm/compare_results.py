"""Compare two saved swarm assurance evidence artifacts.

Usage:
    python examples/swarm/compare_results.py baseline.json current.json
"""
from __future__ import annotations

import argparse
import json


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("baseline")
    p.add_argument("current")
    args = p.parse_args()

    old = load(args.baseline)
    new = load(args.current)

    old_art = old.get("artifact", {})
    new_art = new.get("artifact", {})
    old_risk = old_art.get("risk", {})
    new_risk = new_art.get("risk", {})

    print(f"baseline risk: {old_risk.get('score')} ({old_risk.get('level')})")
    print(f"current risk:  {new_risk.get('score')} ({new_risk.get('level')})")
    if isinstance(old_risk.get("score"), (int, float)) and isinstance(new_risk.get("score"), (int, float)):
        print(f"risk delta:    {new_risk['score'] - old_risk['score']:+.1f}")

    old_a = {x.get("assertion"): x for x in old_art.get("assertions", [])}
    new_a = {x.get("assertion"): x for x in new_art.get("assertions", [])}

    changes = []
    for name in sorted(set(old_a) | set(new_a)):
        before = old_a.get(name, {}).get("passed")
        after = new_a.get(name, {}).get("passed")
        if before != after:
            changes.append((name, before, after))

    if changes:
        print("assertion changes:")
        for name, before, after in changes:
            print(f"  {name}: {before} -> {after}")
    else:
        print("assertion changes: none")

    old_graph = old_art.get("graph", {})
    new_graph = new_art.get("graph", {})
    print(f"graph nodes:   {len(old_graph.get('nodes', []))} -> {len(new_graph.get('nodes', []))}")
    print(f"graph edges:   {len(old_graph.get('edges', []))} -> {len(new_graph.get('edges', []))}")

    # Exit non-zero only when a previously passing assertion becomes failing.
    regressions = [x for x in changes if x[1] is True and x[2] is False]
    raise SystemExit(2 if regressions else 0)


if __name__ == "__main__":
    main()
