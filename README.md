# Patient triage NLP — Russian · Kazakh · mixed

A patient's free-text complaint in → **how urgent** (routine / urgent / emergency) and **which doctor** (11 specialists, or "therapist first" when the model is not sure) out, with the facts the decision rests on. Decision support for a clinic's registration desk; it does not diagnose.

Two models are compared on the same leakage-free splits: a **TF-IDF + linear** baseline and a **fine-tuned multilingual Transformer** (`intfloat/multilingual-e5-small`).

| | |
|---|---|
| Report | [docs/REPORT.md](docs/REPORT.md) |
| Technical documentation (pipeline diagram, configs, reproducibility) | [docs/TECHNICAL.md](docs/TECHNICAL.md) |
| All results, plots, error analysis | [results/](results/) — start with [results/results_table.md](results/results_table.md) |
| Slides · speaker script | `triage_project_final.pptx` · [DEFENCE_EN.md](DEFENCE_EN.md) |
| Team prep notes (Russian) | [PREP_RU.md](PREP_RU.md) |

## Key results

Macro F1 on held-out test data (95% bootstrap intervals in [results/results_table.md](results/results_table.md)):

| model | urgency, test | urgency, new wording | emergencies caught (new wording) | doctor, all test | doctor, real notes | doctor, forum |
|---|---|---|---|---|---|---|
| majority class | 0.205 | 0.188 | 0.000 | 0.022 | 0.033 | 0.015 |
| TF-IDF baseline | 0.964 | 0.721 | 0.720 | 0.785 | 0.758 | 0.698 |
| fine-tuned Transformer | **0.986** | **0.743** | **0.752** | 0.781 | 0.762 | 0.683 |

Urgency: the Transformer is better and catches more emergencies. Doctor (11 classes): a tie — the intervals overlap — and the baseline is ~20× faster (0.75 ms vs 15 ms per complaint, CPU).

## Data

| source | size | labels | licence |
|---|---|---|---|
| `triage_dataset.csv` — our complaints from symptom templates | 6 387 | urgency, doctor, language | own |
| `triage_holdout.csv` — ours, different wording (external test) | 682 | urgency, doctor, language | own |
| `data_real/` — RuMedTop3, real outpatient notes | 6 360 | ICD-10 → doctor | Apache-2.0 |
| MedQA — real patients' forum questions (`scripts/fetch_medqa.py`) | 8 610 sampled of 190 335 | forum section → doctor | not stated; not redistributed |

After de-duplication and the leakage filter: **21 741 complaints**. Per-split sizes, label and language distributions: [results/data_card.json](results/data_card.json). The split itself: [data/processed/split_ids.csv](data/processed/split_ids.csv).

## Setup

```bash
git clone https://github.com/AitzhanovNurlybek/nlp.git && cd nlp
python -m venv .venv && .venv\Scripts\activate        # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt                       # exact tested versions (Python 3.14)
#   if pip cannot find a version for your Python:  pip install -r requirements-loose.txt
```

CPU is enough. The first run downloads the pretrained encoder `intfloat/multilingual-e5-small` (~470 MB) from Hugging Face.

## Reproduce

```bash
python run_all.py            # ~10 min: forum data (266 MB) -> dataset + split -> evaluate the committed models
python run_all.py --train    # ~1.5 h on a 6-core CPU: the same, retraining all four models first
```

`prepare_data.py` prints **`split check: IDENTICAL`** when your split matches the committed one — then your numbers will match `results/`. The steps one by one:

```bash
python scripts/fetch_medqa.py            # forum data (RuMedTop3 is already in data_real/)
python scripts/prepare_data.py           # dataset + leakage-free split + data card
python train.py --config configs/urgency_baseline.json        # 15 s
python train.py --config configs/doctor_baseline.json         # 1 min
python train.py --config configs/urgency_transformer.json     # ~12 min
python train.py --config configs/doctor_transformer.json      # ~1 h
python evaluate.py                       # every metric, plot and table in results/
```

Component analysis (language ID, fact extraction, danger phrases, typos) is in `triage_project.ipynb`; `python scripts/component_metrics.py` copies its numbers to `results/components.json`.

## Inference

```bash
streamlit run app.py                     # demo: http://localhost:8501
```

```python
from src import transformer
import json
cfg = json.load(open("checkpoints/urgency_transformer/config.json"))
model, tok = transformer.load(cfg, ["routine", "urgent", "emergency"], "checkpoints/urgency_transformer/model_trainable.pt")
transformer.predict_proba(model, tok, ["внезапно онемела рука и перекосило лицо"], cfg["max_length"])
```

All four trained models are in the repository: `checkpoints/*_baseline/model.joblib` and `checkpoints/*_transformer/model_trainable.pt`. A Transformer checkpoint holds every trained weight (~86 MB); the frozen token-embedding matrix is not stored, it is loaded from the pretrained encoder — the restored model gives identical predictions to the full 470 MB one. SHA-256 prefixes of every checkpoint: `results/experiments.csv`.

## Repository layout

```
configs/        hyperparameters, one file per run
src/            data & split, text cleaning, baseline, Transformer, metrics
scripts/        data download & preparation, component metrics, deck builder
train.py        training (validation only)
evaluate.py     evaluation (the only code that reads test)
results/        metrics.json, results_table.md, plots, error analysis, experiment log, training logs
checkpoints/    trained models
docs/           report and technical documentation
app.py          Streamlit demo
triage_project.ipynb   component analysis: language ID, fact extraction, danger phrases
```
