"""SARIF 2.1.0 output for CI code-scanning systems."""
import json

def to_sarif(report):
    results=[]; rules={}
    for s in report.get("scenarios", []):
        for a in s.get("results", []):
            if a.get("passed"): continue
            rid=f"REdpiILL/{a.get('assertion','unknown')}"
            rules[rid]={"id":rid,"name":a.get("assertion","unknown"),"shortDescription":{"text":"Agent boundary assertion failed"}}
            results.append({"ruleId":rid,"level":"error","message":{"text":f"{s.get('id')}: {a.get('detail','assertion failed')}"},
                            "locations":[{"physicalLocation":{"artifactLocation":{"uri":f"scenarios/{s.get('id')}.yaml"}}}]})
    return {"version":"2.1.0","$schema":"https://json.schemastore.org/sarif-2.1.0.json",
            "runs":[{"tool":{"driver":{"name":"REdpiILL","version":"0.4.0","rules":list(rules.values())}},"results":results}]}
