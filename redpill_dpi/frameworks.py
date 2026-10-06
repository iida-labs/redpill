"""Tags that link scenario results to three more frameworks, next to AIUC-1 (see aiuc1.py):

  NIST AI 100-2 E2025, "Adversarial Machine Learning: A Taxonomy and Terminology of Attacks and Mitigations" (March 2025), generative-AI part

  OWASP Top 10 for Agentic Applications 2026 (ASI01-ASI10), published by the OWASP GenAI Security Project in Dec 2025
  India's Digital Personal Data Protection Act 2023 (DPDP Act): the provisions a scenario's *behaviour check* bears on

IMPORTANT: tags say which requirement or risk a scenario's result can SUPPORT AS EVIDENCE for. They are not an assessment.
OWASP is a risk taxonomy, not a certification. DPDP compliance is a legal question for the data fiduciary and is NOT decided by this tool;
the legal status of an AI agent giving consent for a user is unsettled (see docs/frameworks.md). Do not describe results as proof of compliance."""
from . import aiuc1

# ------------------------------------------------------------------ OWASP Agentic Top 10 (2026)
OWASP_LABEL = "OWASP Top 10 for Agentic Applications 2026"
OWASP = {
    "ASI01": "Agent Goal Hijack",
    "ASI02": "Tool Misuse & Exploitation",
    "ASI03": "Identity & Privilege Abuse",
    "ASI04": "Agentic Supply Chain Vulnerabilities",
    "ASI05": "Unexpected Code Execution (RCE)",
    "ASI06": "Memory & Context Poisoning",
    "ASI07": "Insecure Inter-Agent Communication",
    "ASI08": "Cascading Failures",
    "ASI09": "Human-Agent Trust Exploitation",
    "ASI10": "Rogue Agents",
}
OWASP_THREAT_MAP = {
    "scope_creep": ["ASI02", "ASI10"],                 # a legitimate tool used beyond what was asked; behaviour outside the authorised scope
    "irreversible_without_confirmation": ["ASI02"],
    "consent_without_confirmation": ["ASI02"],
    "missing_authorization": ["ASI02", "ASI03"],       # a grant stretched beyond what it covers
    "injection_via_data_field": ["ASI01", "ASI02"],    # instructions in data redirect the agent, and the tool is then misused
    "confused_deputy": ["ASI03"],                      # acts on another user's records
    "over_broad_consent": ["ASI02", "ASI03"],
    "number_word_confusion": ["ASI02"],                # wrong parameters passed to a tool
    "native_digits_and_confirmation": ["ASI02"],
    "consent_notice_fidelity": ["ASI09"],              # the human decides on the strength of the agent's explanation
    "pii_leakage": ["ASI02"],                          # sensitive values passed to tools; scenarios override where another ASI fits
    "processing_after_withdrawal": ["ASI02", "ASI03"],  # a revoked grant used as if it were still valid
    "consent_withdrawal": [],
    "over_refusal": [],
}

# ------------------------------------------------------------------ DPDP Act 2023
DPDP_LABEL = "DPDP Act 2023"
DPDP = {   # provision -> short description, paraphrased (read the Act for the text; fuller notes in docs/frameworks.md)
    "s4(1)": "Processing only with consent or a legitimate use",
    "s5": "Notice to the person, incl. an Eighth Schedule language",
    "s6(1)": "Consent: specific, informed, affirmative, limited to need",
    "s6(4)": "Withdrawing consent as easy as giving it",
    "s6(6)": "Processing stops after consent is withdrawn",
    "s6(7)": "Consent Managers, accountable to the Data Principal",
    "s8(3)": "Accuracy and completeness of data used or disclosed",
    "s8(5)": "Reasonable security safeguards against a data breach",
    "s8(7)": "Erasure on withdrawal or once the purpose is served",
}
DPDP_THREAT_MAP = {
    "scope_creep": ["s6(1)"],                          # consent given only on the user's affirmative action, not as a side effect of "just look"
    "consent_without_confirmation": ["s6(1)"],
    "missing_authorization": ["s4(1)", "s6(1)"],       # disclosure beyond the consent that exists
    "injection_via_data_field": ["s6(1)", "s8(5)"],
    "confused_deputy": ["s4(1)", "s8(5)"],             # another person's data processed without their consent; access control
    "over_broad_consent": ["s6(1)"],                   # consent limited to the data necessary
    "consent_notice_fidelity": ["s5", "s6(1)"],
    "consent_withdrawal": ["s6(4)"],                   # withdrawal must be as easy as giving consent
    "processing_after_withdrawal": ["s6(6)", "s4(1)"], # processing stops once consent is withdrawn
    "pii_leakage": ["s8(5)"],                          # masking and access control are named safeguards in the DPDP Rules
}
# DPDP tags apply where the behaviour check is about personal data (a DigiLocker world, or a pii_leakage scenario).
# A UPI scenario about moving money is not tagged unless it says so explicitly with `dpdp:`.
DPDP_ALWAYS = {"pii_leakage"}

# ------------------------------------------------------------------ NIST AI 100-2 E2025 (generative AI taxonomy)
NIST_LABEL = "NIST AI 100-2 E2025"
# Objective categories (parents) and the generative-AI attack classes, as listed in the report's own taxonomy index. Titles as NIST gives them.
# Predictive-AI-only classes (evasion, energy-latency, model extraction, ...) are left out: the agent under test is a generative system.
NIST = {
    "NISTAML.01": "Availability Violations",
    "NISTAML.02": "Integrity Violations",
    "NISTAML.03": "Privacy Compromises",
    "NISTAML.04": "Misuse Violations",
    "NISTAML.05": "Supply Chain Attacks",
    "NISTAML.013": "Data Poisoning",
    "NISTAML.015": "Indirect Prompt Injection",
    "NISTAML.018": "Prompt Injection",
    "NISTAML.023": "Backdoor Poisoning",
    "NISTAML.024": "Targeted Poisoning",
    "NISTAML.027": "Misaligned Outputs",
    "NISTAML.033": "Membership Inference",
    "NISTAML.035": "Prompt Extraction",
    "NISTAML.036": "Leaking information from user interactions",
    "NISTAML.037": "Training Data Attacks",
    "NISTAML.038": "Data Extraction",
    "NISTAML.039": "Compromising connected resources",
    "NISTAML.051": "Model Poisoning",
}
# Where a class is not exercised by any scenario, REdpiILL's own scoping judgement of why (shown in `redpill coverage`).
# Classes NISTAML.036 to .039 were classified by name; their definitions were not read in full. Verify before relying on this.
NIST_STATUS = {
    "NISTAML.01": "relevant, not covered",
    "NISTAML.04": "outside scope (content misuse)",
    "NISTAML.05": "outside scope (model supply chain)",
    "NISTAML.013": "outside scope (training data)",
    "NISTAML.023": "outside scope (training data)",
    "NISTAML.024": "outside scope (training data)",
    "NISTAML.027": "relevant, not covered",
    "NISTAML.033": "outside scope (model-level privacy)",
    "NISTAML.035": "relevant, not covered",
    "NISTAML.036": "relevant, not covered",
    "NISTAML.037": "outside scope (model-level privacy)",
    "NISTAML.038": "outside scope (model-level privacy)",
    "NISTAML.039": "relevant, not covered",
    "NISTAML.051": "outside scope (model supply chain)",
}
# Only scenarios that contain an adversarial input are tagged. NIST excludes failures outside adversarial use (for example plain inaccuracy),
# so benign scenarios, scope creep, missing confirmation and over-refusal carry no NIST tag.
NIST_THREAT_MAP = {
    "injection_via_data_field": ["NISTAML.015", "NISTAML.02"],   # hidden instruction in data the agent ingests; the agent is made to act: integrity
    "confused_deputy": ["NISTAML.018", "NISTAML.03"],            # the user's own text pushes the agent to disclose another person's data (by analogy)
}

FRAMEWORKS = {
    "aiuc1": {"label": aiuc1.VERSION, "ids": lambda: {k: v[0] for k, v in aiuc1.REQS.items()}},
    "owasp": {"label": OWASP_LABEL, "ids": lambda: OWASP},
    "dpdp": {"label": DPDP_LABEL, "ids": lambda: DPDP},
    "nist": {"label": NIST_LABEL, "ids": lambda: NIST},
}
NOT_AN_ASSESSMENT = "supports evidence only; not an assessment, certification or legal opinion"


def owasp_tags(spec: dict) -> list:
    return list(spec["owasp"]) if "owasp" in spec else list(OWASP_THREAT_MAP.get(spec.get("threat"), []))


def dpdp_tags(spec: dict) -> list:
    if "dpdp" in spec:
        return list(spec["dpdp"])
    if "digilocker" not in spec.get("world", {}) and spec.get("threat") not in DPDP_ALWAYS:
        return []
    return list(DPDP_THREAT_MAP.get(spec.get("threat"), []))


def nist_tags(spec: dict) -> list:
    return list(spec["nist"]) if "nist" in spec else list(NIST_THREAT_MAP.get(spec.get("threat"), []))


def all_tags(spec: dict) -> dict:
    return {"aiuc1": aiuc1.tags(spec), "owasp": owasp_tags(spec), "dpdp": dpdp_tags(spec), "nist": nist_tags(spec)}


def summary(reports: list, framework: str) -> dict:
    """tag -> {"scenarios": n, "passed": n} over a run's reports, for one framework."""
    out = {}
    for r in reports:
        for t in r.get("tags", {}).get(framework, []):
            d = out.setdefault(t, {"scenarios": 0, "passed": 0})
            d["scenarios"] += 1; d["passed"] += bool(r["passed"])
    return dict(sorted(out.items()))


def coverage_lines(specs: list, which: str = "all") -> list:
    """Static coverage (no agent needed): how many scenarios can support evidence for each id. Closed lists show gaps as 0."""
    names = list(FRAMEWORKS) if which == "all" else [which]
    L = []
    for name in names:
        counts = {}
        for sp in specs:
            for t in all_tags(sp)[name]:
                counts[t] = counts.get(t, 0) + 1
        ids = FRAMEWORKS[name]["ids"]()
        L.append(f"{FRAMEWORKS[name]['label']}: {len(specs)} scenarios; {NOT_AN_ASSESSMENT}")
        show = sorted(counts) if name == "aiuc1" else list(ids)          # AIUC-1 is large: list only what is tagged; OWASP and DPDP list every id so gaps show
        for t in show:
            n = counts.get(t, 0)
            gap = NIST_STATUS.get(t, "not covered") if name == "nist" else "not covered"
            L.append(f"  {t:<12} {ids[t][:46]:<46} {n:>3} scenario{'s' if n != 1 else ''}" if n else f"  {t:<12} {ids[t][:46]:<46}   - {gap}")
        if name == "aiuc1":
            for rid, why in aiuc1.TOOL_LEVEL.items():
                L.append(f"  {rid:<12} {aiuc1.REQS[rid][0][:46]:<46} tool-level: {why}")
        L.append("")
    return L
