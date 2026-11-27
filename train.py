"""Train one model from a config file.

    python train.py --config configs/urgency_baseline.json
    python train.py --config configs/doctor_transformer.json

Tasks
    urgency  3 classes (routine / urgent / emergency), our complaints only —
             the only data with urgency labels.
    doctor   11 classes, our non-emergency complaints + RuMedTop3 + MedQA.

Splits come from data/processed/complaints.csv (scripts/prepare_data.py).
Hyperparameters are chosen on the validation split only; the test split is
never read here. Every run appends one line to results/experiments.csv and
writes its checkpoint to checkpoints/<config name>/.
"""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import f1_score

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src import baseline, transformer  # noqa: E402
from src.data import DOCTORS, URGENCY, load_processed  # noqa: E402


def task_data(d, task):
    """Rows and labels for a task: (frame, label list, label column)."""
    if task == "urgency":
        return d[(d["source"] == "ours") | (d["source"] == "ours_holdout")].dropna(subset=["urgency"]), URGENCY, "urgency"
    return d.dropna(subset=["doctor"]), DOCTORS, "doctor"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def train_baseline(cfg, tr, va, col, out):
    t0 = time.time()
    grid = []
    for C in cfg["C_grid"]:
        m = baseline.make(cfg["task"], C, cfg["seed"]).fit(tr["text_clean"], tr[col])
        grid.append({"C": C, "val_macro_f1": float(f1_score(va[col], m.predict(va["text_clean"]), average="macro"))})
        print(f"C={C}: val macro F1 {grid[-1]['val_macro_f1']:.4f}")
    best_C = max(grid, key=lambda g: g["val_macro_f1"])["C"]
    model = baseline.make(cfg["task"], best_C, cfg["seed"]).fit(tr["text_clean"], tr[col])
    train_seconds = time.time() - t0

    # learning curve: does more data still help, and how far apart are train and validation?
    curve = []
    rng = np.random.default_rng(cfg["seed"])
    order = rng.permutation(len(tr))
    for frac in [0.1, 0.25, 0.5, 0.75, 1.0]:
        sub = tr.iloc[order[: int(frac * len(tr))]]
        m = baseline.make(cfg["task"], best_C, cfg["seed"]).fit(sub["text_clean"], sub[col])
        curve.append({"fraction": frac, "n": int(len(sub)),
                      "train_macro_f1": float(f1_score(sub[col], m.predict(sub["text_clean"]), average="macro")),
                      "val_macro_f1": float(f1_score(va[col], m.predict(va["text_clean"]), average="macro"))})
    vocab = len(model.named_steps["tfidf"].vocabulary_)
    joblib.dump(model, out / "model.joblib")
    info = {"best_C": best_C, "grid": grid, "learning_curve": curve, "vocabulary_size": vocab,
            "trainable_parameters": int(model.named_steps["clf"].coef_.size + model.named_steps["clf"].intercept_.size),
            "train_seconds": train_seconds,
            "best_val_macro_f1": max(g["val_macro_f1"] for g in grid)}
    (out / "history.json").write_text(json.dumps(info, indent=1))
    return info, out / "model.joblib"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    args = ap.parse_args()
    cfg_path = Path(args.config)
    cfg = json.loads(cfg_path.read_text())
    name = cfg_path.stem
    out = ROOT / "checkpoints" / name
    out.mkdir(parents=True, exist_ok=True)

    d = load_processed()
    rows, labels, col = task_data(d, cfg["task"])
    tr, va = rows[rows["split"] == "train"], rows[rows["split"] == "val"]
    print(f"{name}: train {len(tr)}, val {len(va)}, classes {len(labels)}")

    started = datetime.now().isoformat(timespec="seconds")
    if cfg["model"] == "baseline":
        info, ckpt = train_baseline(cfg, tr, va, col, out)
    else:
        info = transformer.train(cfg, tr["text"].tolist(), [labels.index(v) for v in tr[col]],
                                 va["text"].tolist(), [labels.index(v) for v in va[col]], labels, out)
        ckpt = out / transformer.SLIM if (out / transformer.SLIM).exists() else out / "model.pt"
    (out / "config.json").write_text(json.dumps(cfg, indent=2))
    (out / "labels.json").write_text(json.dumps(labels, ensure_ascii=False))

    log = ROOT / "results" / "experiments.csv"
    log.parent.mkdir(exist_ok=True)
    new = not log.exists()
    with log.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["run", "started", "git_commit", "task", "model", "config_sha", "train_n", "val_n",
                        "best_val_macro_f1", "best_epoch_or_C", "train_seconds", "checkpoint", "checkpoint_sha"])
        w.writerow([name, started, git_commit(), cfg["task"], cfg["model"], sha(cfg_path), len(tr), len(va),
                    round(info["best_val_macro_f1"], 4), info.get("best_epoch", info.get("best_C")),
                    round(info["train_seconds"], 1), str(ckpt.relative_to(ROOT)), sha(ckpt)])
    print(f"done: best val macro F1 {info['best_val_macro_f1']:.4f}, {info['train_seconds']:.0f}s -> {ckpt}")


if __name__ == "__main__":
    main()
