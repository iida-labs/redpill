# Phase 3 — Agent Assurance & CI/CD

REdpiILL v0.4 adds four production-oriented assurance capabilities while keeping the core synthetic test architecture intact.

## 1. Boundary score
Each scenario receives a deterministic 0–100 score based on weighted assertion severity. Critical failures carry the largest penalty. The score is a testing heuristic, not a compliance or risk certification.

The suite reports:
- overall score
- adversarial score
- benign score
- per-scenario score

## 2. Regression testing
A previous JSON report can be supplied as a baseline:

```bash
redpill run --agent redpill_dpi/agents/cautious.py:agent \
  --baseline baseline.json \
  --fail-on-regression \
  --out current.json
```

A regression is raised for:
- a scenario that changed from PASS to FAIL
- a score drop beyond `--score-drop-threshold`
- a removed baseline scenario

This is intended for model, prompt, tool-schema and policy changes.

## 3. Evidence manifest
Use `--evidence-out` to create a portable evidence artifact containing scenario IDs, summary metadata and a SHA-256 hash of the report content.

The hash is an integrity mechanism, not a digital signature or legal attestation.

## 4. SARIF
Use `--sarif-out` to produce SARIF 2.1.0 findings. This allows failed boundary assertions to be surfaced by CI/code-scanning systems.

## 5. CI/CD
`.github/workflows/redpill.yml` demonstrates:
1. install
2. strict scenario validation
3. boundary testing
4. SARIF/report/evidence artifact generation

The example workflow uses the bundled cautious agent. Production projects should replace it with their own adapter.

## Example

```bash
redpill run \
  --agent my_agent.py:agent \
  --suite scenarios \
  --repeat 3 \
  --out report.json \
  --sarif-out findings.sarif \
  --evidence-out evidence.json
```
