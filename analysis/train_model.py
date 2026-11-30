"""Train a model on linguistic features, and test it once.

    python analysis/train_model.py train "PATH/Dataset_5971.zip"
    python analysis/train_model.py test "PATH/Dataset_5971.zip"

The features are the rules in rules_vX.json: 1 if a rule matched, or 0 if it did
not. A logistic regression model learns how much each feature matters. It does
not learn from single words, phone numbers, or links directly, although some
rules use numbers or links to find a feature.

These choices were made before any model results were seen:
- Smishing = scam, and ham = legit. Spam (advertising) is not used for training.
  It is only checked separately.
- Messages that differ only in numbers, punctuation, or capital letters count as
  one message. They are removed if their labels are different.
- Messages that share six words in a row stay in the same split.
- 60% train, 20% validation, and 20% test, for each label.
- The model settings and cutoffs are chosen by F1 on the validation set. Ties are
  decided by recall, then stronger regularization, then a higher cutoff.
- The model is used on the website only if its validation F1 is higher than the
  F1 of the current rules.
- The test results are saved once. After that, the model cannot be trained again
  under the same version.

This stricter condition was added after the v1 validation results were seen:
- A higher validation F1 is not enough to use a model on the website. Its weights
  must make linguistic sense, and it must be checked on new, real messages.

This script uses only the Python standard library and the local rule engine. It
never saves or prints message text. Keep the dataset outside the repository.
"""

import argparse
import csv
import hashlib
import html
import io
import math
import random
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

from common import (
    ROOT,
    DataError,
    input_hashes,
    load_ruleset,
    read_json,
    write_json,
    write_text,
)
from evaluate import inline_code, number, table
from run_rules import run_engine

MODEL_VERSION = "v1"
DATASET = {
    "name": "SMS PHISHING DATASET FOR MACHINE LEARNING AND PATTERN RECOGNITION",
    "creator": "Sandhya Mishra",
    "source": "Mendeley Data, version 1 (2022)",
    "doi": "10.17632/f45bkkt8pr.1",
    "license": "CC BY 4.0",
    "zip_sha256": "9bbf3188fdad81495d8e82825648b9b63b53fc86841a3d26c02629990b233cc3",
}
SPLITS = {"train": 0.6, "validation": 0.2, "test": 0.2}
L2_VALUES = (0.1, 1.0, 10.0)
SHARED_WORDS = 6
BOOTSTRAP_ROUNDS = 2000


# --- Data --------------------------------------------------------------------


def read_dataset(path):
    """Return [(label, text)] from the official ZIP file. Stop if it has changed."""
    path = Path(path).resolve()
    if path.is_relative_to(ROOT.resolve()):
        raise DataError("Keep the dataset outside this repository.")
    if not path.is_file():
        raise DataError("The dataset ZIP file was not found.")
    if hashlib.sha256(path.read_bytes()).hexdigest() != DATASET["zip_sha256"]:
        raise DataError("This is not the official dataset file. Its SHA-256 hash is different.")
    with zipfile.ZipFile(path) as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if len(names) != 1:
            raise DataError("The ZIP file must have exactly one CSV file.")
        content = archive.read(names[0]).decode("utf-8-sig")
    rows = csv.DictReader(io.StringIO(content, newline=""))
    return [(row["LABEL"], row["TEXT"]) for row in rows]


def normalized(text):
    """Ignore numbers, punctuation, and capital letters when comparing messages."""
    return re.sub(r"[\W_]+", " ", re.sub(r"\d+", "0", text.lower())).strip()


def prepare(rows):
    """Remove repeated and conflicting messages. Return (messages, counts)."""
    by_key = {}
    labels = defaultdict(set)
    counts = {"original": len(rows)}
    for number_, (label, text) in enumerate(rows, start=1):
        label = label.strip().lower()
        if label not in ("ham", "smishing", "spam"):
            raise DataError(f"Record {number_} has an unknown label.")
        text = html.unescape(text)
        key = normalized(text)
        if not key:
            continue
        labels[key].add(label)
        by_key.setdefault(key, {"id": f"D{number_:04d}", "text": text, "label": label})
    conflicts = {key for key, values in labels.items() if len(values) > 1}
    messages = [
        {**message, "key": key} for key, message in by_key.items() if key not in conflicts
    ]
    counts["different_texts"] = len(by_key)
    counts["removed_for_different_labels"] = len(conflicts)
    for label in ("ham", "smishing", "spam"):
        counts[label] = sum(message["label"] == label for message in messages)
    return messages, counts


def group_similar(messages):
    """Return groups of messages that share SHARED_WORDS words in a row."""
    parent = list(range(len(messages)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    first_seen = {}
    for i, message in enumerate(messages):
        words = message["key"].split()
        for start in range(len(words) - SHARED_WORDS + 1):
            phrase = tuple(words[start : start + SHARED_WORDS])
            parent[find(i)] = find(first_seen.setdefault(phrase, i))
    groups = defaultdict(list)
    for i, message in enumerate(messages):
        groups[find(i)].append(message)
    return list(groups.values())


def split_groups(groups):
    """Put whole groups into splits, keeping a similar share of each label.

    The order comes from group size and a hash, so it is the same every time.
    """
    strata = defaultdict(list)
    for group in groups:
        is_scam = any(message["label"] == "smishing" for message in group)
        strata["smishing" if is_scam else "ham"].append(group)
    splits = {name: [] for name in SPLITS}
    for stratum in strata.values():
        total = sum(len(group) for group in stratum)
        filled = dict.fromkeys(SPLITS, 0)

        def order(group):
            first = min(message["key"] for message in group)
            return -len(group), hashlib.sha256(first.encode("utf-8")).hexdigest()

        for group in sorted(stratum, key=order):
            # Choose the split that is furthest below its target share.
            name = min(SPLITS, key=lambda split: filled[split] / (SPLITS[split] * total))
            splits[name].append(group)
            filled[name] += len(group)
    return splits


# --- Model -------------------------------------------------------------------


def sigmoid(value):
    if value >= 0:
        return 1 / (1 + math.exp(-value))
    return math.exp(value) / (1 + math.exp(value))


def solve(matrix, vector):
    """Solve a small set of linear equations with Gaussian elimination."""
    rows = [list(row) + [value] for row, value in zip(matrix, vector, strict=True)]
    size = len(rows)
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(rows[row][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        for row in range(column + 1, size):
            factor = rows[row][column] / rows[column][column]
            for k in range(column, size + 1):
                rows[row][k] -= factor * rows[column][k]
    result = [0.0] * size
    for row in reversed(range(size)):
        known = sum(rows[row][k] * result[k] for k in range(row + 1, size))
        result[row] = (rows[row][size] - known) / rows[row][row]
    return result


def fit(vectors, targets, l2):
    """Fit logistic regression with Newton's method. Return [bias, *weights].

    It minimizes log loss + l2 / 2 * (sum of squared weights). The bias is not
    regularized. Equal feature patterns are counted together, so this is fast.
    """
    counts = defaultdict(lambda: [0, 0])
    for vector, target in zip(vectors, targets, strict=True):
        counts[(1, *vector)][target] += 1
    if not any(c[0] for c in counts.values()) or not any(c[1] for c in counts.values()):
        raise DataError("Training needs both scam and legit messages.")
    size = len(next(iter(counts)))
    penalty = [0.0] + [l2] * (size - 1)

    def loss(values):
        total = sum(p * v * v / 2 for p, v in zip(penalty, values))
        for x, (negative, positive) in counts.items():
            score = sum(a * b for a, b in zip(values, x))
            # log(1 + exp(score)), written so that it cannot overflow
            softplus = max(score, 0) + math.log1p(math.exp(-abs(score)))
            total += (negative + positive) * softplus - positive * score
        return total

    values = [0.0] * size
    current = loss(values)
    for _ in range(100):
        gradient = [p * v for p, v in zip(penalty, values)]
        hessian = [[penalty[i] if i == j else 0.0 for j in range(size)] for i in range(size)]
        for x, (negative, positive) in counts.items():
            probability = sigmoid(sum(a * b for a, b in zip(values, x)))
            total = negative + positive
            error = total * probability - positive
            curve = total * probability * (1 - probability)
            active = [i for i in range(size) if x[i]]
            for i in active:
                gradient[i] += error
                for j in active:
                    hessian[i][j] += curve
        if max(abs(value) for value in gradient) < 1e-8:
            return values
        step = solve(hessian, gradient)
        # Near the minimum, rounding can make an equal loss look slightly larger.
        # Allow only that tiny difference. The gradient check above still decides
        # when training is finished.
        allowed = current + 1e-12 * max(1.0, abs(current))
        scale = 1.0
        while scale > 1e-10:
            candidate = [v - scale * s for v, s in zip(values, step)]
            new = loss(candidate)
            if new <= allowed:
                break
            scale /= 2
        else:
            raise DataError("Training could not find a better step.")
        values, current = candidate, new
    raise DataError("Training did not finish.")


def score_vector(values, vector):
    return values[0] + sum(a * b for a, b in zip(values[1:], vector, strict=True))


# --- Metrics and choices -----------------------------------------------------


def f1_from(tp, fp, fn):
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0


def binary_metrics(targets, predictions):
    pairs = list(zip(targets, predictions, strict=True))
    tp = sum(t == 1 and p == 1 for t, p in pairs)
    fp = sum(t == 0 and p == 1 for t, p in pairs)
    fn = sum(t == 1 and p == 0 for t, p in pairs)
    tn = len(pairs) - tp - fp - fn
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "accuracy": (tp + tn) / len(pairs) if pairs else None,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": f1_from(tp, fp, fn),
        "false_alarm_rate": fp / (fp + tn) if fp + tn else None,
    }


def best_cutoff(scores, targets):
    """Return (metrics, cutoff). Ties prefer higher recall, then a higher cutoff."""
    options = []
    for cutoff in sorted(set(scores)):
        metrics = binary_metrics(targets, [int(score >= cutoff) for score in scores])
        options.append((metrics["f1"], metrics["recall"] or 0.0, cutoff, metrics))
    best = max(options, key=lambda option: option[:3])
    return best[3], best[2]


def choose_model(train_set, validation_set):
    """Return the best (metrics, l2, cutoff, values) on the validation set."""
    best = None
    for l2 in L2_VALUES:
        values = fit(train_set["vectors"], train_set["targets"], l2)
        scores = [score_vector(values, vector) for vector in validation_set["vectors"]]
        metrics, cutoff = best_cutoff(scores, validation_set["targets"])
        key = (metrics["f1"], metrics["recall"] or 0.0, l2, cutoff)
        if best is None or key > best[0]:
            best = (key, metrics, l2, cutoff, values)
    return best[1:]


def bootstrap_f1(group_numbers, targets, first, second):
    """Return 95% intervals for F1 of first, F1 of second, and first - second.

    Whole groups of similar messages are sampled together.
    """
    counts = defaultdict(lambda: [0] * 6)
    for group, target, a, b in zip(group_numbers, targets, first, second, strict=True):
        row = counts[group]
        for offset, prediction in ((0, a), (3, b)):
            row[offset] += target == 1 and prediction == 1
            row[offset + 1] += target == 0 and prediction == 1
            row[offset + 2] += target == 1 and prediction == 0
    rows = [counts[group] for group in sorted(counts)]
    generator = random.Random(0)
    samples = []
    for _ in range(BOOTSTRAP_ROUNDS):
        totals = [sum(column) for column in zip(*generator.choices(rows, k=len(rows)))]
        a, b = f1_from(*totals[:3]), f1_from(*totals[3:])
        samples.append((a, b, a - b))

    def interval(values):
        values = sorted(values)
        return [values[int(len(values) * 0.025)], values[int(len(values) * 0.975) - 1]]

    return [interval(column) for column in zip(*samples)]


# --- Features ----------------------------------------------------------------


def rules_version(root):
    return read_json(root / "web" / "config.json")["rules_version"]


def extract_features(root, messages):
    """Run the website's rule engine: {id: {"fired", "net", "level"}}."""
    results = run_engine(root, rules_version(root), messages)
    return {
        message_id: {
            "fired": {finding["rule_id"] for finding in result["findings"]},
            "net": result["score"]["net"],
            "level": result["level"],
        }
        for message_id, result in results.items()
    }


def make_set(messages, features, rule_ids):
    found = [features[message["id"]] for message in messages]
    return {
        "vectors": [tuple(int(rule in f["fired"]) for rule in rule_ids) for f in found],
        "targets": [int(message["label"] == "smishing") for message in messages],
        "net": [f["net"] for f in found],
        # An Uncertain result is not a scam prediction, as in evaluate.py.
        "rules": [int(f["level"] in ("Medium", "High")) for f in found],
        "uncertain": sum(f["level"] == "Uncertain" for f in found),
    }


def model_path(root):
    return root / "models" / f"model_{MODEL_VERSION}.json"


def test_path(root):
    return root / "models" / f"test_{MODEL_VERSION}.json"


def load_splits(rows):
    messages, counts = prepare(rows)
    usable = [message for message in messages if message["label"] != "spam"]
    spam = [message for message in messages if message["label"] == "spam"]
    return split_groups(group_similar(usable)), spam, counts


def fingerprints(root, ruleset):
    hashes = input_hashes(root, ruleset, [])
    return {key: hashes[key] for key in ("rules_sha256", "engine_sha256")}


# --- Train and test ----------------------------------------------------------


def train(root, rows, extract=extract_features):
    if test_path(root).exists():
        raise DataError(
            "This version has already been tested, so it cannot be trained again. Use a "
            "new version and a new test set."
        )
    version = rules_version(root)
    ruleset = load_ruleset(root, version)
    rule_ids = [rule["id"] for rule in ruleset["rules"]]
    splits, _, counts = load_splits(rows)

    # The test split is not analyzed here.
    sets = {}
    for name in ("train", "validation"):
        messages = [message for group in splits[name] for message in group]
        sets[name] = make_set(messages, extract(root, messages), rule_ids)
    metrics, l2, cutoff, values = choose_model(sets["train"], sets["validation"])
    validation = sets["validation"]
    rules = binary_metrics(validation["targets"], validation["rules"])
    tuned, rule_cutoff = best_cutoff(validation["net"], validation["targets"])

    split_counts = {}
    for name, groups in splits.items():
        labels = [message["label"] for group in groups for message in group]
        split_counts[name] = {
            "groups": len(groups),
            "scam": labels.count("smishing"),
            "legit": labels.count("ham"),
        }
    model = {
        "model_version": MODEL_VERSION,
        "type": "logistic regression",
        "rules_version": version,
        **fingerprints(root, ruleset),
        "dataset": {**DATASET, "counts": counts},
        "split_counts": split_counts,
        "l2": l2,
        "bias": values[0],
        "weights": dict(zip(rule_ids, values[1:], strict=True)),
        "training_matches": {
            rule: sum(vector[i] for vector in sets["train"]["vectors"])
            for i, rule in enumerate(rule_ids)
        },
        "cutoff": cutoff,
        "rule_score_cutoff": rule_cutoff,
        "validation": {
            "current_rules": {**rules, "uncertain": validation["uncertain"]},
            "tuned_rule_score": tuned,
            "model": metrics,
        },
        "passed_validation": metrics["f1"] > rules["f1"],
    }
    write_json(model_path(root), model)
    write_report(root, model)
    return model


def test(root, rows, extract=extract_features):
    path = test_path(root)
    if path.exists():
        raise DataError(f"models/{path.name} already exists. Test results are never replaced.")
    if not model_path(root).exists():
        raise DataError("Train the model first.")
    model = read_json(model_path(root))
    ruleset = load_ruleset(root, model["rules_version"])
    for key, value in fingerprints(root, ruleset).items():
        if model[key] != value:
            raise DataError("The rules or engine changed after training. Train the model again.")
    splits, spam, counts = load_splits(rows)
    if counts != model["dataset"]["counts"]:
        raise DataError("The dataset changed after training.")

    rule_ids = list(model["weights"])
    values = [model["bias"], *model["weights"].values()]

    def predict(data):
        return {
            "current_rules": data["rules"],
            "tuned_rule_score": [int(n >= model["rule_score_cutoff"]) for n in data["net"]],
            "model": [
                int(score_vector(values, vector) >= model["cutoff"])
                for vector in data["vectors"]
            ],
        }

    messages = [message for group in splits["test"] for message in group]
    group_numbers = [i for i, group in enumerate(splits["test"]) for _ in group]
    data = make_set(messages, extract(root, messages), rule_ids)
    predictions = predict(data)
    results = {
        name: binary_metrics(data["targets"], values_)
        for name, values_ in predictions.items()
    }
    results["current_rules"]["uncertain"] = data["uncertain"]
    intervals = bootstrap_f1(
        group_numbers, data["targets"], predictions["model"], predictions["current_rules"]
    )
    spam_data = make_set(spam, extract(root, spam), rule_ids) if spam else None
    result = {
        "model_version": MODEL_VERSION,
        "model_sha256": hashlib.sha256(
            model_path(root).read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "test": results,
        "f1_95_percent_intervals": dict(
            zip(("model", "current_rules", "model_minus_current_rules"), intervals)
        ),
        "spam_marked_as_scam": {
            name: {"marked": sum(values_), "total": len(values_)}
            for name, values_ in (predict(spam_data).items() if spam_data else ())
        },
    }
    write_json(path, result)
    write_report(root, model, result)
    return result


# --- Report ------------------------------------------------------------------

SYSTEMS = {
    "current_rules": "Current rules",
    "tuned_rule_score": "Rule score with a tuned cutoff",
    "model": "Learned model",
}


def metrics_rows(results):
    names = ("precision", "recall", "f1", "false_alarm_rate", "accuracy")
    return [
        [
            label,
            *(number(results[key][name]) for name in names),
            *(results[key][name] for name in ("tp", "fp", "fn", "tn")),
        ]
        for key, label in SYSTEMS.items()
    ]


def write_report(root, model, result=None):
    data = model["dataset"]
    counts = data["counts"]
    headers = [
        "System", "Precision", "Recall", "F1", "False alarm rate", "Accuracy",
        "TP", "FP", "FN", "TN",
    ]
    decision = (
        "The learned model had a higher validation F1 than the current rules. **This is "
        "not enough to use it on the website.** Its weights must make linguistic sense, and "
        "it must be checked on new, real messages."
        if model["passed_validation"]
        else "The learned model did not have a higher validation F1 than the current rules, "
        "so it must not be used on the website."
    )
    parts = [
        f"# Learned model {model['model_version']}",
        "This file was created by `analysis/train_model.py`. Do not edit it by hand. It "
        "has no message text.",
        "## Data",
        f"{data['name']}. Creator: {data['creator']}. {data['source']}. DOI: {data['doi']}. "
        f"License: {data['license']}.",
        f"The dataset has {counts['original']} messages. Messages that differ only in "
        "numbers, punctuation, or capital letters were counted as one, which left "
        f"{counts['different_texts']} different texts. "
        f"{counts['removed_for_different_labels']} of them had more than one label and were "
        f"removed. This left {counts['ham']} ham, {counts['smishing']} smishing, and "
        f"{counts['spam']} spam messages. Smishing counts as scam and ham as legit. Spam "
        "was not used for training.",
        "Messages that share six words in a row were kept in the same split.",
        table(
            ["Split", "Groups", "Scam", "Legit"],
            [[name, *values.values()] for name, values in model["split_counts"].items()],
        ),
        "## Model",
        f"Logistic regression on {len(model['weights'])} linguistic features from rules "
        f"{model['rules_version']}. Each feature is 1 if its rule matched and 0 if it did "
        f"not. The regularization value was {model['l2']:g}.",
        "## Validation results",
        "These results were used to choose the settings and cutoffs, so they may look "
        "better than results on new messages.",
        table(headers, metrics_rows(model["validation"])),
        f"Decision: {decision}",
    ]
    if result:
        parts += [
            "## Test results",
            "The test split was not used for training or for choosing settings. These "
            "results are saved only once.",
            table(headers, metrics_rows(result["test"])),
            "## 95% intervals for test F1",
            table(
                ["Value", "Low", "High"],
                [
                    [name.replace("_", " "), f"{low:.3f}", f"{high:.3f}"]
                    for name, (low, high) in result["f1_95_percent_intervals"].items()
                ],
            ),
            f"These intervals come from {BOOTSTRAP_ROUNDS} bootstrap samples. Similar "
            "messages were sampled together.",
        ]
        if result["spam_marked_as_scam"]:
            parts += [
                "## Advertising spam",
                "Advertising spam is not always a scam, so there is no correct answer here. "
                "This table only shows how many spam messages each system marked as a scam.",
                table(
                    ["System", "Marked as scam", "Total"],
                    [
                        [SYSTEMS[name], values["marked"], values["total"]]
                        for name, values in result["spam_marked_as_scam"].items()
                    ],
                ),
            ]
    weights = sorted(model["weights"].items(), key=lambda item: -item[1])
    parts += [
        "## What the model learned",
        "A positive weight moves the result toward scam, and a negative weight moves it "
        "toward legit. A weight shows a pattern in this dataset together with the other "
        "features. It does not show that a feature causes a message to be a scam. Weights "
        "for features with few matches are less reliable.",
        table(
            ["Feature", "Weight", "Matches in the training set"],
            [
                [inline_code(rule), f"{weight:+.3f}", model["training_matches"][rule]]
                for rule, weight in weights
            ],
        ),
        "## Limitations",
        "- The dataset was published in 2022, and many of its messages may be older. Newer "
        "scams may be different.\n"
        "- The sources of the scam and legit messages may be different. Few legit messages "
        "seem to be official notices, so the model may confuse a formal style with a scam. "
        "Test it on new, real notices from banks, delivery companies, and other services.\n"
        "- The dataset has many more legit messages than scam messages. This may not match "
        "real life, so the model's score is not the real chance that a message is a scam. "
        "Do not rely on accuracy alone.\n"
        "- Most scam messages in the dataset have a phone number. The model does not use "
        "that directly, but a number can help a rule find a command.\n"
        "- The grouping method can miss similar messages that do not share six words in a "
        "row.\n"
        "- The rules are a draft. Annotator B has not checked the features or the "
        "explanations.",
    ]
    write_text(
        root / "models" / f"report_{MODEL_VERSION}.md", "\n\n".join(parts) + "\n"
    )


# --- Command line ------------------------------------------------------------


def main(argv=None):
    parser = argparse.ArgumentParser(description="Train or test the learned model.")
    parser.add_argument("command", choices=("train", "test"))
    parser.add_argument("dataset", help="official dataset ZIP file, outside the repository")
    args = parser.parse_args(argv)
    try:
        rows = read_dataset(args.dataset)
        if args.command == "train":
            model = train(ROOT, rows)
            results = model["validation"]
            print(f"Validation set. Higher F1 than the current rules: {model['passed_validation']}")
        else:
            results = test(ROOT, rows)["test"]
            print("Test set")
    except DataError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    for row in metrics_rows(results):
        print(f"{row[0]}: precision {row[1]}, recall {row[2]}, F1 {row[3]}, false alarms {row[4]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
