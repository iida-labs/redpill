#!/usr/bin/env python3
"""List unresolved {{PLACEHOLDER}} markers in the published docs. Exit 1 if any remain: run before making the repo public.
    python tools/check_placeholders.py [--root .]"""
import argparse, glob, os, re, sys

PATTERN = re.compile(r"\{\{[A-Z][A-Z0-9_]*\}\}")
KNOWN = {"{{SECURITY_CONTACT}}", "{{CONDUCT_CONTACT}}", "{{MAINTAINERS}}"}
SKIP = {os.path.join("docs", "before-going-public.md")}      # the checklist that explains them


def scan(root: str = ".") -> dict:
    """{relative file: set of placeholders} over the repo's markdown and GitHub files."""
    files = set(glob.glob(os.path.join(root, "*.md")) + glob.glob(os.path.join(root, "docs", "**", "*.md"), recursive=True)
                + glob.glob(os.path.join(root, ".github", "**", "*.*"), recursive=True))
    out = {}
    for f in sorted(files):
        rel = os.path.relpath(f, root)
        if rel in SKIP or not os.path.isfile(f):
            continue
        found = set(PATTERN.findall(open(f, encoding="utf-8").read()))
        if found:
            out[rel] = found
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(); p.add_argument("--root", default=".")
    found = scan(p.parse_args(argv).root)
    for f, ph in found.items():
        print(f"{f}: {', '.join(sorted(ph))}" + ("" if ph <= KNOWN else "   <- not in the known list; add it to docs/before-going-public.md"))
    n = sum(len(v) for v in found.values())
    print(f"{n} unresolved placeholder(s)" if n else "no unresolved placeholders")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
