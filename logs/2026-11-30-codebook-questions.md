# 2026-11-30: Codebook questions

AI tool: Claude Code (Claude Opus 5.5)

This note separates what the AI proposed from what people decided. Human reasons
are recorded only when someone stated them.

## 1. What happened

- B drafted the codebook on the `b-linguistics` branch. It included eight questions
  for the team, and B asked A to look at three of them.
- A shared B's message with the AI. The AI read the draft (commit `5953d6e`) but did
  not change it. It had no message labels in it.
- The AI suggested a reply. A said that the reply had been sent. It is not recorded
  whether A changed the suggested reply first.
- B later added more difficult cases (commit `51026a3`). The AI has seen only the
  commit title and file name, not the new text.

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
- **Team decisions on all the questions:** TODO
- **Changes to the rules:** none yet. They will be made after the codebook is
  confirmed and reviewed by B.
