"""Metrics used everywhere, so every number is computed the same way.

macro F1     — F1 per class, then the plain average: every class counts equally,
               which matters because emergencies are only ~12% of the data.
weighted F1  — the same average weighted by class size, reported for contrast.
accuracy     — reported, never used alone.
emergency recall — share of real emergencies the model called emergency.
95% CI       — percentile bootstrap over the evaluation set (1 000 resamples).
"""
import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support


def present(y_true, labels):
    """Macro averages run over the classes that occur in this evaluation set:
    our own complaints contain six doctors, so the five others must not enter
    the average as zeros."""
    seen = set(np.asarray(y_true))
    return [l for l in labels if l in seen]


def summary(y_true, y_pred, labels):
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    p, r, f, s = precision_recall_fscore_support(y_true, y_pred, labels=labels, zero_division=0)
    on = [i for i, l in enumerate(labels) if l in set(present(y_true, labels))]
    out = {
        "n": int(len(y_true)),
        "classes_in_set": int(len(on)),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_precision": float(p[on].mean()), "macro_recall": float(r[on].mean()),
        "macro_f1": float(f[on].mean()),
        "weighted_f1": float(f1_score(y_true, y_pred, labels=labels, average="weighted", zero_division=0)),
        "per_class": {lab: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]),
                            "support": int(s[i])} for i, lab in enumerate(labels)},
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
        "labels": list(labels),
    }
    if "emergency" in labels:
        out["emergency_recall"] = out["per_class"]["emergency"]["recall"]
    return out


def bootstrap_ci(y_true, y_pred, labels, n=1000, seed=42):
    """95% percentile interval for macro F1."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    labels = present(y_true, labels)
    rng = np.random.default_rng(seed)
    scores = []
    for _ in range(n):
        idx = rng.integers(0, len(y_true), len(y_true))
        scores.append(f1_score(y_true[idx], y_pred[idx], labels=labels, average="macro", zero_division=0))
    return [float(np.percentile(scores, 2.5)), float(np.percentile(scores, 97.5))]
