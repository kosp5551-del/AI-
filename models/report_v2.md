# Learned model v2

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

Logistic regression on 20 linguistic features from rules v1. Each feature is 1 if its rule matched and 0 if it did not. The regularization value was 100.

This version starts from the rule weights. One rule point equals 1.289 on the model's scale. Only the 5 features with at least 20 training matches could change. The other 15 kept their rule weights. Risk features cannot have negative weights, and protective features cannot have positive weights. A weight of 0 means that the feature has no effect.

| Feature | Starting weight | Learned weight |
| --- | --- | --- |
| `SA_DIR_01` | +2.577 | +2.465 |
| `PER_URG_02` | +1.289 | +1.280 |
| `PER_REW_01` | +2.577 | +2.781 |
| `STY_2P_01` | +1.289 | +1.201 |
| `PRO_NOACT_01` | -1.289 | -1.307 |

The chosen setting passed all 7 linguistic checks. These checks were also used to choose it, so passing them is not independent evidence. The AI chose them after seeing the v1 problems, and annotator B has not reviewed them.

v2 was designed after the v1 validation results were seen, and it uses the same validation set. Its validation results may look better than results on new messages.

## Validation results

These results were used to choose the settings and cutoffs, so they may look better than results on new messages.

| System | Precision | Recall | F1 | False alarm rate | Accuracy | TP | FP | FN | TN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Current rules | 0.950 | 0.458 | 0.618 | 0.002 | 0.955 | 38 | 2 | 45 | 963 |
| Rule score with a tuned cutoff | 0.716 | 0.759 | 0.737 | 0.026 | 0.957 | 63 | 25 | 20 | 940 |
| Learned model | 0.625 | 0.904 | 0.739 | 0.047 | 0.949 | 75 | 45 | 8 | 920 |

Decision: The learned model had a higher validation F1 than the current rules. **This is not enough to use it on the website.** Its weights must make linguistic sense, and it must be checked on new, real messages.

## What the model learned

A positive weight moves the result toward scam, and a negative weight moves it toward legit. A weight shows a pattern in this dataset together with the other features. It does not show that a feature causes a message to be a scam. Weights for features with few matches are less reliable.

| Feature | Weight | Matches in the training set |
| --- | --- | --- |
| `SA_THR_01` | +3.866 | 0 |
| `PER_FAM_02` | +3.866 | 2 |
| `PER_REW_01` | +2.781 | 125 |
| `SA_STA_01` | +2.577 | 4 |
| `PER_URG_01` | +2.577 | 8 |
| `STY_LINK_01` | +2.577 | 15 |
| `SA_DIR_01` | +2.465 | 183 |
| `SA_DIR_02` | +1.289 | 9 |
| `PER_AUT_01` | +1.289 | 19 |
| `PER_FEAR_01` | +1.289 | 7 |
| `PER_FAM_01` | +1.289 | 0 |
| `STY_ADDR_01` | +1.289 | 14 |
| `STY_FORM_01` | +1.289 | 1 |
| `STY_MOD_01` | +1.289 | 18 |
| `PER_URG_02` | +1.280 | 134 |
| `STY_2P_01` | +1.201 | 78 |
| `PRO_NAME_01` | -1.289 | 8 |
| `PRO_NOACT_01` | -1.307 | 2895 |
| `PRO_PWD_01` | -2.577 | 0 |
| `PRO_APP_01` | -2.577 | 0 |

## Limitations

- The dataset was published in 2022, and many of its messages may be older. Newer scams may be different.
- The sources of the scam and legit messages may be different. Few legit messages seem to be official notices, so the model may confuse a formal style with a scam. Test it on new, real notices from banks, delivery companies, and other services.
- The dataset has many more legit messages than scam messages. This may not match real life, so the model's score is not the real chance that a message is a scam. Do not rely on accuracy alone.
- Most scam messages in the dataset have a phone number. The model does not use that directly, but a number can help a rule find a command.
- The grouping method can miss similar messages that do not share six words in a row.
- The rules are a draft. Annotator B has not checked the features or the explanations.
