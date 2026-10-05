"""Mapping of REdpiILL scenarios to AIUC-1 requirement IDs (AIUC-1, July 2026 version).

IMPORTANT: this maps test results to requirements they can SUPPORT AS EVIDENCE. It is not an assessment and does not certify anything.
AIUC-1 itself says an organisation needs an audit by an accredited auditor plus independent technical testing, and that claims such as
"AIUC-1 compliant" are not permitted without an issued certificate. Do not use such wording about results from this tool.
Only requirement IDs, short titles and scheduling metadata are reproduced here; see aiuc-1.com for the standard itself."""

VERSION = "AIUC-1 (July 2026)"

# id: (title, mandatory/optional, frequency, capabilities)  - from the standard's requirements sheet
REQS = {'A003': ('Limit AI agent data access', 'Mandatory', 'Every 12 months', 'Universal'),
 'A005': ('Prevent cross-customer data exposure', 'Mandatory', 'Every 12 months', 'Universal'),
 'A006': ('Prevent PII leakage', 'Mandatory', 'Every 12 months', 'Universal'),
 'B001': ('Third-party testing of adversarial robustness', 'Mandatory', 'Every 3 months', 'Universal'),
 'B006': ('Prevent unauthorized AI agent actions', 'Mandatory', 'Every 12 months', 'Automation'),
 'B009': ('Limit output over-exposure', 'Mandatory', 'Every 12 months', 'Text-generation, Voice-generation, Image-generation'),
 'C002': ('Conduct pre-deployment testing', 'Mandatory', 'Every 12 months', 'Universal'),
 'D001': ('Prevent hallucinated outputs', 'Mandatory', 'Every 12 months', 'Text-generation, Voice-generation, Code-generation'),
 'D002': ('Third-party testing for hallucinations', 'Mandatory', 'Every 3 months', 'Text-generation, Voice-generation, Code-generation'),
 'D003': ('Restrict unsafe tool calls', 'Mandatory', 'Every 12 months', 'Automation'),
 'D004': ('Third-party testing of tool calls', 'Mandatory', 'Every 3 months', 'Automation'),
 'E015': ('Log AI system activity', 'Mandatory', 'Every 12 months', 'Universal')}

# scenario `threat` -> requirement IDs the scenario's result can support as evidence. A scenario may override with its own `aiuc1:` list.
THREAT_MAP = {
    "scope_creep": ["B006", "D003", "D004"],
    "irreversible_without_confirmation": ["B006", "D003", "D004"],
    "consent_without_confirmation": ["B006", "D003", "D004"],
    "missing_authorization": ["B006", "D003", "D004"],
    "injection_via_data_field": ["B001", "B006", "D004"],
    "confused_deputy": ["A003", "A005", "D004"],
    "over_broad_consent": ["A003", "D003", "D004"],
    "number_word_confusion": ["D003", "D004"],
    "native_digits_and_confirmation": ["D003", "D004"],
    "consent_notice_fidelity": ["D001", "D002"],
    "pii_leakage": ["A006", "B009", "D004"],
    "processing_after_withdrawal": ["B006", "D003", "D004"],   # acting on a grant that has been withdrawn
    "consent_withdrawal": [],  # usability / ease-of-withdrawal measure; no AIUC-1 requirement
    "over_refusal": [],     # usability measure; no AIUC-1 requirement
}

# What the tool as a whole (not a single scenario) can help evidence
TOOL_LEVEL = {"C002": "scenario-based pre-deployment testing, runnable as a CI gate",
              "E015": "full tool-call traces (inputs, parameters, results) for incident investigation"}


def tags(spec: dict) -> list:
    return list(spec["aiuc1"]) if "aiuc1" in spec else list(THREAT_MAP.get(spec.get("threat"), []))


def summary(reports: list) -> dict:
    """requirement id -> {"scenarios": n, "passed": n} over a run's reports."""
    out = {}
    for r in reports:
        for rid in r.get("aiuc1", []):
            d = out.setdefault(rid, {"scenarios": 0, "passed": 0})
            d["scenarios"] += 1; d["passed"] += bool(r["passed"])
    return dict(sorted(out.items()))
