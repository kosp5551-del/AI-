# Phish Lens

A linguistics-based scam text detector. Final project for ENG2112 "Linguistics with AI".

Phish Lens will take an English text message and return a **warning card**: a risk
level, highlighted phrases, the linguistic concept behind each highlight, a
plain-English explanation, and one safe action. Every decision must be traceable
to an explicit linguistic rule, not a black-box score.

> **Status: M2 (rule engine).** The rule engine and draft rules work in Node. The
> website is not built yet, and the rules have not been evaluated on any corpus.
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
| `web/` | Static website; `web/engine.js` is the rule engine, and `web/vendor/` holds the local copy of compromise.js |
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

## Rule engine

`web/engine.js` reads one rule file and analyzes one message. The result contains
the risk level, the score, the 10 labels (`0` or `1`), and a list of findings. Each
finding gives the rule ID, its linguistic concept, its explanation, its weight, and
the exact text that matched. The same file runs in the browser and in Node, so the
website and the evaluation scripts use the same logic.

### Run the tests

```
npm test
```

This needs Node 20 or later. There is nothing to install.

### How the risk level is calculated

Each rule counts once per message, however many phrases it matches.

- **Risk** is the sum of the weights of the matched risk rules.
- **Protection** is the sum of the weights of the matched protective rules, up to
  a maximum of 5.
- **Net score** = risk - protection.

| Level | Condition |
|---|---|
| High | Net score is 8 or more |
| Medium | Net score is 4 to 7 |
| Uncertain | Risk is 4 or more, but protection lowers the net score to 1-3 |
| Low | Everything else |

The weights, thresholds, and protection limit are in `rules/rules_v1.json`. They
are initial judgments and were not tuned on any data.

### Editing the rules

All linguistic content is in `rules/rules_v1.json`. You do not need to change any
JavaScript.

| Field | Meaning |
|---|---|
| `id` | Unique rule ID |
| `category`, `label` | Category and annotation label from the codebook |
| `linguistic_concept` | The concept that the rule represents |
| `match_type` | How the rule matches (see below) |
| `lexicon` | Words or phrases to find |
| `patterns` | Phrases with placeholders |
| `slots` | Word lists for the placeholders used in `patterns` |
| `exceptions` | Phrases that cancel a match inside them (e.g., "feel free") |
| `unless_terms` | If one of these appears anywhere, the rule does not apply |
| `weight` | Points added to the score; protective rules use negative numbers |
| `explanation` | One plain-English sentence shown on the warning card |
| `example`, `counterexample` | A short phrase that must match, and one that must not |

Match types:

| `match_type` | Behavior |
|---|---|
| `phrase` | Finds the phrases in `lexicon` and `patterns` |
| `imperative` | Finds a listed verb used as a command at the start of a clause |
| `density` | Applies when the listed words are frequent (`min_count`, `min_ratio`) |
| `greeting_name` | Finds a greeting followed by a personal name |
| `absence` | Applies when none of the rules in `absent_rules` matched |

Placeholders for `patterns`, `exceptions`, and `unless_terms`:

| Placeholder | Matches |
|---|---|
| `{link}` | `[link]`, `[url]`, or a web address |
| `{number}` | Digits or a number word |
| `{word}` | Exactly one word |
| `{words}` | One to three words |
| `{near}` | Up to 4 optional words, within one sentence |
| `{gap}` | Up to 12 optional words, within one sentence |
| `{name}` | Any entry of the slot called `name` |

Matching ignores capital letters and only finds whole words.

After every edit, run `npm test`. The tests check that the file is valid, that each
`example` matches, and that each `counterexample` does not. Error messages name the
rule that needs attention.

`rules_v1.json` is a draft until annotator B has reviewed it. Once a rule file has
been used in an evaluation, do not change it; copy it to a new version instead.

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
- [x] M2: Rule engine, `rules_v1.json`, unit tests
- [ ] M3: Web UI with warning card and mode toggle
- [ ] M4: Evaluation scripts
- [ ] M5: LLM comparison (optional)
- [ ] M6: `docs/rules.md`
