"""Tests for the analysis scripts.

Expected metric values were calculated by hand. The full pipeline runs in a
temporary folder with short feature-level phrases. These tests never read the
team's corpus or labels.

    python -m unittest discover -s tests
"""

import csv
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "analysis"))

from common import (  # noqa: E402
    CORPUS_COLUMNS,
    DataError,
    digest,
    load_corpus,
    load_labels,
    load_prompt,
    messages_digest,
    read_json,
    write_json,
)
from evaluate import code_block, evaluate, inline_code, table  # noqa: E402
from metrics import (  # noqa: E402
    agreement,
    by_subtype,
    classification,
    cohen_kappa,
    compare_predictions,
    pair_counts,
)
from run_rules import run_rules  # noqa: E402


class KappaTest(unittest.TestCase):
    def test_textbook_example(self):
        # yes/yes 20, yes/no 5, no/yes 10, no/no 15.
        # Observed = 35/50 = 0.7. Expected = 0.5*0.6 + 0.5*0.4 = 0.5.
        # Kappa = (0.7 - 0.5) / (1 - 0.5) = 0.4.
        first = [1] * 25 + [0] * 25
        second = [1] * 20 + [0] * 5 + [1] * 10 + [0] * 15
        self.assertAlmostEqual(cohen_kappa(first, second), 0.4)
        self.assertAlmostEqual(cohen_kappa(second, first), 0.4)

    def test_perfect_opposite_and_chance_agreement(self):
        self.assertEqual(cohen_kappa([1, 0, 1], [1, 0, 1]), 1)
        self.assertEqual(cohen_kappa([1, 0], [0, 1]), -1)
        # Observed = 3/4. Expected = (4/4) * (3/4) = 3/4. Kappa = 0.
        self.assertEqual(cohen_kappa([0, 0, 0, 0], [0, 0, 0, 1]), 0)

    def test_undefined_values_are_not_replaced(self):
        self.assertIsNone(cohen_kappa([0, 0], [0, 0]))
        self.assertIsNone(cohen_kappa([1, 1], [1, 1]))
        self.assertIsNone(cohen_kappa([], []))

    def test_different_lengths_are_rejected(self):
        with self.assertRaises(ValueError):
            cohen_kappa([1], [1, 0])


def kappa_from_counts(counts):
    """Calculate kappa from the four counts, using the formula in counts_vX.md.

    This does not use cohen_kappa, so it checks that function independently.
    """
    n = sum(counts.values())
    observed = (counts["00"] + counts["11"]) / n
    expected = (
        (counts["00"] + counts["01"]) * (counts["00"] + counts["10"])
        + (counts["10"] + counts["11"]) * (counts["01"] + counts["11"])
    ) / (n * n)
    return None if expected == 1 else (observed - expected) / (1 - expected)


class PairCountsTest(unittest.TestCase):
    def test_first_digit_is_the_first_rater(self):
        first = [0, 0, 0, 0, 0, 0, 1, 1, 1, 1]
        second = [0, 0, 0, 0, 1, 1, 0, 1, 1, 1]
        self.assertEqual(pair_counts(first, second), {"00": 4, "01": 2, "10": 1, "11": 3})
        self.assertEqual(pair_counts(second, first), {"00": 4, "01": 1, "10": 2, "11": 3})

    def test_zero_counts_are_kept(self):
        self.assertEqual(pair_counts([0, 0], [0, 0]), {"00": 2, "01": 0, "10": 0, "11": 0})

    def test_different_lengths_are_rejected(self):
        with self.assertRaises(ValueError):
            pair_counts([1], [1, 0])

    def test_kappa_can_be_calculated_from_the_counts(self):
        # These are the counts from the textbook example above.
        counts = {"00": 15, "01": 10, "10": 5, "11": 20}
        self.assertAlmostEqual(kappa_from_counts(counts), 0.4)
        for first, second in (
            ([1, 0, 1, 0, 0], [1, 1, 0, 0, 0]),
            ([1, 0], [0, 1]),
            ([0, 0, 0, 0], [0, 0, 0, 1]),
        ):
            self.assertAlmostEqual(
                kappa_from_counts(pair_counts(first, second)), cohen_kappa(first, second)
            )
        self.assertIsNone(kappa_from_counts(pair_counts([0, 0], [0, 0])))


class ClassificationTest(unittest.TestCase):
    def test_uncertain_is_wrong_for_accuracy_and_a_miss_for_recall(self):
        # Scam (5):  3 scam, 1 legit, 1 uncertain.
        # Legit (5): 1 scam, 3 legit, 1 uncertain.
        gold = {f"S{i}": "scam" for i in range(5)} | {f"L{i}": "legit" for i in range(5)}
        predicted = dict(
            zip(
                gold,
                ["scam", "scam", "scam", "legit", "uncertain"]
                + ["scam", "legit", "legit", "legit", "uncertain"],
            )
        )
        result = classification(gold, predicted)
        self.assertEqual(
            result["confusion_matrix"],
            {
                "scam": {"scam": 3, "legit": 1, "uncertain": 1},
                "legit": {"scam": 1, "legit": 3, "uncertain": 1},
            },
        )
        expected = {
            "accuracy": (6, 10),
            "precision": (3, 4),
            "recall": (3, 5),
            "uncertain_rate": (2, 10),
        }
        for key, (numerator, denominator) in expected.items():
            self.assertEqual(result[key]["numerator"], numerator, key)
            self.assertEqual(result[key]["denominator"], denominator, key)
            self.assertAlmostEqual(result[key]["value"], numerator / denominator)

    def test_undefined_metrics_are_none(self):
        result = classification({"a": "legit"}, {"a": "legit"})
        self.assertIsNone(result["precision"]["value"])
        self.assertIsNone(result["recall"]["value"])
        self.assertEqual(result["accuracy"]["value"], 1)

    def test_different_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            classification({"a": "legit"}, {"b": "legit"})

    def test_subtypes_and_version_changes(self):
        messages = [
            {"id": "a", "gold_label": "legit", "subtype": "x"},
            {"id": "b", "gold_label": "legit", "subtype": "x"},
            {"id": "c", "gold_label": "scam", "subtype": "y"},
        ]
        predicted = {"a": "legit", "b": "scam", "c": "uncertain"}
        legit, scam = by_subtype(messages, predicted)
        self.assertEqual(list(legit.values()), ["legit", "x", 2, 1, 1, 0])
        self.assertEqual(list(scam.values()), ["scam", "y", 1, 0, 0, 1])

        gold = {row["id"]: row["gold_label"] for row in messages}
        after = {"a": "uncertain", "b": "legit", "c": "legit"}
        self.assertEqual(
            compare_predictions(gold, predicted, after),
            {"fixed": ["b"], "newly_incorrect": ["a"]},
        )


class AgreementTest(unittest.TestCase):
    def test_pairs_means_and_undefined_kappa(self):
        def ratings(values):
            return {str(i): {"x": value} for i, value in enumerate(values)}

        # A-B: kappa 1. A-C and B-C: observed 2/4, expected 2/4, so kappa 0.
        humans = {
            "A": ratings([1, 1, 0, 0]),
            "B": ratings([1, 1, 0, 0]),
            "C": ratings([0, 0, 0, 0]),
        }
        systems = {"Rules": ratings([0, 0, 0, 0])}
        result = agreement(humans, systems, ["0", "1", "2", "3"], ["x"])["x"]
        self.assertEqual(result["positives"], {"A": 2, "B": 2, "C": 0, "Rules": 0})

        human = result["groups"]["human"]
        self.assertEqual(
            {name: pair["kappa"] for name, pair in human["pairs"].items()},
            {"A-B": 1, "A-C": 0, "B-C": 0},
        )
        self.assertAlmostEqual(human["mean_kappa"], 1 / 3)
        self.assertAlmostEqual(human["mean_agreement"], (1 + 0.5 + 0.5) / 3)

        # C and Rules are both always 0, so that kappa is undefined.
        rules = result["groups"]["Rules"]
        self.assertEqual(list(rules["pairs"]), ["A-Rules", "B-Rules", "C-Rules"])
        self.assertIsNone(rules["pairs"]["C-Rules"]["kappa"])
        self.assertEqual(rules["pairs"]["C-Rules"]["agreement"], 1)
        self.assertEqual((rules["mean_kappa"], rules["defined_pairs"]), (0, 2))


class MarkdownTest(unittest.TestCase):
    def test_text_cannot_break_the_report(self):
        self.assertIn("a\\|b c", table(["x"], [["a|b\nc"]]))
        self.assertEqual(code_block("a ``` b"), "````text\na ``` b\n````")
        self.assertEqual(inline_code("a`b\nc"), "`a'b c`")


class ProjectCase(unittest.TestCase):
    """Create a small temporary copy of the project for each test."""

    # With rules_v1: T1 Low (miss), T2 Low (correct), T3 Uncertain,
    # T4 Medium (correct), T5 Medium (false alarm).
    MESSAGES = [
        ["T1", "final notice", "test", "scam", "t_a"],
        ["T2", "See you tomorrow", "test", "legit", "t_b"],
        ["T3", "Word list: prize, legal action, Royal Mail", "test", "legit", "t_b"],
        ["T4", "Click [link]", "test", "scam", "t_a"],
        ["T5", "Visit [link]", "test", "legit", "t_c"],
    ]

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in (
            "web/engine.js",
            "web/vendor/compromise.js",
            "analysis/run_engine.js",
            "rules/rules_v1.json",
        ):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PROJECT / name, target)
        # Without this, Node could read another package.json in a parent folder.
        write_json(self.root / "package.json", {"type": "commonjs"})

        self.ruleset = read_json(self.root / "rules" / "rules_v1.json")
        self.ruleset["status"] = "approved for this test"
        self.labels = list(self.ruleset["labels"])
        self.save_prompt("Test prompt. " + ", ".join(f"`{label}`" for label in self.labels))
        write_json(self.root / "web" / "config.json", {"rules_version": "v1"})
        self.save_rules(self.ruleset)
        self.save_corpus(self.MESSAGES)
        self.save_all_labels([row[0] for row in self.MESSAGES])

    def save_csv(self, name, rows, encoding="utf-8"):
        path = self.root / "data" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding=encoding, newline="") as file:
            csv.writer(file).writerows(rows)

    def save_corpus(self, rows, name="corpus.csv", **options):
        self.save_csv(name, [CORPUS_COLUMNS, *rows], **options)

    def save_labels(self, annotator, rows, prefix=""):
        header = ["id", *self.labels]
        self.save_csv(f"labels/{prefix}annotator_{annotator}.csv", [header, *rows])

    def save_all_labels(self, ids, prefix=""):
        for annotator in "ABC":
            self.save_labels(annotator, [[i, *[0] * len(self.labels)] for i in ids], prefix)

    def save_prompt(self, text, version="v1"):
        path = self.root / "prompts" / f"{version}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def save_rules(self, ruleset):
        write_json(self.root / "rules" / f"rules_{ruleset['version']}.json", ruleset)

    def save_v2(self):
        """In v2, a directive counts 1 point, so T4 and T5 become Low."""
        v2 = json.loads(json.dumps(self.ruleset))
        v2["version"] = "v2"
        next(rule for rule in v2["rules"] if rule["id"] == "SA_DIR_01")["weight"] = 1
        self.save_rules(v2)

    def change_engine(self):
        path = self.root / "web" / "engine.js"
        path.write_text(path.read_text(encoding="utf-8") + "\n// changed\n", encoding="utf-8")

    def output(self, name):
        return self.root / "outputs" / name

    def assert_error(self, pattern, function, *args, **kwargs):
        with self.assertRaisesRegex(DataError, pattern) as caught:
            function(*args, **kwargs)
        return str(caught.exception)


class DataCheckTest(ProjectCase):
    def test_placeholders_are_skipped_and_excel_files_are_accepted(self):
        placeholder = ["PLACEHOLDER_1", "PLACEHOLDER - replace", "P", "P", "P"]
        text = 'quotes ", commas,\nand lines'
        self.save_corpus(
            [placeholder, ["T1", text, "test", "legit", "t"]], encoding="utf-8-sig"
        )
        messages = load_corpus(self.root, "dev")
        self.assertEqual([(row["id"], row["text"]) for row in messages], [("T1", text)])
        self.save_corpus([placeholder])
        self.assert_error("no real messages yet", load_corpus, self.root, "dev")

    def test_corpus_problems_are_reported_without_message_text(self):
        good = ["T1", "alpha", "test", "legit", "t"]
        cases = [
            ([good, ["T1", "beta", "test", "legit", "t"]], "T1 is used more than once"),
            ([good, ["T2", " ALPHA ", "test", "legit", "t"]], "T1 and T2 have the same text"),
            ([["T1", "alpha", "test", "Scam", "t"]], "must be scam or legit"),
            ([["T1", "alpha", "", "legit", "t"]], 'record 1 has no "source"'),
            ([["T1 ", "alpha", "test", "legit", "t"]], "space around its id"),
            ([["T1", "alpha"]], "record 1 must have 5 columns"),
        ]
        for rows, pattern in cases:
            with self.subTest(pattern):
                self.save_corpus(rows)
                message = self.assert_error(pattern, load_corpus, self.root, "dev")
                self.assertNotIn("alpha", message.lower())

    def test_file_problems_have_readable_errors(self):
        path = self.root / "data" / "corpus.csv"
        for content, pattern in (
            ("id,text\n".encode(), "must have these columns"),
            ('id,text\nT1,"alpha'.encode(), "quotation marks"),
            ("한글".encode("cp949"), "not saved as UTF-8"),
        ):
            with self.subTest(pattern):
                path.write_bytes(content)
                self.assert_error(pattern, load_corpus, self.root, "dev")
        path.unlink()
        self.assert_error("was not found", load_corpus, self.root, "dev")

    def test_incomplete_labels_are_reported_without_label_values(self):
        messages = load_corpus(self.root, "dev")
        full = [[row["id"], *[0] * len(self.labels)] for row in messages]
        bad_value = [full[0][:-1] + ["maybe"], *full[1:]]
        cases = [
            (full[:-2], r"annotator_B\.csv: 2 message\(s\) have no labels"),
            ([*full, full[0]], "used more than once"),
            ([*full, ["T9", *full[0][1:]]], r"1 id\(s\) are not in the corpus"),
            (bad_value, r"1 row\(s\) have a value other than 0 or 1"),
        ]
        for rows, pattern in cases:
            with self.subTest(pattern):
                self.save_labels("B", rows)
                message = self.assert_error(
                    pattern, load_labels, self.root, "dev", messages, self.labels
                )
                self.assertIn("Labeling is not complete", message)
                self.assertNotIn("maybe", message)


class PipelineTest(ProjectCase):
    def test_rules_do_not_run_before_labeling_or_approval(self):
        self.save_labels("C", [])
        self.assert_error("Labeling is not complete", run_rules, self.root, "v1")
        self.save_all_labels([row[0] for row in self.MESSAGES])
        for status in ("draft - not reviewed", " Draft"):
            self.save_rules({**self.ruleset, "status": status})
            self.assert_error("still a draft", run_rules, self.root, "v1")
        without_status = {k: v for k, v in self.ruleset.items() if k != "status"}
        self.save_rules(without_status)
        self.assert_error("still a draft", run_rules, self.root, "v1")
        self.assertFalse(self.output("rules_v1.json").exists())

    def test_invalid_versions_are_rejected(self):
        for version in ("1", "v0", "v1/../v2", "V1"):
            self.assert_error("not a valid version", run_rules, self.root, version)
        self.assert_error("rules_v7.json was not found", run_rules, self.root, "v7")

    def test_engine_errors_are_shown(self):
        self.save_rules({**self.ruleset, "scoring": {}})
        self.assert_error("Scoring needs numbers", run_rules, self.root, "v1")

    def test_full_evaluation_matches_hand_calculated_values(self):
        self.assertIn("5 message(s)", run_rules(self.root, "v1"))
        levels = {
            message_id: result["level"]
            for message_id, result in read_json(self.output("rules_v1.json"))["results"].items()
        }
        self.assertEqual(
            levels,
            {"T1": "Low", "T2": "Low", "T3": "Uncertain", "T4": "Medium", "T5": "Medium"},
        )

        data = evaluate(self.root, "v1")
        result = data["classification"]
        counts = {
            key: (result[key]["numerator"], result[key]["denominator"])
            for key in ("accuracy", "precision", "recall", "uncertain_rate")
        }
        self.assertEqual(
            counts,
            {
                "accuracy": (2, 5),
                "precision": (1, 2),
                "recall": (1, 2),
                "uncertain_rate": (1, 5),
            },
        )
        # The rules find a directive in T4 and T5. All humans marked 0.
        self.assertEqual(
            data["agreement"]["directive"]["positives"], {"A": 0, "B": 0, "C": 0, "Rules": 2}
        )
        self.assertEqual(read_json(self.output("metrics_v1.json")), data)

        report = self.output("report_v1.md").read_text(encoding="utf-8")
        self.assertIn("| Accuracy | 0.400 (2/5) |", report)
        self.assertIn("| scam | 1 | 1 | 0 |", report)
        self.assertIn("| legit | 1 | 1 | 1 |", report)
        self.assertNotIn("Human-LLM", report)

        errors = self.output("errors_v1.md").read_text(encoding="utf-8")
        positive, rest = errors.split("## False negatives (1)")
        negative, uncertain = rest.split("## Uncertain (1)")
        self.assertIn("## False positives (1)", positive)
        self.assertIn("### `T5`", positive)
        self.assertIn("- **SA_DIR_01** (directive, +2): `Visit`", positive)
        self.assertIn("### `T1`", negative)
        self.assertIn("- **PRO_NOACT_01** (protective, -1): whole message", negative)
        self.assertIn("### `T3`", uncertain)
        self.assertNotIn("`T2`", errors)
        self.assertNotIn("`T4`", errors)

    def test_saved_results_are_protected(self):
        self.assert_error("Run run_rules.py first", evaluate, self.root, "v1")
        run_rules(self.root, "v1")
        before = self.output("rules_v1.json").read_bytes()
        self.assertIn("already up to date", run_rules(self.root, "v1"))

        # Changed rules need a new version, even with --rerun.
        self.save_rules({**self.ruleset, "status": "approved again"})
        for rerun in (False, True):
            self.assert_error("as a new version", run_rules, self.root, "v1", rerun=rerun)
        self.assert_error("The rules changed", evaluate, self.root, "v1")
        self.save_rules(self.ruleset)

        # Changed messages or a changed engine need --rerun.
        self.save_corpus([["T1", "beta", "test", "scam", "t_a"], *self.MESSAGES[1:]])
        self.assert_error("Add --rerun", run_rules, self.root, "v1")
        self.assert_error("The messages changed", evaluate, self.root, "v1")
        self.save_corpus(self.MESSAGES)
        self.change_engine()
        self.assert_error("Add --rerun", run_rules, self.root, "v1")
        self.assert_error("The engine changed", evaluate, self.root, "v1")
        self.assertEqual(self.output("rules_v1.json").read_bytes(), before)

        self.assertIn("Saved results", run_rules(self.root, "v1", rerun=True))
        evaluate(self.root, "v1")

    def test_gold_label_corrections_do_not_need_a_new_rule_run(self):
        run_rules(self.root, "v1")
        self.save_corpus([["T1", "final notice", "test", "legit", "t_b"], *self.MESSAGES[1:]])
        data = evaluate(self.root, "v1")
        self.assertEqual(data["classification"]["accuracy"]["numerator"], 3)

    def test_version_comparison(self):
        run_rules(self.root, "v1")
        self.save_v2()
        run_rules(self.root, "v2")
        comparison = evaluate(self.root, "v2", compare="v1")["comparison"]
        self.assertEqual(comparison["fixed"], ["T5"])
        self.assertEqual(comparison["newly_incorrect"], ["T4"])
        self.assertFalse(comparison["engine_changed"])
        report = self.output("report_v2.md").read_text(encoding="utf-8")
        self.assertIn("| Precision | 0.500 (1/2) | n/a (0/0) |", report)
        self.assertIn("- Became correct: `T5`", report)
        self.assert_error("two different", evaluate, self.root, "v1", compare="v1")

    def test_counts_file_has_everything_needed_to_check_the_metrics(self):
        marks = {"A": {"T4", "T5"}, "B": {"T4"}, "C": {"T4", "T5"}}
        for annotator, marked in marks.items():
            rows = [
                [row[0], int(row[0] in marked), *[0] * (len(self.labels) - 1)]
                for row in self.MESSAGES
            ]
            self.save_labels(annotator, rows)
        run_rules(self.root, "v1")
        data = evaluate(self.root, "v1")
        counts_part = self.output("counts_v1.md").read_text(encoding="utf-8")
        script_part = self.output("answers_v1.md").read_text(encoding="utf-8")

        # Part 1 has the six cells of the confusion matrix, including zeros.
        self.assertIn("| scam | 1 | 1 | 0 |", counts_part)
        self.assertIn("| legit | 1 | 1 | 1 |", counts_part)

        # Part 2 has one row for each label and pair: 10 labels x 6 pairs.
        # The header cells 00, 01, 10, and 11 are also digits, so keep only label rows.
        rows = [
            row
            for row in re.findall(
                r"^\| (\w+) \| ([\w-]+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|$",
                counts_part,
                flags=re.M,
            )
            if row[0] in self.labels
        ]
        self.assertEqual(len(rows), len(self.labels) * 6)
        self.assertEqual(len({(label, pair) for label, pair, *_ in rows}), len(rows))
        # A marked T4 and T5, and B marked only T4.
        self.assertIn(("directive", "A-B", "3", "0", "1", "1"), rows)
        self.assertIn(("directive", "B-Rules", "3", "1", "0", "1"), rows)

        # Kappa calculated from each row matches the script's value.
        for label, pair, *cells in rows:
            counts = dict(zip(("00", "01", "10", "11"), map(int, cells)))
            self.assertEqual(sum(counts.values()), len(self.MESSAGES))
            group = "Rules" if pair.endswith("-Rules") else "human"
            saved = data["agreement"][label]["groups"][group]["pairs"][pair]
            self.assertEqual(saved["counts"], counts)
            expected = kappa_from_counts(counts)
            if expected is None:
                self.assertIsNone(saved["kappa"], (label, pair))
            else:
                self.assertAlmostEqual(saved["kappa"], expected, msg=f"{label} {pair}")

        # The script's own values are only in the answers file. The counts file has
        # no metric, kappa, or label frequency, so it cannot give away the answers.
        self.assertIn("| Accuracy | 0.400 (2/5) |", script_part)
        self.assertIn("| directive | 0.697 | 0.848 |", script_part)
        self.assertIn("## Part 3.", script_part)
        self.assertNotIn("## Part 3.", counts_part)
        self.assertNotRegex(counts_part, r"\d\.\d")
        for heading in ("Label frequency", "Mean Cohen's kappa", "Mean percent agreement"):
            self.assertIn(heading, script_part)
            self.assertNotIn(heading, counts_part)
        for text in (counts_part, script_part):
            self.assertNotIn("LLM", text)

    def test_counts_and_answers_never_show_single_messages(self):
        run_rules(self.root, "v1")
        self.save_v2()
        run_rules(self.root, "v2")
        evaluate(self.root, "v2", compare="v1")
        # The development report lists IDs in a comparison. These files must not.
        self.assertIn("`T5`", self.output("report_v2.md").read_text(encoding="utf-8"))
        for name in ("counts_v2.md", "answers_v2.md"):
            content = self.output(name).read_text(encoding="utf-8")
            for message_id, text, _, _, subtype in self.MESSAGES:
                for hidden in (message_id, text, subtype):
                    self.assertNotIn(hidden, content, name)

    def test_comparison_reports_an_engine_change(self):
        run_rules(self.root, "v1")
        self.change_engine()
        self.save_v2()
        run_rules(self.root, "v2")
        data = evaluate(self.root, "v2", compare="v1")
        self.assertTrue(data["comparison"]["engine_changed"])
        report = self.output("report_v2.md").read_text(encoding="utf-8")
        self.assertIn("compromise.js also changed", report)

    def test_llm_labels_are_checked_and_compared(self):
        run_rules(self.root, "v1")
        messages = load_corpus(self.root, "dev")
        ratings = {row["id"]: dict.fromkeys(self.labels, 0) for row in messages}
        prompt = load_prompt(self.root, "v1")
        saved = {
            "model": "Test model",
            "date": "2026-01-02",
            "method": "test method",
            "format_retries": 3,
            "prompt_sha256": digest(prompt),
            "messages_sha256": messages_digest(messages),
            "labels": ratings,
        }
        path = self.output("llm_v1.json")
        write_json(path, saved)
        data = evaluate(self.root, "v1", llm="v1")
        groups = data["agreement"]["directive"]["groups"]
        self.assertEqual(list(groups), ["human", "Rules", "LLM"])
        self.assertIsNone(groups["LLM"]["mean_kappa"])
        report = self.output("report_v1.md").read_text(encoding="utf-8")
        self.assertIn("Human-LLM", report)
        for row in (
            "| Prompt | v1 |",
            "| Model | Test model |",
            "| Date | 2026-01-02 |",
            "| Method | test method |",
            "| New chats because of a wrong format | 3 |",
        ):
            self.assertIn(row, report)

        self.save_prompt(prompt + " changed")
        self.assert_error("v1.md changed", evaluate, self.root, "v1", llm="v1")
        self.save_prompt(prompt)
        write_json(path, {key: value for key, value in saved.items() if key != "model"})
        self.assert_error("must include: model", evaluate, self.root, "v1", llm="v1")
        counts = self.output("counts_v1.md").read_text(encoding="utf-8")
        self.assertIn("| directive | A-LLM | 5 | 0 | 0 | 0 |", counts)
        self.assertIn("it has no confusion matrix", counts)

        write_json(path, {**saved, "messages_sha256": "old"})
        self.assert_error("The messages changed", evaluate, self.root, "v1", llm="v1")
        for value in (2, True, "1"):
            ratings["T1"]["directive"] = value
            write_json(path, saved)
            self.assert_error("0 or 1 for every", evaluate, self.root, "v1", llm="v1")
        del ratings["T1"]
        write_json(path, saved)
        self.assert_error("0 or 1 for every", evaluate, self.root, "v1", llm="v1")


class FinalSetTest(ProjectCase):
    FINAL = [
        ["F1", "Tap [link]", "test", "scam", "t_a"],
        ["F2", "Good morning", "test", "legit", "t_b"],
    ]

    def setUp(self):
        super().setUp()
        self.save_final(self.FINAL)

    def save_final(self, rows):
        self.save_corpus(rows, name="final_corpus.csv")
        self.save_all_labels([row[0] for row in rows], prefix="final_")

    def run_final(self, version="v1", **options):
        return run_rules(self.root, version, "final", frozen=True, **options)

    def test_final_run_needs_confirmation_and_complete_labels(self):
        self.assert_error("Add --frozen", run_rules, self.root, "v1", "final")
        self.assert_error("cannot be used with the final", self.run_final, rerun=True)
        self.save_labels("A", [], prefix="final_")
        self.assert_error("final_annotator_A.csv", self.run_final)
        self.assertFalse(self.output("rules_v1_final.json").exists())

    def test_final_set_cannot_overlap_the_development_set(self):
        for shared in (
            ["T1", "a new text", "test", "legit", "t"],
            ["F3", " click   [LINK]", "test", "legit", "t"],
        ):
            self.save_final([*self.FINAL, shared])
            message = self.assert_error("development set", self.run_final)
            self.assertIn(shared[0], message)
            self.assertNotIn("F1", message)

    def test_final_results_cannot_be_replaced(self):
        self.run_final()
        before = self.output("rules_v1_final.json").read_bytes()
        self.assertIn("already up to date", self.run_final())
        self.change_engine()
        self.assert_error("cannot be replaced", self.run_final)
        self.assertEqual(self.output("rules_v1_final.json").read_bytes(), before)
        # The saved final results can still be evaluated.
        data = evaluate(self.root, "v1", "final")
        self.assertEqual(data["classification"]["accuracy"]["value"], 1)

    def test_final_metrics_and_report_show_totals_only(self):
        self.save_v2()
        self.run_final("v1")
        self.run_final("v2")
        comparison = evaluate(self.root, "v2", "final", compare="v1")["comparison"]
        self.assertEqual(comparison["newly_incorrect_count"], 1)
        for name in (
            "metrics_v2_final.json",
            "report_v2_final.md",
            "counts_v2_final.md",
            "answers_v2_final.md",
        ):
            content = self.output(name).read_text(encoding="utf-8")
            for hidden in ("F1", "F2", "Tap [link]", "Good morning"):
                self.assertNotIn(hidden, content, name)
        errors = self.output("errors_v2_final.md").read_text(encoding="utf-8")
        self.assertIn("Do not use this file to change the rules", errors)
        self.assertFalse(self.output("metrics_v2.json").exists())


if __name__ == "__main__":
    unittest.main()
