# Patient triage from free-text complaints in Russian and Kazakh

Project report. Technical details and reproduction steps: `docs/TECHNICAL.md`. All numbers below are produced by `evaluate.py` (`results/metrics.json`) or by the notebook (`results/components.json`).

## 1. Problem statement and task definition

A patient writes what bothers them — in Russian, in Kazakh, or mixing both in one sentence, which is how people in Kazakhstan often write. The system answers two questions a clinic's first-contact desk answers:

| | |
|---|---|
| **Task A — urgency** | text classification, 3 classes: `routine`, `urgent`, `emergency` |
| **Task B — doctor** | text classification, 11 classes: therapist, cardiologist, neurologist, gastroenterologist, dermatologist, ENT, orthopedist, rheumatologist, endocrinologist, gynaecologist, urologist; emergencies are sent to an ambulance instead |
| **Input** | one free-text complaint (raw string) |
| **Output** | urgency level, doctor (or "therapist first" when the model is not sure), the model's confidence, and the extracted facts behind the decision (symptoms, body parts, duration, denied symptoms) |
| **Intended users** | a clinic's registration desk or booking chatbot, as decision support; not patients self-triaging, not a diagnosis |
| **Success criteria** | high **emergency recall** (a missed emergency is the costly error), good **macro F1** on text the model was not tuned on, and on real patients' text |

The system does not diagnose; that boundary is deliberate.

## 2. Approach and baseline (rationale)

The **baseline** is the standard strong method for short-text classification: TF-IDF over character 3–5-grams with a linear classifier. Character n-grams handle Russian and Kazakh morphology (endings change constantly) and typos without a language-specific tokenizer.

The **proposed model** is a pretrained multilingual Transformer, `intfloat/multilingual-e5-small`, fine-tuned end to end for each task. Its XLM-R tokenizer covers Kazakh, and contextual representations should generalise beyond the exact phrasing seen in training. A third row, the **majority-class** predictor, gives the floor.

Around the classifiers sit components that make the output checkable: word-level language identification, rule-based fact extraction (pymorphy3 lemmas for Russian, stems and endings for Kazakh, negation handling), danger phrases that may only raise urgency, and a confidence threshold that routes unsure cases to a therapist.

## 3. Data

| source | what | labels | licence |
|---|---|---|---|
| **ours** (`data/triage_dataset.csv`) | complaints written by the team from symptom templates, paraphrased; Russian, Kazakh, mixed | urgency + doctor (6) | own |
| **ours_holdout** (`data/triage_holdout.csv`) | the same conditions written separately, in deliberately different words | urgency + doctor | own |
| **RuMedTop3** (Sber AI Lab, MedBench) | real outpatient complaints with an ICD-10 code | doctor, mapped from ICD-10 code by code | Apache-2.0 |
| **MedQA** (`blinoff/medical_qa_ru_data`) | real patient questions from a Russian medical forum, with the forum section | doctor, mapped from the forum section | not stated; used for coursework only, not redistributed |

Urgency labels exist only in our own data: no public Russian or Kazakh corpus has them, and urgency does not follow from a diagnosis. Sizes, splits, label and language distributions: `results/data_card.json` and section 6.

## 4. Preprocessing and leakage prevention

1. `clean_text`: lower-case; keep Russian letters, the nine Kazakh-specific letters (ә ғ қ ң ө ұ ү һ і), digits and basic punctuation; collapse whitespace. An earlier version dropped the Kazakh letters and silently corrupted every Kazakh complaint.
2. Typo repair (`src/typo_fix.py`): an unknown Russian word becomes the most frequent training word one edit away (two for 6+ letters); Kazakh words are never changed.
3. Exact duplicates removed. Near-duplicates (character 3–5-gram TF-IDF cosine ≥ 0.8) are grouped and each group is kept inside one split; any evaluation text still ≥ 0.8 to a training text is removed. With a plain random split, 33% of our test complaints had such a near-twin in training.
4. No stop-word removal and no stemming for the classifiers: character n-grams and subword tokens carry morphology themselves, and words like «не», «нет», «без» are exactly what negation depends on.

## 5. Models and training

See `docs/TECHNICAL.md` §5 for the full configuration table. In short: the baseline chooses its regularisation C on validation macro F1; the Transformer is fine-tuned with AdamW (lr 5e-5, weight decay 0.01), linear warm-up and decay, batch 32, max 128 tokens, cross-entropy with balanced class weights, token-embedding matrix frozen (21.4 M of 117.7 M parameters trained), early stopping on validation macro F1, seed 42. CPU only.

## 6. Results

All numbers: macro F1 on held-out data never used for any choice, with a 95% bootstrap interval (1 000 resamples). Full table: `results/results_table.md`.

| model | urgency, test (936) | urgency, new wording (680) | emergency recall, new wording | doctor, all test (2 848) | doctor, RuMedTop3 (731) | doctor, forum (1 292) |
|---|---|---|---|---|---|---|
| majority class | 0.205 | 0.188 | 0.000 | 0.022 | 0.033 | 0.015 |
| TF-IDF baseline | 0.964 (0.947–0.979) | 0.721 (0.688–0.753) | 0.720 | **0.785** (0.769–0.800) | 0.758 | **0.698** |
| fine-tuned Transformer | **0.986** (0.977–0.994) | **0.743** (0.709–0.773) | **0.752** | 0.781 (0.764–0.795) | **0.762** | 0.683 |

**Urgency.** The Transformer is ahead on both sets and catches more emergencies (test: 0.991 against 0.901 emergency recall; new wording: 0.752 against 0.720). On new wording no emergency was called routine; the errors are emergencies called urgent (40 of 161) and, more often, routine complaints called urgent (125 of 268) — the model errs on the side of caution.

**Doctor.** A tie: the intervals overlap on every set. The baseline is about 20× faster (0.75 ms against 15 ms per complaint on CPU). The Transformer's validation loss was still falling at its last epoch (4 epochs, 59 min on CPU), so it is likely under-trained; more epochs or a GPU are the obvious next experiment.

**Confidence rule.** With the threshold chosen on validation, the doctor model answers 86% of test complaints at accuracy 0.86 (0.79 without the rule) and sends the rest to a therapist first.

**Training.** Urgency Transformer: best validation macro F1 0.993 at epoch 4 of 6 (early stopping), 12 min. Doctor Transformer: 0.779 at epoch 4 of 4, 59 min. Baselines: C = 50 (urgency) and 0.25 (doctor), chosen on validation, 15 s and 47 s. Curves: `results/curves_both.png`, `results/learning_curve_*.png`.

**Our own test set flatters every model** (0.96–0.99): even after removing near-duplicates its complaints come from the same templates as training. The informative numbers are the new-wording set and the two real sources.

## 7. Error analysis

`results/error_analysis.md` lists the most confident correct and wrong predictions; `results/confusion_*.png` the full matrices.

- **Doctor, most confused pairs:** neurologist → orthopedist (56), orthopedist → rheumatologist (39), therapist → ENT (25), therapist → gastroenterologist (22), therapist → cardiologist (18). These are clinically plausible: back pain radiating into a leg is coded as an orthopedic condition but routinely seen by a neurologist; joint pain sits between orthopedics and rheumatology; the therapist has no symptom profile of its own and absorbs what the others reject.
- **Hardest doctor:** rheumatologist (F1 0.63) — the smallest class (119 test complaints) and the one closest to orthopedics. Best: gastroenterologist (0.88).
- **Urgency:** mistakes are between neighbouring levels. Confident errors are short complaints whose words point to a more serious level than their label («боль в ухе несильная после купания» labelled routine, predicted urgent).
- **How we investigate a failure:** nearest training complaints (is there a near-identical one with another label?), the extracted facts, the tokens that drive the score, and whether the label itself — an ICD code or a forum section — is right for the text.

## 8. Limitations and ethics

- Our complaints are synthetic; no clinician and no native Kazakh speaker has reviewed them.
- Urgency has never been measured on real patients' text: no labelled data exists.
- The five doctors added from real data have no Kazakh examples.
- The gold standard for the fact layer is 60 complaints annotated by one person.
- The danger-phrase list is not a medical triage protocol and is not aligned with any ministry protocol.
- Decision support only: the system does not diagnose, and its output must be checked by staff.
- Forum texts may contain personal details written by their authors; they are not redistributed, not quoted in the report, and only their ids are committed.
