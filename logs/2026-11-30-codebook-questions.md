# 2026-11-30: Codebook questions

AI tool: Claude Code (Claude Opus 5.5)

This note separates what the AI proposed from what people decided. Human reasons
are recorded only when someone stated them.

## 1. What happened

- **Correction:** This log first said only that B drafted the codebook. B later
  reported that **almost all of the criteria were AI suggestions that B adopted
  without changes.** See section 6.
- The codebook draft on the `b-linguistics` branch had eight questions for the team.
  B's message asked A to look at three of them. According to B's record 5, B's AI
  assistant wrote a reply to A about the draft's status, and B sent it as written.
- A shared B's message with the AI. The AI read the draft (commit `5953d6e`) but did
  not change it. It had no message labels in it.
- The AI suggested a reply. A said that the reply had been sent. It is not recorded
  whether A changed the suggested reply first.
- B later added more difficult cases (commit `51026a3`). B's record 6 says that these
  were AI suggestions too.
- B then added the team decisions (commit `04bf8c7`), and A's AI read that version.
  See section 7.

## 2. Suggested answers to B's three questions

Main principle: **the rules should follow the codebook, not the other way around.**

| Question | AI proposal |
|---|---|
| Add a notes column to the label files? | No. The scripts accept a fixed set of columns. Each annotator keeps private notes outside the repository until all three have finished labeling. |
| Should "no action demanded" need an explicit statement? | Yes. Change the rule to match the codebook. |
| Should "near `[link]`" mean the same sentence? | If the team confirms this, change the engine to match. |

The AI also suggested using one message as the unit of annotation, because the label
files and evaluation scripts already use one row per message.

## 3. Other questions the AI found in the draft

The suggested reply asked the team to decide:

1. Is "will be suspended" a `threat` without a stated condition?
2. Is `protective` = 1 when a message has both an app reference and a link?
3. Does the "dear" in "Dear Sarah" or "Dear customer" count as `familiarity`?
4. Is a negative command, such as "Do not share your code", a `directive`?
5. Does a promise not to ask for a PIN or security code count as `protective`?

## 4. Protecting the codebook from the rules

- The AI found other differences between the rules and the draft. They are left out
  of this log on purpose, because B and C can read it. Add them after the codebook
  is confirmed.
- The AI advised A not to share these differences with B or C until then, so that
  the codebook is not changed to fit the rules. The suggested reply also asked B not
  to look at the engine's current value for second-person density.
- **Limitation:** The draft rules are already in this repository, so the team cannot
  be fully prevented from seeing them.

## 5. Decisions

- **A's reasons for the reply:** TODO (A to add)
- **First team decisions:** made by an AI assistant and accepted by the team. See
  section 7.
- **Decisions after human review:** TODO. See section 8.
- **Changes to the rules:** none yet. They will be made after the codebook is
  confirmed. B will review them after labeling is finished.

## 6. How the codebook criteria were written

B shared these records through A. They describe B's work with B's AI assistant, not
with A's AI, which wrote this log. The table keeps their content but shortens the
wording. The reasons that B's AI assistant gave are not in the records.

| No. | AI suggestion | Human decision | Human reason |
|---|---|---|---|
| 1 | Annotation rules: label features, not verdicts; independent labels; grouped labels; mark 0 and add a note when unsure; names and kinship terms; "no action" only when explicit; indirect directives count | Adopted (all 8) | Agreed with the AI's stated reasons |
| 2 | Criteria for `directive`, `threat`, and `status_claim` | Adopted (all 7) | Agreed with the AI's stated reasons |
| 3 | Criteria for `urgency`, `authority`, `fear`, `reward`, and `familiarity` | Adopted (all 10) | Agreed with the AI's stated reasons |
| 4 | Criteria for `style_register` and `protective`, and three team questions | Adopted (all 10) | Agreed with the AI's stated reasons |
| 5 | A reply to A about the draft's status | Adopted as written | Not stated |
| 6 | Difficult cases for six labels, and a team question about scarcity | Adopted (all 10) | Agreed with the AI's stated reasons |
| 7 | Decisions on team questions 1-9 | The team let the AI decide and accepted its decisions | Team decision after the meeting. B wrote that people were now deciding these again. |

- **In records 1-4 and 6, all 45 AI suggestions were adopted.** None were changed or
  rejected. The total includes some team questions, so it is not the number of
  criteria.
- B also told the team that almost all of the Definition, Include, Exclude, and
  Difficult cases fields were AI suggestions adopted without changes. B suggested
  that all three people review them again.
- **This was not the plan.** B was supposed to make the final decisions, and the AI
  was supposed to ask questions and organize B's answers.

## 7. Problems found in commit `04bf8c7`

1. **The codebook said that the team had let the AI make its decisions.** It listed 11
   decisions. Nine match the team questions in record 7. The other two, on
   overlapping labels and single grouped labels, were already listed in the first
   draft as resolved by B.
2. **The threshold for second-person density was copied from the rules** (at least 3
   forms and 12% of words). A's AI had chosen these numbers as a first guess, without
   data. Using them for people too could make human-rule agreement on
   `style_register` look higher than it really is. The records do not say who looked
   at the rule file. B later said that the rule file and `docs/rules.md` would not be
   shown to AI again.
3. **The five questions in section 3 had no recorded decision.**

- **AI proposal:** Do not confirm the codebook yet. Let all three people write their
  own ideas without AI first, and then review every criterion and decision. Keep the
  record of what the AI decided.
- **Human decision:** B agreed not to add confirmation dates yet. B also suggested
  reviewing all the criteria, not only the team decisions.

## 8. Human review

- **Status:** A said that the team had reviewed and confirmed the codebook. When A's
  AI then checked GitHub, `b-linguistics` was still at `04bf8c7`. It had no review
  changes, and all three confirmation dates were still TODO.
- **Reviewed codebook commit:** TODO
- **How the review was done, and whether AI was used:** TODO
- **Criteria kept, changed, and deleted:** TODO
- **Criteria that people did not review:** TODO
- **Decisions and human reasons, including second-person density:** TODO
- **Practice results:** TODO

## 9. Limitations for the report

- Even after human review, describe this codebook as **drafted by AI and reviewed by
  people**, only as far as the review was really done. It was not written by people
  from the beginning.
- People saw the AI's criteria before the review, so the AI may still have influenced
  their decisions. It may also affect agreement between the human annotators.
- AI wrote most of the criteria, so they may be easier for an LLM to follow. High
  human-LLM agreement alone does not show that the LLM is accurate.
- The team has seen the rule file's threshold for second-person density, so any new
  choice may be influenced by it.
