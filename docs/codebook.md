# Annotation Codebook

> **Status: template.** The label set is provisional. Annotator B drafts the
> criteria, and the whole team confirms the label set and criteria before labeling
> starts. Human annotators, the rule engine, and the LLM must all use the same
> labels.

## Labels

Each label is binary: `1` = present, `0` = absent. A message can have several labels.

## Annotation rules

- **Unit of annotation: to be confirmed by the team.** The table below assumes
  one row per message. Do not start labeling until the team confirms the unit.
- **Label features, not verdicts.** Mark a label when the feature is present,
  whether the message is a scam or legitimate. Do not consider the gold label.
- **Labels are independent.** Judge each label on its own. One phrase can count
  for several labels (e.g., "suspended within 24 hours" may count for `threat`,
  `fear`, and `urgency`).
- **Grouped labels.** `style_register` and `protective` are `1` if at least one
  of their sub-features is clearly present.
- **When unsure, mark `0`** and write the message ID in a separate note.

| Label (CSV column) | Category | Covers |
|---|---|---|
| `directive` | Speech acts | Directives |
| `threat` | Speech acts | Threats as conditional commissives |
| `status_claim` | Speech acts | Assertives that claim status |
| `urgency` | Persuasion strategies | Deadlines and temporal pressure |
| `authority` | Persuasion strategies | Authority / impersonation |
| `fear` | Persuasion strategies | Loss, suspension, legal action, penalty |
| `reward` | Persuasion strategies | Reward / lure |
| `familiarity` | Persuasion strategies | Familiarity, unexplained intimacy |
| `style_register` | Style and register | Generic address, formulaic phrasing, second-person density, modal pressure, action verb near `[link]` |
| `protective` | Protective features | Personalized name, no-password notice, official app instead of a link, no action demanded |

## Criteria

Complete every field before labeling starts. Use short phrases as examples, not
full scam messages.

### `directive`

- Definition: An utterance that asks the reader to perform a concrete action
  outside the message (e.g., click, call, reply, pay, enter information).
- Include: Imperatives and indirect requests with this function, including
  opt-out instructions ("reply STOP").
- Exclude: Requests for attention or a mental state only ("please note",
  "don't worry").
- Difficult cases: Indirect directives ("you must verify", "Can you ...?") count
  as `directive` if they ask the reader to act. If they use a modal verb to
  apply pressure, also mark `style_register`.

### `threat`

- Definition: A statement that a negative consequence for the reader depends on
  whether the reader acts (a conditional commissive).
- Include: Explicit conditionals ("if you do not ..."), conditions inside a noun
  phrase ("failure to verify will result in ..."), and agentless or
  outcome-only forms ("will be suspended", "you will lose access").
- Exclude: Losing a benefit the reader does not yet have ("the offer expires");
  mark `reward`, and `urgency` if a deadline is given.
- Difficult cases: TODO

### `status_claim`

- Definition: An assertion about the current state of the reader's account,
  delivery, payment, or similar.
- Include: Any such assertion, whether or not it seems true ("your account has
  been locked", "your order has shipped").
- Exclude: Claims about the sender's identity; mark `authority` instead.
- Difficult cases: TODO

### `urgency`

- Definition: TODO
- Include: TODO
- Exclude: TODO
- Difficult cases: TODO

### `authority`

- Definition: TODO
- Include: TODO
- Exclude: TODO
- Difficult cases: TODO

### `fear`

- Definition: TODO
- Include: TODO
- Exclude: TODO
- Difficult cases: TODO

### `reward`

- Definition: TODO
- Include: TODO
- Exclude: TODO
- Difficult cases: TODO

### `familiarity`

- Definition: TODO
- Include: TODO
- Exclude: TODO
- Difficult cases: A kinship term, endearment ("Mom", "dear"), or unexplained
  intimacy counts as `familiarity`. The recipient's personal name counts as
  `protective`, not `familiarity`. Decide from the text only, because the real
  relationship cannot be checked.

### `style_register`

- Definition: TODO
- Include: Any one of: generic address, formulaic phrasing, second-person
  density, modal pressure, action verb near `[link]`.
- Exclude: TODO
- Difficult cases: Do not judge second-person density until the team sets a
  numeric threshold.

### `protective`

- Definition: TODO
- Include: Any one of: the recipient's personal name, a notice that the sender
  will never ask for a password, a pointer to the official app instead of a
  link, an explicit statement that no action is needed.
- Exclude: TODO
- Difficult cases: "No action demanded" counts only when stated explicitly
  ("no action is required"). The mere absence of a directive is already
  captured by `directive` = `0`.

## Questions for the team

- What is the unit of annotation (message, sentence, or phrase)?
- What numeric threshold defines second-person density?
- Should the label files get a notes column for unsure cases? (Format change: A)
- The rule engine treats "no action demanded" as absence of other rules. Human
  annotators use only an explicit statement. Should the engine match this? (A)

Resolved by B (pending team confirmation):
- Overlapping labels: mark all that apply.
- `style_register` and `protective` stay single labels for now.

## Team confirmation

- Confirmed by A: TODO (date)
- Confirmed by B: TODO (date)
- Confirmed by C: TODO (date)
