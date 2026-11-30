# 2026-11-30: Blind labeling

AI tool: Claude Code (Claude Opus 5.5)

This note separates what the AI proposed from what people decided. Human reasons
are recorded only when someone stated them.

## 1. A mistake in the AI's plan

- **What was wrong:** The AI's instructions and the README said to put real messages
  in `data/corpus.csv` before labeling. That file also has the gold label, source, and
  subtype. A and B could have seen the answers before labeling. The instructions for
  the final set had the same problem.
- **How it was found:** A shared a teammate's questions about where to put the
  development data and who should fill in `gold_label` and `subtype`. While preparing
  the reply, the AI noticed the problem and told A.
- **Effect:** When the AI checked the remote branches before building this feature,
  no corpus file had changed, so the answers had not been shared through GitHub. The
  AI cannot check whether any data was shared in another way.
- **AI proposal:** Make blind labeling sheets, and add the corpus to the repository
  only after all three annotators have finished.
- **Human decision:** A asked the AI to add this feature.
- **Human reason:** TODO (A to add)

## 2. How the sheets hide the answers

The choices below are AI proposals.

1. **The sheets have only temporary IDs, message text, and empty label columns.**
   Original IDs are hidden too, because an ID such as `S001` can give away the answer.
2. **Each annotator gets a different order.** It comes from a hash of the annotator,
   original ID, and message text, so it does not depend on the gold labels. Different
   orders also make it less likely that the order affects everyone in the same way.
3. **The full corpus must stay outside the repository until labeling is finished.** The
   script does not accept a folder inside the repository.
4. **Labeling cannot start while the codebook has a TODO.**
5. **The sheets do not match if a message or original ID changes.** The labels would
   no longer be for the same text. Gold labels and subtypes can still be corrected.
6. **Completion checks show counts only.** They do not show message text or label
   values.
7. **The sheets are combined only if all three are complete.** Existing real data is
   never replaced.

- **Human decision on these choices:** TODO
- **Human reason:** TODO

## 3. Verification

- All 74 Python tests pass. The 14 new labeling tests use neutral phrases in temporary
  folders.
- In one test, the original IDs and corpus order both gave away the answers. The
  sheets showed neither. Changing the gold labels, sources, subtypes, and corpus order
  gave exactly the same sheets.
- Each person and message had a different pattern of labels. All of them were saved
  for the right person and message, even after the sheets were sorted.
- The tests also cover unfinished, missing, invalid, and swapped sheets, changed
  messages, line endings, text that looks like an Excel formula, possible personal
  data, existing data, and overlap between the two sets.
- In the real project, four commands were tried with temporary neutral data or a folder
  inside the repository. Each one stopped with a clear reason and changed nothing.

Not verified: real data, saving the sheets in Excel, and Mac computers.

## 4. Limitations

- C manages the gold labels, so C is not fully blind. Anyone else who collects examples
  may also know the answers to those examples.
- A message may still give away the answer through its wording.
- The script cannot stop someone from sharing the corpus early, opening another
  person's sheet, or using AI to label.
