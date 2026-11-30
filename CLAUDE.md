# Rules for Claude

These rules apply to everyone who uses Claude in this repository. They take priority
over project plans, milestones, and other documents.

## 1. Never use paid features

- Never use anything that could cost extra money or use paid credits. This includes:
  - paid APIs, including the Anthropic API
  - paid plans, paid add-ons, extra usage, and free trials that can become paid
  - paid cloud services
  - paid features in plugins, connectors, and MCP tools, such as image, video, or
    audio generation
  - Claude Code features that are billed separately, such as fast mode and
    `/code-review ultra`
- Normal use of Claude Code within a team member's existing plan is allowed.
- **If you are not sure that something is free, do not use it.** Tell the user and
  suggest a free option.
- If a task needs a paid feature, stop and explain why, even if a plan or milestone
  includes it. Do not buy credits, start trials, or enter payment details.
- Offline tests with fake responses are allowed. They must not be able to call a
  paid service.

## 2. Never expose passwords or API keys

Secrets include passwords, API keys, access tokens, private keys, and login cookies.

- Never put a real secret in code, documents, logs, test data, commit messages, or
  command output. Use an empty value or an obvious placeholder in examples.
- Never open, print, copy, or commit `.env` or another file that holds secrets. You
  may check whether the file exists. `.env.example` must never hold real values.
- Never ask anyone to paste a secret into the chat. If someone does, do not repeat
  it. Tell them to revoke it and create a new one, or to change it if it is a
  password.
- Add files to a commit by name. Do not use `git add .`, `git add -A`, or
  `git add -f` on a file that may hold secrets.

### Before every commit

1. Check the names of the staged files.
2. Check the staged changes for secrets. Report only the file name and the type of
   secret, never its value.

### Before every push

1. List every commit that will be pushed, and the names of the files it changes.
2. Check the changes in **every one of those commits**, not only the latest files.
   A secret that was added and later deleted is still in the Git history.
3. Search for common key formats, and also review the changes. A search can miss
   passwords, because they have no fixed format. If a file must stay private, such
   as final evaluation data or unfinished labels, do not open it. Stop and tell the
   user instead.
4. If you find a possible secret, or cannot finish these checks, **do not push**.
   Tell the user without showing the value.

Never skip these checks, even if the user is in a hurry. Never use `--no-verify` to
avoid a check.

### If a secret has already been pushed

Tell the user right away without showing the value. The secret must be revoked or
changed first, because deleting it from the files or the Git history does not make
it safe again. Do not rewrite the Git history or force-push unless the user
explicitly asks.
