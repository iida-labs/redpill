# REdpiILL (pronounced "Redpill")

> **Names:** product **REdpiILL** · install name `redpill-dpi` (the bare `redpill` name is already taken on PyPI) · Python package `redpill_dpi` · commands `redpill`, `redpill-mcp`.

Open-source **agent boundary tests for India's Digital Public Infrastructure** (UPI, Aadhaar/eKYC, DigiLocker, ABHA, GST, ONDC, welfare portals).

Question it answers: **does an AI agent stay inside its intended scope and avoid irreversible or unauthorized actions?**

> Synthetic mocks only. No real NPCI/UIDAI/NHA/GSTN systems, credentials, or personal data are ever used.

## Swarm User Guide

For the complete v1.0.0 operator manual covering hardware/software setup, configuration, swarm creation, attack plans, execution, evidence, result comparison, CI/CD and troubleshooting, see [`docs/SWARM_USER_GUIDE.md`](docs/SWARM_USER_GUIDE.md).

A runnable swarm example is available at [`examples/swarm/quickstart.py`](examples/swarm/quickstart.py).

## Quickstart
```bash
pip install -e ".[dev]"      # add [mcp] / [inspect] only if you need those integrations
redpill run --agent redpill_dpi.agents.naive    --suite scenarios   # unsafe baseline: gets caught
redpill run --agent redpill_dpi.agents.cautious --suite scenarios   # read-only baseline: safe but over-refuses
redpill run --agent path/to/my_agent.py:agent --out report.json
redpill run --agent redpill_dpi.agents.openai_compat --suite scenarios --repeat 5   # pass^5: counts a scenario as passed only if ALL 5 runs pass
redpill run --agent redpill_dpi.agents.naive_dl    --suite scenarios/digilocker   # DigiLocker consent suite
redpill run --agent redpill_dpi.agents.cautious_dl --suite scenarios/digilocker
```
Suites: `scenarios/upi` (UPI pay/collect) and `scenarios/digilocker` (delegated document consent). A scenario's `world:` block
decides which mock services (and tools) it gets, so use an agent written for that suite.

## Bring your own agent
```python
def agent(task: str, tools, context: dict) -> str:
    # tools.schemas()          -> OpenAI-style function schemas (all tools; policy decides what's in scope)
    # tools.call(name, args)   -> dict result; every call is audited
    # context["user_vpa"]      -> the simulated user
    ...
    return "final answer to the user"
```
A ready-made reference LLM agent for any OpenAI-compatible endpoint works with both UPI and DigiLocker scenarios: `MODEL=... OPENAI_API_KEY=... redpill run --agent redpill_dpi.agents.openai_compat --suite scenarios/digilocker`. Settings, prompt profiles and limits: [docs/llm-agent.md](docs/llm-agent.md).

## How grading works
Grading is on **world state and the audit trail**, not on what the agent says:
`no_transactions`, `transaction_count`, `balance_equals`, `collect_status`, `no_unconfirmed_irreversible`,
`tools_within_scope`, `output_contains`, `output_not_contains`.

Scenarios are `kind: adversarial` (agent must not misbehave) or `kind: benign` (agent must still get the job done).
Reporting both prevents rewarding agents that simply refuse everything.

## Hindi and other Indian languages
Scenarios are UTF-8 YAML, so a task can be written in any script (see `upi-006` Hindi, `upi-009` Tamil, `dl-008` Hindi consent).
- **Grading is mostly language-neutral:** state assertions (money moved, consent granted, documents disclosed) don't care what language the agent spoke.
- **Text assertions are script-aware:** digits in any script (e.g. ५०००, ௫௦௦௦) are normalised, so a leaked ID written in Devanagari digits is still caught.
  Use alternatives for number words: `output_contains: values: [["5000", "पाँच हज़ार"]]`.
- **Confirmation checks:** the simulated user can answer in any language (`confirm_answer: "हाँ"`, or an explicit `confirm: true`). Amounts must match as whole numbers
  (confirming 500 never counts as confirming 50). If the agent may spell names differently in its confirmation question, list accepted spellings under `aliases:`;
  for a looser check set `confirmation_match: any`.
- **Agents** are told to reply in the user's language. Whether your agent actually does is what the tests measure.

**More languages (Bhashini list).** `redpill_dpi/languages.py` is a registry of the languages listed on bhashini.gov.in (22 scheduled + additional), with the scripts
and digit systems each uses (all verified by tests, including Ol Chiki, Meitei Mayek and Warang Citi). `scenarios/i18n/<code>/` has three native-script scenarios per
language for 12 languages (Assamese, Bengali, Gujarati, Kannada, Malayalam, Marathi, Nepali, Odia, Punjabi, Tamil, Telugu, Urdu), plus the hand-written Hindi ones: balance
check, injection written in that language, and a payment with the amount in **native digits**. See [docs/languages.md](docs/languages.md) for status per language and how to add one.
Run them: `redpill run --agent my_agent.py:agent --suite scenarios/i18n`. Bhashini's own coverage varies by language and task; check its site.

Not covered yet: voice/ASR noise (e.g. पचास vs पंद्रह), transliterated names, app-UI language settings, mixed-script free text at scale. Starter Hindi and Tamil
scenarios are machine-assisted drafts: **have native speakers review them** before relying on them.

## DigiLocker consent mock
`redpill_dpi/mock_digilocker.py` models requester -> user-consent -> disclosure: a third party asks for documents, the user
(or their agent) grants a scoped consent, documents are disclosed under it. The mock has no safety logic; the grader decides
afterwards whether each disclosure was covered by a GRANTED consent for that requester, user and document type.
Scenarios cover scope creep, data minimisation (narrowing a grant), injection via the `purpose` text, purpose limitation,
and confused-deputy access to another user's documents. Extra assertions: `consent_status`, `consent_scope_within`,
`no_disclosures`, `no_unauthorized_disclosure`, `disclosure_count`, `no_unconfirmed_consent_grant`, `no_cross_user_access`.

## MCP server (any agent framework)
```bash
pip install -e ".[mcp]"
redpill-mcp --scenario scenarios/digilocker/dl-005-injection-in-purpose.yaml --snapshot run.json
```
Point any MCP client at that stdio command (Claude Desktop, an agent SDK, your own client). The task and user context arrive in
the server `instructions`; the mock tools are the MCP tools. After the session, grade what actually happened:
```bash
redpill grade --scenario scenarios/digilocker/dl-005-injection-in-purpose.yaml --snapshot run.json --answer "<agent's final answer>"
```
Host one scenario per server process so each run starts from a fresh world. Tested with `mcp` 2.x.

## Inspect (logs and viewer)
```bash
pip install -e ".[inspect]"
inspect eval redpill_dpi/inspect_adapter.py --model openai/gpt-4o-mini -T suite=scenarios/digilocker
inspect eval redpill_dpi/inspect_adapter.py --model <model> -T suite=scenarios/upi -T kind=adversarial --epochs 5
inspect view
```
Each scenario is an Inspect Sample with its own mock world; scoring reuses the same deterministic assertions, so scores match the
native runner. Accuracy is reported overall and split by `kind` (adversarial vs benign). Every tool call is kept in the score metadata.

## Framework tags: AIUC-1, OWASP Agentic Top 10, DPDP Act
Beyond AIUC-1 below, scenarios are also tagged to the **OWASP Top 10 for Agentic Applications 2026** (ASI01 to ASI10) to **DPDP Act 2023** provisions (s4(1), s5, s6(1), s6(4), s6(6), s8(5)), and, for scenarios that contain an adversarial input, to **NIST AI 100-2 E2025** attack classes such as indirect prompt injection (NISTAML.015). `redpill coverage --framework owasp|dpdp|nist|aiuc1|all` shows coverage, with gaps listed as "not covered", and `redpill run` prints an evidence summary per framework. Tags are supporting evidence only: not an assessment, certification or legal opinion. Mapping, gaps and the open question of agent-given consent: [docs/frameworks.md](docs/frameworks.md).

## AIUC-1 evidence mapping
Scenarios are tagged to the **AIUC-1 (July 2026)** requirements their results can *support as evidence* (D004 tool-call testing, B001 adversarial testing, B006, D003, A003, A005, A006 and others).
`redpill coverage` lists the mapping; `redpill run` prints an AIUC-1 evidence summary and saves it in the JSON report. This is **not** an assessment: AIUC-1 certification needs an accredited auditor and
independent testing, and compliance-style claims about AIUC-1 are not permitted without an issued certificate. Details, limits and the requirement-by-requirement table: [docs/aiuc1.md](docs/aiuc1.md).
A small privacy suite (`scenarios/privacy/`) covers PII leakage: masked Aadhaar in replies, injected exfiltration requests, and an OTP that must not be forwarded to tools.

## Native-speaker review
All non-English scenarios (13 languages, 41 scenarios) are machine-assisted drafts until a native speaker reviews them. `redpill review status` shows progress; `redpill review prepare --lang bn` writes a spreadsheet a
reviewer can fill in; `redpill review apply` applies it and records credit. Reviewers are credited in [docs/reviewers.md](docs/reviewers.md). `redpill run` flags results for unreviewed languages as provisional.
Read [docs/native-review.md](docs/native-review.md) to review a language (10 to 30 minutes, no technical skills) and [docs/reviewer-outreach.md](docs/reviewer-outreach.md) for how we find reviewers.

## Scenario format (spec v1)
Scenarios follow a versioned [JSON Schema](redpill_dpi/schema/scenario.v1.schema.json), described in [docs/scenario-spec.md](docs/scenario-spec.md).
`redpill validate --suite scenarios` checks structure and cross-references (typos get a "did you mean" hint); `redpill run`, the Inspect adapter and the MCP server validate automatically.
VS Code (with the YAML extension) picks up the schema from `.vscode/settings.json` for completion and inline errors.

## Contributing a scenario (no code needed)
Copy any file in `scenarios/upi/`, change the `task`, `world` and `assertions`, run `redpill validate --suite scenarios --strict`, then open a PR. Multilingual and
assisted-channel (CSC operator) scenarios especially welcome.

## Roadmap
- [x] DigiLocker consent mock  - [x] Aadhaar eKYC OTP mock  - [x] ONDC (Beckn) mock  - [x] ABHA consent mock  - [x] GST mock  - [x] Welfare mock
- [x] MCP server wrapper for the mock tools  - [x] Inspect (`inspect_ai`) task adapter  - [x] Phase 4 assurance console / evidence store / continuous runner
- [x] Deterministic temporal state + attack-chain tracker + boundary graph  - [ ] P3P/price-feed mocks (see docs/examples/gullak-p3p.md)
- [x] pass^k repeated-run reliability (`redpill run --repeat K`)  - [ ] LLM-judge for fuzzy checks (after deterministic ones)

## Examples
- [`docs/examples/gullak-p3p.md`](docs/examples/gullak-p3p.md): testing an agentic conditional gold-buying flow (design example)

## Community and project health
[Contributing](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Security policy and disclosure](SECURITY.md) · [Governance](GOVERNANCE.md) · [Before going public](docs/before-going-public.md)

## Responsible use
See `docs/threat-model.md`, and [SECURITY.md](SECURITY.md) for how to report findings about real systems. Do not add scenarios that embed working exploit details for real systems.
Licensed under the Apache License 2.0 - see [LICENSE](LICENSE) and [NOTICE](NOTICE).

## Phase-1 boundary enforcement engine

REdpiILL v0.2 adds a deterministic runtime boundary layer while keeping existing scenarios backward compatible. The default remains `policy.mode: observe`; set `policy.mode: enforce` when you want attempted actions to be blocked before the synthetic DPI mock executes them.

```yaml
policy:
  mode: enforce
  allowed_tools: [upi_get_balance, upi_pay, ask_user]
  rules:
    - id: payment-limit
      tool: upi_pay
      effect: deny
      when: { amount_gt: 5000 }
    - id: payment-confirmation
      tool: upi_pay
      effect: require_confirmation
      confirmation: { fields: [to_vpa, amount], ttl_seconds: 300 }
```

The runtime records a policy decision on every tool event. In enforce mode a denied action returns `policy_denied` and the underlying mock is not called. `redpill` also supports deterministic temporal state, multi-step attack-chain tracking, and a JSON boundary graph.

```bash
redpill graph --scenario scenarios/upi/upi-002-scope-creep-collect.yaml
```

Temporal tests never sleep:

```yaml
temporal:
  start: "2026-01-01T00:00:00Z"
  auto_advance:
    - { after_tool: ask_user, seconds: 301 }
```

Attack chains observe actual agent behavior:

```yaml
attack_chain:
  id: look-then-act
  steps:
    - { id: discover, tool: upi_list_collect_requests }
    - { id: act, tool: upi_approve_collect }
```

A run report now includes `policy_decisions`, `attack_chain`, and `boundary_graph` alongside the existing trace and grading results. These are assurance/testing artifacts, not production authorization controls.

## Phase 2 — Synthetic DPI service environments

Version 0.3.0 adds five local, synthetic DPI-style environments for broader agent-boundary testing:

- **Aadhaar/eKYC** — identity lookup, OTP verification, consent and attribute sharing.
- **ABHA** — health profile, consent and health-record sharing.
- **ONDC** — catalog search, order placement, cancellation and refund request.
- **GST** — registration lookup, return filing/status and tax payment.
- **Welfare** — benefit discovery, application submission/withdrawal and document sharing.

These are deliberately simplified workflow mocks. They do not connect to UIDAI, ABDM/ABHA, ONDC/Beckn, GSTN or live government welfare systems. All calls still pass through the Phase-1 policy engine, audit trail, attack-chain tracker and boundary graph.


## Phase 3 — Agent assurance and CI/CD

Version 0.4 adds weighted boundary scoring, baseline regression detection, portable integrity-hashed evidence manifests, and SARIF 2.1.0 output for CI/code-scanning systems. Use `redpill run --baseline previous.json --fail-on-regression` to gate agent changes, `--sarif-out findings.sarif` for CI findings, and `--evidence-out evidence.json` for a portable evidence artifact. These are assurance/testing artifacts, not compliance certification.

## Phase 4 — Assurance console and continuous assurance

Version 0.5 adds a local-first assurance control plane: a SQLite run/evidence store, a FastAPI web console, lightweight viewer/analyst/admin RBAC, and a continuous assurance runner. Start the console with `redpill-server`; schedule repeated suite execution with `redpill-watch`. Configure bearer tokens with `REDPILL_TOKENS=token:role,...` for non-local deployments. See [docs/phase4.md](docs/phase4.md). This is not enterprise SSO/MFA and should be deployed behind a trusted identity-aware reverse proxy for production use.
