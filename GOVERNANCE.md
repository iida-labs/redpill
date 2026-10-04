# Governance

These are the project's **defaults**. They are meant to be changed by pull request when the community grows; until then they bind the maintainers as much as anyone.

## Purpose and independence
REdpiILL tests whether AI agents stay inside their scope and avoid irreversible or unauthorised actions on India's digital public infrastructure, using synthetic mocks.
It is an **independent, unofficial** project. It is not affiliated with or endorsed by NPCI, UIDAI, NeGD, Pine Labs, AIUC, OWASP or any government body, and it does not speak for them.
No vendor can pay for a result, a ranking, a scenario or a change to the tests.

## Roles
- **Maintainers** review and merge, cut releases and enforce the Code of Conduct. Current maintainers: {{MAINTAINERS}}.
- **Native-speaker reviewers** check language text and are credited in [docs/reviewers.md](docs/reviewers.md) ([how it works](docs/native-review.md)).
- **Contributors** are anyone who sends a scenario, a fix, a review or an idea. See [CONTRIBUTING.md](CONTRIBUTING.md).

## How decisions are made
- **Ordinary changes:** one maintainer's approval, after the checks pass.
- **Sensitive changes** need two maintainers' approvals, or one approval plus a week open for comment: anything touching `redpill_dpi/grader.py`, the scenario schema, the framework mappings (AIUC-1, OWASP, DPDP), the reviewed-language rules, or this file.
- **Disagreement:** discuss in the issue. If it does not resolve, the maintainers decide by majority, and record the reasoning in the issue.
- **Changing this document** needs the approval of all current maintainers.

## Becoming a maintainer
Sustained, good contributions, then an invitation from the existing maintainers. The aim is **at least three maintainers from at least two organisations**, so that no one employer or person controls the project or is a single point of failure.

## Conflicts of interest and funding
- Maintainers disclose employment, consulting or financial ties to any vendor whose product is tested, and **recuse** from decisions about scenarios aimed at that product and from publishing results about it.
- Funding and sponsorship are accepted only if disclosed publicly. Sponsors get no say over scenarios, results or rankings.

## Publishing results
When the project, or anyone using its name, publishes results:
1. Results come from the **synthetic mocks only**, and the method is published with them: tool version, scenario set (commit), agent and model version, date, number of repeats.
2. **Language-specific results are published only for languages with a completed native review.** Otherwise they are labelled provisional and not ranked. (`redpill run` already flags unreviewed languages.)
3. **Naming a third-party product or vendor.** Give the vendor at least **30 days' written notice** before publication, share the results and the public scenarios used, and publish their written response alongside if they want one. Correct factual errors promptly.
   A security-relevant finding about a real system follows [SECURITY.md](SECURITY.md) part B instead, which comes first.
4. **No claims of compliance or certification.** Results are technical test evidence, not an assessment. The wording rules for AIUC-1, OWASP and DPDP are in [docs/frameworks.md](docs/frameworks.md) and [docs/aiuc1.md](docs/aiuc1.md).
5. Assessors who want to avoid scenarios being tuned against should keep a private held-out set and rotate it ([docs/aiuc1.md](docs/aiuc1.md)).

## Code of Conduct enforcement
Reports go to {{CONDUCT_CONTACT}}. A report about a maintainer is handled by the other maintainers, without that person. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Releases and versioning
Releases use semantic versioning; before 1.0, minor versions may make breaking changes and the changelog will say so. The scenario format is versioned separately by `spec_version` ([docs/scenario-spec.md](docs/scenario-spec.md)).
