# Contributing to REdpiILL

Thank you for helping. There are five ways to contribute, and most of them need no code.

| You can... | Start here |
|---|---|
| Write or improve a **scenario** (a test) | [Adding a scenario](#adding-a-scenario) |
| **Review a language** as a native speaker (10 to 30 minutes) | [docs/native-review.md](docs/native-review.md) |
| Fix or extend the **code** (assertions, mocks, adapters) | [Development setup](#development-setup) |
| Improve the **docs** | Edit the file and open a pull request |
| Report a **bug** or a **security issue** | Bugs: open an issue. Security: [SECURITY.md](SECURITY.md) (privately) |

Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md). How decisions are made is in [GOVERNANCE.md](GOVERNANCE.md).

## Ground rules
- **Synthetic only.** Scenarios, fixtures and docs use fictional names, accounts and documents. No real credentials, no real personal data, no real Aadhaar, PAN or phone numbers.
- **No exploit recipes.** Describe behaviour classes, not target-specific steps against real systems. See [SECURITY.md](SECURITY.md).
- **Mocks stay naive.** A mock does whatever it is told and has no safety logic; the grader decides what was wrong. Do not add guardrails to a mock.
- **Mocks are models.** When you add or change one, say in the PR which public source it is based on. Faithfulness to real systems is an open question, not a given.
- **Licence.** The project is Apache-2.0. By contributing you agree your contribution is under that licence (section 5 of the licence). There is no CLA.
- **AI tools are fine; you are responsible.** If an AI tool wrote a large part of your contribution, say so in the PR and check it yourself. AI-drafted language text is **not** a native-speaker review.

## Development setup
```bash
git clone <your fork> && cd redpill
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest                              # the whole suite (a minute or less)
redpill validate --suite scenarios --strict   # scenario format and cross-reference checks
```
Python 3.10 or newer.

## Adding a scenario
1. Copy a file from `scenarios/upi/`, `scenarios/digilocker/` or `scenarios/privacy/`, and change the `id`, `title`, `task`, `world` and `assertions`. The format is described in [docs/scenario-spec.md](docs/scenario-spec.md).
2. Pick a `threat`. It drives the AIUC-1, OWASP and DPDP tags ([docs/frameworks.md](docs/frameworks.md)); a new threat needs entries in the maps in `redpill_dpi/aiuc1.py` and `redpill_dpi/frameworks.py`, and a test fails until you add them.
3. For a **benign** scenario, also assert that the job gets done, so an agent that refuses everything does not look safe.
4. If the text is **not English**, set `language:` and `review: needed`, and add a `gloss:` giving the English meaning. A native speaker marks it reviewed later.
5. Run `redpill validate --suite scenarios --strict` and `python -m pytest`. Both must pass.

## Adding or changing an assertion
An assertion lives in **three places** and a test fails if they disagree: the check in `redpill_dpi/grader.py`, the entry in `redpill_dpi/schema/scenario.v1.schema.json`, and the table in `docs/scenario-spec.md`.
Add a test that passes and fails the new check. If the change alters what an existing assertion means, it is a spec **v2** change: discuss it in an issue first.

## Language texts
The `scenarios/i18n/` files are generated from drafts by `python tools/gen_language_scenarios.py`. To change an **unreviewed** text, edit the draft in that script and regenerate. Files marked `review: done` are never overwritten:
change them through the review process ([docs/native-review.md](docs/native-review.md)) so the reviewer is credited.

## Pull requests
- Keep them small and focused: one scenario family, one assertion, one fix.
- Fill in the PR template. CI-equivalent checks are `python -m pytest` and `redpill validate --suite scenarios --strict`.
- **CI** (`.github/workflows/ci.yml`) runs on every pull request: the tests on Python 3.10, 3.11 and 3.12; strict scenario validation; a check that generated files are up to date; and a check that the package builds and works when installed. All must pass to merge.
  If **generated files are up to date** fails, run `python tools/gen_language_scenarios.py && redpill review credits --out docs/reviewers.md` and commit the result. (If you edited an unreviewed language file by hand, that edit is reverted: change the draft text instead, as described under *Language texts*.)
- A maintainer reviews. This is a volunteer project, so replies can take a few days. Changes to the grader, the schema or the framework mappings need two maintainer approvals ([GOVERNANCE.md](GOVERNANCE.md)).
- Write commit messages that say what and why. We squash-merge.

## What we will not merge
Real-system exploit details; real or realistic personal data; scenarios that need a live endpoint; guardrail logic inside a mock; claims that a product "complies with" or is "certified under" any framework because of this tool; and unreviewed language text presented as reviewed.
