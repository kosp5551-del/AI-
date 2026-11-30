"""Tests for model v3. They use made-up words and never read either dataset."""

import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "analysis"))

import train_model as tm  # noqa: E402
import train_model_v3 as v3  # noqa: E402
from common import DataError, load_ruleset, read_json, write_json  # noqa: E402

LETTERS = "abcdefghij"
WORDS = [a + b + c for a in LETTERS for b in LETTERS for c in LETTERS]


class DataTest(unittest.TestCase):
    def test_similar_messages_are_removed_or_grouped(self):
        first = [("ham", "a b c d e f g"), ("spam", "same text 1")]
        rows = [
            (1, "banking", "x a b c d e f"),  # shares six words with the first dataset
            (2, "banking", "Same text 22!"),  # same text, except for the number
            (3, "delivery", "p q r s t u v"),
            (4, "delivery", "P q r s t u v!"),  # repeats record 3
            (5, "delivery", "z p q r s t u"),  # similar to record 3
            (6, "telecom", "different words"),
        ]
        splits, counts = v3.prepare_new(rows, first)
        messages = [message for items in splits.values() for message in items]
        self.assertEqual(sorted(m["records"] for m in messages), [[3, 4, 5], [6]])
        self.assertEqual(counts["removed_for_overlap_with_first_dataset"], 2)
        self.assertEqual(counts["different_texts"], 3)
        self.assertEqual(counts["groups_of_similar_messages"], 2)

    def test_each_type_is_split_in_the_same_way_every_time(self):
        rows = [(i, v3.TYPES[i % 2], f"word {w}") for i, w in enumerate(WORDS[:200])]
        splits, counts = v3.prepare_new(rows, [])
        again, _ = v3.prepare_new(rows[::-1], [])
        for kind in v3.TYPES[:2]:
            self.assertEqual(
                counts["by_type"][kind], {"train": 60, "validation": 20, "test": 20}
            )
        for name in splits:
            self.assertEqual({m["id"] for m in splits[name]}, {m["id"] for m in again[name]})

    def test_only_the_expected_file_is_accepted(self):
        with self.assertRaisesRegex(DataError, "outside this repository"):
            v3.read_new_data(PROJECT / "data" / "corpus.csv")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.csv"
            path.write_text("wrong", encoding="utf-8")
            with self.assertRaisesRegex(DataError, "hash is different"):
                v3.read_new_data(path)


class ModelTest(unittest.TestCase):
    def test_the_fast_method_gives_the_same_answer_as_v2(self):
        weights = [2, 1, -1, 1]
        vectors = [(1, 0, 0, 0)] * 60 + [(1, 0, 1, 1)] * 30 + [(0, 0, 0, 1)] * 10
        vectors += [(0, 1, 0, 0)] * 40 + [(0, 0, 0, 0)] * 100 + [(1, 1, 0, 1)] * 10
        targets = [1] * 100 + [0] * 150
        for l2 in (0.1, *tm.V2_L2_VALUES):
            slow, slow_details = tm.fit_v2(vectors, targets, weights, l2)
            fast, fast_details = v3.fit_v3(vectors, targets, weights, l2)
            self.assertEqual(slow_details, fast_details)
            for a, b in zip(slow, fast, strict=True):
                self.assertAlmostEqual(a, b, places=6)

    def test_cutoffs_above_the_false_alarm_limit_are_not_allowed(self):
        scores = [5] * 10 + [4] * 2 + [3] * 2 + [1] * 96
        targets = [1] * 10 + [0] * 100
        # Cutoff 4 gives 2 of 100 false alarms, and cutoff 3 gives 4 of 100. Cutoff 6
        # marks nothing as a scam.
        self.assertEqual(
            [cutoff for _, cutoff in v3.allowed_cutoffs(scores, targets)], [4, 5, 6]
        )


class PipelineTest(unittest.TestCase):
    CHECKS = ((("R1",), 1), (("R2",), 0))

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        write_json(self.root / "web" / "config.json", {"rules_version": "v1"})
        rules = [{"id": "R1", "weight": 2}, {"id": "R2", "weight": -1}]
        write_json(
            self.root / "rules" / "rules_v1.json",
            {"version": "v1", "labels": {"x": {}}, "rules": rules},
        )
        for name in ("web/engine.js", "web/vendor/compromise.js"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fake", encoding="utf-8")
        self.first = [("smishing", f"secretword {w}") for w in WORDS[:50]]
        self.first += [("ham", f"plainword {w}") for w in WORDS[50:350]]
        self.new = [(i, "banking", f"newword {w}") for i, w in enumerate(WORDS[350:450], 1)]
        self.analyzed = []

    def extract(self, level):
        def run(root, messages):
            self.analyzed += [message["text"] for message in messages]
            return {
                m["id"]: {
                    "fired": {"R1"} if m["label"] == "smishing" else {"R2"},
                    "net": 0,
                    "level": level if m["label"] == "smishing" else "Low",
                }
                for m in messages
            }

        return run

    def test_training_never_analyzes_the_test_split(self):
        model, records = v3.train(
            self.root, self.first, self.new, self.extract("Low"), self.CHECKS
        )
        messages, _, _, _ = v3.load_all(self.first, self.new)
        hidden = {message["text"] for message in messages["test"]}
        self.assertEqual(len(hidden), 10 + 60 + 20)
        self.assertFalse(hidden & set(self.analyzed))
        self.assertEqual(model["split_counts"]["train"], {"scam": 90, "legit": 180})
        # Every record number is in exactly one split.
        self.assertEqual(sorted(sum(records.values(), [])), list(range(1, 101)))

    def test_a_better_model_is_tested_once_and_saves_no_text(self):
        extract = self.extract("Low")
        with self.assertRaisesRegex(DataError, "Train the model first"):
            v3.test(self.root, self.first, self.new, extract)
        model, _ = v3.train(self.root, self.first, self.new, extract, self.CHECKS)
        self.assertTrue(model["passed_validation"])
        result = v3.test(self.root, self.first, self.new, extract)
        self.assertEqual(result["test"]["model"]["f1"], 1)
        self.assertEqual(
            result["scams_found"]["banking"],
            {"total": 20, "current_rules": 0, "tuned_rule_score": 0, "model": 20},
        )
        with self.assertRaisesRegex(DataError, "never replaced"):
            v3.test(self.root, self.first, self.new, extract)
        with self.assertRaisesRegex(DataError, "cannot be trained again"):
            v3.train(self.root, self.first, self.new, extract, self.CHECKS)
        for path in (self.root / "models").iterdir():
            content = path.read_text(encoding="utf-8")
            for hidden in ("secretword", "plainword", "newword"):
                self.assertNotIn(hidden, content, path.name)

    def test_an_equal_model_cannot_use_the_test_split(self):
        extract = self.extract("High")
        model, _ = v3.train(self.root, self.first, self.new, extract, self.CHECKS)
        self.assertFalse(model["passed_validation"])
        with self.assertRaisesRegex(DataError, "did not pass validation"):
            v3.test(self.root, self.first, self.new, extract)


class SavedModelTest(unittest.TestCase):
    def test_saved_model_matches_the_current_rules_and_engine(self):
        path = tm.model_path(PROJECT, v3.NAME)
        if not path.exists():
            self.skipTest("v3 has not been trained yet")
        model = read_json(path)
        ruleset = load_ruleset(PROJECT, model["rules_version"])
        for key, value in tm.fingerprints(PROJECT, ruleset).items():
            self.assertEqual(model[key], value, "Train a new model version.")
        values = [model["bias"], *model["weights"].values()]
        self.assertTrue(
            tm.passes_checks(
                values, model["cutoff"], list(model["weights"]), tm.LINGUISTIC_CHECKS
            )
        )


if __name__ == "__main__":
    unittest.main()
