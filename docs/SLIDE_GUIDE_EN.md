# Slide guide — what each slide means and what to say

For the two of us, to prepare for the defence. Each slide has three parts:
**What it shows** · **How to read it** · **Say** (lines to say out loud).
Exact numbers are also in `docs/DEFENCE_EN.md`, which is generated from `results/`.

---

## 1 · Title

**Say:** "A patient writes what hurts. Our system answers two questions: how urgent is it, and which doctor should the patient see. It is decision support for a clinic's front desk. It does not diagnose."

---

## 2 · Task

**What it shows:** two text-classification tasks on the same input.

- Input: the raw complaint, in Russian, Kazakh, or a mix of both.
- Task A, urgency, 3 classes: **routine** (a planned visit), **urgent** (see a doctor soon), **emergency** (call an ambulance).
- Task B, doctor, 11 classes: therapist, cardiologist, neurologist, gastroenterologist, dermatologist, ENT, orthopedist, rheumatologist, endocrinologist, gynecologist, urologist.

**Say:** "The most expensive mistake is a missed emergency, so emergency recall is our first success criterion."

---

## 3 · Data — 21 741 complaints, 4 sources

**What it shows:** four cards, one per source.

| card | what it is | where the label comes from |
|---|---|---|
| 6 336 | our complaints, written from symptom templates | set when the complaint was written: urgency + doctor |
| 680 | the same situations, written in different words | a separate external test set |
| 6 115 | **RuMedTop3**: real outpatient notes (github.com/sb-ai-lab/MedBench, Apache-2.0) | ICD-10 diagnosis code → doctor (for example I10 → cardiologist) |
| 8 610 | **medical forum**: real patients' questions | forum section → doctor ("Cardiology" → cardiologist) |

**Where the 8 610 forum questions come from** (likely question):

- The dataset is `blinoff/medical_qa_ru_data` on Hugging Face: 190 335 questions from a Russian medical forum. Each question sits in a section.
- We kept only the 11 sections that match our 11 doctors, and texts of 40–700 characters.
- We sampled up to 800 questions per doctor (seed 42), so gynecology does not take over the data. That is at most 8 800.
- After removing duplicates and leaked texts, 8 610 are left.
- Its licence is not stated, so the texts are not in our Git repository. `scripts/fetch_medqa.py` downloads the file and checks its SHA-256 checksum.

**Say:** "Half of the data we wrote ourselves, half is real text from patients and clinics. **Urgency labels exist only in our own data — no public dataset has them.**"

If asked about class balance: emergencies are 12% of the urgency labels. So we use balanced class weights and macro F1.

---

## 4 · Splits — train 70% · validation 15% · test 15%, no leakage

**What it shows:** three cards (train 70% — the model learns · validation 15% — we choose settings · test 15% — final score, used once) and two numbers: 30% near-copies with a random split, 0% with ours. The histogram is in Appendix I, for questions.

**How to read the histogram (Appendix I):**

- X axis: how similar a test complaint is to its most similar training complaint. 1.0 means a copy.
- Orange = random split (before). There is a big hill to the right of the 0.8 line: 30% of test complaints almost exactly matched a training complaint. The score was too high because the model had already seen them.
- Blue = our group split (now). Nothing is to the right of 0.8.

**What we did:** complaints with similarity ≥ 0.8 (character 3–5-gram TF-IDF, cosine) are put into one group. A whole group always goes into one split. Then any validation or test text with similarity ≥ 0.8 to any training text is removed. This filter also removed 181 near-copies inside RuMedTop3's own official split.

**Say:** "With a random split, 30% of test complaints had a near-copy in training. With our group split — 0%."

---

## 5 · From text to model input — clean → repair typos → tokens

**What it shows:** the preprocessing steps on the left, and a real complaint turned into tokens on the right.

1. **Clean:** lower-case; keep Russian and Kazakh letters, digits and basic punctuation.
2. **Fix typos:** "балит галава" → "болит голова". This only changes Russian words that are not in the dictionary. Kazakh words are never changed.
3. Then the two models go different ways:
   - **3a Baseline:** pieces of 3–5 letters → a TF-IDF vector.
   - **3b Transformer:** subword tokens → token IDs → attention mask.

### What is TF-IDF (likely question)

1. We cut every complaint into small letter pieces of 3–5 characters inside each word. For example "болит" gives "бол", "оли", "лит", "боли", "олит", "болит", and so on.
2. Every possible piece is one column in a very wide table. One complaint becomes one row of numbers.
3. The number in each cell is **TF × IDF**:
   - **TF — term frequency:** how many times this piece appears *in this complaint*.
   - **IDF — inverse document frequency:** how *rare* this piece is across *all* complaints. A piece that is almost everywhere (like "ит ") gets a weight close to zero. A rare, informative piece (like "серд", "сыпь", "онем") gets a big weight.
4. **How to read it:** a high TF-IDF value means the piece is frequent in this complaint but rare in others, so it is typical of this complaint.
5. The row is normalised to length 1. Then the linear model multiplies each number by a learned weight and adds them up, once per class. The class with the highest score wins.

**Why letter pieces and not whole words:** "боль", "боли" and "болит" share pieces, so different word forms still match. A typo breaks only one or two pieces, not the whole word. Kazakh endings are covered too.

**Say:** "TF-IDF turns a complaint into numbers. Each number belongs to a 3–5 letter piece and is weighted by how often the piece appears in this complaint and how rare it is across all complaints."

### The token table on the right

- `<s>` (ID 0) is a special token that marks the start of the text. `</s>` marks the end.
- `▁que` `ry` `:` is the prefix `query: `. The e5 model was trained with this prefix, so we add it to every text. **Expect this question.**
- `▁` means "a new word starts here". "кеудем" becomes `▁ке` + `у` + `дем`.
- **ID** is the token's number in a vocabulary of 250 002 entries (XLM-R SentencePiece tokenizer).
- **Mask = 1** means a real token. In a batch, shorter texts are padded with `<pad>` (ID 1) up to the longest text, and those positions get mask = 0. The model ignores them.
- Texts longer than 128 tokens are cut (truncation).

**Say:** "Short texts in a batch are padded; the attention mask tells the model which tokens are real."

---

## 6 · Models — baseline vs Transformer, same data, same splits

**Baseline:**

- TF-IDF on letter pieces → logistic regression (urgency) or linear SVM (doctor).
- One setting: C, the inverse of regularisation strength (small C = simpler model). It is chosen on validation.
- Trains in seconds.

**Transformer (`intfloat/multilingual-e5-small`):**

1. Token IDs → embeddings: each token becomes a vector of 384 numbers. These are **frozen**.
2. → 12 Transformer layers with self-attention (12 heads). Every token looks at every other token, so the model understands context.
3. → **mean pooling**: the average of all token vectors where mask = 1. This gives one vector for the whole complaint.
4. → dropout 0.1 → linear layer → softmax, which gives one probability per class.
5. Loss: cross-entropy with balanced class weights.

**Why only 21.44 M of 117.65 M weights are trained:** we froze the token-embedding table. That table alone is 250 002 tokens × 384 numbers ≈ 96 M weights. Freezing it makes training faster on a CPU and reduces overfitting.

**Say:** "The baseline is a classic strong method for short texts. The Transformer is a pretrained multilingual model that also knows Kazakh; we add a small output layer and fine-tune it. **We did not assume the Transformer is better — we tested both on the same split.**"

---

## 7 · Training settings — all in `configs/*.json`

**How to read it:** the left column is the Transformer, the right column is the baseline.

- **AdamW, learning rate 0.00005:** a small step, so the pretrained knowledge is not destroyed. Weight decay is 0.01.
- **Warm-up, then linear decay:** for the first 10% of steps the learning rate grows from 0, then it slowly goes down.
- **Batch 32; up to 6 epochs (urgency), 4 (doctor).**
- **Stop rule:** early stopping on validation macro F1. Urgency stops after 2 epochs without improvement (patience 2); doctor after 1 (patience 1).
- **Regularisation:** dropout, weight decay, frozen embeddings. The baseline uses L2 regularisation (C).
- **Baseline solvers:** lbfgs for logistic regression, liblinear for the linear SVM.
- **Time:** CPU only, no GPU. Intel i5-11400H, 16 GB RAM. Urgency Transformer 12 min, doctor Transformer 59 min; baselines 15 s and 47 s.
- **Seed:** 42 everywhere.

**Say:** "After every epoch we check validation and keep the best checkpoint. **Everything ran on a laptop CPU. Seeds are fixed.**"

---

## 8 · Learning curves — loss goes down; we keep the best epoch

**How to read it:**

- Left: cross-entropy loss per epoch. Blue = train, orange = validation.
- Right: validation macro F1 per epoch. The circle marks the selected checkpoint.

**What it shows:**

- **Urgency:** validation loss goes 0.27 → 0.11 → 0.07 → 0.05 and then stays flat. The best validation F1 (0.993) is at epoch 4, so we keep epoch 4.
- **Doctor:** validation loss is still going down at epoch 4 (1.03 → 0.81 → 0.75 → 0.73). The model is **slightly under-trained**. With a GPU we would train longer. Say this honestly if asked.
- **Overfitting** = train loss goes down while validation loss goes up. We do not see that.
- **Underfitting** = both losses stay high and flat.

**Say:** "We keep the epoch with the best validation score, not the last one. **The test set is never used here.**"

---

## 9 · Results on the test set — macro F1, higher is better

**How to read it:**

- Row 1, "always the biggest class": a dummy model that always answers the most common class. It is the floor; any real model must beat it.
- Columns: *urgency test* = our test split; *new wording* = our external set written in other words; *emergencies caught* = emergency recall on new wording; *doctor all test*, then split into *real notes* (RuMedTop3) and *forum*.
- Test sizes are under the table: urgency 936, new wording 680, doctor 2 848.

**Macro F1:** compute F1 for each class separately, then take the simple average. The rare emergency class counts as much as the big ones.

**Say:** "**Urgency: the Transformer is ahead — 0.743 vs 0.721 on new wording — and catches more emergencies. Doctor: a tie — the 95% intervals overlap (0.781 vs 0.785), and the baseline is about 20 times faster.**"

If asked why our own test scores 0.98: our test texts are written in the same style as training. The fair numbers are "new wording" and the real data.

If asked about the intervals: 95% bootstrap confidence intervals, 1 000 resamples of the test set (Appendix H).

---

## 10 · Where the mistakes go — urgency, new wording

**How to read the confusion matrix:** rows = the true class, columns = the model's answer. The diagonal is correct.

- Row *routine*: 142 correct, but 125 called *urgent*. So routine recall is only 0.53. The model plays it safe.
- Row *emergency*: 121 caught, 40 called *urgent*, **0 called routine**.

**How the numbers on the right are computed:**

- Emergency recall = 121 / (0 + 40 + 121) = 121 / 161 = **0.75**: of the real emergencies, how many we caught.
- Emergency precision = 121 / (1 + 6 + 121) = 121 / 128 = **0.95**: of our emergency alarms, how many were right.
- F1 = harmonic mean of the two = 2 × 0.95 × 0.75 / (0.95 + 0.75) ≈ **0.84**.

**Say:** "Most mistakes are between neighbours — routine and urgent. **The dangerous mistake, an emergency called routine, happened 0 times out of 161.**"

---

## 11 · Error examples — what the model gets right and wrong

**How to read it:** ✓ = correct, ✗ = wrong. *conf.* = the model's probability for its answer.

- Wrong at high confidence (0.97) shows the model can be confidently wrong. That is why we also have the abstain rule (Appendix B): below confidence 0.57 the patient goes to a therapist first.
- The most common doctor mistake is neurologist → orthopedist (56 times). It makes medical sense: back pain belongs to both.

**Say:** "To investigate a mistake we look at similar training complaints, the extracted facts, the tokens that drive the score, and whether the label itself is right."

Example to give: "боли в левом подреберье" — true endocrinologist, predicted gastroenterologist at 0.87. The left upper abdomen is a typical gastro complaint, so the label itself may be questionable.

---

## 12 · Live demo

**What to do:** switch to the browser at `localhost:8501`. Start it before the talk with `streamlit run app.py`; the first load takes about 30 s.

1. Ask the examiner for a complaint, or type a new one. The guidelines ask for *unseen* examples.
2. Show it in order: cleaned text → tokens, IDs and attention mask → probabilities per class → confidence → the extracted facts.

**Say:** "The demo uses the same trained models as the results table. **One complaint takes about 14 ms with the Transformer and under 1 ms with the baseline.**"

---

## 13 · Conclusion

**Say:** "**We built a two-task triage model for Russian and Kazakh, with a fair evaluation and a working demo.** The main limit: our labels come from templates, ICD codes and forum sections, not from doctors. The next step is clinical — real complaints with urgency labelled by a doctor."

---

## If they ask you to show something in the repository

| they ask | open |
|---|---|
| training config | `configs/*.json` |
| training code | `train.py`, `src/transformer.py`, `src/baseline.py` |
| evaluation code (the only code that reads test) | `evaluate.py`, `src/metrics.py` |
| checkpoints | `checkpoints/<run>/`; record and hash in `results/experiments.csv` |
| training history | `checkpoints/<run>/history.json`, plots in `results/` |
| dataset and split | `data/`, `src/data.py`, `scripts/prepare_data.py` |
| all numbers | `results/results_table.md`, `results/metrics.json` |
