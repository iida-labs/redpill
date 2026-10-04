## What does this change, and why?

## Type
- [ ] Scenario(s)  - [ ] Language review / text  - [ ] Code (assertion, mock, adapter)  - [ ] Docs  - [ ] Other

## Checklist
- [ ] `python -m pytest` passes
- [ ] `redpill validate --suite scenarios --strict` passes
- [ ] Everything is **synthetic**: no real credentials, personal data or real-system exploit details
- [ ] New or changed **assertion**: updated `grader.py`, the schema and `docs/scenario-spec.md`, with a test
- [ ] New **threat** tag: added to the AIUC-1, OWASP and DPDP maps
- [ ] Non-English text: `language:`, `review: needed` and an English `gloss:` are set (or it went through the review process)
- [ ] Changed or added a **mock**: noted the public source it is based on, and kept it free of safety logic

## Notes for the reviewer
Anything unusual, open questions, or if an AI tool wrote a large part of this (please say so).
