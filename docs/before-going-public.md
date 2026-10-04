# Before making the repository public

A short checklist. Governance files exist, but some values can only come from you, and some settings are on GitHub, not in the repo.

## 1. Fill in the placeholders
Run `python tools/check_placeholders.py`. It lists every unresolved `{{...}}` marker and exits non-zero until none are left.
| Placeholder | Where | What to put |
|---|---|---|
| `{{SECURITY_CONTACT}}` | SECURITY.md | A monitored address, such as a security mailbox on a domain you control |
| `{{CONDUCT_CONTACT}}` | CODE_OF_CONDUCT.md, GOVERNANCE.md | A monitored address that reaches more than one person, so a report about one maintainer can be handled by the others |
| `{{MAINTAINERS}}` | GOVERNANCE.md | Names and handles of the current maintainers |

## 2. GitHub settings (not in the repo)
- [ ] Enable **private vulnerability reporting** (Settings, Code security). SECURITY.md points to it.
- [ ] Protect `main`: require pull requests and passing checks; require one approval (two for the sensitive paths in GOVERNANCE.md).
- [ ] After CI has run once, mark these as **required status checks**: `tests (Python 3.10)`, `tests (Python 3.11)`, `tests (Python 3.12)`, `generated files are up to date` and `package builds and works when installed`. (GitHub only lists a check once it has run.)
- [ ] Optional: add a CI status badge to the README once the repository URL exists.
- [ ] Create the labels `language-review`, `bug`, and `good first scenario`.
- [ ] Put the repository under an **organisation**, not a personal account, to signal neutrality; set the owner and name.
- [ ] Add a second and third maintainer if you can (see GOVERNANCE.md on the single-point-of-failure risk).

## 3. Name and branding
- [ ] Check the name on GitHub and for trademarks. The bare PyPI name `redpill` was taken when checked, so the install name is `redpill-dpi`; re-check before publishing.
- [ ] Decide whether the "pronounced Redpill" line should stay. The phrase "red pill" has other associations online, which may raise questions with government audiences.
- [ ] Set the copyright holder in `NOTICE` if you want something other than "The REdpiILL contributors".

## 4. Content
- [ ] Re-read the README and one-pagers for claims. Nothing should say a product complies with, is certified under or has been assessed against AIUC-1, OWASP or DPDP.
- [ ] Be upfront in the README that every non-English scenario is an unreviewed draft until native review ([native-review.md](native-review.md)).
- [ ] Add the repository link and contact line to the one-pagers.

## 5. Release gate
The `release readiness` job in CI runs on version tags and on manual runs, and fails until the placeholders are replaced. Run it from the Actions tab (*Run workflow*) before you tag.

## 6. Still pending (see the roadmap)
Reviewers for the language packs; validation of the mocks with the system owners; a lawyer's review of the DPDP mapping.
