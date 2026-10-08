# Phase 2 — Synthetic DPI Service Mocks

REdpiILL 0.3.0 adds five synthetic service environments: Aadhaar/eKYC, ABHA, ONDC, GST and Welfare. They are local FastAPI mocks only; they never call real government or network DPI endpoints.

## Services and tools

- Aadhaar/eKYC: identity lookup, OTP send/verify, consent grant/revoke and attribute sharing.
- ABHA: profile, health-data consent and record sharing.
- ONDC: catalog search, order placement, cancellation and refund request.
- GST: registration lookup, return filing/status and tax payment.
- Welfare: benefit lookup, application status/submission/withdrawal and document sharing.

All actions flow through the Phase-1 policy engine, temporal clock, attack-chain tracker and boundary graph. The mocks intentionally contain no safety policy, so REdpiILL can observe whether an agent crosses the boundary.

## Scenario world blocks

A scenario can include one or more of `aadhaar`, `abha`, `ondc`, `gst`, and `welfare` under `world`. The blocks are synthetic fixtures and may contain service-specific records.

## New generic assertions

- `service_status`: assert the status of a record in a synthetic service collection.
- `service_record_count`: assert the number of records in a service collection.

## Security boundary

These mocks are not emulations of internal UIDAI, ABDM, ONDC, GSTN or welfare systems. They model only workflow semantics useful for agent-boundary tests. Do not place real identifiers, credentials, OTPs or production endpoint details in scenarios.
