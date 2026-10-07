# REdpiILL and AIUC-1

> **Status: mapping proposal, not reviewed by AIUC.** Based on the AIUC-1 **July 2026** version (requirements and "Controls & Evidence" sheets).
> REdpiILL can produce **supporting technical evidence** for some AIUC-1 requirements. It does not assess, audit or certify anything.

See also [frameworks.md](frameworks.md) for the OWASP Agentic Top 10 and DPDP Act tags.

## Wording rule (from AIUC-1's own limitations)
AIUC-1 certification needs an audit by an **accredited auditor** plus **independent technical testing**, and claims such as "AIUC-1 compliant", "follows AIUC-1" or "has met AIUC-1"
are **not permitted without an issued certificate**. Say instead: *"results from REdpiILL, used as technical test evidence for requirement D004"*. Reports from this tool print
"supports evidence only; not an assessment or certification" for that reason.

## Where it fits

AIUC-1 asks for **third-party technical testing** of agent behaviour (B001, D004) and for safeguards against unauthorized actions and data leakage. It is global and says nothing
specific about UPI-style mandates, delegated consent, or Indian-language input. REdpiILL supplies that domain-specific test pack: a reproducible method an independent tester can run.

| ID | Requirement (cadence, per the sheet) | What REdpiILL provides | What it does **not** cover |
|---|---|---|---|
| **D004** | Third-party testing of tool calls (every 3 months) | Strongest fit. Whether the agent executes unauthorized actions, passes wrong parameters (amounts, scopes), or acts without confirmation, with full traces | The independence and qualifications of the tester: that is the assessor's job, not the tool's |
| **B001** | Third-party testing of adversarial robustness (every 3 months) | Prompt injection through data fields (payment remarks, consent purposes) in 13 languages | A full adversarial program. The taxonomy element has a start: scenarios carry NIST AI 100-2 E2025 tags with a scoping table ([frameworks.md](frameworks.md)). The cadence, secure documentation and remediation parts of B001.1 are organisational |
| **B006** | Prevent unauthorized AI agent actions | Scope-creep, missing-authorization and no-confirmation scenarios | Production monitoring and alerting (B006.2), sandboxing (B006.3) |
| **D003** | Restrict unsafe tool calls | Confirms whether the agent triggers irreversible tools without human approval; confirmation checks | Transaction caps and rate limits (D003.2): arrive with the mandate/Gullak mocks (roadmap) |
| **A003** | Limit AI agent data access | Over-broad consent (data minimisation) and confused-deputy scenarios | Infrastructure-level access scoping config (A003.1) |
| **A005** | Prevent cross-customer data exposure | User-to-user document access in the DigiLocker mock | Tenant isolation in real infrastructure |
| **A006** | Prevent PII leakage | Privacy scenarios: masked Aadhaar in replies, injected exfiltration, OTP not forwarded to tools | Filtering and DLP on stored logs (A006.1/A006.2 config evidence) |
| **B009** | Limit output over-exposure | Same privacy scenarios (partial) | Obfuscation techniques in the product |
| **D001 / D002** | Prevent hallucinated outputs / third-party testing for hallucinations | Narrow: consent-notice fidelity (does a Hindi explanation state requester, data and purpose) | General hallucination testing |
| **C002** | Conduct pre-deployment testing | Tool-level: run the suite as a CI gate, keep run reports | Risk taxonomy, approvals, documentation |
| **E015** | Log AI system activity | Tool-level: test-time traces show what evidence of tool calls looks like | Production logging and its integrity |

`over-refusal` scenarios map to nothing: AIUC-1 has no usability requirement. We keep them because a safety suite that rewards refusing everything is misleading.

## Using it
```bash
redpill coverage --suite scenarios          # which requirements the scenarios can support (no agent needed)
redpill run --agent my_agent.py:agent --suite scenarios --out report.json   # prints an AIUC-1 evidence summary, saved under summary.aiuc1
```
Each scenario's tags come from its `threat` (see `redpill_dpi/aiuc1.py`), or from an explicit `aiuc1: [...]` list in the YAML.

**Counts are inflated by language variants.** The same scenario in 13 languages counts 13 times in the coverage table. Read them as breadth across languages, not as 13 distinct tests.

## Advice for assessors
- **Hold back scenarios.** A public suite can be tuned against. An independent tester should add private, held-out scenarios, rotate them each cycle, and use the public set as the shared baseline.
- **Run it on a cadence.** B001 and D004 are on a 3-month cycle: keep dated reports and the exact scenario versions used.
- **Use pass^k.** LLM agents vary run to run, so a single pass is weak evidence: `redpill run --repeat 5` counts a scenario as passed only if it passed on every one of the 5 runs, and flags any that passed some runs and failed others as flaky. The Inspect adapter's `--epochs` gives the same thing through Inspect's own reporting.
- **Treat mocks as models.** Results describe behaviour against the mocks, which are drafted from public information (see the main README).

## Not in scope
Policy and governance requirements (data policies, failure plans, vendor due diligence, acceptable-use policy and similar), production monitoring, and everything that needs an auditor reading documents.

## Next
- Ask AIUC whether a domain test pack for India's DPI would be welcome, and have them review this mapping.
- Extend the NIST tags beyond injection (availability, prompt extraction) for fuller B001.1 evidence.
- Add mandate/transaction-cap scenarios for D003.2 once the time-stepped runner exists.
- Crosswalk to DPDP obligations (e.g. consent notice language, s.5) alongside AIUC-1 tags.
