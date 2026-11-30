# 2026-11-30: Learning from linguistic features

AI tool: Claude Code (Claude Opus 5.5)

This note separates what the AI proposed from what people decided. Human reasons
are recorded only when someone stated them.

## 1. Change of direction

- **Human request:** A wanted the AI to find the linguistic features of scam messages
  and judge messages on its own. A asked why human records were needed.
- **AI explanation:** The website did not need human records to judge messages. They
  were needed for the planned comparison with human labels. The current rules use
  weights that the AI chose, so they are not machine learning.
- **AI proposal:** Keep the linguistic features, and train a model to learn how
  important each one is. The model can run in the browser without a paid API.
- **Human decision:** A chose this approach. A said that the team had been told in the
  group chat and that the assignment instructions seemed to allow it. Replies from B
  and C are not recorded.
- **Paused:** the full codebook review, the 10-label annotation, human agreement
  (kappa), and the manual LLM comparison. Their tools are still in the repository.
  Do not report results for these steps unless they are completed.

## 2. Data

- **Problem:** The team's workbook had only eight messages. The AI checked its
  structure and counts without displaying any message text.
- **AI proposal:** Use a public research dataset for training, and keep the team's
  messages for the final check. This changed the plan to use only messages collected
  by the team from public awareness materials.
- **Human decision:** A approved training on public data.
- **Dataset:** Mishra, S. (2022). *SMS PHISHING DATASET FOR MACHINE LEARNING AND
  PATTERN RECOGNITION*. Mendeley Data, V1. DOI: 10.17632/f45bkkt8pr.1. License:
  CC BY 4.0. This citation uses the creator listed in the DOI record.
- The downloaded ZIP file matched the official SHA-256 hash. It stays outside the
  repository. Saved model files have no message text.
- **Cleaning:** Repeated messages were merged, and 37 texts with both smishing and
  spam labels were removed. Similar messages stayed in the same split. The details
  are in [the model report](../models/report_v1.md).

## 3. Model v1

The data split, features, settings, and selection method were written in the code
before any model results were seen.

| Validation set | Precision | Recall | F1 |
|---|---|---|---|
| Current rules | 0.950 | 0.458 | 0.618 |
| Rule score with a tuned cutoff | 0.716 | 0.759 | 0.737 |
| Learned model v1 | 0.909 | 0.723 | 0.805 |

Settings and cutoffs were chosen on this set, so these results may look better than
results on new messages. **They are not test results.**

## 4. Why v1 is not used on the website

Model v1 had the highest F1, but its weights did not make linguistic sense. The AI
checked combinations of features, without writing any messages:

| Features | Model v1 | Current rules |
|---|---|---|
| Family term, new number, and command | legit | Medium |
| Threat, deadline, and command | legit | Medium |
| Institution, obligation, command, and threat | legit | Medium |
| Personal name, problem, command, and official app | scam | Uncertain |
| No features | scam | Low |

- 15 of the 20 features had fewer than 20 matches in the training set. Four had none:
  threats, family terms, password notices, and official app references.
- The model learned that a claim about a new number points toward legit. This was
  based on only two training messages.
- **AI decision:** Do not add v1 to the website, and do not use the test split yet.
  The test split can still be used fairly for a later model.
- **Change made after seeing the results:** The first condition for using a model was
  only a higher validation F1. The AI added a stricter one: its weights must make
  linguistic sense, and it must be checked on new, real messages. The v1 model and its
  results did not change.
- **Human decision:** TODO

## 5. Verification

- Tests use made-up words and fake features. They check the learned weights against
  exact values, the metrics, repeated and similar messages, the saved test result,
  and that training never analyzes the test split.
- **Error found by tests:** At first, training did not finish with two opposite
  features. Near the correct answer, rounding made an equal loss look larger. The
  comparison now allows only that tiny difference. The rule for finishing training
  did not change. The code could also have returned an unfinished result, but it now
  stops with an error. A test covers the case that failed.

## 6. Next step

- **AI proposal for v2:** Start from the rule weights, and change them only as much as
  the data supports. Keep the rule weight of any feature with fewer than 20 training
  matches. Do not let risk features lower the risk, or protective features raise it.
  Choose only settings that pass seven linguistic checks.
- **Human decision:** A asked for v2 without new data.
- **Human reason:** TODO
- **When this was decided:** The v2 method was written in the code after the v1
  validation results were seen, but before any v2 results were seen. The AI chose the
  seven checks, partly from the v1 problems. B has not reviewed them.

## 7. Model v2

v2 used the same training and validation data as v1. See
[the v2 report](../models/report_v2.md).

| Validation set | Precision | Recall | F1 | False alarms (of 965 legit) |
|---|---|---|---|---|
| Current rules | 0.950 | 0.458 | 0.618 | 2 |
| Rule score with a tuned cutoff | 0.716 | 0.759 | 0.737 | 25 |
| Learned model v2 | 0.625 | 0.904 | 0.739 | 45 |

- **v2 passed all seven checks, but learning helped very little.** Its F1 was only
  0.002 higher than the rule score with a tuned cutoff. The strongest regularization
  value (100) was chosen, and the five weights that could change stayed close to their
  rule weights. The other 15 features kept their rule weights.
- v2 found more scams but had many more false alarms than the current rules.
- The checks were also used to choose v2, so passing them is not independent evidence.
  The same validation set was used again, so these results may look better than
  results on new messages. **They are not test results.**
- **AI decision:** Do not add v2 to the website, and do not use the test split. v2
  shows that this dataset has too few examples of many features. Better training data
  is needed, especially newer scams and official legit notices.
- **Human decision:** TODO

**Errors found by tests before v2 was trained:**

1. The training code worked only for feature values of 0 and 1. v2 also uses sums of
   rule weights, such as 2 and -1. The code now uses the size and sign of each value.
2. A variable for the model name was reused for the data split name, so training v1
   ran the v2 method. The tests stopped this before any saved model changed.

After these errors were fixed, retraining v1 gave exactly the same model and report
as before.

## 8. C's candidate messages

- A shared a message from C about 60 candidate messages. The AI did not open the file,
  which is on C's computer.
- **30 legit candidates cannot be used for testing.** They come from the Mendeley
  dataset that was used to develop v1 and v2. Official legit notices from another
  source are needed.
- **30 scam candidates may be used after C checks them.** They come from the dataset
  for Agarwal et al. (2025), *Fishing for Smishing*. Its public repository has a
  CC BY 4.0 license. This data was not used for v1 or v2. If other messages from it
  are used for training, the 30 candidates and similar messages must be left out.
- **How the candidates were chosen, and whether AI was used:** TODO (C to confirm)

Not done: the test split, a check on the team's new messages, B's check of 20-30
results, and any change to the website.

## 9. Model v3 and the demo

- **Human request:** A asked for v3 and a demo. A reported that B and C had no
  objections. The details and reasons are not recorded, so do not report this as a
  full review.
- **New data:** English scam messages from six types in the *Fishing for Smishing*
  dataset. Messages similar to the first dataset were removed, and one message was
  used from each group of similar messages. No new legit messages were added.
- The method was written in the code after the v1 and v2 validation results were
  seen, but before any v3 results were seen. v3 passed all seven linguistic checks,
  which were also used to choose it. It also met the conditions for testing. The test
  split was used once.

| Test set (705 scam, 965 legit) | Precision | Recall | F1 | False alarms |
|---|---|---|---|---|
| Current rules | 0.981 | 0.143 | 0.250 | 2 |
| Rule score with a tuned cutoff | 0.970 | 0.233 | 0.375 | 5 |
| Learned model v3 | 0.975 | 0.275 | 0.429 | 5 |

- The F1 difference between v3 and the tuned rule score had a 95% interval of 0.035
  to 0.076. **v3 still missed 511 of 705 scams.** The rules often found too few
  features. See [the v3 report](../models/report_v3.md).
- **The results do not show how v3 handles real official notices.** The scam and
  legit messages came from different places. The second condition in section 4, a
  check on new, real messages, has not been met. At A's request, v3 is on the website
  only as an **experimental demo**. The page shows its limits and the rules result.
- **C's 30 scam candidates:** C's record numbers have not been received. Candidates
  used for training or validation, and similar ones, cannot be used for a final
  check. A file outside the repository lists the record numbers in each split.
- **Browser check:** Switching between the AI model and the rules worked, and so did
  both views. All 10 requests went to the local site, nothing was stored, and there
  were no console errors. The phone-size page did not scroll sideways. Screenshots
  timed out, so a person still needs to check how the page looks.
- Windows antivirus blocked one PowerShell editing command. It did not run. The AI did
  not turn off or try to bypass the antivirus. It used the file editing tool instead.

Not done: a check on new, real messages (including official notices), B's check of
20-30 results, and a user test.
