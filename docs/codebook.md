# Annotation Codebook

> **Status: AI-drafted, not reviewed by the team.** The AI assistant (Claude)
> drafted all criteria and the Team decisions below, and B adopted them without
> changes. The team has not reviewed them. B reports that the instructor said
> the AI-drafted parts do not need human review. See `logs/` for the full
> record.

## Labels

Each label is binary: `1` = present, `0` = absent. A message can have several labels.

## Annotation rules

- **Unit of annotation: one message.** Each row in a label file is one message.
- **Label features, not verdicts.** Mark a label when the feature is present,
  whether the message is a scam or legitimate. Do not consider the gold label.
- **Labels are independent.** Judge each label on its own. One phrase can count
  for several labels (e.g., "suspended within 24 hours" may count for `threat`,
  `fear`, and `urgency`).
- **Grouped labels.** `style_register` and `protective` are `1` if at least one
  of their sub-features is clearly present.
- **When unsure, mark `0`** and explain briefly in the `notes` column.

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
- Difficult cases: A vague consequence still counts ("further action will be
  taken"). A condition about a past fact rather than the reader's future
  action does not count ("if you did not make this request"); mark `fear` if
  a risk is mentioned.

### `status_claim`

- Definition: An assertion about the current state of the reader's account,
  delivery, payment, or similar.
- Include: Any such assertion, whether or not it seems true ("your account has
  been locked", "your order has shipped").
- Exclude: Claims about the sender's identity; mark `authority` instead.
- Difficult cases: A state that is only presupposed counts ("to unlock your
  account"). A hedged claim counts ("may have been compromised"). Check
  agreement on presupposed cases after development labeling.

### `urgency`

- Definition: Temporal pressure on the reader to act soon.
- Include: Deadlines ("within 24 hours"), immediacy adverbs ("immediately",
  "now"), and urgency markers ("Urgent:", "Final notice").
- Exclude: Time information not tied to pressure to act ("your appointment is
  tomorrow").
- Difficult cases: Scarcity is not temporal pressure ("only 3 left"); do not
  mark `urgency`. A past deadline alone ("your payment is overdue") is
  `status_claim`; mark `urgency` only if the message also presses the reader
  to act soon.

### `authority`

- Definition: The sender claims to be, or to act for, an institution or an
  official role.
- Include: Named institutions as the sender, and official trappings without a
  name ("security department", "case number").
- Exclude: Institutions mentioned in another role ("pay with your card").
- Difficult cases: A generic institution noun counts ("your bank", "delivery
  service"). A sign-off alone counts ("Support Team").

### `fear`

- Definition: Content that mentions a negative event or risk affecting the
  reader (loss, suspension, legal action, penalty, fraud).
- Include: Any such mention, in any form ("suspicious login detected").
  Conditional structure is not required; that is `threat`.
- Exclude: General safety advice ("never share your code").
- Difficult cases: Negated or reassuring mentions do not count ("no fraud
  detected", "your account is safe").

### `reward`

- Definition: Content that offers the reader a gain.
- Include: Prizes, discounts, free items, refunds, or money owed ("a refund is
  pending"), including in legitimate promotions.
- Exclude: Routine service updates ("your delivery is on its way"); see
  `status_claim`.
- Difficult cases: Being chosen counts as an implied gain ("you've been
  selected"). "Good news" alone does not count.

### `familiarity`

- Definition: The sender implies a personal relationship with the reader
  without establishing it.
- Include: Kinship terms, endearments, and claims of prior contact or shared
  context ("it's me", "new number").
- Exclude: Informal tone or emoji alone.
- Difficult cases: A kinship term, endearment ("Mom", "dear"), or unexplained
  intimacy counts as `familiarity`. The recipient's personal name counts as
  `protective`, not `familiarity`. Decide from the text only, because the real
  relationship cannot be checked.

### `style_register`

- Definition: Formal features of wording, independent of content, that suggest
  a mass-sent or pressuring register.
- Include: Any one of:
  - generic address: a role noun instead of a name ("Dear customer",
    "valued member")
  - formulaic phrasing: fixed institutional formulas ("we regret to inform
    you", "kindly"); use judgment, as there is no closed list
  - second-person density
  - modal pressure: "must", "need to", "have to", "required to"
  - action verb near `[link]`: in the same sentence as the link
- Exclude: The content itself (threats, rewards, etc.), which other labels
  cover. A bare greeting with no name ("Hi"). Advice or permission modals
  ("should", "may").
- Difficult cases: Second-person density counts when the message has at least
  3 second-person forms ("you", "your", "yours", "yourself", "you're",
  "you'll", "you've", "you'd") and they make up at least 12% of its words.
  This matches the rule file. Informal tone or emoji alone does not count.

### `protective`

- Definition: Features that show legitimate practice or lower the pressure to
  act.
- Include: Any one of:
  - the recipient's personal name, with or without a title ("Mr. Kim")
  - a notice that the sender will never ask for a password
  - a pointer to the official app, or to another channel the reader finds
    independently (e.g., typing the address themselves), instead of a link
  - an explicit statement that no action is needed
- Exclude: Other personal details, such as the last digits of an account.
  Protective-sounding phrases used to push an action ("for your security,
  verify now"); mark `style_register` instead.
- Difficult cases: "No action demanded" counts only when stated explicitly
  ("no action is required"). The mere absence of a directive is already
  captured by `directive` = `0`. A protective feature still counts when the
  message also has a link or a directive.

## Team decisions (2026-11-30)

The team delegated these decisions to the AI assistant and accepted them.
These decisions were not re-decided by the team.

Limitation: the second-person density threshold was taken from the rule file,
so agreement between annotators and the rule engine on this sub-feature may be
higher than it would otherwise be.

- Unit of annotation: one message.
- Overlapping labels: mark all that apply.
- `style_register` and `protective` stay single labels.
- Second-person density: same threshold as the rule file (3 forms, 12%).
- Label files get a `notes` column for unsure cases. (A)
- "No action demanded": the engine should use only an explicit statement, as
  annotators do. (A)
- "Near `[link]`": the engine should use the same sentence, as annotators do. (A)
- Informal tone or emoji: not a sub-feature in this version.
- Personal details other than a name: not `protective`.
- Another channel the reader finds independently: counts with "official app".
- Scarcity: not added in this version; note as a limitation.

## Open questions (not decided)

- `threat` without a condition
- `protective` when both an app pointer and a link appear
- Whether "Dear" counts as `familiarity`
- Whether prohibitions ("do not ...") count as `directive`
- Whether a notice that the sender never asks for a PIN or verification code
  counts as `protective`

## Team confirmation

- Confirmed by A: Not confirmed
- Confirmed by B: Not confirmed
- Confirmed by C: Not confirmed
