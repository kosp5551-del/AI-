# 2026-11-30: M4 evaluation scripts

AI tool: Claude Code (Claude Opus 5.5)

This note separates what the AI proposed from what people decided. Human reasons
are recorded only when someone stated them.

## 1. Decisions about measurement

A asked the AI to start M4. A had already approved how risk levels map to `scam` and
`legit` and how `Uncertain` is counted (see the project setup log). The choices
below are new AI proposals.

1. **Kappa is calculated for pairs of raters, then averaged.** Labels are not
   combined by majority vote, because that would hide disagreement between people.
2. **Undefined values stay undefined.** The report shows `n/a`, not 0 or 1. It also
   says how many pairs are included in each mean.
3. **Kappa is shown with label frequency and percent agreement,** because it can be
   unstable for rare labels.
4. **Every metric shows its counts,** such as `0.600 (6/10)`. A small set can make a
   percentage look more precise than it is.
5. **Version comparisons show new errors as well as fixes.** In a test with five
   short phrases, accuracy stayed at 0.400, but recall fell from 0.500 to 0.
6. **Results are also shown by subtype,** so the team can check legitimate urgent
   messages separately.

- **Human decision:** TODO
- **Human reason:** TODO

## 2. Decisions that protect the evaluation

1. **Rules do not run until labeling is complete.** The script checks that all three
   label files have a 0 or 1 for every message and label. Errors do not show message
   text or label values.
2. **Draft rules do not run.** Annotator B must approve them first.
3. **Evaluated rules cannot change.** Each result file stores fingerprints of the
   rules, messages, and engine. Changed rules must be saved as a new version.
4. **An engine change is reported.** If the engine or compromise.js changed between
   two versions, the report says that the rules may not be the only cause.
5. **The final set has extra checks.** It needs `--frozen` and cannot share an id or
   text with the development set. The script never replaces saved final results.
   The final metrics and report show totals only.

The scripts cannot check whether people labeled without AI, whether the rules and
prompt are really frozen, or whether someone went around the checks. For example,
someone could delete a result file. The Git history can help only if the files were
committed.

## 3. Engineering decisions

- **Only Python's standard library is used.** The calculations are short, can be
  checked by hand, and need no installation.
- **Python runs the website's JavaScript engine.** The rules are not written again
  in Python, so the demo and the evaluation use the same logic.
- **Messages in the error report are in code blocks,** so web addresses in them are
  not clickable.

## 4. Problem found and fixed during development

The first version of `evaluate.py` could use development results from an older
engine. It now stops and asks for a new rule run. Earlier versions in a comparison
and final results are kept as they were.

## 5. Verification

- 27 new Python tests and the 48 existing Node tests pass.
- The expected values were calculated by hand. They cover kappa values of 1, 0.4,
  0, and -1, undefined kappa, the confusion matrix, all four metrics, subtypes, and
  version changes. The mean kappa in a sample report (0.697) was also checked by
  hand.
- The tests run the full process in temporary folders with short phrases. They do
  not read the team's corpus or labels.
- The tests cover incomplete labels, draft rules, changed rules, messages, and
  engine files, final-set checks, and invalid data files.
- In the real project, the three commands that were tried stopped with a clear
  reason and saved nothing. The rules are still a draft, and there is no real data.

Not verified: results on real data, real LLM labels (M5), and computers other than
the Windows laptop used for development.

## 6. Addition: counts for checking the metrics by hand

- **Request:** In a message that A shared with the AI, C asked for totals to check
  the metrics: the six cells of the confusion matrix, and either Fleiss' kappa
  counts or the `00`, `01`, `10`, and `11` counts for each label and pair of raters.
  C asked the team not to send message text, message IDs, or labels or predictions
  for single messages.
- **What was missing:** The scripts already saved the confusion matrix, but not the
  four counts for each pair.
- **AI proposal:** Save the four counts and create a separate file,
  `outputs/counts_vX.md`, that has totals only. The development report is not
  suitable, because it has subtypes and can list message IDs. The script's own
  values come last, so that C can calculate the values first.
- **Human decision:** A asked the AI to add this before the first evaluation.
- **Kappa type:** Cohen's kappa for each pair. Fleiss' kappa is not used, so its
  counts are not included.
- **LLM:** The LLM gives linguistic labels only, so it has no confusion matrix.
- **Verification:** Six new tests were added. All 42 Python tests and 49 Node tests
  pass. One test calculates kappa for all 60 combinations of label and pair, using
  only the counts and a separate formula. All 60 results matched the script,
  including undefined values. Other tests check that the counts file has no message
  text, IDs, or subtypes, even when versions are compared, and that the final counts
  file has no message text or IDs.
- **Test error found and fixed:** One new test first failed because it counted the
  two table headers as data (62 rows instead of 60). The counts file was correct, so
  only the test was changed.

Not verified: C's check with real results. There is no real data yet.

## 7. Change: separate files for the counts and the answers

- **Request:** In another message that A shared with the AI, C asked for only parts 1
  and 2 first. C would send the calculated values before receiving part 3.
- **Problem:** All three parts were in `counts_vX.md`, so part 3 could be sent by
  mistake.
- **AI proposal:** Keep parts 1 and 2 in `counts_vX.md`, and move part 3 to
  `answers_vX.md`. Commit C's values before sending the answers. Until then, do not
  push any output or share any metric.
- **Human decision:** A asked the AI to split the file.
- **Human reason:** TODO (A to add)
- **Verification:** Tests check that the counts file has no calculated metric, kappa,
  or label frequency table. They also check that neither file has message text, IDs,
  or subtypes, even when versions are compared.

Not verified: the new order with real results. The scripts cannot stop someone from
sharing or pushing the answers too early.
