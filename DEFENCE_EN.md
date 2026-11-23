# Defence script

For `triage_project_final.pptx`, 20 slides: 1–15 the talk, 16–20 the Appendix (backup slides for questions). The grey block on each slide is the text to read; **bold** is what must be said. Every number is from the notebook's latest run. The talk takes about 9–10 minutes with the demo. Russian prep with every term explained — `PREP_RU.md`.

Before the talk: start the demo (`run_demo.bat`) — the first load takes about 30 seconds.

---

## 1 — Title (15 s)

> **A person writes what hurts. The system answers two things: how urgent it is, and which doctor to see.**

> Three urgency levels and eleven doctors. It works on Russian, Kazakh, and complaints that mix both in one sentence. It does not diagnose — that boundary is deliberate.

## 2 — How it works (35 s)

> Five steps. Clean the text. Detect the language. Pull out the facts: what hurts, where, for how long, and what the patient denies. Judge urgency. Choose the doctor — and when the model is not sure, send the patient to a therapist first instead of guessing.

> **On top sits a list of danger phrases. It can only raise urgency, never lower it. A false alarm costs a wasted trip; a missed emergency can cost a life. The errors are not symmetrical, so the handling is not either.**

## 3 — The data (35 s)

> Three sources. 6 387 complaints we wrote ourselves, split into three parts: to learn from, to choose settings, and to test once. 682 more kept aside, describing the same conditions in different words. And 6 360 real patient complaints from RuMedTop3, an open corpus released by Sber's AI lab.

> **Our own complaints are synthetic: no doctor and no native Kazakh speaker has reviewed them. That is why the real complaints matter — they are the only text in the project nobody here wrote.**

If asked how the real complaints are used: each has a diagnosis code; we mapped the codes to doctors one by one. 6 298 of 6 360 map onto our eleven doctors — 4 645 to train, 836 to choose the threshold, 817 to test.

## 4 — How we test (35 s)

> Each test set answers a different question. Settings are chosen on validation only, so its score is not an estimate of anything. The test set is read once, at the end. All splits keep the same share of urgency levels and languages.

> **The test set is worded like the training data, so it flatters us. The numbers to judge us on are the kept-aside set and the real complaints.**

## 5 — Language (30 s)

> The language is detected word by word. A small model learned what Russian and Kazakh spelling looks like — which letter sequences occur — so «давление» is recognised as Russian even though every one of its letters also exists in Kazakh.

> **Russian and Kazakh are told apart perfectly. Sentences that mix both are the hard case: 82 percent are recognised as mixed.** For extracting facts a looser check is used, so a Russian fragment inside a Kazakh sentence still goes through the Russian extractor.

## 6 — The facts (40 s)

> For every complaint the system pulls out what hurts, where, for how long, and what the patient denies. «Температуры нет» is recognised as denied, not as a symptom. The point is not accuracy: a doctor can check what the decision rests on.

> **Checked against 60 complaints we annotated by hand: of the symptoms it reports, 95 percent are right; of all symptoms in the text, it finds 54 percent. It is right about what it says and silent about half of what is there — people describe symptoms in hundreds of ways.**

Body parts: precision 0.95, recall 0.88. Duration: found in 16 of 22 complaints that state one.

## 7 — Urgency (35 s)

> The text is cut into pieces of three to five letters, each piece weighted by how telling it is, and a logistic regression gives a probability for each urgency level. Its setting was chosen on validation by one criterion: catch as many emergencies as possible.

> **Judge it on the kept-aside set: 0.76 overall, and 79 percent of emergencies caught on wording it has never seen. The 0.98 on the test set is mostly recognition of familiar phrasing.**

By language on the kept-aside set: Russian 0.73, Kazakh 0.77, mixed 0.93.

## 8 — The confusion matrix (40 s)

> Rows are the truth, columns are what the system said; the dark diagonal is correct. Of 163 real emergencies, 129 were caught, 30 called urgent, 4 routine. Of 145 emergency alarms, 129 were right.

> **Almost all mistakes are between neighbouring levels: routine and urgent are confused 125 times, emergency and routine only 9. The most dangerous cell — an emergency called routine — holds 4 of 682.**

## 9 — The safety layer (30 s)

> The danger phrases are patterns on word stems in both languages — loss of consciousness, chest pain into the arm, trouble breathing. If one fires, urgency becomes emergency; it can never be lowered.

> **Measured on their own, the phrases catch 72 percent of emergencies; the model catches 98. So the model carries the safety, and the phrases are a backstop for the cases it misses. They raise some false alarms — for triage that is the right direction.**

## 10 — The doctor (45 s)

> A linear SVM chooses among eleven doctors: the six from our data, plus orthopedist, rheumatologist, endocrinologist, gynaecologist and urologist, learned from real complaints. When the gap between the top two doctors is small, the system does not guess — the patient goes to a therapist first.

> **On 817 real complaints it has never seen, macro F1 is 0.78. Specialties with their own vocabulary are easiest; the therapist is hardest, because it has no symptom profile of its own. Most confusion is between neurologist and orthopedist — back pain into the leg, which polyclinics also send to both.**

## 11 — Which data to train on (40 s)

> We trained the same doctor model on three different data sets and tested each on both kinds of text. Trained on our complaints only, it gets 0.65 on real ones. Add two thousand real complaints, and it gets 0.85 — losing only three points on ours.

> **Trained on real notes alone, it gets 0.86 on real text and 0.32 on ours. Clinical notes and booking-form complaints are different kinds of text; a model learns the kind it is shown. That is why the final model is trained on both.**

(These are six-doctor models, so 0.85 here and 0.78 on slide 10 are not comparable: eleven choices are harder than six.)

## 12 — Typos (35 s)

> We added a typo to every third word of the kept-aside set. The models barely notice — they read pieces of words — but the fact layer and the danger phrases match whole words, so a spelling repair runs first: an unknown word becomes the nearest known one.

> **With the repair, urgency and emergency recall return to their clean-text level, and on clean text nothing changes. Kazakh words are never touched — «танауым», nose, must not become «тамағым», throat.**

Numbers: urgency 0.740 → 0.764, emergencies caught 0.742 → 0.791.

## 13 — A bigger model (35 s)

> We compared our models with sentence embeddings — a multilingual model that represents meaning rather than spelling. Expectation: meaning should not care how a complaint is worded.

> **On urgency and on choosing the doctor, our simpler models win. Our complaints are built from set phrases, so exact words are the strongest clue, and embeddings abstract them away. Embeddings win on catching emergencies and on Kazakh — where exact words help least.**

Numbers: urgency 0.757 vs 0.708; emergencies 0.791 vs 0.816; doctor 0.840 vs 0.755.

## 14 — Limitations (30 s)

> We state these ourselves. The data we wrote has not been reviewed by a doctor or a native Kazakh speaker. Urgency could not be tested on real complaints, because no public Russian or Kazakh corpus carries urgency labels.

> **The next step is clinical: a physician annotating urgency on real complaints, a native speaker reviewing the Kazakh, and a second annotator for the gold standard. The system does not diagnose, and it is not a replacement for a triage protocol.**

## 15 — Live demo (60–90 s)

> The demo runs the notebook's own code, so what you see is exactly what was measured. It shows the urgency, the doctor, how sure the models are, and the facts the decision rests on.

Click the example buttons, do not type:
1. **«Горло, без температуры»** — fever is in "denies", not in symptoms.
2. **«Смешанный: грудь → рука»** — language: mixed; the danger phrase raises it to emergency.
3. **«Поясница (ортопед)»** — one of the new doctors.
4. **«Реальная запись (RuMedTop3)»** — a real clinical note, blood pressure 150/100 → cardiologist.
5. If time: **«С ошибками»** — «понято как: болит голова и температура уже неделю». Switch "Исправлять опечатки" off — the symptoms disappear.

If someone types English: *"It refuses on purpose — the models never saw English, and a confident answer would be a guess."*

---

## Appendix — open when asked

| slide | open it when asked |
|---|---|
| 17 — A | "What are precision and recall?" |
| 18 — B | "What is F1 / macro F1? Why not accuracy?" |
| 19 — C | "How do the models work? What is TF-IDF?" |
| 20 — D | "What is NER / a lemma / the gold standard?" |
| 8 | "Where does the model make mistakes?" |

---

## Likely questions

**"Why is the test 0.98 but the kept-aside set 0.76?"**
> The test set is worded like the training data; the kept-aside set is not. The gap measures how much of the high number is recognition of familiar phrasing, which is why we report 0.76.

**"Isn't 0.78 on real complaints low?"**
> It is eleven doctors on text nobody here wrote — clinical shorthand, typos, abbreviations. The hardest pairs are genuinely ambiguous, like neurologist and orthopedist for back pain.

**"Why not a bigger model?"**
> We tested sentence embeddings and they lost on our data, 0.708 against 0.757. The useful clues here are exact words, which they abstract away.

**"Why recall on emergencies, not accuracy?"**
> The errors are not symmetrical. A missed emergency can cost a life; a false alarm costs a trip. Accuracy treats them the same.

**"How do you know you did not tune on the test?"**
> Settings are chosen on validation only. The test set is read once. For the real complaints, the threshold is chosen on the dev file and the score reported on the test file.

**"Why wasn't urgency tested on real data?"**
> The real corpus has diagnoses only, and urgency does not follow from a diagnosis. No public Russian or Kazakh corpus has urgency labels.

**"Does it diagnose?"**
> No. Only urgency and which doctor. That boundary is deliberate.

**"How long does the notebook take?"**
> Under two minutes, no errors.

---

## Numbers cheat sheet

| | value |
|---|---|
| Our complaints / split | 6 387 = 4 470 learn · 958 choose · 959 test |
| Kept aside (different words) | 682 |
| Real complaints (RuMedTop3) | 6 360; 6 298 used = 4 645 · 836 · 817 |
| Languages in our data | ru 4 995 · kk 1 067 · mixed 325 |
| Language detection, validation | ru 1.00 · kk 1.00 · mixed 0.82 (recall) · accuracy 0.99 |
| Facts, gold standard (60) | symptoms P 0.95 / R 0.54 · body parts 0.95 / 0.88 · duration 16 of 22 |
| Urgency macro F1: validation / test / kept aside | 0.988 / 0.983 / **0.757** |
| Emergencies caught | 0.982 / 0.982 / **0.791** |
| Kept aside by language | ru 0.73 · kk 0.77 · mixed 0.93 |
| Confusion matrix | 129 of 163 caught; 145 alarms, 129 right; emergency→routine 4 of 682 |
| Danger phrases alone (validation) | recall 0.72 · precision 0.75 (model: 0.98) |
| Doctor, 11 doctors | **0.78** real test (817) · 0.80 kept aside · 0.98 validation |
| Best / hardest doctors | gynaecologist 0.93 · therapist 0.64 |
| Which data (six doctors), real / ours | ours 0.65 / 0.84 · ours+real **0.85** / 0.81 · real 0.86 / 0.32 |
| Typos in every 3rd word | urgency 0.740 → 0.764 · emergencies 0.742 → 0.791 |
| Embeddings vs ours | urgency 0.708 vs 0.757 · emergencies 0.816 vs 0.791 · doctor 0.755 vs 0.840 |

## What not to say

- Do not call 0.98 the result. The numbers to lead with: **0.76** urgency on the kept-aside set, **0.79** emergencies caught, **0.78** doctor on real complaints.
- Do not say "the system diagnoses" — only urgency and which doctor.
- Do not say it is aligned with the Ministry of Health.
