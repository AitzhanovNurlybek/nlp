# Technical documentation

## 1. Pipeline

```mermaid
flowchart LR
    A[Raw complaint<br/>ru / kk / mixed] --> B[clean_text<br/>lower-case, keep 9 Kazakh letters]
    B --> C[typo repair<br/>typo_fix.py]
    C --> D[language ID<br/>word-level char n-gram model]
    C --> E[fact extraction<br/>pymorphy3 lemmas · Kazakh stems · negation]
    C --> F1[TF-IDF char 3-5 grams]
    C --> F2[XLM-R tokenizer<br/>token IDs + attention mask]
    F1 --> G1[Logistic regression / linear SVM<br/>baseline]
    F2 --> G2[multilingual-e5-small<br/>12 layers → mean pool → linear<br/>proposed]
    G1 --> H[probabilities / scores]
    G2 --> H
    H --> I[danger phrases: may only RAISE urgency]
    I --> J[confidence below threshold → therapist first]
    J --> K[urgency + doctor + facts]
```

Two classification tasks share this pipeline:

| task | input | output | labels | data |
|---|---|---|---|---|
| **urgency** | complaint text | 1 of 3 levels | routine · urgent · emergency | our complaints (the only data with urgency labels) |
| **doctor** | complaint text (non-emergency) | 1 of 11 doctors | therapist, cardiologist, neurologist, gastroenterologist, dermatologist, ENT, orthopedist, rheumatologist, endocrinologist, gynaecologist, urologist | ours + RuMedTop3 + MedQA |

Emergencies are not routed to a doctor: they go to an ambulance.

## 2. Where everything is

| what | file |
|---|---|
| data sources, label maps, leakage-aware split | `src/data.py` |
| text normalisation | `src/text.py` |
| baseline model (TF-IDF + LR / SVM) | `src/baseline.py` |
| proposed model, training loop, checkpointing | `src/transformer.py` |
| metrics (macro F1, bootstrap CI) | `src/metrics.py` |
| build the dataset and the split | `scripts/prepare_data.py` |
| download the forum data | `scripts/fetch_medqa.py`, RuMedTop3: `scripts/fetch_rumedtop3.py` |
| training configs (all hyperparameters) | `configs/*.json` |
| training entry point | `train.py` |
| evaluation entry point (the only code that reads test) | `evaluate.py` |
| checkpoints | `checkpoints/<config name>/` |
| experiment record | `results/experiments.csv` |
| all metrics, plots, error analysis | `results/` |
| language ID, fact extraction, danger phrases (component analysis) | `triage_project.ipynb` |
| demo | `app.py` |

## 3. Reproduce

```bash
pip install -r requirements.txt
python run_all.py              # fetch forum data -> prepare data & split -> evaluate committed models (~10 min)
python run_all.py --train      # ... retraining all four models first (~1.5 h on CPU)
streamlit run app.py
```

Step by step: `scripts/fetch_medqa.py` (266 MB, not redistributed; SHA-256 checked) → `scripts/prepare_data.py` → `train.py --config configs/<run>.json` × 4 → `evaluate.py`. RuMedTop3 is already in `data_real/` (`scripts/fetch_rumedtop3.py` re-downloads it).

Seeds are fixed (`seed: 42` in every config; NumPy, PyTorch and Python `random` are seeded; the split uses `random_state=42`). The split is committed as `data/processed/split_ids.csv`; `prepare_data.py` compares the split it builds with it and prints `IDENTICAL` or `DIFFERS`.

**Checkpoints.** All four trained models are in the repository. Baselines: `checkpoints/*_baseline/model.joblib`. Transformers: `checkpoints/*_transformer/model_trainable.pt` (~86 MB) — every trained weight; the frozen token-embedding matrix (~380 MB) is identical to the pretrained one, so it is not stored and is loaded from `intfloat/multilingual-e5-small`. Verified: predictions from the slim checkpoint equal those of the full 470 MB state dict (max probability difference 0.0). `results/experiments.csv` stores the SHA-256 prefix of each checkpoint behind the reported numbers. Loading: `src.transformer.load(config, labels, "checkpoints/<run>/model_trainable.pt")`.

**External model.** `intfloat/multilingual-e5-small` is downloaded from Hugging Face on first use (~470 MB, MIT licence).

## 3b. Dataset card

**Labels.**

| label | definition |
|---|---|
| `routine` | a planned visit is fine (check-ups, mild long-standing complaints) |
| `urgent` | should be seen within days (acute but not life-threatening) |
| `emergency` | call an ambulance now (loss of consciousness, stroke signs, chest pain into the arm, breathing trouble …); no doctor is chosen |
| doctor | one of 11: therapist, cardiologist, neurologist, gastroenterologist, dermatologist, ENT, orthopedist, rheumatologist, endocrinologist, gynaecologist, urologist |

**How labels were obtained.** Ours: by construction, from the symptom template a complaint was written from. RuMedTop3: ICD-10 code → doctor, code by code (`ICD_TO_DOCTOR` in `src/data.py`; 6 298 of 6 360 complaints map). Forum: section → doctor (`MEDQA_SECTION_TO_DOCTOR` in `scripts/prepare_data.py`; questions of 40–700 characters, at most 800 per doctor, sampled with seed 42).

**Splits after de-duplication and the leakage filter** (`results/data_card.json`):

| source | train | val | test | external | labels |
|---|---|---|---|---|---|
| ours | 4 466 | 934 | 936 | — | urgency + doctor (6) + language |
| ours, different wording | — | — | — | 680 | urgency + doctor (6) + language |
| RuMedTop3 | 4 643 | 741 | 731 | — | doctor (11) |
| forum | 6 025 | 1 293 | 1 292 | — | doctor (11) |
| **total 21 741** | | | | | |

Urgency in training: routine 2 010 · urgent 1 933 · emergency 523 (12%). Languages in our data: Russian, Kazakh, mixed. Missing values: none after cleaning (empty forum questions are dropped).

## 4. Leakage prevention

1. **Exact duplicates** (after `clean_text`) are removed inside and across sources.
2. **Near-duplicates inside a source**: complaints whose character 3–5-gram TF-IDF cosine is ≥ 0.8 are linked; connected components form groups; `StratifiedGroupKFold` (20 folds: 14 train, 3 validation, 3 test; stratified on urgency × language, or on doctor) keeps every group inside one split.
3. **Near-duplicates across sources and in official splits**: any validation, test or external text with cosine ≥ 0.8 to any training text is removed from evaluation. This also removes leakage that ships inside RuMedTop3's own train/dev/test files.
4. The result is verified and recorded in `results/data_card.json` (`max_similarity_to_train_after_filter`: the highest similarity of any evaluation text to the training set, per split).
5. Model selection (C, epochs, confidence threshold) uses validation only; `evaluate.py` is the only code that reads test, once, after all choices are fixed.

## 5. Model and training configuration

See `configs/*.json` (the values below are copied from them).

| | baseline | proposed |
|---|---|---|
| representation | TF-IDF, character 3–5-grams within word boundaries, no length limit | XLM-R SentencePiece tokens, vocabulary 250 002, `"query: "` prefix, max 128 tokens (truncation), dynamic padding per batch, attention mask |
| model | urgency: multinomial logistic regression; doctor: one-vs-rest linear SVM | multilingual-e5-small: 12 Transformer layers, hidden 384, 12 heads → mean pooling over the attention mask → dropout 0.1 → linear layer |
| parameters | one weight per n-gram per class | 117.7 M total; 21.4 M trainable (token-embedding matrix frozen) |
| loss | cross-entropy (LR) / squared hinge (SVM), balanced class weights | cross-entropy, balanced class weights |
| optimiser | lbfgs (LR) / liblinear (SVM) — closed-form-style solvers, no epochs | AdamW, lr 5e-5, weight decay 0.01 (not on biases / LayerNorm), gradient clipping 1.0 |
| schedule | — | linear warm-up over 10% of steps, then linear decay |
| batch / epochs | — | 32; up to 6 (urgency) / 4 (doctor) epochs; early stopping on validation macro F1 (patience 2 / 1) |
| selection | C from a grid, best validation macro F1 | epoch with best validation macro F1 |
| regularisation | L2 (C) | dropout 0.1, weight decay, early stopping, frozen embeddings |
| seed | 42 | 42 |

Hardware: Intel Core i5-11400H (6 cores / 12 threads), 16 GB RAM, **no GPU**; Windows 11, Python 3.14.2, PyTorch 2.14.1 (CPU).

| run | train / val complaints | selected | training time | inference per complaint |
|---|---|---|---|---|
| urgency baseline | 4 466 / 934 | C = 50 | 15 s | 0.7 ms |
| doctor baseline | 14 611 / 2 857 | C = 0.25 | 47 s | 0.8 ms |
| urgency Transformer | 4 466 / 934 | epoch 4 of 6 (early stop) | 12 min | 14 ms |
| doctor Transformer | 14 611 / 2 857 | epoch 4 of 4 | 59 min | 15 ms |

Exact values: `results/experiments.csv` (training), `results/metrics.json` (`latency_ms_per_complaint`). One run per configuration (one seed); run-to-run variation is approximated by the 95% bootstrap intervals over the test set.
