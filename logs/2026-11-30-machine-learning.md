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
  the data supports. Risk features must not lower the risk, and protective features
  must not raise it. Features with little data then stay close to their rule weights.
  This idea came after the v1 validation results, so report it that way. Test the
  final model once, and then check it on the team's new messages.
- **Human decision:** TODO

Not done: the test split, the team's new messages, B's check of 20-30 results, and
any change to the website.
