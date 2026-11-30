# Learned model v3 (experimental)

This file was created by `analysis/train_model_v3.py`. Do not edit it by hand. It has no message text.

## Data

- SMS PHISHING DATASET FOR MACHINE LEARNING AND PATTERN RECOGNITION. Sandhya Mishra. Mendeley Data, version 1 (2022). DOI: 10.17632/f45bkkt8pr.1. License: CC BY 4.0.
- Fishing for Smishing dataset (IMC 2025). Sharad Agarwal, Antonis Papasavva, Guillermo Suarez-Tangil, Marie Vasek. https://github.com/reportsmishing/Smishing-Dataset-IMC25. DOI: 10.1145/3730567.3764431. License: CC BY 4.0.

The new data had 16104 English messages of the chosen types. 591 were removed because they were the same as, or similar to, messages in the first dataset. The rest had 9947 different texts in 3111 groups of similar messages. One message from each group was used. **All legit messages come from the first dataset.**

| Split | Scam | Legit |
| --- | --- | --- |
| train | 2114 | 2896 |
| validation | 706 | 965 |
| test | 705 | 965 |

| New scam type | train | validation | test |
| --- | --- | --- | --- |
| banking | 874 | 291 | 291 |
| delivery | 307 | 103 | 102 |
| government | 275 | 92 | 92 |
| telecom | 297 | 99 | 99 |
| hey mum/dad | 17 | 6 | 6 |
| wrong number | 96 | 32 | 32 |

## Validation results

These results were used to choose the settings and cutoffs. The same legit messages were also used to choose v1 and v2, so these results may look better than results on new messages. The model and the tuned rule score could have at most 2% false alarms. The chosen setting passed all 7 linguistic checks. These checks were also used to choose it, so passing them is not independent evidence.

| System | Precision | Recall | F1 | False alarm rate | Accuracy | TP | FP | FN | TN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Current rules | 0.979 | 0.133 | 0.234 | 0.002 | 0.633 | 94 | 2 | 612 | 963 |
| Rule score with a tuned cutoff | 0.977 | 0.238 | 0.383 | 0.004 | 0.676 | 168 | 4 | 538 | 961 |
| Learned model | 0.977 | 0.302 | 0.461 | 0.005 | 0.702 | 213 | 5 | 493 | 960 |

Decision: v3 passed the validation condition. Its F1 had to be higher than both rule systems. **Passing does not show that it is ready for real use.**

## Test results

The test split was not used for training or for choosing settings. These results are saved only once.

| System | Precision | Recall | F1 | False alarm rate | Accuracy | TP | FP | FN | TN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Current rules | 0.981 | 0.143 | 0.250 | 0.002 | 0.637 | 101 | 2 | 604 | 963 |
| Rule score with a tuned cutoff | 0.970 | 0.233 | 0.375 | 0.005 | 0.673 | 164 | 5 | 541 | 960 |
| Learned model | 0.975 | 0.275 | 0.429 | 0.005 | 0.691 | 194 | 5 | 511 | 960 |

Scam messages found in each group:

| Scam messages | Total | Current rules | Rule score with a tuned cutoff | Learned model |
| --- | --- | --- | --- | --- |
| first dataset | 83 | 46 | 54 | 56 |
| banking | 291 | 32 | 67 | 83 |
| delivery | 102 | 7 | 13 | 16 |
| government | 92 | 6 | 8 | 13 |
| telecom | 99 | 8 | 15 | 19 |
| hey mum/dad | 6 | 1 | 5 | 5 |
| wrong number | 32 | 1 | 2 | 2 |

95% intervals for test F1:

| Value | Low | High |
| --- | --- | --- |
| model | 0.372 | 0.482 |
| tuned rule score | 0.312 | 0.434 |
| model minus tuned rule score | 0.035 | 0.076 |

## What the model learned

13 features had at least 20 training matches and could change. The others kept their rule weights. Positive weights move the result toward scam, and negative weights move it toward legit. A weight of 0 has no effect.

| Feature | Starting weight | Final weight | Training matches |
| --- | --- | --- | --- |
| `SA_THR_01` | +3.456 | +3.456 | 4 |
| `PER_FAM_02` | +3.456 | +3.456 | 14 |
| `SA_STA_01` | +2.304 | +2.764 | 99 |
| `PER_AUT_01` | +1.152 | +2.653 | 353 |
| `STY_ADDR_01` | +1.152 | +2.587 | 183 |
| `PER_REW_01` | +2.304 | +2.402 | 292 |
| `PER_URG_01` | +2.304 | +2.304 | 9 |
| `STY_LINK_01` | +2.304 | +2.239 | 23 |
| `PER_FEAR_01` | +1.152 | +2.017 | 127 |
| `SA_DIR_01` | +2.304 | +1.961 | 819 |
| `PER_FAM_01` | +1.152 | +1.152 | 10 |
| `STY_FORM_01` | +1.152 | +1.152 | 12 |
| `STY_MOD_01` | +1.152 | +0.922 | 78 |
| `SA_DIR_02` | +1.152 | +0.720 | 23 |
| `STY_2P_01` | +1.152 | +0.700 | 176 |
| `PER_URG_02` | +1.152 | +0.530 | 248 |
| `PRO_NAME_01` | -1.152 | -0.497 | 27 |
| `PRO_NOACT_01` | -1.152 | -1.095 | 4068 |
| `PRO_PWD_01` | -2.304 | -2.304 | 0 |
| `PRO_APP_01` | -2.304 | -2.304 | 2 |

## Limitations

- **The scam and legit messages come from different places.** Most scam messages are newer user reports, but the legit messages are older, and few seem to be official notices. The model may learn this difference instead of scam language, and these results cannot show how often it wrongly warns about real notices. Check it on new, real notices before using it for real decisions.
- The numbers of scam and legit messages do not match real life, so the score is not the real chance that a message is a scam.
- The grouping method can miss similar messages. The scam types come from the dataset and were not checked by the team.
- The rules are a draft. A reported that B and C had no objections, but no reasons were recorded.
