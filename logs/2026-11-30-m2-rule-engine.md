# 2026-11-30: M2 rule engine and draft rules

AI tool: Claude Code (Claude Opus 5.5, then Claude Fable 5.2)

This note separates what the AI proposed from what people decided. Human reasons
are recorded only when someone stated them.

## 1. Draft rules (`rules/rules_v1.json`)

- **AI proposal:** 20 rules with lexicons, weights, explanations, and examples,
  based on the framework in the project brief.
- **Evidence used:** the brief and short test phrases only. The AI did not read or
  use the corpus, and no rule was tuned on data.
- **Human decision:** TODO. Annotator B must review the concepts, lexicons,
  weights, and explanations before the first evaluation.

## 2. Decisions that affect the linguistic framework

Each of these is an AI proposal that the team can change.

1. **Imperatives need a clause-initial position.** A listed verb counts as a
   directive only at the start of a clause, after "please" or "kindly", or when it
   is coordinated with an earlier imperative ("Click here and confirm").
2. **compromise.js is corrected by word lists.** The tagger labels some short
   commands as nouns ("Click [link]", "Call customer service"). A following word
   from `complement_starters` (e.g., "your", "the", "customer") confirms the
   imperative. A following adjective or past form rejects it ("Update available").
3. **Negated commands are not directives.** "Do not click the link" does not match
   the directive rule or the link rule.
4. **A threat needs two parts.** It must have a condition ("or", "otherwise",
   "if you do not") and a negative consequence in the same sentence.
5. **A status claim must describe a problem.** "Your parcel has been delivered"
   does not match.
6. **Words inside a web address are ignored.** They are not part of the message's
   language.
7. **"No action demanded" is defined by the other rules.** It applies when no
   directive, threat, obligation, or link was found.
8. **An app reference is protective only without a link.**
9. **Family terms are not personal names.** "Hi Mum" is familiarity, not
   personalized address.
10. **Each rule counts once per message.** Repeating a phrase does not raise the
    score.
11. **`Uncertain` means partly offset risk.** Risk alone reaches Medium, but
    protection lowers the net score to between 1 and 3.
12. **Protection is limited to 5 points,** so protective phrases alone cannot
    cancel a High-risk message.
13. **The Low message never says that a message is safe.** It says that few warning
    signs were found.
14. **Indirect directives are an addition to the brief (`SA_DIR_02`).** The brief
    lists imperatives only. The AI added requests such as "Could you send" so that
    fewer messages with a request count as "no action demanded".
15. **One phrase can count under several rules.** "Your account has been suspended"
    counts as both a status claim and a fear appeal.

## 3. Engineering decisions

- **compromise 14.20.0 instead of 14.21.0.** Version 14.21.0 was three days old.
  The AI chose the previous release, checked its hash against npm, and searched
  the file for network calls.
- **Word characters are limited to English and accented Latin letters.** The first
  analysis took 0.6-1.4 seconds with full Unicode classes and 0.2-0.4 seconds
  after the change (measured on one laptop). These times cover rule matching only.
  They leave out the first run of compromise.js, so the full first analysis takes
  longer.
- **Rule files are validated before use.** Editing mistakes produce an error that
  names the rule.

## 4. Known limitations found with short test phrases

These were not fixed, so that later rule changes can be based on corpus evidence.

| Phrase | Result | Reason |
|---|---|---|
| "To avoid this verify your details" | Directive missed | No punctuation or "please" before the verb |
| "Track parcel" | Directive missed | Tagged as two nouns, and "parcel" is not in `complement_starters` |
| "Update to our terms", "Open until 5pm", "Use by Friday" | Directive found (false alarm) | A listed word starts the clause and is tagged as a verb |
| "The river bank" | Authority found (false alarm) | "bank" has more than one meaning |
| "must-see film" | Obligation found (false alarm) | A hyphen counts as a word boundary |
| "you have 2 days off" | Deadline found (false alarm) | The pattern does not check the following word |

Scammers can also copy protective phrases such as "we will never ask for your
password". Each protective explanation says so.

## 5. Verification

- 34 unit tests pass (`npm test`). They use short phrases and neutral made-up words
  only.
- The tests check every rule's `example` and `counterexample`, the scoring
  thresholds, exact highlight positions, validation errors, and that a
  browser-like environment gives the same results as Node.
- Not verified: accuracy on real messages. That needs the corpus and M4.
