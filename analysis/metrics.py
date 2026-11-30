"""Calculate evaluation metrics. These functions do not read or write files."""

from itertools import combinations

PREDICTIONS = ("scam", "legit", "uncertain")
LEVEL_TO_PREDICTION = {
    "Low": "legit",
    "Medium": "scam",
    "High": "scam",
    "Uncertain": "uncertain",
}


def ratio(numerator, denominator):
    """Keep the counts with the value. The value is None if it is undefined."""
    return {
        "value": numerator / denominator if denominator else None,
        "numerator": numerator,
        "denominator": denominator,
    }


def classification(gold, predicted):
    """Compare {id: gold label} with {id: prediction}.

    Uncertain stays in its own column. It counts as wrong for accuracy and as a
    miss for recall. It does not count as a scam prediction for precision.
    """
    if gold.keys() != predicted.keys():
        raise ValueError("Gold labels and predictions must have the same ids.")
    matrix = {label: dict.fromkeys(PREDICTIONS, 0) for label in ("scam", "legit")}
    for message_id, label in gold.items():
        matrix[label][predicted[message_id]] += 1

    total = len(gold)
    true_scam = matrix["scam"]["scam"]
    uncertain = matrix["scam"]["uncertain"] + matrix["legit"]["uncertain"]
    return {
        "confusion_matrix": matrix,
        "accuracy": ratio(true_scam + matrix["legit"]["legit"], total),
        "precision": ratio(true_scam, true_scam + matrix["legit"]["scam"]),
        "recall": ratio(true_scam, sum(matrix["scam"].values())),
        "uncertain_rate": ratio(uncertain, total),
    }


def by_subtype(messages, predicted):
    """Count correct, wrong, and uncertain results for each gold label and subtype."""
    groups = {}
    for row in messages:
        key = (row["gold_label"], row["subtype"])
        counts = groups.setdefault(key, {"total": 0, "correct": 0, "wrong": 0, "uncertain": 0})
        prediction = predicted[row["id"]]
        counts["total"] += 1
        if prediction == "uncertain":
            counts["uncertain"] += 1
        elif prediction == row["gold_label"]:
            counts["correct"] += 1
        else:
            counts["wrong"] += 1
    return [
        {"gold_label": gold, "subtype": subtype, **counts}
        for (gold, subtype), counts in sorted(groups.items())
    ]


def cohen_kappa(first, second):
    """Return Cohen's kappa for two lists of labels.

    kappa = (observed - expected) / (1 - expected)

    Both parts are multiplied by n * n, so the calculation uses whole numbers
    until the final division. Kappa is undefined (None) when expected agreement
    is 1, such as when both raters give every message the same label.
    """
    if len(first) != len(second):
        raise ValueError("Both raters must label the same number of messages.")
    n = len(first)
    agreed = sum(a == b for a, b in zip(first, second))
    expected = sum(first.count(value) * second.count(value) for value in set(first))
    if n * n == expected:
        return None
    return (n * agreed - expected) / (n * n - expected)


def pair_counts(first, second):
    """Count each pair of labels. "01" means the first rater gave 0 and the second gave 1."""
    counts = dict.fromkeys(("00", "01", "10", "11"), 0)
    for a, b in zip(first, second, strict=True):
        counts[f"{a}{b}"] += 1
    return counts


def _mean(values):
    return sum(values) / len(values) if values else None


def agreement(humans, systems, ids, labels):
    """Compare raters in pairs, separately for each label.

    humans and systems have the form {name: {id: {label: 0 or 1}}}. Labels are
    not combined by majority vote, which would hide disagreement between people.
    Groups: "human" (each human pair) and one group per system (each human with
    that system). Each group mean leaves out undefined kappa values and says how
    many pairs it includes.
    """
    raters = {**humans, **systems}
    groups = {"human": list(combinations(humans, 2))}
    for system in systems:
        groups[system] = [(human, system) for human in humans]

    result = {}
    for label in labels:
        values = {
            name: [ratings[message_id][label] for message_id in ids]
            for name, ratings in raters.items()
        }
        label_groups = {}
        for group, pairs in groups.items():
            details = {}
            for first, second in pairs:
                matching = sum(a == b for a, b in zip(values[first], values[second]))
                details[f"{first}-{second}"] = {
                    "counts": pair_counts(values[first], values[second]),
                    "kappa": cohen_kappa(values[first], values[second]),
                    "agreement": ratio(matching, len(ids))["value"],
                }
            kappas = [d["kappa"] for d in details.values() if d["kappa"] is not None]
            label_groups[group] = {
                "pairs": details,
                "mean_kappa": _mean(kappas),
                "defined_pairs": len(kappas),
                "mean_agreement": _mean(
                    [d["agreement"] for d in details.values() if d["agreement"] is not None]
                ),
            }
        result[label] = {
            "positives": {name: sum(ratings) for name, ratings in values.items()},
            "groups": label_groups,
        }
    return result


def compare_predictions(gold, before, after):
    """List the messages that became correct or stopped being correct."""
    if not gold.keys() == before.keys() == after.keys():
        raise ValueError("Both versions must cover the same messages.")
    return {
        "fixed": [i for i in gold if before[i] != gold[i] and after[i] == gold[i]],
        "newly_incorrect": [i for i in gold if before[i] == gold[i] and after[i] != gold[i]],
    }
