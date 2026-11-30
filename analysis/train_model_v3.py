"""Train model v3 with newer scam messages, and test it once.

    python analysis/train_model_v3.py train "PATH/Dataset_5971.zip" "PATH/final_dataset_output.csv"
    python analysis/train_model_v3.py test "PATH/Dataset_5971.zip" "PATH/final_dataset_output.csv"

v3 was designed after the v1 and v2 validation results were seen. These choices
were made before any v3 results were seen:
- The first dataset has the same splits as in v1 and v2.
- The new data has English scam messages of the types in TYPES. A new message is
  removed if it is the same as, or shares six words in a row with, any message in
  the first dataset.
- Similar new messages form one group, and only one message from each group is
  used. Each type is split into 60% train, 20% validation, and 20% test.
- As in v2, weights start from the rules. Features with fewer than 20 training
  matches keep their rule weights, and no weight can have the wrong sign.
- Only settings that pass all seven linguistic checks and have at most 2% false
  alarms on the validation set can be chosen. The tuned rule score has the same
  2% limit. The choice uses F1 and the same tie rules as v1.
- v3 is tested only if its validation F1 is higher than both the current rules
  and the tuned rule score. The test results are saved once.

There is no new data for official legit messages, so v3 is experimental. This
script never saves or prints message text. Keep both datasets outside the
repository.
"""

import argparse
import csv
import hashlib
import html
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

import train_model as tm
from common import ROOT, DataError, load_ruleset, read_json, write_json, write_text
from evaluate import inline_code, number, table

NAME = "v3"
NEW_DATA = {
    "name": "Fishing for Smishing dataset (IMC 2025)",
    "creator": "Sharad Agarwal, Antonis Papasavva, Guillermo Suarez-Tangil, Marie Vasek",
    "source": "https://github.com/reportsmishing/Smishing-Dataset-IMC25",
    "commit": "a6175560b57387199871e51fbef6bc523d2516b4",
    "doi": "10.1145/3730567.3764431",
    "license": "CC BY 4.0",
    "csv_sha256": "1bbd1e9e82c3ea023112207b80da268a5c4a07d2353c2b0898360ab037fa9a64",
}
TYPES = ("banking", "delivery", "government", "telecom", "hey mum/dad", "wrong number")
MAX_FALSE_ALARMS = 0.02


# --- Data --------------------------------------------------------------------


def read_new_data(path):
    """Return [(record number, type, text)]. Record 1 is the first row after the header."""
    path = Path(path).resolve()
    if path.is_relative_to(ROOT.resolve()):
        raise DataError("Keep the dataset outside this repository.")
    if not path.is_file():
        raise DataError("The new dataset was not found.")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != NEW_DATA["csv_sha256"]:
        raise DataError("The new dataset is not the expected file. Its hash is different.")
    rows = csv.DictReader(io.StringIO(content.decode("utf-8-sig"), newline=""))
    return [
        (record, row["scam_type"].strip(), row["text"])
        for record, row in enumerate(rows, start=1)
        if row["language"].strip() == "English" and row["scam_type"].strip() in TYPES
    ]


def phrases(key):
    words = key.split()
    size = tm.SHARED_WORDS
    return {tuple(words[i : i + size]) for i in range(len(words) - size + 1)}


def key_hash(message):
    return hashlib.sha256(message["key"].encode("utf-8")).hexdigest()


def prepare_new(rows, first_rows):
    """Return (messages in each split, counts). Each group of similar messages has one."""
    first_keys = {tm.normalized(html.unescape(text)) for _, text in first_rows}
    first_phrases = set().union(*(phrases(key) for key in first_keys))
    by_key = {}
    overlap = 0
    for record, scam_type, text in sorted(rows):
        text = html.unescape(text)
        key = tm.normalized(text)
        if not key:
            continue
        if key in first_keys or phrases(key) & first_phrases:
            overlap += 1
            continue
        message = by_key.setdefault(
            key,
            {
                "id": f"N{record:05d}",
                "text": text,
                "key": key,
                "label": "smishing",
                "type": scam_type,
                "records": [],
            },
        )
        message["records"].append(record)

    by_type = defaultdict(list)
    for group in tm.group_similar(list(by_key.values())):
        chosen = min(group, key=key_hash)
        records = sorted(record for message in group for record in message["records"])
        by_type[chosen["type"]].append({**chosen, "records": records})
    splits = {name: [] for name in tm.SPLITS}
    for messages in by_type.values():
        messages.sort(key=key_hash)
        first, second = round(len(messages) * 0.6), round(len(messages) * 0.8)
        splits["train"] += messages[:first]
        splits["validation"] += messages[first:second]
        splits["test"] += messages[second:]
    counts = {
        "english_messages_of_chosen_types": len(rows),
        "removed_for_overlap_with_first_dataset": overlap,
        "different_texts": len(by_key),
        "groups_of_similar_messages": sum(map(len, splits.values())),
        "by_type": {
            scam_type: {
                name: sum(message["type"] == scam_type for message in messages)
                for name, messages in splits.items()
            }
            for scam_type in TYPES
        },
    }
    return splits, counts


def load_all(first_rows, new_rows):
    first, _, first_counts = tm.load_splits(first_rows)
    new, new_counts = prepare_new(new_rows, first_rows)
    messages = {
        name: [message for group in first[name] for message in group] + new[name]
        for name in tm.SPLITS
    }
    # Similar messages have the same group number, for the bootstrap.
    groups = {
        name: [i for i, group in enumerate(first[name]) for _ in group]
        + [len(first[name]) + i for i in range(len(new[name]))]
        for name in tm.SPLITS
    }
    return messages, groups, new, {"first": first_counts, "new": new_counts}


# --- Model -------------------------------------------------------------------


def fit_v3(vectors, targets, rule_weights, l2):
    """Solve the same problem as fit_v2, but quickly when many features can change.

    Weights with the wrong sign are set to 0. A weight leaves 0 only if moving it in
    the allowed direction makes the loss smaller. When nothing changes, the answer is
    the exact minimum, because the problem is convex.
    """
    sums = [(sum(w * x for w, x in zip(rule_weights, v, strict=True)),) for v in vectors]
    scale = tm.fit(sums, targets, 1e-6)[1]
    if scale <= 0:
        raise DataError("The rule scores do not point toward scam in the training set.")
    centers = [scale * weight for weight in rule_weights]
    matches = [sum(column) for column in zip(*vectors)]
    learned = [
        i for i, w in enumerate(rule_weights) if w != 0 and matches[i] >= tm.MIN_MATCHES
    ]
    offsets = [
        sum(c * x for i, (c, x) in enumerate(zip(centers, vector)) if i not in learned)
        for vector in vectors
    ]
    zeros, seen = set(), set()
    while frozenset(zeros) not in seen:
        seen.add(frozenset(zeros))
        free = [i for i in learned if i not in zeros]
        bias, *weights = tm.fit(
            [tuple(vector[i] for i in free) for vector in vectors],
            targets,
            l2,
            offsets,
            [centers[i] for i in free],
        )
        wrong = [i for i, weight in zip(free, weights) if weight * rule_weights[i] < 0]
        if wrong:
            zeros.update(wrong)
            continue
        values = [bias, *centers]
        for i in zeros:
            values[i + 1] = 0.0
        for i, weight in zip(free, weights):
            values[i + 1] = weight
        errors = [
            tm.sigmoid(tm.score_vector(values, vector)) - target
            for vector, target in zip(vectors, targets)
        ]
        release = []
        for i in zeros:
            gradient = sum(e * vector[i] for e, vector in zip(errors, vectors))
            gradient -= l2 * centers[i]
            slope = gradient if rule_weights[i] > 0 else -gradient
            if slope < -1e-6:
                release.append((slope, i))
        if not release:
            return values, {"scale": scale, "centers": centers, "learned": learned}
        zeros.remove(min(release)[1])
    raise DataError("Training did not settle.")


def allowed_cutoffs(scores, targets):
    """Return [(metrics, cutoff)] for cutoffs within the false alarm limit."""
    results = []
    # The last cutoff is above every score, so it marks nothing as a scam.
    for cutoff in [*sorted(set(scores)), max(scores) + 1]:
        metrics = tm.binary_metrics(targets, [int(score >= cutoff) for score in scores])
        if (metrics["false_alarm_rate"] or 0.0) <= MAX_FALSE_ALARMS:
            results.append((metrics, cutoff))
    return results


def choose(train_set, validation_set, rule_ids, rule_weights, checks):
    best = None
    for l2 in tm.V2_L2_VALUES:
        values, details = fit_v3(
            train_set["vectors"], train_set["targets"], rule_weights, l2
        )
        scores = [tm.score_vector(values, vector) for vector in validation_set["vectors"]]
        for metrics, cutoff in allowed_cutoffs(scores, validation_set["targets"]):
            if not tm.passes_checks(values, cutoff, rule_ids, checks):
                continue
            key = (metrics["f1"], metrics["recall"] or 0.0, l2, cutoff)
            if best is None or key > best[0]:
                best = (key, metrics, l2, cutoff, values, details)
    if best is None:
        raise DataError(
            "No v3 setting passed every check and the false alarm limit, so nothing was saved."
        )
    return best[1:]


# --- Train and test ----------------------------------------------------------


def train(root, first_rows, new_rows, extract=tm.extract_features, checks=tm.LINGUISTIC_CHECKS):
    if tm.test_path(root, NAME).exists():
        raise DataError("v3 has already been tested, so it cannot be trained again.")
    version = tm.rules_version(root)
    ruleset = load_ruleset(root, version)
    rule_ids = [rule["id"] for rule in ruleset["rules"]]
    messages, _, new, counts = load_all(first_rows, new_rows)
    # The test split is not analyzed here.
    sets = {
        split: tm.make_set(messages[split], extract(root, messages[split]), rule_ids)
        for split in ("train", "validation")
    }
    metrics, l2, cutoff, values, details = choose(
        sets["train"],
        sets["validation"],
        rule_ids,
        [rule["weight"] for rule in ruleset["rules"]],
        checks,
    )
    validation = sets["validation"]
    rules = tm.binary_metrics(validation["targets"], validation["rules"])
    tuned, rule_cutoff = max(
        allowed_cutoffs(validation["net"], validation["targets"]),
        key=lambda option: (option[0]["f1"], option[0]["recall"] or 0.0, option[1]),
    )
    model = {
        "model_version": NAME,
        "type": "logistic regression",
        "status": "experimental",
        "rules_version": version,
        **tm.fingerprints(root, ruleset),
        "datasets": [tm.DATASET, NEW_DATA],
        "counts": counts,
        "split_counts": {
            split: {
                "scam": sum(m["label"] == "smishing" for m in items),
                "legit": sum(m["label"] == "ham" for m in items),
            }
            for split, items in messages.items()
        },
        "l2": l2,
        "scale": details["scale"],
        "bias": values[0],
        "weights": dict(zip(rule_ids, values[1:], strict=True)),
        "starting_weights": dict(zip(rule_ids, details["centers"], strict=True)),
        "learned_features": [rule_ids[i] for i in details["learned"]],
        "training_matches": {
            rule: sum(vector[i] for vector in sets["train"]["vectors"])
            for i, rule in enumerate(rule_ids)
        },
        "cutoff": cutoff,
        "rule_score_cutoff": rule_cutoff,
        "linguistic_checks_passed": len(checks),
        "validation": {"current_rules": rules, "tuned_rule_score": tuned, "model": metrics},
        "passed_validation": metrics["f1"] > max(rules["f1"], tuned["f1"]),
    }
    write_json(tm.model_path(root, NAME), model)
    write_report(root, model)
    records = {
        split: sorted(record for message in items for record in message["records"])
        for split, items in new.items()
    }
    return model, records


def test(root, first_rows, new_rows, extract=tm.extract_features):
    path = tm.test_path(root, NAME)
    if path.exists():
        raise DataError(f"models/{path.name} already exists. Test results are never replaced.")
    if not tm.model_path(root, NAME).exists():
        raise DataError("Train the model first.")
    model = read_json(tm.model_path(root, NAME))
    if not model["passed_validation"]:
        raise DataError("v3 did not pass validation, so the test split must not be used.")
    ruleset = load_ruleset(root, model["rules_version"])
    if any(model[k] != v for k, v in tm.fingerprints(root, ruleset).items()):
        raise DataError("The rules or engine changed after training. Train the model again.")
    messages, groups, _, counts = load_all(first_rows, new_rows)
    if counts != model["counts"]:
        raise DataError("The data changed after training.")

    items = messages["test"]
    data = tm.make_set(items, extract(root, items), list(model["weights"]))
    values = [model["bias"], *model["weights"].values()]
    predictions = {
        "current_rules": data["rules"],
        "tuned_rule_score": [int(n >= model["rule_score_cutoff"]) for n in data["net"]],
        "model": [
            int(tm.score_vector(values, vector) >= model["cutoff"])
            for vector in data["vectors"]
        ],
    }
    found = {}
    for kind in ("first dataset", *TYPES):
        rows = [
            i
            for i, message in enumerate(items)
            if message["label"] == "smishing" and message.get("type", "first dataset") == kind
        ]
        found[kind] = {
            "total": len(rows),
            **{name: sum(marks[i] for i in rows) for name, marks in predictions.items()},
        }
    intervals = tm.bootstrap_f1(
        groups["test"], data["targets"], predictions["model"], predictions["tuned_rule_score"]
    )
    result = {
        "model_version": NAME,
        "model_sha256": hashlib.sha256(
            tm.model_path(root, NAME).read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "test": {
            name: tm.binary_metrics(data["targets"], marks)
            for name, marks in predictions.items()
        },
        "scams_found": found,
        "f1_95_percent_intervals": dict(
            zip(("model", "tuned_rule_score", "model_minus_tuned_rule_score"), intervals)
        ),
    }
    write_json(path, result)
    write_report(root, model, result)
    return result


# --- Report ------------------------------------------------------------------


def write_report(root, model, result=None):
    headers = [
        "System", "Precision", "Recall", "F1", "False alarm rate", "Accuracy",
        "TP", "FP", "FN", "TN",
    ]
    new = model["counts"]["new"]
    parts = [
        "# Learned model v3 (experimental)",
        "This file was created by `analysis/train_model_v3.py`. Do not edit it by hand. It "
        "has no message text.",
        "## Data",
        "\n".join(
            f"- {d['name']}. {d['creator']}. {d['source']}. DOI: {d['doi']}. "
            f"License: {d['license']}."
            for d in model["datasets"]
        ),
        f"The new data had {new['english_messages_of_chosen_types']} English messages of the "
        f"chosen types. {new['removed_for_overlap_with_first_dataset']} were removed because "
        "they were the same as, or similar to, messages in the first dataset. The rest had "
        f"{new['different_texts']} different texts in {new['groups_of_similar_messages']} "
        "groups of similar messages. One message from each group was used. **All legit "
        "messages come from the first dataset.**",
        table(
            ["Split", "Scam", "Legit"],
            [[name, *values.values()] for name, values in model["split_counts"].items()],
        ),
        table(
            ["New scam type", *tm.SPLITS],
            [[kind, *values.values()] for kind, values in new["by_type"].items()],
        ),
        "## Validation results",
        "These results were used to choose the settings and cutoffs. The same legit "
        "messages were also used to choose v1 and v2, so these results may look better than "
        "results on new messages. The model and the tuned rule score could have at most "
        f"{MAX_FALSE_ALARMS:.0%} false alarms. The chosen setting passed all "
        f"{model['linguistic_checks_passed']} linguistic checks. These checks were also used "
        "to choose it, so passing them is not independent evidence.",
        table(headers, tm.metrics_rows(model["validation"])),
        "Decision: v3 "
        + ("passed" if model["passed_validation"] else "did not pass")
        + " the validation condition. Its F1 had to be higher than both rule systems. "
        "**Passing does not show that it is ready for real use.**",
    ]
    if result:
        parts += [
            "## Test results",
            "The test split was not used for training or for choosing settings. These "
            "results are saved only once.",
            table(headers, tm.metrics_rows(result["test"])),
            "Scam messages found in each group:",
            table(
                ["Scam messages", "Total", *tm.SYSTEMS.values()],
                [
                    [kind, values["total"], *(values[name] for name in tm.SYSTEMS)]
                    for kind, values in result["scams_found"].items()
                ],
            ),
            "95% intervals for test F1:",
            table(
                ["Value", "Low", "High"],
                [
                    [name.replace("_", " "), number(low), number(high)]
                    for name, (low, high) in result["f1_95_percent_intervals"].items()
                ],
            ),
        ]
    parts += [
        "## What the model learned",
        f"{len(model['learned_features'])} features had at least {tm.MIN_MATCHES} training "
        "matches and could change. The others kept their rule weights. Positive weights "
        "move the result toward scam, and negative weights move it toward legit. A weight "
        "of 0 has no effect.",
        table(
            ["Feature", "Starting weight", "Final weight", "Training matches"],
            [
                [
                    inline_code(rule),
                    f"{model['starting_weights'][rule]:+.3f}",
                    f"{weight:+.3f}",
                    model["training_matches"][rule],
                ]
                for rule, weight in sorted(model["weights"].items(), key=lambda x: -x[1])
            ],
        ),
        "## Limitations",
        "- **The scam and legit messages come from different places.** Most scam messages "
        "are newer user reports, but the legit messages are older, and few seem to be "
        "official notices. The model may learn this difference instead of scam language, "
        "and these results cannot show how often it wrongly warns about real notices. Check "
        "it on new, real notices before using it for real decisions.\n"
        "- The numbers of scam and legit messages do not match real life, so the score is "
        "not the real chance that a message is a scam.\n"
        "- The grouping method can miss similar messages. The scam types come from the "
        "dataset and were not checked by the team.\n"
        "- The rules are a draft. A reported that B and C had no objections, but no reasons "
        "were recorded.",
    ]
    write_text(root / "models" / f"report_{NAME}.md", "\n\n".join(parts) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Train or test model v3.")
    parser.add_argument("command", choices=("train", "test"))
    parser.add_argument("first", help="Dataset_5971.zip, outside the repository")
    parser.add_argument("new", help="final_dataset_output.csv, outside the repository")
    args = parser.parse_args(argv)
    try:
        first_rows, new_rows = tm.read_dataset(args.first), read_new_data(args.new)
        if args.command == "train":
            model, records = train(ROOT, first_rows, new_rows)
            # Record numbers only. C's test messages can be compared with this file.
            path = Path(args.new).resolve().parent / "v3_record_splits.json"
            path.write_text(json.dumps(records), encoding="utf-8")
            results = model["validation"]
            print(f"Validation set. Passed the condition: {model['passed_validation']}")
        else:
            results = test(ROOT, first_rows, new_rows)["test"]
            print("Test set")
    except DataError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    for row in tm.metrics_rows(results):
        print(f"{row[0]}: precision {row[1]}, recall {row[2]}, F1 {row[3]}, false alarms {row[4]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
