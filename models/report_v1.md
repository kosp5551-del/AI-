# Learned model v1

This file was created by `analysis/train_model.py`. Do not edit it by hand. It has no message text.

## Data

SMS PHISHING DATASET FOR MACHINE LEARNING AND PATTERN RECOGNITION. Creator: Sandhya Mishra. Mendeley Data, version 1 (2022). DOI: 10.17632/f45bkkt8pr.1. License: CC BY 4.0.

The dataset has 5971 messages. Messages that differ only in numbers, punctuation, or capital letters were counted as one, which left 5707 different texts. 37 of them had more than one label and were removed. This left 4826 ham, 414 smishing, and 430 spam messages. Smishing counts as scam and ham as legit. Spam was not used for training.

Messages that share six words in a row were kept in the same split.

| Split | Groups | Scam | Legit |
| --- | --- | --- | --- |
| train | 2787 | 248 | 2896 |
| validation | 927 | 83 | 965 |
| test | 928 | 83 | 965 |

## Model

Logistic regression on 20 linguistic features from rules v1. Each feature is 1 if its rule matched and 0 if it did not. The regularization value was 0.1.

## Validation results

These results were used to choose the settings and cutoffs, so they may look better than results on new messages.

| System | Precision | Recall | F1 | False alarm rate | Accuracy | TP | FP | FN | TN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Current rules | 0.950 | 0.458 | 0.618 | 0.002 | 0.955 | 38 | 2 | 45 | 963 |
| Rule score with a tuned cutoff | 0.716 | 0.759 | 0.737 | 0.026 | 0.957 | 63 | 25 | 20 | 940 |
| Learned model | 0.909 | 0.723 | 0.805 | 0.006 | 0.972 | 60 | 6 | 23 | 959 |

Decision: The learned model had a higher validation F1 than the current rules. **This is not enough to use it on the website.** Its weights must make linguistic sense, and it must be checked on new, real messages.

## What the model learned

A positive weight moves the result toward scam, and a negative weight moves it toward legit. A weight shows a pattern in this dataset together with the other features. It does not show that a feature causes a message to be a scam. Weights for features with few matches are less reliable.

| Feature | Weight | Matches in the training set |
| --- | --- | --- |
| `STY_ADDR_01` | +4.701 | 14 |
| `SA_STA_01` | +4.232 | 4 |
| `PER_REW_01` | +3.794 | 125 |
| `PER_FEAR_01` | +1.455 | 7 |
| `STY_LINK_01` | +1.253 | 15 |
| `PER_URG_02` | +0.978 | 134 |
| `STY_FORM_01` | +0.045 | 1 |
| `SA_THR_01` | +0.000 | 0 |
| `PER_FAM_01` | +0.000 | 0 |
| `PRO_PWD_01` | +0.000 | 0 |
| `PRO_APP_01` | +0.000 | 0 |
| `PER_AUT_01` | -0.484 | 19 |
| `SA_DIR_01` | -0.546 | 183 |
| `PER_URG_01` | -0.661 | 8 |
| `PRO_NAME_01` | -0.709 | 8 |
| `PER_FAM_02` | -1.577 | 2 |
| `STY_MOD_01` | -2.279 | 18 |
| `STY_2P_01` | -2.474 | 78 |
| `SA_DIR_02` | -3.427 | 9 |
| `PRO_NOACT_01` | -4.300 | 2895 |

## Limitations

- The dataset was published in 2022, and many of its messages may be older. Newer scams may be different.
- The sources of the scam and legit messages may be different. Few legit messages seem to be official notices, so the model may confuse a formal style with a scam. Test it on new, real notices from banks, delivery companies, and other services.
- The dataset has many more legit messages than scam messages. This may not match real life, so the model's score is not the real chance that a message is a scam. Do not rely on accuracy alone.
- Most scam messages in the dataset have a phone number. The model does not use that directly, but a number can help a rule find a command.
- The grouping method can miss similar messages that do not share six words in a row.
- The rules are a draft. Annotator B has not checked the features or the explanations.
