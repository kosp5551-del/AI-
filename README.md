# Phish Lens

A linguistics-based scam text detector. Final project for ENG2112 "Linguistics with AI".

Phish Lens will take an English text message and return a **warning card**: a risk
level, highlighted phrases, the linguistic concept behind each highlight, a
plain-English explanation, and one safe action. Every decision must be traceable
to an explicit linguistic rule, not a black-box score.

> **Status: M1 (scaffold).** The detector and website are not built yet.
> See [Milestones](#milestones).

## Scope and safety

- Detection and education only. This project never generates scam messages.
- The corpus contains only real examples that the team collects from public
  awareness materials. AI does not write corpus data.
- Unit tests use short feature-level phrases (e.g., "within 24 hours"), not full
  scam messages.
- The website will not send or store the user's input. It will only load its own
  static files (such as rules and precomputed examples) from the same site.
- API keys live in `.env`, which is never committed.

## Linguistic framework

| Category | Features |
|---|---|
| Speech acts | Directives, threats (conditional commissives), assertives that claim status |
| Persuasion strategies | Urgency, authority / impersonation, fear, reward / lure, familiarity |
| Style and register | Generic address, formulaic phrasing, second-person density, modal pressure, action verb near a `[link]` placeholder |
| Protective features (lower the score) | Personalized name, "we will never ask for your password", official app instead of a link, no action demanded |

For annotation, these features are grouped into 10 **provisional** labels. The team
must confirm them before labeling starts. See [docs/codebook.md](docs/codebook.md).

## Repository structure

| Path | Contents |
|---|---|
| `web/` | Static website; `web/vendor/` will hold the local copy of compromise.js |
| `rules/` | Versioned rule files that linguists can edit without touching JavaScript |
| `data/corpus.csv` | Development corpus (currently placeholders only) |
| `data/labels/` | Independent human labels, one file per annotator |
| `prompts/` | Versioned prompts for the optional LLM comparison |
| `outputs/` | Saved rule-engine and LLM results |
| `analysis/` | Python evaluation scripts |
| `tests/` | Unit tests |
| `docs/` | Codebook and, from M6, the rule table |
| `logs/` | Short notes on key decisions made with AI |
| `CHANGELOG.md` | Rule changes with before/after metrics |

## Data format

`data/corpus.csv`

| Column | Meaning |
|---|---|
| `id` | Unique message ID |
| `text` | Message text |
| `source` | Where the team found the real example |
| `gold_label` | `scam` or `legit` |
| `subtype` | e.g., `legit_urgent`, `scam_subtle`, `scam_typical` |

Replace all three `PLACEHOLDER` rows with real examples. Placeholder rows are not
data and must never be included in evaluation results.

Each file in `data/labels/` has an `id` column and one column per label. Use `1`
if the feature is present and `0` if it is absent.

## Evaluation protocol

1. **Labeling is independent.** All three annotators label without AI. Until
   everyone has finished, nobody looks at another annotator's labels or at rule or
   LLM results for those messages. Commit the completed label files only after all
   three annotators have finished.
2. **Original labels do not change.** Discuss disagreements after calculating
   kappa, without editing the original labels.
3. **The final evaluation set stays outside this repository.** Annotator C keeps it
   until the rules and LLM prompt are frozen. It must not be shown to annotators A
   or B, or to any AI tool, before then. After the freeze, all three annotators
   label it independently before the final evaluation is run.
4. **Risk levels map to labels as follows:** Low = `legit`; Medium and High = `scam`.
5. **`Uncertain` is reported separately.** It counts as incorrect for accuracy. For
   a real scam, it also counts as a miss for recall. Precision includes only
   messages predicted as `scam`. The `Uncertain` rate is always reported.
6. **Label frequency is reported with kappa,** because kappa can be unstable for
   rare labels.

**Known limitation:** Annotator C collects the final set and knows its gold labels,
so C's annotation of that set is not fully blind.

## Versioning

Never overwrite a released rule file. Copy it to a new version
(`rules_v1.json` -> `rules_v2.json`) and record the change in
[CHANGELOG.md](CHANGELOG.md).

## Milestones

- [x] M1: Scaffold, README, `.gitignore`
- [ ] M2: Rule engine, `rules_v1.json`, unit tests
- [ ] M3: Web UI with warning card and mode toggle
- [ ] M4: Evaluation scripts
- [ ] M5: LLM comparison (optional)
- [ ] M6: `docs/rules.md`
