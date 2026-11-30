# Changelog

This file records every change to the detection rules. Never overwrite a released
rule file, and only report metrics produced by the evaluation scripts.

## Rule versions

### rules_v1 (2026-11-30, draft)

- **Status:** first draft, written with AI. Annotator B has not reviewed it yet.
- **Contents:** 20 rules: 4 speech-act rules, 7 persuasion rules, 5 style and
  register rules, and 4 protective rules.
- **Weights and thresholds:** initial judgments. They were not tuned on any data.
- **Metrics:** none. This version has not been run on the corpus.
- **Draft edits in M3:** added short label names for the website. Changed the
  familiarity safe action from "the new number" to "this message", because a family
  greeting can match without any mention of a new number. These edits do not change
  matching, weights, or risk levels. See
  [the M3 log](logs/2026-11-30-m3-web-ui.md).
- **Rule document (M6):** [docs/rules.md](docs/rules.md) is created from the rule
  file. M6 did not change the rules. See [the M6 log](logs/2026-11-30-m6-rules-doc.md).
- **Known limitations:** see `logs/2026-11-30-m2-rule-engine.md`.

## Entry template

Copy this template for each new rule version. Copy the metrics table and the lists
of changed messages from `outputs/report_vX.md`, made with
`python analysis/evaluate.py vX --compare vY`.

### rules_vX (YYYY-MM-DD)

- **Failed input:** development corpus ID(s) and error type (false positive or
  false negative)
- **Rules that fired:** rule ID(s), or "none"
- **Linguistic reason:** why the previous rules failed
- **Rule change:** rule ID(s) and what changed
- **Messages that became correct:** development corpus ID(s), or "none"
- **Messages that stopped being correct:** development corpus ID(s), or "none"
- **Approved by:** annotator B (date)

| Metric (development set) | Before | After |
|---|---|---|
| Accuracy | | |
| Precision | | |
| Recall | | |
| Uncertain rate | | |
