# Medical triage NLP

Classifies a patient's complaint (Russian, Kazakh, mixed) by **urgency** and **specialist**. No diagnosis — by design.

## Files
| File | What |
|---|---|
| `app.py` | Streamlit demo: type a complaint, see urgency, specialist, extracted facts and model confidence |
| `triage_project.ipynb` | Main notebook: preprocessing, models, evaluation |
| `triage_dataset.csv` / `triage_holdout.csv` | Dataset and holdout set (read by relative path) |
| `data_real/*.jsonl` | Real-data train/dev/test split |
| `embeddings_e5_small.npz` | Precomputed e5-small embeddings |
| `scripts/` | Data generation, merging, NER gold, embedding experiments, deck builder |
| `triage_project_final.pptx` | Presentation (14 slides) |
| `backup_deck_short_2026-11-09.pptx` | Short backup deck |
| `DEFENCE_EN.md` | Defence script |
| `PREP_RU.md` | Prep notes in Russian: every metric and term explained with the project's numbers |

## Run
```bash
pip install -r requirements.txt
jupyter notebook triage_project.ipynb
```

## Demo
```bash
streamlit run app.py
```
Opens at http://localhost:8501. First load trains the models from the notebook (~30 s), then every answer is instant.
The app executes the notebook's own cells, so it always shows exactly what the notebook computes.
