"""Data sources, label maps and the leakage-aware split.

Every complaint in the project ends up in one table with the same columns:

    id, text, source, lang, urgency, doctor, split

source  ours          — complaints we wrote (urgency + doctor labels)
        ours_holdout  — ours, same conditions in deliberately different words
        rumedtop3     — real outpatient complaints, ICD-10 code -> doctor
        medqa         — real patient questions from a Russian medical forum,
                        forum section -> doctor
split   train / val / test, and "external" for ours_holdout

Leakage prevention has two layers:
  1. inside a source, near-duplicates (char 3-5 gram TF-IDF cosine >= 0.8)
     are grouped, and a whole group goes to one split (StratifiedGroupKFold);
  2. across sources, any val/test text with cosine >= 0.8 to ANY training
     text is removed from evaluation (leakage filter).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import StratifiedGroupKFold

from .text import clean_text

ROOT = Path(__file__).resolve().parents[1]
NEAR_DUP = 0.8
SEED = 42

URGENCY = ["routine", "urgent", "emergency"]

# ---------------------------------------------------------------- doctors
DOCTORS = ["терапевт", "кардиолог", "невролог", "гастроэнтеролог", "дерматолог", "ЛОР",
           "ортопед", "ревматолог", "эндокринолог", "гинеколог", "уролог"]
DOCTOR_EN = {
    "терапевт": "therapist", "кардиолог": "cardiologist", "невролог": "neurologist",
    "гастроэнтеролог": "gastroenterologist", "дерматолог": "dermatologist", "ЛОР": "ENT",
    "ортопед": "orthopedist", "ревматолог": "rheumatologist", "эндокринолог": "endocrinologist",
    "гинеколог": "gynaecologist", "уролог": "urologist",
}

# ICD-10 code -> doctor, mapped code by code (not by chapter, so the therapist
# does not become a bin for everything unmapped).
ICD_TO_DOCTOR = {
    **{c: "невролог" for c in ["G20", "G25", "G30", "G35", "G37", "G40", "G43", "G44", "G50",
                                "G52", "G54", "G56", "G57", "G58", "G60", "G62", "G90", "G93",
                                "G96", "G98", "I67", "H81"]},
    **{c: "кардиолог" for c in ["I10", "I11", "I20", "I25", "I48", "I49", "I50"]},
    **{c: "гастроэнтеролог" for c in ["K21", "K25", "K26", "K29", "K30", "K52", "K58", "K59",
                                       "K76", "K80", "K81"]},
    **{c: "дерматолог" for c in ["L20", "L21", "L23", "L28", "L30", "L40", "L43", "L50", "L70",
                                  "L71", "L85", "D23"]},
    **{c: "ЛОР" for c in ["J00", "J01", "J02", "J03", "J30", "J31", "J32", "J34", "J35", "J37",
                           "H65", "H66"]},
    **{c: "терапевт" for c in ["J06", "J11", "J18", "J20", "J40", "J41", "J42", "J44", "J45",
                                "J47", "J84", "D50", "Z00"]},
    **{c: "ортопед" for c in ["M15", "M17", "M19", "M42", "M51", "M53", "M54", "M75", "M77"]},
    **{c: "ревматолог" for c in ["M02", "M05", "M06", "M10", "M13"]},
    **{c: "эндокринолог" for c in ["E01", "E03", "E04", "E05", "E06", "E11", "E22", "E27", "E66",
                                    "E74", "E89"]},
    **{c: "гинеколог" for c in ["N76", "N80", "N81", "N83", "N84", "N86", "N91", "N92", "N93",
                                 "N94", "N95", "N97", "D25", "E28"]},
    **{c: "уролог" for c in ["N20", "N28", "N30", "N34", "N39", "N40", "N41"]},
}


# ---------------------------------------------------------------- loaders
def load_ours():
    d = pd.read_csv(ROOT / "data" / "triage_dataset.csv")
    out = pd.DataFrame({
        "id": "ours:" + d.index.astype(str), "text": d["text"], "source": "ours",
        "lang": d["lang"], "urgency": d["urgency"],
        "doctor": d["specialist"].where(d["specialist"] != "скорая помощь"),
    })
    return out


def load_ours_holdout():
    d = pd.read_csv(ROOT / "data" / "triage_holdout.csv")
    return pd.DataFrame({
        "id": "holdout:" + d.index.astype(str), "text": d["text"], "source": "ours_holdout",
        "lang": d["lang"], "urgency": d["urgency"],
        "doctor": d["specialist"].where(d["specialist"] != "скорая помощь"),
        "split": "external",
    })


def load_rumedtop3():
    rows = []
    for name, split in [("train_v1", "train"), ("dev_v1", "val"), ("test_v1", "test")]:
        f = ROOT / "data" / "rumedtop3" / f"{name}.jsonl"
        for line in f.open(encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                rows.append({"id": "rumed:" + r["idx"], "text": r["symptoms"], "code": r["code"],
                             "split": split})
    d = pd.DataFrame(rows)
    d["doctor"] = d["code"].map(ICD_TO_DOCTOR)
    d = d.dropna(subset=["doctor"])
    return pd.DataFrame({"id": d["id"], "text": d["text"], "source": "rumedtop3", "lang": "ru",
                         "urgency": np.nan, "doctor": d["doctor"], "split": d["split"]})


# ---------------------------------------------------------------- leakage
def tfidf_fit(texts):
    return TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit(texts)


def near_dup_groups(clean_texts, threshold=NEAR_DUP):
    """Connected components of the 'cosine >= threshold' graph."""
    X = tfidf_fit(clean_texts).transform(clean_texts)
    S = (X @ X.T).tocsr()
    S.data = (S.data >= threshold).astype(np.int8)
    S.eliminate_zeros()
    return connected_components(S, directed=False)[1]


def group_split(clean_texts, strata, seed=SEED, n_folds=20, n_train=14, n_val=3):
    """~70/15/15 split in which a near-duplicate group never crosses splits."""
    groups = near_dup_groups(clean_texts)
    fold = np.empty(len(clean_texts), dtype=int)
    sgkf = StratifiedGroupKFold(n_splits=n_folds, shuffle=True, random_state=seed)
    for k, (_, idx) in enumerate(sgkf.split(np.zeros(len(strata)), strata, groups)):
        fold[idx] = k
    return np.where(fold < n_train, "train", np.where(fold < n_train + n_val, "val", "test")), groups


def max_sim_to(train_texts, other_texts, vec=None, batch=2000):
    """Highest cosine of each `other` text to any training text. Pass `vec`
    (one vectorizer fitted on the whole corpus) so every check measures
    similarity in the same space."""
    vec = vec or tfidf_fit(train_texts)
    Xt = vec.transform(train_texts).T.tocsc()
    out = []
    for i in range(0, len(other_texts), batch):
        out.append((vec.transform(other_texts[i:i + batch]) @ Xt).max(axis=1).toarray().ravel())
    return np.concatenate(out) if out else np.array([])


def load_processed():
    """The table written by scripts/prepare_data.py."""
    d = pd.read_csv(ROOT / "data" / "processed" / "complaints.csv")
    d["text_clean"] = d["text"].map(clean_text)
    return d
