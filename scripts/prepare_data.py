"""Build the single dataset every model is trained and evaluated on.

    python scripts/prepare_data.py

Writes
    data/processed/complaints.csv   all complaints with their split (NOT in git:
                                    it contains forum text with an unknown licence)
    data/processed/split_ids.csv    id, source, split — in git, so the split is
                                    reproducible and auditable without the texts
    results/data_card.json          sizes, label and language distributions,
                                    duplicates removed, leakage checks

Sources: see src/data.py. MedQA is fetched by scripts/fetch_medqa.py.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sklearn.model_selection import train_test_split  # noqa: E402

from src.data import (DOCTORS, NEAR_DUP, SEED, group_split, load_ours, load_ours_holdout,  # noqa: E402
                      load_rumedtop3, max_sim_to, tfidf_fit)
from src.text import clean_text  # noqa: E402

MEDQA_RAW = ROOT / "data" / "external" / "medqa_raw" / "medical_qa_ru_data.csv"
MEDQA_SIZE = 265_838_965        # a partial download must not be read
MEDQA_PER_DOCTOR = 800         # cap per doctor, so gynaecology does not swamp the rest
MEDQA_MIN_CHARS, MEDQA_MAX_CHARS = 40, 700

# forum section -> doctor; every other section is left out
MEDQA_SECTION_TO_DOCTOR = {
    "Терапия": "терапевт", "Кардиология": "кардиолог", "Неврология": "невролог",
    "Гастроэнтерология": "гастроэнтеролог", "Дерматология": "дерматолог",
    "Оториноларингология": "ЛОР", "Травматология и ортопедия": "ортопед",
    "Ревматология": "ревматолог", "Эндокринология": "эндокринолог",
    "Гинекология": "гинеколог", "Урология и андрология": "уролог",
}


def load_medqa(card):
    d = pd.read_csv(MEDQA_RAW, usecols=["categ", "desc"])
    card["medqa_raw_rows"] = int(len(d))
    d["doctor"] = d["categ"].map(MEDQA_SECTION_TO_DOCTOR)
    d = d.dropna(subset=["doctor", "desc"])
    d["text"] = d["desc"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    n = d["text"].str.len()
    d = d[(n >= MEDQA_MIN_CHARS) & (n <= MEDQA_MAX_CHARS)]
    card["medqa_mapped_in_length_range"] = int(len(d))
    d = d[~d["text"].map(clean_text).duplicated()]
    d = d.sample(frac=1, random_state=SEED).groupby("doctor").head(MEDQA_PER_DOCTOR)
    return pd.DataFrame({"id": "medqa:" + d.index.astype(str), "text": d["text"].values,
                         "source": "medqa", "lang": "ru", "urgency": np.nan,
                         "doctor": d["doctor"].values})


def leak_stats(s):
    return {"n": int(len(s)), "median": round(float(np.median(s)), 3), "max": round(float(s.max()), 3),
            "share_ge_0.8": round(float((s >= 0.8).mean()), 3), "share_ge_0.9": round(float((s >= 0.9).mean()), 3)}


def plot_leakage(random_sim, group_sim):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    blue, orange, ink, muted = "#257de0", "#f47230", "#191919", "#666666"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": "#bbbbbb", "axes.labelcolor": muted,
                         "xtick.color": muted, "ytick.color": muted})
    fig, ax = plt.subplots(figsize=(6.4, 3.3))
    bins = np.linspace(0, 1, 41)
    ax.hist(random_sim, bins=bins, color=orange, alpha=0.75, label="random split (before)", edgecolor="white", lw=1)
    ax.hist(group_sim, bins=bins, color=blue, alpha=0.75, label="group split (now)", edgecolor="white", lw=1)
    ax.axvline(NEAR_DUP, color=ink, lw=1.2, ls="--")
    ax.text(NEAR_DUP + 0.01, ax.get_ylim()[1] * 0.92, "near-duplicate ≥ 0.8", color=ink, fontsize=9)
    ax.set_xlabel("similarity of a test complaint to its nearest training complaint")
    ax.set_ylabel("test complaints")
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(ROOT / "results" / "leakage.png", dpi=160)
    plt.close(fig)


def main():
    card = {"near_duplicate_threshold": NEAR_DUP, "seed": SEED}
    (ROOT / "results").mkdir(exist_ok=True)

    ours = load_ours()
    ours["text_clean"] = ours["text"].map(clean_text)
    dup = ours["text_clean"].duplicated()
    card["ours_exact_duplicates_removed"] = int(dup.sum())
    ours = ours[~dup].reset_index(drop=True)
    ours["split"], groups = group_split(ours["text_clean"].values,
                                        (ours["urgency"] + "|" + ours["lang"]).values)
    card["ours_near_duplicate_groups"] = int(groups.max() + 1)

    holdout = load_ours_holdout()
    rumed = load_rumedtop3()
    frames = [ours, holdout, rumed]

    if MEDQA_RAW.exists() and MEDQA_RAW.stat().st_size == MEDQA_SIZE:
        medqa = load_medqa(card)
        medqa["text_clean"] = medqa["text"].map(clean_text)
        medqa["split"], g = group_split(medqa["text_clean"].values, medqa["doctor"].values)
        card["medqa_near_duplicate_groups"] = int(g.max() + 1)
        frames.append(medqa)
    else:
        print("MedQA not found — run scripts/fetch_medqa.py; continuing without it")

    d = pd.concat(frames, ignore_index=True)
    d["text_clean"] = d["text"].map(clean_text)

    # exact duplicates across sources: keep the first (ours > holdout > rumed > medqa)
    dup = d["text_clean"].duplicated()
    card["cross_source_exact_duplicates_removed"] = int(dup.sum())
    d = d[~dup].reset_index(drop=True)

    # ONE similarity space for every check: TF-IDF fitted on the whole corpus
    space = tfidf_fit(d["text_clean"].values)

    # leakage filter: no evaluation text may be a near-duplicate of a training text
    train_texts = d.loc[d["split"] == "train", "text_clean"].values
    is_eval = d["split"].isin(["val", "test", "external"])
    sims = max_sim_to(train_texts, d.loc[is_eval, "text_clean"].values, space)
    leak = np.zeros(len(d), dtype=bool)
    leak[np.where(is_eval)[0]] = sims >= NEAR_DUP
    card["leakage_filter_removed"] = {f"{k[0]}/{k[1]}": int(v) for k, v in
                                      d[leak].groupby(["source", "split"]).size().items()}
    d = d[~leak].reset_index(drop=True)

    # the same check, before vs after, for our complaints: a plain random split
    # (the earlier protocol) against the group split
    ours_now = d[d["source"] == "ours"]
    rnd_tr, rnd_tmp = train_test_split(ours, test_size=0.30, random_state=SEED,
                                       stratify=ours["urgency"] + "|" + ours["lang"])
    _, rnd_te = train_test_split(rnd_tmp, test_size=0.50, random_state=SEED,
                                 stratify=rnd_tmp["urgency"] + "|" + rnd_tmp["lang"])
    rnd = max_sim_to(rnd_tr["text_clean"].values, rnd_te["text_clean"].values, space)
    grp = max_sim_to(ours_now.loc[ours_now["split"] == "train", "text_clean"].values,
                     ours_now.loc[ours_now["split"] == "test", "text_clean"].values, space)
    card["ours_test_similarity_random_vs_group"] = {name: leak_stats(s) for name, s in
                                                    [("random_split", rnd), ("group_split", grp)]}
    plot_leakage(rnd, grp)

    # after the filter: how close is each evaluation split to training, at most?
    train_texts = d.loc[d["split"] == "train", "text_clean"].values
    card["max_similarity_to_train_after_filter"] = {}
    for (src, split), g in d[d["split"] != "train"].groupby(["source", "split"]):
        s = max_sim_to(train_texts, g["text_clean"].values, space)
        card["max_similarity_to_train_after_filter"][f"{src}/{split}"] = {
            "n": int(len(g)), "median": round(float(np.median(s)), 3),
            "max": round(float(s.max()), 3)}

    # sizes and distributions
    card["total_complaints"] = int(len(d))
    card["by_source_split"] = {f"{k[0]}/{k[1]}": int(v)
                               for k, v in d.groupby(["source", "split"]).size().items()}
    card["urgency_labels"] = {f"{k[0]}/{k[1]}": int(v) for k, v in
                              d.dropna(subset=["urgency"]).groupby(["split", "urgency"]).size().items()}
    card["doctor_labels"] = {doc: {s: int(((d["doctor"] == doc) & (d["split"] == s)).sum())
                                   for s in ["train", "val", "test", "external"]}
                             for doc in DOCTORS}
    card["languages"] = {f"{k[0]}/{k[1]}": int(v) for k, v in d.groupby(["source", "lang"]).size().items()}
    card["chars"] = {src: {q: int(v) for q, v in g["text"].str.len().quantile([.5, .9, .99]).items()}
                     for src, g in d.groupby("source")}

    out = ROOT / "data" / "processed"
    out.mkdir(parents=True, exist_ok=True)
    d.drop(columns=["text_clean"]).to_csv(out / "complaints.csv", index=False)
    ids = d[["id", "source", "split"]]
    committed = out / "split_ids.csv"
    if committed.exists():
        same = pd.read_csv(committed).reset_index(drop=True).equals(ids.reset_index(drop=True))
        print("split check:", "IDENTICAL to the committed data/processed/split_ids.csv" if same else
              "DIFFERS from the committed split_ids.csv — results will not match the report "
              "(different library versions or source files?)")
        card["split_identical_to_committed"] = bool(same)
    ids.to_csv(committed, index=False)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "data_card.json").write_text(
        json.dumps(card, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: card[k] for k in ["total_complaints", "by_source_split",
                                           "leakage_filter_removed"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
