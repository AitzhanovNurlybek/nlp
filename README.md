# Medical triage NLP

Reads a patient's complaint in Russian, Kazakh, or both in one sentence, and answers two things: **how urgent** (routine / urgent / emergency) and **which doctor** (eleven specialists; a therapist when the model is not sure). No diagnosis — by design.

## Data

| Source | Size | Labels |
|---|---|---|
| `triage_dataset.csv` — our complaints (synthetic) | 6 387 = 4 470 train · 958 validation · 959 test | urgency, doctor, language |
| `triage_holdout.csv` — ours, same conditions in different words | 682 | urgency, doctor, language |
| `data_real/*.jsonl` — RuMedTop3, real patient complaints (Sber AI Lab, Apache-2.0) | 6 360; 6 298 used = 4 645 train · 836 dev · 817 test | ICD-10 code → doctor |

## Key results

| | |
|---|---|
| Urgency, macro F1 on the kept-aside set | 0.757 (emergencies caught 0.791) |
| Doctor, eleven-way macro F1 on real complaints (817) | 0.78 |
| Language detection, validation | ru 1.00 · kk 1.00 · mixed 0.82 |
| Facts vs hand-annotated gold standard (60) | symptoms precision 0.95 · recall 0.54 |

## Files

| File | What |
|---|---|
| `triage_project.ipynb` | Main notebook: preprocessing, language detection, fact extraction, models, all tests |
| `typo_fix.py` | Spelling repair before the fact layer (vocabulary from the training split; Kazakh untouched) |
| `app.py` | Streamlit demo: urgency, doctor, model confidence, extracted facts |
| `run_demo.bat` | Starts the demo on Windows (expects the `medassist` venv) |
| `embeddings_e5_small.npz` | Precomputed e5-small embeddings for the comparison test |
| `scripts/` | Data generation, NER gold standard, embedding experiment, `build_deck.js` (builds the deck) |
| `triage_project_final.pptx` | Presentation: 15 slides + 5 appendix slides |
| `DEFENCE_EN.md` | What to say on each slide, likely questions, numbers cheat sheet |
| `PREP_RU.md` | Prep notes in Russian: every metric and term explained with the project's numbers |
| `backup_deck_short_2026-11-09.pptx` | Older short deck |

## Run

```bash
pip install -r requirements.txt
jupyter notebook triage_project.ipynb     # full run: under two minutes
```

## Demo

```bash
streamlit run app.py
```

Opens at http://localhost:8501. The first load trains the models from the notebook (~30 s), then every answer is instant. The app executes the notebook's own cells, so it shows exactly what the notebook computes. After changing the notebook, restart the app — it caches the loaded models.

## Rebuild the deck

```bash
npm install pptxgenjs@3.12.0
node scripts/build_deck.js
```
