# Annotation Codebook

> **Status: template.** The label set is provisional. Annotator B drafts the
> criteria, and the whole team confirms the label set and criteria before labeling
> starts. Human annotators, the rule engine, and the LLM must all use the same
> labels.

## Labels

Each label is binary: `1` = present, `0` = absent. A message can have several labels.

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

- Definition: TODO
- Include: TODO
- Exclude: TODO
- Difficult cases: TODO

### `threat`

- Definition: TODO
- Include: TODO
- Exclude: TODO
- Difficult cases: TODO

### `status_claim`

- Definition: TODO
- Include: TODO
- Exclude: TODO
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
- Difficult cases: TODO

### `style_register`

- Definition: TODO
- Include: TODO
- Exclude: TODO
- Difficult cases: TODO

### `protective`

- Definition: TODO
- Include: TODO
- Exclude: TODO
- Difficult cases: TODO

## Questions for the team

- Are these 10 labels the right unit of analysis?
- When `threat` and `fear` overlap, should annotators mark both?
- Is one `style_register` label specific enough for the analysis?
- Should `protective` stay as one label or be split by feature?

## Team confirmation

- Confirmed by A: TODO (date)
- Confirmed by B: TODO (date)
- Confirmed by C: TODO (date)
