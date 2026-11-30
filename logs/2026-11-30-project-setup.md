# 2026-11-30: Project setup

AI tool: Claude Code (Claude Opus 5.5)

This note separates what the AI proposed from what people decided. Human reasons
are recorded only when someone stated them.

## 1. Team roles

- **AI proposal:** Give each team member their own area of responsibility, with
  independent labeling by all three.
- **Human decision:** A asked for a revision so that A would do most of the AI work.
- **Human reason:** A has the largest AI token budget.
- **Revised AI proposal:** A handles AI and development, B makes linguistic
  decisions and approves rule changes, and C handles data and verification.
- **Team confirmation:** TODO

## 2. Evaluation and project setup

- **AI proposal:**
  - Use 10 provisional annotation labels.
  - Treat Low as `legit`, and Medium and High as `scam`. Report `Uncertain`
    separately and count it as incorrect for accuracy.
  - Keep only development data in `corpus.csv`. C keeps the final evaluation set
    outside the repository until the rules and LLM prompt are frozen.
  - Load only static files from the same site, with no external requests.
  - Deploy only `web/` and `rules/` to GitHub Pages.
- **AI reasoning:** Keep the persuasion strategies separate for analysis, avoid
  hiding uncertain results, reduce the risk of tuning rules on final test data, and
  protect user input.
- **Human decision:** A approved this plan for M1. The 10 labels remain provisional
  until B reviews them and the team confirms them.
- **Human reason:** TODO (A to add)
