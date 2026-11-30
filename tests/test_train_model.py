"""Tests for the learned model.

They use made-up neutral words and fake features. They never read the public
dataset or the team's messages. Expected values were calculated by hand.
"""

import math
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "analysis"))

import train_model as tm  # noqa: E402
from common import DataError, read_json, write_json  # noqa: E402


def message(key, label="ham"):
    return {"id": key, "text": key, "key": key, "label": label}


class DataTest(unittest.TestCase):
    def test_only_numbers_punctuation_and_capitals_are_ignored(self):
        self.assertEqual(tm.normalized("Alpha, BETA 123!"), tm.normalized("alpha beta 9"))
        self.assertNotEqual(tm.normalized("alpha beta"), tm.normalized("alpha gamma"))

    def test_repeats_are_merged_and_conflicts_are_removed(self):
        rows = [
            ("ham", "alpha 1"),
            ("ham", "ALPHA 22!"),
            ("Smishing", "beta &amp; gamma"),
            ("smishing", "delta 5"),
            ("Spam", "delta 6"),
            ("spam", "epsilon"),
            ("ham", " ... "),
        ]
        messages, counts = tm.prepare(rows)
        self.assertEqual(
            [(m["id"], m["text"], m["label"]) for m in messages],
            [
                ("D0001", "alpha 1", "ham"),
                ("D0003", "beta & gamma", "smishing"),
                ("D0006", "epsilon", "spam"),
            ],
        )
        self.assertEqual(
            counts,
            {
                "original": 7,
                "different_texts": 4,
                "removed_for_different_labels": 1,
                "ham": 1,
                "smishing": 1,
                "spam": 1,
            },
        )
        with self.assertRaisesRegex(DataError, "Record 1 has an unknown label"):
            tm.prepare([("other", "alpha")])

    def test_messages_that_share_six_words_are_grouped(self):
        keys = [
            "a b c d e f g",
            "x b c d e f g",  # shares six words with the first
            "b c d e f g h i j k",  # shares six words with the first two
            "h i j k l",  # shares only four words with the third
            "a b c d e z",  # shares only five words with the first
        ]
        groups = tm.group_similar([message(key) for key in keys])
        self.assertEqual(
            sorted(sorted(m["key"] for m in group) for group in groups),
            sorted([sorted(keys[:3]), [keys[3]], [keys[4]]]),
        )

    def test_splits_keep_groups_together_and_are_the_same_every_time(self):
        groups = [[message(f"ham {i} {j}") for j in range(1 + i % 3)] for i in range(100)]
        groups += [[message(f"scam {i}", "smishing")] for i in range(50)]
        splits = tm.split_groups(groups)
        again = tm.split_groups(groups[::-1])
        seen = [m["id"] for part in splits.values() for group in part for m in group]
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(len(seen), sum(map(len, groups)))
        for name, share in tm.SPLITS.items():
            ids = {m["id"] for group in splits[name] for m in group}
            self.assertEqual(ids, {m["id"] for group in again[name] for m in group})
            self.assertTrue(all(group in groups for group in splits[name]))
            scam = sum(m["label"] == "smishing" for g in splits[name] for m in g)
            self.assertEqual(scam, round(50 * share))

    def test_only_the_official_file_outside_the_repository_is_accepted(self):
        with self.assertRaisesRegex(DataError, "outside this repository"):
            tm.read_dataset(PROJECT / "data" / "corpus.csv")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Dataset_5971.zip"
            with self.assertRaisesRegex(DataError, "not found"):
                tm.read_dataset(path)
            path.write_bytes(b"not the dataset")
            with self.assertRaisesRegex(DataError, "SHA-256"):
                tm.read_dataset(path)


class ModelTest(unittest.TestCase):
    def test_learned_weights_match_the_exact_answer(self):
        # Without the feature: 20 scam of 100. With it: 60 scam of 80.
        # Almost no regularization: bias = log(20/80), weight = log(60/20) - bias.
        vectors = [(0,)] * 100 + [(1,)] * 80
        targets = [1] * 20 + [0] * 80 + [1] * 60 + [0] * 20
        bias, weight = tm.fit(vectors, targets, 1e-9)
        self.assertAlmostEqual(bias, math.log(20 / 80), places=6)
        self.assertAlmostEqual(weight, math.log(60 / 20) - math.log(20 / 80), places=6)

    def test_regularization_makes_weights_smaller_and_reaches_the_minimum(self):
        vectors = [(0, 1), (0, 0), (1, 0), (1, 1), (1, 1), (0, 1)]
        targets = [0, 0, 1, 1, 0, 1]
        weak, strong = (tm.fit(vectors, targets, l2) for l2 in (0.1, 10))
        self.assertLess(sum(w * w for w in strong[1:]), sum(w * w for w in weak[1:]))
        # At the minimum, every part of the gradient is zero.
        errors = [
            tm.sigmoid(tm.score_vector(weak, v)) - t for v, t in zip(vectors, targets)
        ]
        self.assertAlmostEqual(sum(errors), 0, places=6)
        for i in range(2):
            gradient = sum(e * v[i] for e, v in zip(errors, vectors)) + 0.1 * weak[i + 1]
            self.assertAlmostEqual(gradient, 0, places=6)

    def test_feature_values_other_than_0_and_1_are_used_correctly(self):
        # A feature that is twice as large needs a weight that is half as large.
        vectors, targets = [(0,)] * 100 + [(1,)] * 80, [1] * 20 + [0] * 80 + [1] * 60 + [0] * 20
        bias, weight = tm.fit(vectors, targets, 1e-9)
        for size in (2, -1, 0.5):
            scaled = tm.fit([(size * v[0],) for v in vectors], targets, 1e-9)
            self.assertAlmostEqual(scaled[0], bias, places=5)
            self.assertAlmostEqual(scaled[1], weight / size, places=5)

    def test_opposite_features_reach_the_minimum(self):
        # Rounding once stopped training here, although the answer was correct.
        vectors = [(1, 0)] * 60 + [(0, 1)] * 180
        targets = [1] * 60 + [0] * 180
        for l2 in tm.L2_VALUES:
            values = tm.fit(vectors, targets, l2)
            self.assertAlmostEqual(values[1], -values[2], places=6)
            # The gradients for the bias and the first feature are zero.
            scam = 60 * (tm.sigmoid(values[0] + values[1]) - 1)
            legit = 180 * tm.sigmoid(values[0] + values[2])
            self.assertAlmostEqual(scam + legit, 0, places=7)
            self.assertAlmostEqual(scam + l2 * values[1], 0, places=7)

    def test_unused_and_perfect_features_do_not_cause_errors(self):
        values = tm.fit([(1, 0)] * 5 + [(0, 0)] * 5, [1] * 5 + [0] * 5, 1.0)
        self.assertGreater(values[1], 0)
        self.assertAlmostEqual(values[2], 0)
        with self.assertRaisesRegex(DataError, "both scam and legit"):
            tm.fit([(1,)], [1], 1.0)
        self.assertEqual((tm.sigmoid(1000), tm.sigmoid(-1000)), (1, 0))

    def test_linear_equations_are_solved(self):
        # 0x + 2y = 4 and 3x + y = 5, so x = 1 and y = 2.
        x, y = tm.solve([[0, 2], [3, 1]], [4, 5])
        self.assertAlmostEqual(x, 1)
        self.assertAlmostEqual(y, 2)


class MetricsTest(unittest.TestCase):
    def test_metrics_match_hand_calculated_values(self):
        result = tm.binary_metrics([1] * 4 + [0] * 6, [1, 1, 1, 0, 1, 1, 0, 0, 0, 0])
        self.assertEqual([result[k] for k in ("tp", "fp", "fn", "tn")], [3, 2, 1, 4])
        for name, value in {
            "accuracy": 7 / 10,
            "precision": 3 / 5,
            "recall": 3 / 4,
            "f1": 6 / 9,
            "false_alarm_rate": 2 / 6,
        }.items():
            self.assertAlmostEqual(result[name], value, msg=name)
        empty = tm.binary_metrics([0, 0], [0, 0])
        self.assertIsNone(empty["precision"])
        self.assertIsNone(empty["recall"])
        self.assertEqual(empty["f1"], 0)

    def test_cutoff_uses_f1_then_recall(self):
        metrics, cutoff = tm.best_cutoff([0.9, 0.8, 0.3, 0.1], [1, 1, 0, 0])
        self.assertEqual((cutoff, metrics["f1"]), (0.8, 1))
        # Cutoffs 4 and 1 both give F1 = 2/3. Cutoff 1 has the higher recall.
        metrics, cutoff = tm.best_cutoff([4, 3, 2, 1], [1, 0, 0, 1])
        self.assertEqual((cutoff, metrics["recall"]), (1, 1))

    def test_bootstrap_is_repeatable_and_compares_both_systems(self):
        targets = [1, 1, 0, 0] * 10
        groups = [i // 2 for i in range(40)]
        wrong = [1 - target for target in targets]
        first = tm.bootstrap_f1(groups, targets, targets, wrong)
        self.assertEqual(first, tm.bootstrap_f1(groups, targets, targets, wrong))
        self.assertEqual(first, [[1, 1], [0, 0], [1, 1]])


class PipelineTest(unittest.TestCase):
    """Use a small fake project in which rule R1 is a useful feature."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        write_json(self.root / "web" / "config.json", {"rules_version": "v1"})
        self.save_rules("draft")
        for name in ("web/engine.js", "web/vendor/compromise.js"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fake", encoding="utf-8")
        letters = "abcdefghij"
        words = [a + b + c for a in letters for b in letters for c in letters]
        self.rows = [("smishing", f"secretword {w}") for w in words[:100]]
        self.rows += [("ham", f"plainword {w}") for w in words[100:400]]
        self.rows += [("spam", f"advertword {w}") for w in words[400:420]]
        self.analyzed = []

    def save_rules(self, status):
        write_json(
            self.root / "rules" / "rules_v1.json",
            {
                "version": "v1",
                "status": status,
                "labels": {"x": {}},
                "rules": [{"id": "R1"}, {"id": "R2"}],
            },
        )

    def useful(self, root, messages):
        """R1 matches smishing. The current rules find nothing."""
        self.analyzed += [m["text"] for m in messages]
        return {
            m["id"]: {
                "fired": {"R1"} if m["label"] == "smishing" else {"R2"},
                "net": 0,
                "level": "Uncertain" if m["label"] == "smishing" else "Low",
            }
            for m in messages
        }

    def test_training_never_analyzes_the_test_split_or_spam(self):
        tm.train(self.root, self.rows, self.useful)
        splits, _, _ = tm.load_splits(self.rows)
        hidden = {m["text"] for group in splits["test"] for m in group}
        self.assertEqual(len(hidden), 80)
        self.assertFalse(hidden & set(self.analyzed))
        self.assertFalse(any("advertword" in text for text in self.analyzed))

    def test_a_better_model_is_chosen_and_tested_once(self):
        model = tm.train(self.root, self.rows, self.useful)
        self.assertTrue(model["passed_validation"])
        report = (self.root / "models" / "report_v1.md").read_text(encoding="utf-8")
        self.assertIn("not enough to use it on the website", report)
        self.assertGreater(model["weights"]["R1"], 0)
        self.assertLess(model["weights"]["R2"], 0)
        self.assertEqual(model["validation"]["model"]["f1"], 1)
        # Uncertain is not a scam prediction.
        self.assertEqual(model["validation"]["current_rules"]["f1"], 0)
        self.assertEqual(model["validation"]["current_rules"]["uncertain"], 20)
        self.assertEqual(
            model["split_counts"]["train"], {"groups": 240, "scam": 60, "legit": 180}
        )

        result = tm.test(self.root, self.rows, self.useful)
        self.assertEqual(result["test"]["model"]["f1"], 1)
        self.assertEqual(result["spam_marked_as_scam"]["model"], {"marked": 0, "total": 20})
        path = self.root / "models" / "test_v1.json"
        before = path.read_bytes()
        with self.assertRaisesRegex(DataError, "never replaced"):
            tm.test(self.root, self.rows, self.useful)
        with self.assertRaisesRegex(DataError, "cannot be trained again"):
            tm.train(self.root, self.rows, self.useful)
        self.assertEqual(path.read_bytes(), before)

    def test_v1_and_v2_use_their_own_method_and_files(self):
        v1 = tm.train(self.root, self.rows, self.useful)
        self.assertEqual(v1["model_version"], "v1")
        self.assertNotIn("learned_features", v1)
        before = (self.root / "models" / "model_v1.json").read_bytes()

        path = self.root / "rules" / "rules_v1.json"
        rules = read_json(path)
        for rule, weight in zip(rules["rules"], (2, -1)):
            rule["weight"] = weight
        write_json(path, rules)
        checks = ((("R1",), 1), (("R2",), 0))
        v2 = tm.train(self.root, self.rows, self.useful, "v2", checks)
        self.assertEqual(v2["model_version"], "v2")
        self.assertEqual(v2["learned_features"], ["R1", "R2"])
        self.assertEqual(v2["linguistic_checks_passed"], 2)
        self.assertEqual((self.root / "models" / "model_v1.json").read_bytes(), before)

        tm.test(self.root, self.rows, self.useful, "v2")
        self.assertEqual(
            sorted(p.name for p in (self.root / "models").iterdir()),
            ["model_v1.json", "model_v2.json", "report_v1.md", "report_v2.md", "test_v2.json"],
        )

    def test_an_equal_model_is_not_used(self):
        def same(root, messages):
            return {
                m["id"]: {
                    "fired": {"R1"} if m["label"] == "smishing" else set(),
                    "net": 9 if m["label"] == "smishing" else 0,
                    "level": "High" if m["label"] == "smishing" else "Low",
                }
                for m in messages
            }

        model = tm.train(self.root, self.rows, same)
        self.assertEqual(model["validation"]["model"]["f1"], 1)
        self.assertFalse(model["passed_validation"])
        report = (self.root / "models" / "report_v1.md").read_text(encoding="utf-8")
        self.assertIn("must not be used on the website", report)

    def test_testing_stops_if_something_changed_after_training(self):
        with self.assertRaisesRegex(DataError, "Train the model first"):
            tm.test(self.root, self.rows, self.useful)
        tm.train(self.root, self.rows, self.useful)
        with self.assertRaisesRegex(DataError, "dataset changed"):
            tm.test(self.root, self.rows[1:], self.useful)
        self.save_rules("changed")
        with self.assertRaisesRegex(DataError, "rules or engine changed"):
            tm.test(self.root, self.rows, self.useful)
        self.assertFalse((self.root / "models" / "test_v1.json").exists())

    def test_saved_files_never_have_message_text(self):
        tm.train(self.root, self.rows, self.useful)
        tm.test(self.root, self.rows, self.useful)
        files = sorted(path.name for path in (self.root / "models").iterdir())
        self.assertEqual(files, ["model_v1.json", "report_v1.md", "test_v1.json"])
        for name in files:
            content = (self.root / "models" / name).read_text(encoding="utf-8")
            for hidden in ("secretword", "plainword", "advertword"):
                self.assertNotIn(hidden, content, name)
        self.assertEqual(
            read_json(self.root / "models" / "model_v1.json")["dataset"]["license"],
            "CC BY 4.0",
        )


class V2Test(unittest.TestCase):
    """Rule weights: R1 and R2 are risk features, and P1 is a protective feature."""

    WEIGHTS = [2, 1, -1]

    def data(self):
        # R1 points toward scam. R2 and P1 point the wrong way in this fake data.
        vectors = [(1, 0, 0)] * 60 + [(1, 0, 1)] * 30 + [(0, 0, 0)] * 10
        vectors += [(0, 1, 0)] * 40 + [(0, 0, 0)] * 100 + [(1, 0, 0)] * 10
        return vectors, [1] * 100 + [0] * 150

    def test_weights_never_have_the_wrong_sign(self):
        vectors, targets = self.data()
        free = tm.fit(vectors, targets, 1.0)
        self.assertLess(free[2], 0)
        self.assertGreater(free[3], 0)
        values, details = tm.fit_v2(vectors, targets, self.WEIGHTS, 1.0)
        self.assertEqual(details["learned"], [0, 1, 2])
        self.assertGreater(values[1], 0)
        self.assertEqual(values[2:], [0, 0])

        # No small allowed change gives a smaller loss, so this is the minimum.
        def loss(candidate):
            return tm.penalized_loss(vectors, targets, 1.0, candidate, details["centers"])

        for i, sign in ((0, 0), (1, 1), (2, 1), (3, -1)):
            for change in (-1e-3, 1e-3):
                candidate = list(values)
                candidate[i] += change
                if not sign or candidate[i] * sign >= 0:
                    self.assertGreater(loss(candidate), loss(values), (i, change))

    def test_rare_features_keep_their_rule_weight(self):
        vectors = [(1, 0, 0)] * 80 + [(0, 1, 0)] * (tm.MIN_MATCHES - 1) + [(0, 0, 1)] * 100
        targets = [1] * 70 + [0] * 10 + [0] * (tm.MIN_MATCHES - 1) + [0] * 95 + [1] * 5
        for l2 in tm.V2_L2_VALUES:
            values, details = tm.fit_v2(vectors, targets, self.WEIGHTS, l2)
            self.assertEqual(details["learned"], [0, 2])
            self.assertEqual(values[2], details["scale"] * 1)
            self.assertGreater(values[2], 0)

    def test_a_stronger_setting_stays_closer_to_the_rules(self):
        vectors, targets = self.data()

        def distance(l2):
            values, details = tm.fit_v2(vectors, targets, self.WEIGHTS, l2)
            return sum((v - c) ** 2 for v, c in zip(values[1:], details["centers"]))

        self.assertLess(distance(100.0), distance(1.0))

    def test_offsets_and_centers_give_the_exact_answer(self):
        # Adding a fixed offset of 1 to every message lowers the bias by exactly 1.
        vectors, targets = [(0,)] * 10 + [(1,)] * 10, [0] * 8 + [1] * 2 + [0] * 3 + [1] * 7
        plain = tm.fit(vectors, targets, 1.0)
        shifted = tm.fit(vectors, targets, 1.0, [1.0] * 20)
        self.assertAlmostEqual(shifted[0], plain[0] - 1, places=6)
        self.assertAlmostEqual(shifted[1], plain[1], places=6)
        # A very strong penalty keeps the weight at its center.
        self.assertAlmostEqual(tm.fit(vectors, targets, 1e6, None, [3.0])[1], 3, places=4)

    def test_only_settings_that_pass_every_check_can_be_chosen(self):
        vectors, targets = self.data()
        data = {"vectors": vectors, "targets": targets}
        ids = ["R1", "R2", "P1"]
        good = ((("R1",), 1), ((), 0))
        metrics, _, cutoff, values, _ = tm.choose_model_v2(data, data, ids, self.WEIGHTS, good)
        self.assertTrue(tm.passes_checks(values, cutoff, ids, good))
        self.assertGreater(metrics["f1"], 0.8)
        impossible = ((("R1",), 0), ((), 1))
        with self.assertRaisesRegex(DataError, "nothing was saved"):
            tm.choose_model_v2(data, data, ids, self.WEIGHTS, impossible)

    def test_checks_use_real_rules(self):
        rules = read_json(PROJECT / "rules" / "rules_v1.json")["rules"]
        known = {rule["id"] for rule in rules}
        for found, expected in tm.LINGUISTIC_CHECKS:
            self.assertLessEqual(set(found), known)
            self.assertIn(expected, (0, 1))


if __name__ == "__main__":
    unittest.main()
