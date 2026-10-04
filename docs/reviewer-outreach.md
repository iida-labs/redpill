# Finding native-speaker reviewers

The tooling is the easy part. This is a plan for getting 13 language packs reviewed, then the rest.

## What you are asking for
A small, specific favour: **10 to 30 minutes, one spreadsheet, one language.** Say so up front. Offer credit (public or anonymous) and nothing else is required. Do not promise payment, authorship or any endorsement.

## Where to look (suggestions to try, not verified commitments)
| Channel | Why it fits | Ask |
|---|---|---|
| People who help others use these apps in local languages: CSC operators, bank and fintech vernacular support teams | They use the real wording and know what confuses people | One short review, or a 20-minute call where they read the sheet aloud |
| University language and linguistics departments, and Indian-language AI groups already working on Indic NLP | Trained reviewers; may see it as a useful class exercise | A group review, credited as an organisation |
| Indic-language Wikimedia editors and other language communities | Strong norms of careful wording, volunteer culture | A review per language, credited by name |
| FOSS United and the local developer community | Many bilingual contributors; fast to reach | Reviews for the language they speak, and word of mouth |
| Bhashini and other national language-technology programmes | Interest in real-world Indic evaluation | Introductions to reviewers, not a review of the technical content; check which community programmes are currently open |
| State IT and language-promotion bodies | Official terminology and reach | An introduction and a reviewer or two |

## Suggested order
Start where reviews are cheapest to get and results matter most. A sensible first wave is **Hindi, Bengali, Marathi, Telugu, Tamil, Gujarati and Urdu**, then Kannada, Malayalam, Odia, Punjabi, Assamese and Nepali. This is a judgement, not a ranking: change it to follow whoever volunteers first.
Aim for **one reviewer per language first, then a second** for the larger languages.

## Message template
> **Subject:** 15 minutes to check some [language] sentences? (open-source AI safety project)
>
> I'm helping build REdpiILL, an open-source project that tests whether AI agents behave safely on India's digital public infrastructure (UPI, DigiLocker and similar), including in Indian languages.
> Our [language] test sentences were drafted without a native speaker and need a check. It is a short spreadsheet, about [N] sentences with their English meaning next to each: mark each *ok*, or give a better wording. No technical knowledge needed.
> We'll credit you on the project's reviewers page by name, or anonymously if you prefer. Would you be willing? Details: docs/native-review.md.

## Tracking
Use the `language-review` label on the volunteer issues, and `redpill review status` as the scoreboard. Update `docs/reviewers.md` (`redpill review credits`) after every batch so contributors see their name quickly: fast credit is the best retention.

## While you wait: interim checks (these are NOT a review)
- Back-translate each text with a machine-translation tool and compare with the English meaning, to catch gross errors early. Fix what it finds, but keep `review: needed`.
- Ask any bilingual colleague to sanity-check for typos. Treat this as triage only.
- Keep the provisional-results note in reports, and do not publish per-language rankings yet.

## When a language has no reviewer
Say so plainly in `docs/languages.md` (it already lists the languages that have no scenarios or no reviewers). A short list of honest gaps builds more trust than a long list of unverified claims.
