"""Build docs/rules.md from the rule file used by the website.

    python analysis/build_rules_doc.py

web/config.json sets the rule version. Do not edit docs/rules.md by hand. Change
the rule file, then run this script again. It does not read the corpus.
"""

import sys

from common import ROOT, DataError, load_ruleset, read_json, write_text
from evaluate import inline_code, table

# Every list that a rule can have, in the order used in the document.
LIST_NAMES = {
    "lexicon": "Words and phrases",
    "patterns": "Patterns",
    "politeness_markers": "Politeness markers",
    "lead_ins": "Optional words before the verb",
    "coordinators": "Coordinators",
    "complement_starters": "Following words that confirm a command",
    "name_placeholders": "Name placeholders",
    "excluded_names": "Words that do not count as names",
    "absent_rules": "Rules that must not match",
    "exceptions": "Exceptions",
    "unless_terms": "Does not apply if the message contains",
}

MATCH_TYPES = {
    "phrase": "Finds any listed phrase or pattern.",
    "imperative": "Finds a listed verb used as a command. See the steps above.",
    "greeting_name": (
        "Finds a listed greeting at the start of a line, followed by a name placeholder or "
        "by one to three capitalized words. Capitalized words must come before punctuation "
        "or the end of the line."
    ),
    "absence": "Applies to the whole message when none of the listed rules match.",
}

IMPERATIVE_STEPS = """\
compromise.js tags parts of speech, but it sometimes tags a short command as a noun
(`Click [link]`) or a noun phrase as a command (`Update available`). The engine
therefore combines its tags with the word's position and the words that follow. It
checks each listed verb in this order:

1. **Position.** The verb must be in one of these positions:
   - at the start of a clause, where optional words such as `please` or `now` may
     come first
   - after a politeness marker, as in `To avoid this please verify`
   - after a coordinator, when the sentence already has a command, as in
     `Click here and confirm`

   This leaves out verbs after a subject, modal verb, or negation, such as
   `We will verify` and `Do not click`.
2. **Heading or list item.** If no word follows the verb in its clause, a colon or
   comma straight after it rules out a command, as in `Update: office hours`.
3. **Following word.** A link, a number, or a listed word such as `your` or `the`
   confirms the command, as in `Click [link]`. The remaining steps are skipped.
4. **Noun phrase.** The verb is rejected if the next word is tagged as an adjective
   or past form (`Update available`). It is also rejected if a noun and then a
   modal, auxiliary, copula, or past form follow (`Call charges may apply`).
5. **Part of speech.** Otherwise, compromise.js must tag the word as a verb."""


def code_list(values):
    return ", ".join(inline_code(value) for value in values)


def describe_match(rule):
    if rule["match_type"] == "density":
        return (
            f"Applies when the listed words appear at least {rule['min_count']} times and "
            f"make up at least {rule['min_ratio'] * 100:g}% of the words, not counting links."
        )
    return MATCH_TYPES[rule["match_type"]]


def rule_details(rule):
    lines = [
        f"- **Concept:** {rule['linguistic_concept']}",
        f"- **Explanation shown to users:** {rule['explanation']}",
        f"- **How it matches:** {describe_match(rule)}",
    ]
    for key, name in LIST_NAMES.items():
        if rule.get(key):
            lines.append(f"- **{name}:** {code_list(rule[key])}")
        if key == "patterns":
            for slot, values in rule.get("slots", {}).items():
                lines.append(f"- **{inline_code('{' + slot + '}')}:** {code_list(values)}")
    if rule.get("reference"):
        lines.append(f"- **Reference:** {rule['reference']}")
    return f"### {rule['id']}\n\n" + "\n".join(lines)


def build_document(ruleset):
    version = ruleset["version"]
    rules = ruleset["rules"]
    labels = ruleset["labels"]
    scoring = ruleset["scoring"]
    medium, high = scoring["medium"], scoring["high"]

    parts = [
        f"# Detection rules ({version})",
        f"> **Status:** {ruleset.get('status', 'draft')}",
        f"`analysis/build_rules_doc.py` created this file from `rules/rules_{version}.json`. "
        "Do not edit it by hand.",
        f"This version has {len(rules)} rules. Each rule is based on one linguistic concept "
        "and belongs to one annotation label (see the [codebook](codebook.md)). A match "
        "shows a language feature. It does not prove that a message is a scam.",
        "## Rules by category",
        "Each rule must match its example and must not match its counterexample. `npm test` "
        "checks both. Positive weights add risk, and negative weights add protection.",
    ]
    for category, info in ruleset["categories"].items():
        rows = [
            [
                rule["id"],
                labels[rule["label"]]["name"],
                rule["linguistic_concept"],
                inline_code(rule["example"]),
                inline_code(rule["counterexample"]) if rule.get("counterexample") else "none",
                f"{rule['weight']:+g}" if rule["weight"] else "0",
            ]
            for rule in rules
            if rule["category"] == category
        ]
        headers = ["Rule", "Label", "Linguistic concept", "Example", "Counterexample", "Weight"]
        parts += [f"### {info['name']}", table(headers, rows)]

    if any(rule["match_type"] == "imperative" for rule in rules):
        parts += ["## How commands are found", IMPERATIVE_STEPS]

    parts += [
        "## How the risk level is calculated",
        "Each rule counts once per message, however many phrases it matches. One phrase can "
        "match several rules, because it can do several things at once.",
        "- **Risk** is the sum of the positive weights.\n"
        "- **Protection** is the sum of the negative weights, shown as a positive number. "
        f"The maximum is {scoring['max_protection']:g}.\n"
        "- **Net score** = risk - protection.",
        table(
            ["Level", "Condition"],
            [
                ["High", f"Net score is {high:g} or more"],
                ["Medium", f"Net score is at least {medium:g} but less than {high:g}"],
                [
                    "Uncertain",
                    f"Risk is {medium:g} or more, and the net score is above 0 but less "
                    f"than {medium:g}",
                ],
                ["Low", "All other messages"],
            ],
        ),
        "## Recommended actions",
        "For Medium, High, and Uncertain messages, the first matching row in this table gives "
        "the recommended action.",
        table(
            ["If any of these rules or labels match", "Action"],
            [
                [code_list(entry["when"]), entry["action"]]
                for entry in ruleset["safe_actions"]["priority"]
            ],
        ),
        "Low messages, and messages that match none of those rows, use the action for their "
        "level.",
        table(
            ["Level", "Action"],
            [
                [level, action]
                for level, action in ruleset["safe_actions"]["by_level"].items()
            ],
        ),
        "## Rule details",
        "Matching ignores capital letters, except that a personal name in a greeting must "
        "start with a capital letter. Words inside a web address are ignored. An exception "
        "cancels a match that is completely inside it. Placeholders such as `{near}` are "
        "explained under \"Editing the rules\" in the [README](../README.md).",
        *(rule_details(rule) for rule in rules),
    ]
    return "\n\n".join(parts) + "\n"


def current_document(root):
    config = read_json(root / "web" / "config.json")
    return build_document(load_ruleset(root, config["rules_version"]))


def main():
    try:
        write_text(ROOT / "docs" / "rules.md", current_document(ROOT))
    except DataError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print("Saved docs/rules.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
