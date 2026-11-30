"""Tests for docs/rules.md. They read the rule file but never the corpus."""

import copy
import re
import sys
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "analysis"))

from build_rules_doc import LIST_NAMES, build_document, current_document  # noqa: E402
from common import load_ruleset, read_json  # noqa: E402
from evaluate import inline_code  # noqa: E402


class RulesDocumentTest(unittest.TestCase):
    def setUp(self):
        version = read_json(PROJECT / "web" / "config.json")["rules_version"]
        self.ruleset = load_ruleset(PROJECT, version)
        self.document = build_document(self.ruleset)

    def section(self, rule_id, document=None):
        """Return the details for one rule."""
        details = (document or self.document).split("## Rule details", 1)[1]
        return re.split(r"^### ", details.split(f"### {rule_id}\n", 1)[1], flags=re.M)[0]

    def test_saved_document_is_up_to_date(self):
        saved = (PROJECT / "docs" / "rules.md").read_text(encoding="utf-8")
        self.assertTrue(
            saved == current_document(PROJECT),
            "docs/rules.md is out of date. Run: python analysis/build_rules_doc.py",
        )

    def test_every_rule_is_in_one_table_row(self):
        for rule in self.ruleset["rules"]:
            rows = re.findall(rf"^\| {rule['id']} \|.*$", self.document, flags=re.M)
            self.assertEqual(len(rows), 1, rule["id"])
            for value in (
                self.ruleset["labels"][rule["label"]]["name"],
                rule["linguistic_concept"],
                inline_code(rule["example"]),
                inline_code(rule["counterexample"]),
                f"| {rule['weight']:+g} |",
            ):
                self.assertIn(value, rows[0])

    def test_details_include_every_word_pattern_and_slot(self):
        for rule in self.ruleset["rules"]:
            section = self.section(rule["id"])
            self.assertIn(rule["explanation"], section)
            values = [value for key in LIST_NAMES for value in rule.get(key, [])]
            for slot, words in rule.get("slots", {}).items():
                values += ["{" + slot + "}", *words]
            for value in values:
                self.assertIn(inline_code(value), section, rule["id"])

    def test_no_list_in_a_rule_is_left_out(self):
        for rule in self.ruleset["rules"]:
            lists = {key for key, value in rule.items() if isinstance(value, list)}
            self.assertLessEqual(lists, set(LIST_NAMES), rule["id"])

    def test_scoring_actions_and_status_come_from_the_rule_file(self):
        ruleset = copy.deepcopy(self.ruleset)
        ruleset["status"] = "approved for this test"
        ruleset["scoring"] = {"medium": 4.5, "high": 11, "max_protection": 6}
        ruleset["safe_actions"]["by_level"]["Low"] = "Test action"
        document = build_document(ruleset)
        for text in (
            "**Status:** approved for this test",
            "Net score is 11 or more",
            "at least 4.5 but less than 11",
            "Risk is 4.5 or more, and the net score is above 0 but less than 4.5",
            "The maximum is 6.",
            "| Low | Test action |",
        ):
            self.assertIn(text, document)
        for entry in ruleset["safe_actions"]["priority"]:
            self.assertIn(entry["action"], document)

    def test_references_are_shown_only_when_given(self):
        self.assertNotIn(
            "**Reference:**",
            build_document(
                {
                    **self.ruleset,
                    "rules": [
                        {key: value for key, value in rule.items() if key != "reference"}
                        for rule in self.ruleset["rules"]
                    ],
                }
            ),
        )
        ruleset = copy.deepcopy(self.ruleset)
        rule = ruleset["rules"][0]
        rule["reference"] = "Test reference"
        section = self.section(rule["id"], build_document(ruleset))
        self.assertIn("- **Reference:** Test reference", section)

    def test_special_characters_do_not_break_tables(self):
        ruleset = copy.deepcopy(self.ruleset)
        rule = ruleset["rules"][0]
        rule["linguistic_concept"] = "one | two"
        rule["example"] = "a`b | c"
        del rule["counterexample"]
        row = re.search(rf"^\| {rule['id']} \|.*$", build_document(ruleset), flags=re.M)[0]
        self.assertIn("one \\| two", row)
        self.assertIn("`a'b \\| c` | none |", row)
        # Six columns have seven separators that are not escaped.
        self.assertEqual(len(re.findall(r"(?<!\\)\|", row)), 7)

    def test_commands_section_appears_only_with_an_imperative_rule(self):
        self.assertIn("## How commands are found", self.document)
        rules = [rule for rule in self.ruleset["rules"] if rule["match_type"] != "imperative"]
        document = build_document({**self.ruleset, "rules": rules})
        self.assertNotIn("## How commands are found", document)

    def test_local_links_work(self):
        links = re.findall(r"\]\((?!https?:|#)([^)#]+)", self.document)
        self.assertTrue(links)
        for link in links:
            self.assertTrue((PROJECT / "docs" / link).exists(), link)


if __name__ == "__main__":
    unittest.main()
