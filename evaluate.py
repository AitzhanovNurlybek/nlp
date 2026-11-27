"""Evaluate every trained model on the held-out splits and write all evidence.

    python evaluate.py

Reads checkpoints/<run>/ (from train.py) and data/processed/complaints.csv.
Writes to results/:
    metrics.json              every metric, every model, every evaluation set
    results_table.md          baseline vs proposed, same splits (the slide table)
    curves_<task>.png         transformer train/val loss and val macro F1 per epoch
    learning_curve_<task>.png baseline train vs val macro F1 by training-set size
    confusion_<task>_<model>.png
    error_analysis.md         correct and incorrect examples, most confused pairs

The test splits are read here and only here, once models and
hyperparameters are fixed.
"""
import json
import sys
import time
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src import baseline, transformer  # noqa: E402
from src.data import DOCTOR_EN, load_processed  # noqa: E402
from src.metrics import bootstrap_ci, summary  # noqa: E402
from train import task_data  # noqa: E402

RES = ROOT / "results"
BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#bbbbbb",
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.titlecolor": INK, "axes.spines.top": False, "axes.spines.right": False})


def eval_sets(rows, task):
    sets = {"test": rows[rows["split"] == "test"], "external": rows[rows["split"] == "external"]}
    if task == "doctor":
        for src in ["ours", "rumedtop3", "medqa"]:
            part = rows[(rows["split"] == "test") & (rows["source"] == src)]
            if len(part):
                sets[f"test_{src}"] = part
    return sets


def load_models(task, labels, tr, col):
    models = {"majority": baseline.majority().fit(tr["text_clean"], tr[col])}
    b = ROOT / "checkpoints" / f"{task}_baseline" / "model.joblib"
    if b.exists():
        models["baseline"] = joblib.load(b)
    t = ROOT / "checkpoints" / f"{task}_transformer"
    if transformer.has_checkpoint(t):
        cfg = json.loads((t / "config.json").read_text())
        m, tok = transformer.load(cfg, labels, t / "model.pt")
        models["transformer"] = (m, tok, cfg)
    return models


def predict(model, frame, labels):
    """Return (predicted labels, confidence of the prediction or None)."""
    if isinstance(model, tuple):
        m, tok, cfg = model
        p = transformer.predict_proba(m, tok, frame["text"].tolist(), cfg["max_length"])
        return np.array(labels)[p.argmax(1)], p.max(1)
    pred = model.predict(frame["text_clean"])
    if hasattr(model, "predict_proba"):
        return pred, model.predict_proba(frame["text_clean"]).max(1)
    return pred, None


def confidence_scores(model, frame, labels):
    """(predicted labels, confidence): softmax top-1 for the Transformer,
    gap between the two best decision scores for the linear SVM."""
    if isinstance(model, tuple):
        m, tok, cfg = model
        p = transformer.predict_proba(m, tok, frame["text"].tolist(), cfg["max_length"])
        return np.array(labels)[p.argmax(1)], p.max(1)
    dec = model.decision_function(frame["text_clean"])
    top2 = np.sort(dec, axis=1)[:, -2:]
    return model.classes_[dec.argmax(1)], top2[:, 1] - top2[:, 0]


def abstain_rule(model, val, test, labels, col, min_answered=0.85):
    """'Not sure -> therapist first': choose the confidence threshold on
    VALIDATION (best accuracy among thresholds that still answer >= 85%),
    then apply it once to test."""
    vp, vc = confidence_scores(model, val, labels)
    best = None
    for thr in np.unique(np.quantile(vc, np.linspace(0, 0.3, 31))):
        keep = vc >= thr
        if keep.mean() < min_answered:
            continue
        acc = float((vp[keep] == val[col].values[keep]).mean())
        if best is None or acc > best[1]:
            best = (float(thr), acc, float(keep.mean()))
    tp, tc = confidence_scores(model, test, labels)
    keep = tc >= best[0]
    return {"threshold": best[0], "val_answered": best[2], "val_accuracy_when_answering": best[1],
            "test_answered": float(keep.mean()),
            "test_accuracy_when_answering": float((tp[keep] == test[col].values[keep]).mean()),
            "test_accuracy_all": float((tp == test[col].values).mean())}


def latency_ms(model, frame, n=50):
    sample = frame.sample(min(n, len(frame)), random_state=0)
    times = []
    for i in range(len(sample)):
        one = sample.iloc[[i]]
        t0 = time.perf_counter()
        predict(model, one, ["x"] * 20) if isinstance(model, tuple) else model.predict(one["text_clean"])
        times.append((time.perf_counter() - t0) * 1000)
    return float(np.median(times[1:]))


# ---------------------------------------------------------------- plots
def plot_curves(task):
    f = ROOT / "checkpoints" / f"{task}_transformer" / "history.json"
    if not f.exists():
        return
    h = json.loads(f.read_text())
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.6))
    a.plot(h["epoch"], h["epoch_train_loss"], color=BLUE, lw=2, marker="o", ms=6, label="train")
    a.plot(h["epoch"], h["val_loss"], color=ORANGE, lw=2, marker="o", ms=6, label="validation")
    a.set_xlabel("epoch")
    a.set_ylabel("cross-entropy loss")
    a.set_title("Loss", loc="left", fontsize=11)
    a.legend(frameon=False)
    a.grid(axis="y", color=GRID, lw=0.8)
    b.plot(h["epoch"], h["val_macro_f1"], color=ORANGE, lw=2, marker="o", ms=6, label="validation macro F1")
    best = h.get("best_epoch")
    if best:
        b.scatter([best], [h["val_macro_f1"][best - 1]], s=110, facecolor="none", edgecolor=INK, lw=1.5, zorder=3)
        b.annotate(f"selected: epoch {best}", (best, h["val_macro_f1"][best - 1]), textcoords="offset points",
                   xytext=(8, -14), color=INK, fontsize=9)
    b.set_xlabel("epoch")
    b.set_ylabel("macro F1")
    b.set_title("Validation macro F1 (checkpoint rule: best)", loc="left", fontsize=11)
    b.grid(axis="y", color=GRID, lw=0.8)
    for ax in (a, b):
        ax.set_xticks(h["epoch"])
    fig.tight_layout()
    fig.savefig(RES / f"curves_{task}.png", dpi=160)
    plt.close(fig)


def plot_curves_both():
    """2 x 2 figure for the slides: rows = task, columns = loss / validation macro F1."""
    hs = {t: ROOT / "checkpoints" / f"{t}_transformer" / "history.json" for t in ["urgency", "doctor"]}
    if not all(f.exists() for f in hs.values()):
        return
    fig, axes = plt.subplots(2, 2, figsize=(10, 5.6))
    for row, task in enumerate(["urgency", "doctor"]):
        h = json.loads(hs[task].read_text())
        a, b = axes[row]
        a.plot(h["epoch"], h["epoch_train_loss"], color=BLUE, lw=2, marker="o", ms=6, label="train")
        a.plot(h["epoch"], h["val_loss"], color=ORANGE, lw=2, marker="o", ms=6, label="validation")
        a.set_title(f"{task}: cross-entropy loss", loc="left", fontsize=11)
        a.legend(frameon=False)
        b.plot(h["epoch"], h["val_macro_f1"], color=ORANGE, lw=2, marker="o", ms=6)
        be = h.get("best_epoch")
        b.scatter([be], [h["val_macro_f1"][be - 1]], s=110, facecolor="none", edgecolor=INK, lw=1.5, zorder=3)
        b.annotate(f"selected checkpoint: epoch {be}", (be, h["val_macro_f1"][be - 1]),
                   textcoords="offset points", xytext=(-40, -16), color=INK, fontsize=9)
        b.set_title(f"{task}: validation macro F1", loc="left", fontsize=11)
        for ax in (a, b):
            ax.set_xticks(h["epoch"])
            ax.grid(axis="y", color=GRID, lw=0.8)
            if row == 1:
                ax.set_xlabel("epoch")
    fig.tight_layout()
    fig.savefig(RES / "curves_both.png", dpi=160)
    plt.close(fig)


def plot_learning_curve(task):
    f = ROOT / "checkpoints" / f"{task}_baseline" / "history.json"
    if not f.exists():
        return
    lc = json.loads(f.read_text())["learning_curve"]
    n = [c["n"] for c in lc]
    fig, ax = plt.subplots(figsize=(5, 3.4))
    ax.plot(n, [c["train_macro_f1"] for c in lc], color=BLUE, lw=2, marker="o", ms=6, label="train")
    ax.plot(n, [c["val_macro_f1"] for c in lc], color=ORANGE, lw=2, marker="o", ms=6, label="validation")
    ax.set_xlabel("training complaints")
    ax.set_ylabel("macro F1")
    ax.set_title(f"Baseline learning curve — {task}", loc="left", fontsize=11)
    ax.legend(frameon=False)
    ax.grid(axis="y", color=GRID, lw=0.8)
    fig.tight_layout()
    fig.savefig(RES / f"learning_curve_{task}.png", dpi=160)
    plt.close(fig)


def plot_confusion(cm, labels, path, title):
    cm = np.array(cm)
    names = [DOCTOR_EN.get(l, l) for l in labels]
    norm = cm / np.maximum(cm.sum(1, keepdims=True), 1)
    size = 3.6 if len(labels) <= 3 else 7.2
    fig, ax = plt.subplots(figsize=(size + 0.8, size))
    ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    for i in range(len(labels)):
        for j in range(len(labels)):
            if cm[i, j] or len(labels) <= 3:
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=9 if len(labels) > 3 else 11,
                        color="white" if norm[i, j] > 0.55 else INK)
    ax.set_xticks(range(len(labels)), names, rotation=45 if len(labels) > 3 else 0, ha="right" if len(labels) > 3 else "center")
    ax.set_yticks(range(len(labels)), names)
    ax.set_xlabel("predicted")
    ax.set_ylabel("true")
    ax.set_title(title, loc="left", fontsize=11)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------- error analysis
EXAMPLES = {}


def error_section(task, frame, pred, conf, labels, col):
    lines = [f"## {task}", ""]
    f = frame.assign(pred=pred, conf=conf if conf is not None else np.nan)
    q = f[f["source"].isin(["ours", "ours_holdout", "rumedtop3"]) & (f["text"].str.len() < 110)]
    pick = lambda part: [{"text": r["text"], "true": r[col], "pred": r["pred"], "conf": float(r["conf"]),
                          "source": r["source"]} for _, r in part.iterrows()]
    EXAMPLES[task] = {"correct": pick(q[q[col] == q["pred"]].nlargest(3, "conf")),
                      "wrong_confident": pick(q[q[col] != q["pred"]].nlargest(4, "conf")),
                      "pairs": [[t, p, int(n)] for (t, p), n in
                                f[f[col] != f["pred"]].groupby([col, "pred"]).size()
                                .sort_values(ascending=False).head(5).items()],
                      "errors": int((f[col] != f["pred"]).sum()), "n": int(len(f))}
    wrong = f[f[col] != f["pred"]]
    pairs = (wrong.groupby([col, "pred"]).size().sort_values(ascending=False).head(6))
    lines += [f"Errors: {len(wrong)} of {len(f)}. Most confused pairs (true → predicted):", ""]
    for (t, p), n in pairs.items():
        lines.append(f"- {DOCTOR_EN.get(t, t)} → {DOCTOR_EN.get(p, p)}: {n}")
    # forum texts (unknown licence) are not quoted; examples come from ours and RuMedTop3
    quotable = f[f["source"].isin(["ours", "ours_holdout", "rumedtop3"])]
    for title, part in [("Correct, most confident", quotable[quotable[col] == quotable["pred"]].nlargest(4, "conf")),
                        ("Wrong, most confident", quotable[quotable[col] != quotable["pred"]].nlargest(6, "conf")),
                        ("Wrong, least confident", quotable[quotable[col] != quotable["pred"]].nsmallest(4, "conf"))]:
        lines += ["", f"### {title}", "", "| text | true | predicted | confidence | source |", "|---|---|---|---|---|"]
        for _, r in part.iterrows():
            t = str(r["text"]).replace("|", "/").replace("\n", " ")[:140]
            lines.append(f"| {t} | {DOCTOR_EN.get(r[col], r[col])} | {DOCTOR_EN.get(r['pred'], r['pred'])} | "
                         f"{r['conf']:.2f} | {r['source']} |")
    return lines + [""]


def main():
    RES.mkdir(exist_ok=True)
    d = load_processed()
    metrics, table, errors = {}, [], ["# Error analysis", "",
                                      "Proposed model (fine-tuned Transformer) on the test split. "
                                      "Forum (MedQA) texts are counted but not quoted: their licence is unknown.", ""]
    for task in ["urgency", "doctor"]:
        rows, labels, col = task_data(d, task)
        tr = rows[rows["split"] == "train"]
        models = load_models(task, labels, tr, col)
        metrics[task] = {}
        for name, model in models.items():
            metrics[task][name] = {}
            for set_name, frame in eval_sets(rows, task).items():
                pred, conf = predict(model, frame, labels)
                s = summary(frame[col], pred, labels)
                s["macro_f1_95ci"] = bootstrap_ci(frame[col], pred, labels)
                metrics[task][name][set_name] = s
                if set_name in ("test", "external") and name != "majority":
                    suffix = "" if set_name == "test" else "_external"
                    plot_confusion(s["confusion_matrix"], labels, RES / f"confusion_{task}_{name}{suffix}.png",
                                   f"{task} — {name}, {set_name} (n={s['n']})")
                if set_name == "test" and name == "transformer":
                    errors += error_section(task, frame, pred, conf, labels, col)
            if name != "majority":
                metrics[task][name]["latency_ms_per_complaint"] = latency_ms(model, rows[rows["split"] == "test"])
            if task == "doctor" and name != "majority":
                metrics[task][name]["abstain"] = abstain_rule(model, rows[rows["split"] == "val"],
                                                              rows[rows["split"] == "test"], labels, col)
            print(task, name, {k: round(v["macro_f1"], 3) for k, v in metrics[task][name].items()
                               if isinstance(v, dict) and "macro_f1" in v})
        plot_curves(task)
        plot_learning_curve(task)

        table += [f"### {task}", "", "| model | eval set | n | accuracy | macro P | macro R | macro F1 (95% CI) |"
                  + (" emergency recall |" if task == "urgency" else ""),
                  "|---|---|---|---|---|---|---|" + ("---|" if task == "urgency" else "")]
        for name in models:
            for set_name, s in metrics[task][name].items():
                if not isinstance(s, dict) or "macro_f1" not in s:
                    continue
                lo, hi = s["macro_f1_95ci"]
                row = (f"| {name} | {set_name} | {s['n']} | {s['accuracy']:.3f} | {s['macro_precision']:.3f} | "
                       f"{s['macro_recall']:.3f} | {s['macro_f1']:.3f} ({lo:.3f}–{hi:.3f}) |")
                if task == "urgency":
                    row += f" {s['emergency_recall']:.3f} |"
                table.append(row)
        table.append("")

    plot_curves_both()
    (RES / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=1), encoding="utf-8")
    (RES / "results_table.md").write_text("# Results — held-out splits\n\nMacro F1 with a 95% bootstrap "
                                          "interval (1 000 resamples). `test` = held-out test split; "
                                          "`external` = our kept-aside set written in different words.\n\n"
                                          + "\n".join(table), encoding="utf-8")
    (RES / "error_analysis.md").write_text("\n".join(errors), encoding="utf-8")
    (RES / "error_examples.json").write_text(json.dumps(EXAMPLES, ensure_ascii=False, indent=1), encoding="utf-8")

    # what the Transformer actually receives, for the slides and the report
    t = ROOT / "checkpoints" / "urgency_transformer" / "config.json"
    if t.exists():
        from transformers import AutoTokenizer
        cfg = json.loads(t.read_text())
        tok = AutoTokenizer.from_pretrained(cfg["encoder"])
        sample = "кеудем қысылады, боль отдает в левую руку"
        enc = tok(transformer.PREFIX + sample, truncation=True, max_length=cfg["max_length"])
        lens = {}
        for src, g in d.groupby("source"):
            n = np.array([len(tok(transformer.PREFIX + x)["input_ids"]) for x in g["text"]])
            lens[src] = {"median": int(np.median(n)), "p95": int(np.percentile(n, 95)),
                         "truncated_share": float((n > cfg["max_length"]).mean())}
        (RES / "tokenization.json").write_text(json.dumps({
            "text": sample, "tokens": tok.convert_ids_to_tokens(enc["input_ids"]),
            "input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"],
            "vocab_size": tok.vocab_size, "max_length": cfg["max_length"], "lengths": lens},
            ensure_ascii=False, indent=1), encoding="utf-8")
    print("written to", RES)


if __name__ == "__main__":
    main()
