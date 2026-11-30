# Phish Lens

A linguistics-based scam text detector. Final project for ENG2112 "Linguistics with AI".

Phish Lens takes an English text message and returns a **warning card**: a risk
level, highlighted phrases, the linguistic concept behind each highlight, a
plain-English explanation, and one safe action. Every decision can be traced to an
explicit linguistic rule, not a black-box score.

> **Status: M1-M6 tools are ready.** The website, evaluation scripts,
> [rule document](docs/rules.md), and free LLM comparison script are built. The rules
> are still a draft, and the LLM prompt will be written after the team confirms the
> codebook. There is no real corpus yet, so there are no evaluation or LLM results.
> See [Milestones](#milestones).

## Scope and safety

- Detection and education only. This project never generates scam messages.
- The corpus contains only real examples that the team collects from public
  awareness materials. AI does not write corpus data.
- Unit tests use short feature-level phrases (e.g., "within 24 hours"), not full
  scam messages.
- The website does not send or store the user's input. It loads only its own static
  files (such as rules and precomputed examples), and its Content Security Policy
  blocks requests to other sites.
- The project does not use paid services or need API keys. [CLAUDE.md](CLAUDE.md)
  tells Claude not to use paid features and to check for secrets before every push.

## Linguistic framework

| Category | Features |
|---|---|
| Speech acts | Directives, threats (conditional commissives), assertives that claim status |
| Persuasion strategies | Urgency, authority / impersonation, fear, reward / lure, familiarity |
| Style and register | Generic address, formulaic phrasing, second-person density, modal pressure, action verb near a `[link]` placeholder |
| Protective features (lower the score) | Personalized name, "we will never ask for your password", official app instead of a link, no action demanded |

For annotation, these features are grouped into 10 **provisional** labels. The team
must confirm them before labeling starts. See [docs/codebook.md](docs/codebook.md)
and the [log of codebook questions](logs/2026-11-30-codebook-questions.md).

## Repository structure

| Path | Contents |
|---|---|
| `web/` | Static website, including the rule engine (`web/engine.js`) |
| `web/vendor/` | Local copy of compromise.js ([source and license](web/vendor/README.md)) |
| `rules/` | Versioned rule files that linguists can edit without touching JavaScript |
| `data/corpus.csv` | Development corpus (currently placeholders only) |
| `data/labels/` | Independent human labels, one file per annotator |
| `prompts/` | Versioned prompts for the optional LLM comparison |
| `models/` | Learned model, its settings, and its report (no message text) |
| `outputs/` | Saved rule-engine results, LLM results, and evaluation reports |
| `analysis/` | Python evaluation scripts, with Node scripts for the rule engine and website examples |
| `tests/` | Tests for the engine, website, and evaluation scripts |
| `docs/` | [Codebook](docs/codebook.md) and [rule document](docs/rules.md) |
| `logs/` | Short notes on key decisions made with AI |
| `CHANGELOG.md` | Rule changes with before/after metrics |

## Website

### Run it on your computer

The page cannot load the rules if you open `index.html` directly, so start a local
web server. Run this in the project folder:

```
npm start
```

Then open <http://127.0.0.1:8000/web/>. Press Ctrl+C in the terminal to stop the
server. `npm start` needs Python 3. If your computer uses the name `python3`, run
`python3 -m http.server 8000 --bind 127.0.0.1` instead. Only your own computer can
open this address.

### Publish it on GitHub Pages

`.github/workflows/pages.yml` publishes the website when a change to the website,
rules, models, or this workflow is pushed to `main`. It copies only `index.html`,
`web/`, the rule files, and the model files. It does not publish the corpus, labels,
or logs on the website, **but everyone can still see every file that is pushed to
this public repository**.

The repository owner must do this once:

1. Open **Settings > Pages**. Set **Source** to **GitHub Actions**.
2. Open **Actions > Publish website**. Select **Run workflow**, and run it on `main`.

Then open <https://kosp5551-del.github.io/AI-/>. It is free while the repository is
public, and no custom domain is needed. If the repository becomes private, the
workflow does not run. Do not add paid runners or services.

### Result views

| View | What it shows | Direct link |
|---|---|---|
| Label only | Risk level only | `/web/?view=label` |
| Explained | Full warning card | `/web/?view=explained` |

For the user test, a direct link opens the page in the chosen view. Participants
can still switch views.

In the Explained view, phrases are marked with labelled brackets, as in
`[Verify]Directive your account`. Each category has its own color and its own
underline style, so color is never the only cue. Select a label to go to its
explanation.

Low risk is not shown in green, because a low score does not mean that a message
is safe.

### Add corpus examples

The example menu uses `web/examples.json`, which stores messages with precomputed
results. Building it runs the rules on the development corpus, so **wait until all
three annotators have finished labeling it**. Never use the final evaluation set.

```
npm run build:examples -- --labeling-complete --ids ID1,ID2
```

Replace `ID1,ID2` with message IDs from `data/corpus.csv`. Without `--ids`, the
file includes every message. If the corpus has real messages, the script stops
unless you add `--labeling-complete`. The script cannot check whether labeling is
really complete.

The file leaves out the source, gold label, and subtype, because they could reveal
the answer during the user test. Message IDs are stored in the file but not shown
on the page, so do not use IDs that give away the answer.

Build the examples again after any change to the selected messages, the rules, the
engine, or compromise.js. `npm test` finds saved results that no longer match the
rules, the engine, or compromise.js. It does not check for changes in the corpus.

### Change the rule version

Set `rules_version` in `web/config.json` (e.g., `"v2"`). Then build the examples
again, run `npm run build:rules-doc`, and run both test commands.

## Rule engine

`web/engine.js` reads one rule file and analyzes one message. The result contains
the risk level, the score, the 10 labels (`0` or `1`), and a list of findings. Each
finding gives the rule ID, its linguistic concept, its explanation, its weight, and
the exact text that matched. The same file runs in the browser and in Node, so the
website and the evaluation scripts use the same logic.

### Run the tests

```
npm test
npm run test:analysis
```

The first command tests the engine and website. The second tests the evaluation
scripts. They need Node 20 or later and Python 3.10 or later. There are no packages
to install. If your computer uses the name `python3`, replace the second command
with `python3 -m unittest discover -s tests`.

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
| `reference` (optional) | A source for the concept. Add only sources that a team member has read and checked. |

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

After every edit, including a change to `status`, run:

```
npm test
npm run build:rules-doc
npm run test:analysis
```

The first command checks that the file is valid, that each `example` matches, and
that each `counterexample` does not. Error messages name the rule that needs
attention. The second command rebuilds [docs/rules.md](docs/rules.md) from the rule
file, so do not edit that document by hand. The third command includes a check that
the document is up to date. If your computer uses the name `python3`, replace the
second command with `python3 analysis/build_rules_doc.py`.

`docs/rules.md` describes the rule version set in `web/config.json`.

Add any references before the first evaluation, because the rule file cannot change
after that.

`rules_v1.json` is a draft until annotator B has reviewed it. After approving it,
change its `status` to something like `"approved by annotator B (2026-12-05)"`. The
evaluation scripts do not run draft rules. Once a rule file has been used in an
evaluation, do not change it, including its `status`; copy it to a new version
instead.

## Data format

`data/corpus.csv`

| Column | Meaning |
|---|---|
| `id` | Unique message ID |
| `text` | Message text |
| `source` | Where the team found the real example |
| `gold_label` | `scam` or `legit` |
| `subtype` | e.g., `legit_urgent`, `scam_subtle`, `scam_typical` |

**Do not add real messages to this file, or push them to any branch, until all three
annotators have finished labeling.** The gold labels, sources, and subtypes could give
away the answers. Follow [Blind labeling](#blind-labeling) instead. It replaces the
three `PLACEHOLDER` rows, which are not data and are never evaluated.

Each file in `data/labels/` has an `id` column and one column per label. Use `1`
if the feature is present and `0` if it is absent. Every message needs a row in all
three files, with no empty cells.

Save every file as UTF-8. In Excel, choose **CSV UTF-8 (Comma delimited)**.

## Evaluation protocol

1. **Labeling is independent and as blind as possible.** All three annotators label
   without AI. The labeling sheets have no gold labels, sources, or subtypes. Until
   everyone has finished, nobody looks at another annotator's labels or at rule or
   LLM results for those messages. Commit the corpus and label files only after all
   three annotators have finished.
2. **Original labels do not change.** Discuss disagreements after calculating
   kappa, without editing the original labels.
3. **The final evaluation set stays outside this repository.** Annotator C keeps it
   until the rules and LLM prompt are frozen. It must not be shown to annotators A
   or B, or to any AI tool, before then. After the freeze, all three annotators
   label it independently with blind sheets before the final evaluation is run.
4. **Risk levels map to labels as follows:** Low = `legit`; Medium and High = `scam`.
5. **`Uncertain` is reported separately.** It counts as incorrect for accuracy. For
   a real scam, it also counts as a miss for recall. Precision includes only
   messages predicted as `scam`. The `Uncertain` rate is always reported.
6. **Label frequency is reported with kappa,** because kappa can be unstable for
   rare labels.

**Known limitations:**

- Annotator C manages the gold labels for both sets, so C's annotation is not fully
  blind. Anyone else who collects examples may also know the answers to those
  examples.
- Annotator A saw the draft rules before labeling. The same applies to anyone else
  who reviews the rules before labeling, so their labels may be closer to the rules.

## Blind labeling

`analysis/labeling.py` makes labeling sheets that do not show the answers. The
reasons for its design are in the
[blind labeling log](logs/2026-11-30-blind-labeling.md). Everyone needs Python 3.10 or
later and the latest `main` branch. Follow these steps for the development set:

1. **Before you start:** The team confirms the codebook and merges it into `main`. It
   must not have any TODOs left.
2. **Annotator C** makes a folder **outside this repository** and puts the full
   `corpus.csv` in it, with all five columns. C hides personal data and real links,
   fills in `gold_label` and `subtype` without AI, and runs:

   ```
   python analysis/labeling.py make "FOLDER"
   ```

   This makes `labeling_A.csv`, `labeling_B.csv`, and `labeling_C.csv`. C gives A and
   B **only their own sheet**, tells them how many messages it has, and keeps
   `corpus.csv` private.
3. **Each annotator** saves their sheet outside the repository and fills in every label
   with `0` or `1`, without AI. Sorting the rows is fine, but do not change the IDs,
   text, or columns. In Excel, save the file as **CSV UTF-8 (Comma delimited)**. Then
   check that it is complete:

   ```
   python analysis/labeling.py check "labeling_B.csv"
   ```

   Use the full path to your own sheet. The result shows counts only, not label
   values. Tell the team only that you have finished.
4. **After all three have finished,** B and C send their sheets to A, and C also sends
   `corpus.csv`. Share them privately, not through GitHub. A puts all four files in one
   folder outside the repository and runs:

   ```
   python analysis/labeling.py combine "FOLDER"
   ```

   This writes `data/corpus.csv` and the three files in `data/labels/`. They can now
   be committed together.

What the sheets hide and check:

- They have only a temporary ID, the message text, and empty label columns. They hide
  the original IDs, because an ID such as `S001` can give away the answer.
- Each person gets a different order that does not depend on the gold labels.
- After the sheets are made, **do not change any message or original ID**. The sheets
  could no longer be combined. A gold label or subtype can still be corrected.
- If a message starts with `=`, `+`, `-`, or `@`, the sheet shows `'` before it. This
  stops Excel from reading it as a formula. The corpus keeps the original text.
- `make` stops if it finds a possible email address, phone number, or web address. It
  cannot find names or street addresses, so check every message yourself. If every
  match is harmless, add `--checked-by-hand`.
- `combine` changes nothing unless all three sheets are complete, and it never replaces
  real data that is already in the repository.

## Run the evaluation

The scripts use only Python's standard library. They run the same JavaScript engine
as the website. The reasons for their design are in the
[M4 log](logs/2026-11-30-m4-evaluation.md).

### Development set

Before you start, finish [Blind labeling](#blind-labeling). Annotator B must also have
approved the rules. Run these commands in the project folder:

```
python analysis/run_rules.py v1
python analysis/evaluate.py v1
```

To improve the rules, copy `rules_v1.json` to `rules_v2.json` and change `version`
to `"v2"` and `status` to `"draft"`. Make the changes, run `npm test`, and ask
annotator B to approve them. Then compare the two versions:

```
python analysis/run_rules.py v2
python analysis/evaluate.py v2 --compare v1
```

After [the check by hand](#check-the-metrics-by-hand), copy the before/after table
from `outputs/report_v2.md` to [CHANGELOG.md](CHANGELOG.md). Look at all four metrics and the messages that stopped
being correct. Accuracy can stay the same while recall falls.

To include LLM labels made with prompt v1, follow [LLM comparison](#llm-comparison),
then add `--llm v1` to `evaluate.py`.

| File in `outputs/` | Contents |
|---|---|
| `llm_vX.json` | LLM labels for prompt vX, with the model, date, and method (optional) |
| `rules_vX.json` | Result for each message, with fingerprints of the rules, engine, and messages |
| `metrics_vX.json` | All metrics, without message text |
| `report_vX.md` | Metrics, confusion matrix, subtypes, version changes, label frequency, and agreement |
| `counts_vX.md` | Totals for calculating the metrics by hand (parts 1 and 2) |
| `answers_vX.md` | The script's values, to compare after that calculation (part 3) |
| `errors_vX.md` | False positives, false negatives, and uncertain results, with the rules that fired |

### Check the metrics by hand

Annotator C calculates the metrics before seeing the script's values. Follow this
order after each evaluation:

1. A sends C **only `outputs/counts_vX.md`**. Part 1 has the six cells of the
   confusion matrix. Part 2 has the `00`, `01`, `10`, and `11` counts for each label
   and pair of raters. For the pair A-B, `01` means that A gave 0 and B gave 1.
2. C calculates all four metrics, kappa for each pair, and the mean kappa for each
   label and comparison. C sends these values to A.
3. A records C's values in `logs/` and commits that log **before** sending the
   answers. C's first values must not be changed after this.
4. A sends C `outputs/answers_vX.md` (part 3), and C compares the values.
5. Record the result in `logs/`, whether or not the values match. If any differ, find
   out why and record the reason.

**Until step 3 is finished, do not push anything from `outputs/` or share any metric.**
C could see the answers on GitHub or in the group chat. Adding results to
`CHANGELOG.md` must also wait.

The counts and answers files have no message text, message IDs, subtypes, or results
for single messages. Do not send the development `report_vX.md` for this check. It has
the script's values and subtypes, and it can list message IDs when it compares
versions. Each rule version has its own counts and answers files. The LLM gives linguistic labels only, so it has kappa counts but no
confusion matrix.

### Agreement

Cohen's kappa is calculated separately for each label:

| Comparison | Pairs |
|---|---|
| Human-human | A-B, A-C, B-C |
| Human-rules | A-Rules, B-Rules, C-Rules |
| Human-LLM | A-LLM, B-LLM, C-LLM |

The report shows each pair and the mean for each comparison. Labels are not combined
by majority vote, because that would hide disagreement between people. If both
raters give every message the same label, kappa is undefined. The report shows
`n/a`, leaves that pair out of the mean, and says how many pairs were included.

### Safeguards

| The scripts stop if | What to do |
|---|---|
| A label is missing or is not `0` or `1` | Ask that annotator to finish. The message does not show any label values. |
| The rules are a draft | Ask annotator B to review them |
| The rules changed after they were evaluated | Restore the file and save the changes as a new version |
| Development messages or the engine changed | Add `--rerun` to `run_rules.py`, then run `evaluate.py` again |
| Two messages have the same id or text | Correct or remove the duplicate |

Correcting a gold label or subtype does not need a new rule run. Run `evaluate.py`
again, and record the correction and the reason in `logs/`. Do not change a gold
label just because the rules got it wrong.

These checks prevent mistakes, but they cannot stop someone from going around them.
They also cannot check that people labeled without AI or that `--frozen` is true.

### Final set

1. Freeze the rules and the LLM prompt, if you use one. Do not change them after
   this step.
2. Follow the steps in [Blind labeling](#blind-labeling) with a **new folder** outside
   the repository. Put the full final set in it as `corpus.csv`. C needs the latest
   `main` branch with the development set, so the script can check for overlap:

   ```
   python analysis/labeling.py make "FINAL FOLDER" --set final --frozen
   ```

3. After everyone has finished and shared their files privately, A runs:

   ```
   python analysis/labeling.py combine "FINAL FOLDER" --set final
   ```

   This writes `data/final_corpus.csv` and three `data/labels/final_annotator_X.csv`
   files on A's computer.
4. Run the final evaluation, replacing `v2` with the frozen version:

   ```
   python analysis/run_rules.py v2 --set final --frozen
   python analysis/evaluate.py v2 --set final
   ```

To compare versions on the final set, run every version with the same options before
you look at any results. Then add `--compare v1` to `evaluate.py`.

The script stops if a final message has the same id or text as a development
message. It never replaces saved final results. The final metrics, report, counts, and
answers show totals only. Follow the same order to
[check the metrics by hand](#check-the-metrics-by-hand), using `counts_vX_final.md`
first and `answers_vX_final.md` last. `rules_vX_final.json` and `errors_vX_final.md` contain results for
single messages, so **do not use them to change the rules or show them to B's or C's
AI tools**.

Git ignores the final data files in step 3, but not the final results in `outputs/`.
The results can contain message text, so agree as a team before you commit them. If
you publish the final data after the evaluation, add its files with `git add -f`.

## Learned model

> **Current direction:** The team is testing a model that learns how important each
> linguistic feature is. The full codebook review, the 10-label annotation, human
> agreement (kappa), and the LLM comparison are paused. The sections about them
> describe optional tools, not completed work.

`analysis/train_model.py` trains a logistic regression model. Its features are the
rules: 1 if a rule matched, and 0 if it did not. It does not use a paid service.

The training data is the SMS phishing dataset by Sandhya Mishra (Mendeley Data, V1,
2022, DOI: [10.17632/f45bkkt8pr.1](https://doi.org/10.17632/f45bkkt8pr.1), CC BY 4.0).
Download `Dataset_5971.zip` from that page, and **keep it outside this repository**.
The script checks its hash. Then run:

```
python analysis/train_model.py train "PATH/Dataset_5971.zip" --model v2
```

**Model v1 is not used on the website.** It had a higher validation F1 than the
current rules (0.805 and 0.618), but its weights did not make linguistic sense. For
example, it judged a family term, a new number, and a command together as legit.

**Model v2 is not used on the website either.** It passed all seven linguistic checks
used to choose it. Its validation F1 (0.739) was almost the same as the F1 of the rule
score with a tuned cutoff (0.737). It also had 45 false alarms in 965 legit messages,
while the current rules had 2. The results for v1 and v2 are validation results.

**Model v3 is an experimental demo on the website.** It also learned from newer scam
messages in the Fishing for Smishing dataset by Agarwal et al. (2025, DOI:
[10.1145/3730567.3764431](https://doi.org/10.1145/3730567.3764431), CC BY 4.0). Its
code is in `analysis/train_model_v3.py`. On the test set, its F1 was 0.429. The F1 of
the rule score with a tuned cutoff was 0.375. **v3 found only 27.5% of scams, and it
has not been tested on enough real official notices.** Do not use it to decide whether
a real message is safe. Use **Judged by** on the page to switch to the rules.
`web/config.json` sets the model version. If the model cannot be loaded, the page uses
the rules. A published site must include `web/`, `rules/`, and `models/`.

See the reports for [v1](models/report_v1.md), [v2](models/report_v2.md), and
[v3](models/report_v3.md), and the
[machine learning log](logs/2026-11-30-machine-learning.md).

**The test split has now been used for v3.** Do not use these results to change the
model. A new model needs a new test set.

## LLM comparison

This optional step compares human labels with LLM labels. It **does not use an API
and must not cost extra money**. A person pastes each batch into a chat, and
`analysis/llm_label.py` checks and saves the answers. The script never uses the
network. The reasons for this design are in the [M5 log](logs/2026-11-30-m5-llm.md).

### Before you start

- The team has confirmed the codebook, and `prompts/v1.md` uses the same criteria.
- All three annotators have finished labeling.
- Personal data and real links have been hidden, such as by using `[link]`.
- The whole team has agreed to paste the messages into an AI chat.
- Extra paid usage is turned off in the account that will be used. If you reach a
  usage limit, wait until it resets. Do not pay to continue.

### 1. Prepare the batches

```
python analysis/llm_label.py prepare v1 --team-agreed
```

This writes `batch_01.txt`, an empty `answer_01.txt`, and so on to
`private/llm_v1/`. Git ignores `private/`. Each batch has up to 10 messages, with
temporary IDs and message text only. The order does not depend on the gold labels.

The script stops if it finds a possible email address, phone number, or web address.
**It cannot find names or street addresses, so check every message yourself.** If
every match is harmless, add `--checked-by-hand`.

### 2. Collect the answers

Use an incognito chat on claude.ai if you can. Do not use the chat that built this
project, because it has seen the rules. Do not use Claude Code either, because it
can load your settings, plugins, and hooks, even in an empty folder.

1. Turn off web search, connectors, and other tools. Remove any custom instructions
   that the chat would use. Choose one model, and write down its exact name.
2. Start a **new chat for each batch**, with the same model and settings. Paste the
   whole `batch_XX.txt` file.
3. Copy the whole reply into the matching `answer_XX.txt`, and save it as UTF-8.
   Do this before you close the chat, because incognito chats are not saved.
4. Use the **first reply with a valid format**. Never ask again because you disagree
   with the labels, and never correct a reply by hand.

Collect all the answers on one day if you can. Do not show them to anyone before you
save them.

### 3. Save the answers

```
python analysis/llm_label.py save v1 --model "MODEL NAME" --date YYYY-MM-DD
```

Replace the model name and date with the real ones. The script saves
`outputs/llm_v1.json` only if **every** answer is complete and valid. If a reply was
copied correctly but has the wrong format, paste the same batch into a new chat. Add
`--format-retries N`, where `N` is the total number of extra chats you started for
this reason.

Saved LLM labels are never replaced. To change the prompt, save it as a new version,
such as `prompts/v2.md`, and use `v2` in both commands. Keep the old prompt file.

### 4. Evaluate

```
python analysis/evaluate.py v1 --llm v1
```

The first `v1` is the rule version, and the second is the prompt version. The report
shows how the LLM labels were collected.

For the final set, freeze the prompt first. Add `--set final --frozen` to `prepare`
and `--set final` to `save`. The files go to `private/llm_vX_final/`.

### Limitations

- Chat replies cannot be reproduced exactly. The service may have its own hidden
  instructions, and the model can change.
- The model name, date, and number of extra chats are entered by hand. The script
  cannot check them, or check that the first valid reply was used.
- The LLM sees up to 10 messages at once, so one message may affect how it labels
  another. Human annotators may not work in the same way.

## Versioning

Never overwrite a released rule file. Copy it to a new version
(`rules_v1.json` -> `rules_v2.json`) and record the change in
[CHANGELOG.md](CHANGELOG.md).

## Milestones

- [x] M1: Scaffold, README, `.gitignore`
- [x] M2: Rule engine, `rules_v1.json`, unit tests
- [x] M3: Web UI with warning card and mode toggle
- [x] M4: Evaluation scripts
- [x] M5: Free LLM comparison script (optional; the prompt and real answers are still needed)
- [x] M6: `docs/rules.md`
