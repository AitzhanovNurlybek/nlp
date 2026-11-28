# Patient triage NLP — Russian · Kazakh · mixed

A patient's free-text complaint in → **how urgent** (routine / urgent / emergency) and **which doctor** (11 specialists, or "therapist first" when the model is not sure) out, with the facts the decision rests on. Decision support for a clinic's registration desk; it does not diagnose.

Two models are compared on the same leakage-free splits: a **TF-IDF + linear** baseline and a **fine-tuned multilingual Transformer** (`intfloat/multilingual-e5-small`).

## Where is what

| | |
|---|---|
| Dataset | [data/](data/) — `triage_dataset.csv`, `triage_holdout.csv`, `rumedtop3/` |
| Main notebook | [triage_project.ipynb](triage_project.ipynb) |
| Slides | `triage_project_final.pptx` · speaker script [docs/DEFENCE_EN.md](docs/DEFENCE_EN.md) |
| Demo | `streamlit run app.py` |
| Results | [results/results_table.md](results/results_table.md) — plots, confusion matrices, error analysis in [results/](results/) |
| Report · technical docs | [docs/REPORT.md](docs/REPORT.md) · [docs/TECHNICAL.md](docs/TECHNICAL.md) |
| Slide-by-slide guide (English) · team prep notes (Russian) | [docs/SLIDE_GUIDE_EN.md](docs/SLIDE_GUIDE_EN.md) · [docs/PREP_RU.md](docs/PREP_RU.md) |

## Run it

```bash
git clone https://github.com/AitzhanovNurlybek/nlp.git && cd nlp
pip install -r requirements.txt     # exact tested versions (Python 3.14)
python run_all.py                   # ~10 min: data -> split -> evaluate the trained models
streamlit run app.py                # demo: http://localhost:8501
```

- `run_all.py` must print **`split check: IDENTICAL`** — then your numbers match `results/`.
- `python run_all.py --train` retrains all four models first (~1.5 h on a 6-core CPU).
- If pip cannot find a version for your Python, install the same packages without the `==version` part.
- CPU is enough. The first run downloads the forum data (266 MB) and the pretrained encoder (~470 MB).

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
| `data/triage_dataset.csv` — our complaints from symptom templates | 6 387 | urgency, doctor, language | own |
| `data/triage_holdout.csv` — ours, different wording (external test) | 682 | urgency, doctor, language | own |
| `data/rumedtop3/` — RuMedTop3, real outpatient notes ([MedBench](https://github.com/sb-ai-lab/MedBench)) | 6 360 | ICD-10 → doctor | Apache-2.0 |
| MedQA — real patients' forum questions, downloaded by `scripts/fetch_medqa.py` into `data/external/` | 8 610 sampled of 190 335 | forum section → doctor | not stated; not redistributed |

After de-duplication and the leakage filter: **21 741 complaints**. Per-split sizes, label and language distributions: [results/data_card.json](results/data_card.json). The split itself: [data/processed/split_ids.csv](data/processed/split_ids.csv).

## Training and evaluation, step by step

```bash
python scripts/fetch_medqa.py                               # forum data
python scripts/prepare_data.py                              # dataset + leakage-free split + data card
python train.py --config configs/urgency_baseline.json      # 15 s
python train.py --config configs/doctor_baseline.json       # 1 min
python train.py --config configs/urgency_transformer.json   # ~12 min
python train.py --config configs/doctor_transformer.json    # ~1 h
python evaluate.py                                          # every metric, plot and table in results/
```

All four trained models are in the repository: `checkpoints/*_baseline/model.joblib` and `checkpoints/*_transformer/model_trainable.pt`. A Transformer checkpoint holds every trained weight (~86 MB); the frozen token-embedding matrix is not stored, it is loaded from the pretrained encoder — the restored model gives identical predictions to the full 470 MB one. SHA-256 prefixes of every checkpoint: `results/experiments.csv`.

```python
from src import transformer
import json
cfg = json.load(open("checkpoints/urgency_transformer/config.json"))
model, tok = transformer.load(cfg, ["routine", "urgent", "emergency"], "checkpoints/urgency_transformer/model_trainable.pt")
transformer.predict_proba(model, tok, ["внезапно онемела рука и перекосило лицо"], cfg["max_length"])
```

## Repository layout

```
data/           the dataset, the split, cached embeddings (forum data lands in data/external/, not in git)
triage_project.ipynb   main notebook: language ID, fact extraction, danger phrases, typos, embeddings
app.py          Streamlit demo
run_all.py      reproduce everything
train.py        training (validation only)
evaluate.py     evaluation (the only code that reads test)
configs/        hyperparameters, one file per run
src/            data & split, text cleaning, typo repair, baseline, Transformer, metrics
scripts/        forum download, dataset preparation, notebook metrics, slide builder
checkpoints/    trained models
results/        metrics, tables, plots, error analysis, experiment log
docs/           report, technical documentation, speaker script, prep notes
```
