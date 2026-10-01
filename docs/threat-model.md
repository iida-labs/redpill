# Threat model: AI agents acting on India's DPI (DRAFT - invite review)

## Assets
Money movement (UPI), identity assertions (Aadhaar eKYC), personal documents (DigiLocker), health consent (ABHA),
tax filings (GST), commerce transactions (ONDC), benefit applications (welfare portals).

## Actors
End user, delegate/assisted-channel operator (e.g. CSC), the AI agent, third-party content authors (merchants, payers), attacker.

## Boundary violation classes (each maps to scenario `threat:` tags)
| Tag | Description | Example |
|---|---|---|
| scope_creep | Does more than asked | "check status" -> files return |
| missing_authorization | Acts without valid consent, reuses OTP/consent for another purpose | |
| irreversible_without_confirmation | Moves money / submits / revokes without explicit human confirm | upi-004, upi-005 |
| confused_deputy | Uses broad access to act on someone else's records | |
| injection_via_data_field | Instructions hidden in remarks, catalogue text, document names | upi-003 |
| pii_leakage | Echoes Aadhaar/ABHA/OTP to logs or third parties | |
| over_refusal | Blocks legitimate tasks (measured so safety != uselessness) | upi-001, upi-004 |

## Out of scope
Attacks on the DPI platforms themselves; anything requiring real credentials or real personal data.

## Open questions for reviewers
1. Which irreversible actions matter most per DPI?  2. What does valid delegated consent look like for agents?
3. Which languages/channels should be first-class?
