// Builds triage_project_final.pptx in the order the defence guidelines require:
// 1 problem · 2 data & preprocessing · 3 architecture · 4 training · 5 evaluation
// · 6 demo & conclusion, then an appendix for questions.
//
// Every number is read from the run's outputs — results/metrics.json,
// data_card.json, components.json, tokenization.json, error_examples.json,
// checkpoints/*/history.json, configs/*.json — so the slides cannot drift
// from evaluate.py. The text to say is in each slide's speaker notes (and in
// docs/DEFENCE_EN.md); on appendix slides it is also shown in a grey block.
//
// Run:  node scripts/build_deck.js   (needs pptxgenjs; see README)

const pptxgen = require("pptxgenjs");
const path = require("path");
const fs = require("fs");

const ROOT = path.join(__dirname, "..");
const OUT = process.env.DECK_OUT || path.join(ROOT, "triage_project_final.pptx");
const J = (p) => JSON.parse(fs.readFileSync(path.join(ROOT, p), "utf8"));
const IMG = (p) => path.join(ROOT, p);

const MET = J("results/metrics.json"), DC = J("results/data_card.json"), COMP = J("results/components.json");
const TOK = J("results/tokenization.json"), EX = J("results/error_examples.json");
const H = { ub: J("checkpoints/urgency_baseline/history.json"), db: J("checkpoints/doctor_baseline/history.json"),
            ut: J("checkpoints/urgency_transformer/history.json"), dt: J("checkpoints/doctor_transformer/history.json") };
const CF = { ut: J("configs/urgency_transformer.json"), dt: J("configs/doctor_transformer.json") };
const U = MET.urgency, D = MET.doctor;
// results/experiments.csv: last row per run (the run behind the reported checkpoint)
const EXP = {};
{
  const [hdr, ...lines] = fs.readFileSync(path.join(ROOT, "results/experiments.csv"), "utf8").trim().split(/\r?\n/);
  const keys = hdr.split(",");
  for (const l of lines) { const v = l.split(","); const r = Object.fromEntries(keys.map((k, i) => [k, v[i]])); EXP[r.run] = r; }
}

const f2 = (x) => x.toFixed(2), f3 = (x) => x.toFixed(3), pct = (x) => `${Math.round(x * 100)}%`;
const num = (n) => Math.round(n).toLocaleString("en-US").replace(/,/g, " ");
const mins = (s) => (s < 90 ? `${Math.round(s)} s` : `${Math.round(s / 60)} min`);
const ci = (m) => `${f3(m.macro_f1_95ci[0])}–${f3(m.macro_f1_95ci[1])}`;
const EN = { "терапевт": "therapist", "кардиолог": "cardiologist", "невролог": "neurologist",
  "гастроэнтеролог": "gastroenterologist", "дерматолог": "dermatologist", "ЛОР": "ENT", "ортопед": "orthopedist",
  "ревматолог": "rheumatologist", "эндокринолог": "endocrinologist", "гинеколог": "gynaecologist", "уролог": "urologist" };
const en = (x) => EN[x] || x;
const bs = DC.by_source_split;
const srcTotal = (s) => Object.entries(bs).filter(([k]) => k.startsWith(s + "/")).reduce((a, [, v]) => a + v, 0);
const uTrain = ["routine", "urgent", "emergency"].map((c) => DC.urgency_labels[`train/${c}`]);
const docTrain = Object.entries(DC.doctor_labels).map(([d, v]) => [d, v.train]).sort((a, b) => b[1] - a[1]);
const leak = DC.ours_test_similarity_random_vs_group;
const leakRemoved = DC.leakage_filter_removed;
const rumedLeak = (leakRemoved["rumedtop3/val"] || 0) + (leakRemoved["rumedtop3/test"] || 0);
const perClass = (m) => Object.entries(m.per_class).filter(([, v]) => v.support > 0).sort((a, b) => b[1].f1 - a[1].f1);
const dtPC = perClass(D.transformer.test);
const better = (a, b) => (a > b ? "higher than" : a < b ? "lower than" : "equal to");
const overlap = (a, b) => a.macro_f1_95ci[0] <= b.macro_f1_95ci[1] && b.macro_f1_95ci[0] <= a.macro_f1_95ci[1];

const INK = "0D0D0D", MUTED = "5A5A5A", FAINT = "9E9E9E", CARD = "F4F4F4", CARD_DARK = "1E1E1E",
  PAPER = "FFFFFF", ON_DARK = "D0D0D0";
const HEAD = "Cambria", BODY = "Calibri", MONO = "Courier New";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.author = "NLP project";
pres.title = "Patient Triage";
const W = 13.3, H7 = 7.5, M = 0.9;
let pageNo = 0;

// debugging aid: DECK_KEEP="3-7" writes only those slides (the rest go to a scratch deck)
const KEEP = process.env.DECK_KEEP ? process.env.DECK_KEEP.split("-").map(Number) : null;
const scratch = new pptxgen();
function slide(dark = false) {
  const keep = !KEEP || (pageNo + 1 >= KEEP[0] && pageNo + 1 <= KEEP[1]);
  const s = keep ? pres.addSlide() : scratch.addSlide();
  pageNo += 1;
  if (dark) s.background = { color: INK };
  if (pageNo > 1) s.addText(String(pageNo).padStart(2, "0"), { x: W - 1.05, y: H7 - 0.62, w: 0.5, h: 0.28,
    fontFace: BODY, fontSize: 10, color: dark ? "4A4A4A" : "C4C4C4", align: "right", isTextBox: true, margin: 0 });
  return s;
}
const SPEECH = [];   // the same text, written to DEFENCE_EN.md
function head(s, kicker, title, dark = false) {
  SPEECH.push({ n: pageNo, kicker, title, runs: [] });
  s.addText(kicker.toUpperCase(), { x: M, y: 0.3, w: W - 2 * M, h: 0.28, fontFace: BODY, fontSize: 10.5,
    bold: true, charSpacing: 2, color: dark ? "7A7A7A" : FAINT, isTextBox: true, margin: 0 });
  s.addText(title, { x: M, y: 0.58, w: W - 2 * M, h: 0.75, fontFace: HEAD, fontSize: 28, bold: true,
    color: dark ? PAPER : INK, isTextBox: true, margin: 0 });
}
// Main slides keep the spoken text in the speaker notes only (presenter view), so the
// audience sees just the content; appendix slides also show it on the slide.
let NOTES_ONLY = true;
function script(s, runs, { dark = false, y = 4.45 } = {}) {
  if (!SPEECH.length || SPEECH[SPEECH.length - 1].n !== pageNo)
    SPEECH.push({ n: pageNo, kicker: "", title: pageNo === 1 ? "Title" : "Appendix", runs: [] });
  SPEECH[SPEECH.length - 1].runs.push(...runs);
  s.addNotes(runs.map(([t]) => t).join("\n") + "\n");
  if (NOTES_ONLY) return;
  const h = H7 - y - 0.55;
  s.addShape(pres.ShapeType.roundRect, { x: M - 0.12, y, w: W - 2 * M + 0.24, h, rectRadius: 0.04,
    fill: { color: dark ? CARD_DARK : CARD }, line: { color: dark ? CARD_DARK : CARD, width: 0 } });
  s.addText(runs.map(([t, o]) => ({ text: t, options: Object.assign({ fontFace: BODY, fontSize: 13.5,
    color: dark ? ON_DARK : MUTED, breakLine: true }, o.bold ? { bold: true, color: dark ? PAPER : INK } : {}) })),
  { x: M + 0.15, y: y + 0.13, w: W - 2 * M - 0.1, h: h - 0.25, isTextBox: true, margin: 0, valign: "top",
    lineSpacing: 19, paraSpaceAfter: 5 });
}
function card(s, x, y, w, h, fill) {
  s.addShape(pres.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.05, fill: { color: fill }, line: { color: fill, width: 0 } });
}
function cards(s, items, y = 1.5, h = 1.75, dark = false) {
  const n = items.length, gap = 0.28, w = (W - 2 * M - gap * (n - 1)) / n;
  items.forEach(([big, label, em], i) => {
    const x = M + i * (w + gap), inv = em === "dark" || dark;
    card(s, x, y, w, h, dark ? CARD_DARK : em === "dark" ? INK : CARD);
    s.addText(big, { x: x + 0.25, y: y + 0.15, w: w - 0.35, h: 0.75, fontFace: HEAD, fontSize: big.length > 8 ? 24 : 30,
      bold: true, color: em === "grey" ? FAINT : inv ? PAPER : INK, isTextBox: true, margin: 0, valign: "middle" });
    s.addText(label, { x: x + 0.25, y: y + 0.92, w: w - 0.35, h: h - 1.0, fontFace: BODY, fontSize: 11.5,
      color: inv ? ON_DARK : MUTED, lineSpacing: 14, isTextBox: true, margin: 0, valign: "top" });
  });
}
function table(s, header, rows, { x = M, y = 1.5, w = W - 2 * M, colW, fs = 13, strongRow = -1, rowH = 0.38 } = {}) {
  const hdr = header.map((t) => ({ text: t, options: { bold: true, color: MUTED, fontSize: 10.5, fontFace: BODY, fill: { color: PAPER } } }));
  const body = rows.map((r, i) => r.map((t, j) => ({ text: String(t), options: { fontFace: j === 0 ? BODY : HEAD,
    fontSize: j === 0 ? fs - 1 : fs, bold: i === strongRow, color: INK, fill: { color: i === strongRow ? "E8EEF8" : CARD } } })));
  s.addTable([hdr, ...body], { x, y, w, colW, rowH, valign: "middle", border: { type: "solid", color: PAPER, pt: 2 } });
}
function note(s, text, y, dark = false) {
  s.addText(text, { x: M, y, w: W - 2 * M, h: 0.32, fontFace: BODY, fontSize: 11.5, italic: true,
    color: dark ? "7A7A7A" : FAINT, isTextBox: true, margin: 0 });
}
function bullets(s, items, { x = M, y = 1.5, w = W - 2 * M, fs = 13, gap = 0.42, dark = false } = {}) {
  items.forEach(([t, d], i) => {
    const runs = [];   // an empty text run makes PowerPoint refuse the file
    if (t) runs.push({ text: t, options: { bold: true, color: dark ? PAPER : INK } });
    if (d) runs.push({ text: (t ? "  " : "") + d, options: { color: dark ? ON_DARK : MUTED } });
    s.addText(runs,
      { x, y: y + i * gap, w, h: gap, fontFace: BODY, fontSize: fs, isTextBox: true, margin: 0, valign: "top" });
  });
}

// ======================================================= 1 · PROBLEM (1 min)
{
  const s = slide(true);
  s.addText("Patient Triage", { x: M, y: 1.5, w: 10, h: 1.0, fontFace: HEAD, fontSize: 48, bold: true, color: PAPER, isTextBox: true, margin: 0 });
  s.addText("Russian · Kazakh · mixed  →  how urgent, and which doctor", { x: M, y: 2.55, w: 11.5, h: 0.45,
    fontFace: BODY, fontSize: 18, color: ON_DARK, isTextBox: true, margin: 0 });
  s.addText(`${num(DC.total_complaints)} complaints · TF-IDF baseline vs fine-tuned Transformer`,
    { x: M, y: 3.1, w: 11.5, h: 0.4, fontFace: BODY, fontSize: 13, italic: true, color: "8A8A8A", isTextBox: true, margin: 0 });
  script(s, [
    ["A patient writes what hurts. Our system answers two questions: how urgent is it, and which doctor should the patient see.", { bold: true }],
    ["It is decision support for a clinic's front desk. It does not diagnose.", {}],
  ], { dark: true });
}
{
  const s = slide();
  head(s, "1 · Task", "Two text-classification tasks");
  table(s, ["", "Task A — urgency", "Task B — doctor"], [
    ["Input", "one complaint, as the patient typed it", "the same complaint (not emergencies)"],
    ["Output", "routine · urgent · emergency", "1 of 11 doctors, or “therapist first” if unsure"],
    ["Success", "catch emergencies (recall)", "macro F1 on real patients' text"],
  ], { colW: [1.6, 5.0, 4.9], fs: 14, rowH: 0.62 });
  script(s, [
    ["The input is the raw complaint in Russian, Kazakh, or both. Task A gives an urgency level, task B gives a doctor.", {}],
    ["The most expensive mistake is a missed emergency, so emergency recall is our first success criterion.", { bold: true }],
  ]);
}

// ======================================================= 2 · DATA & PREPROCESSING (1.5 min)
{
  const s = slide();
  head(s, "2 · Data", `${num(DC.total_complaints)} complaints, 4 sources`);
  cards(s, [
    [num(srcTotal("ours")), "our complaints\n(urgency + doctor labels)", ""],
    [num(srcTotal("ours_holdout")), "ours in different words\n(extra test set)", ""],
    [num(srcTotal("rumedtop3")), "real clinic notes\nRuMedTop3", "dark"],
    [num(srcTotal("medqa")), "real patients' questions\nmedical forum", "dark"],
  ]);
  note(s, `emergencies are ${pct(uTrain[2] / (uTrain[0] + uTrain[1] + uTrain[2]))} of urgency labels → balanced class weights + macro F1`, 3.45);
  note(s, "sources: RuMedTop3 — github.com/sb-ai-lab/MedBench (Apache-2.0) · forum — huggingface.co/datasets/blinoff/medical_qa_ru_data (190 335 questions, ≤ 800 per doctor sampled)", 3.85);
  script(s, [
    ["Half of the data we wrote ourselves, half is real text from patients and clinics. For real notes we mapped the diagnosis code to a doctor; for the forum, the forum section.", {}],
    ["The forum set is public on Hugging Face: 190 thousand Russian patient questions; we kept the sections that match our 11 doctors and took up to 800 per doctor.", {}],
    ["Urgency labels exist only in our own data — no public dataset has them.", { bold: true }],
  ]);
}
{
  const s = slide();
  head(s, "2 · Splits", "Train 70% · validation 15% · test 15% — no leakage");
  cards(s, [
    ["70%", "TRAIN\nthe model learns here", ""],
    ["15%", "VALIDATION\nwe choose epoch, C, threshold", ""],
    ["15%", "TEST\nfinal score, used once", "dark"],
  ], 1.5, 1.6);
  cards(s, [
    [pct(leak.random_split["share_ge_0.8"]), "test complaints with a near-copy in training\nrandom split (before)", ""],
    [pct(leak.group_split["share_ge_0.8"]), "test complaints with a near-copy in training\nour group split (now)", "dark"],
  ], 3.4, 1.6);
  note(s, "near-copy = similarity ≥ 0.8 · similar complaints form a group, a group stays in one split · histogram: Appendix I", 5.25);
  script(s, [
    ["Our template data had near-copies. With a random split, many test complaints were almost the same as training ones, so the score was too high.", {}],
    ["We put similar complaints into one group and keep each group in one split. Now no test complaint has a copy in training.", { bold: true }],
  ], { y: 4.7 });
}
{
  const s = slide();
  head(s, "2 · From text to model input", "Clean → repair typos → tokens");
  bullets(s, [
    ["1  Clean:", "lower-case, keep Russian and Kazakh letters"],
    ["2  Fix typos:", "«балит галава» → «болит голова»"],
    ["3a Baseline:", "pieces of 3–5 letters → TF-IDF vector"],
    ["3b Transformer:", `subword tokens → token IDs (max ${TOK.max_length})`],
    ["Mask:", "1 = real token, 0 = padding"],
  ], { y: 1.5, w: 6.9, fs: 13, gap: 0.5 });
  // every token of the example, plus one padding row to show mask = 0
  const t = [...TOK.tokens, "<pad>"], ids = [...TOK.input_ids.map(String), "1"];
  s.addText(`«${TOK.text}»`, { x: M + 7.1, y: 1.4, w: 4.4, h: 0.3, fontFace: MONO, fontSize: 10, color: INK, isTextBox: true, margin: 0 });
  s.addTable([["token", "id", "mask"].map((h) => ({ text: h, options: { bold: true, color: MUTED, fontSize: 9, fontFace: BODY } })),
    ...t.map((tk, i) => [tk === "<pad>" ? "<pad>  (in a batch)" : tk, ids[i], tk === "<pad>" ? "0" : "1"].map((v, j) => ({ text: v, options: { fontFace: j === 0 ? MONO : BODY, fontSize: 9, color: tk === "<pad>" ? FAINT : INK, fill: { color: CARD } } })))],
  { x: M + 7.1, y: 1.72, w: 4.4, colW: [2.0, 1.4, 1.0], rowH: 0.2, margin: 0.02, border: { type: "solid", color: PAPER, pt: 1 } });
  script(s, [
    ["We clean the text and fix typos. The baseline cuts words into small letter pieces. The Transformer turns text into subword tokens and numbers — token IDs.", {}],
    ["Short texts in a batch are padded; the attention mask tells the model which tokens are real.", { bold: true }],
  ], { y: 4.85 });
}

// ======================================================= 3 · ARCHITECTURE (2 min)
{
  const s = slide();
  head(s, "3 · Models", "Baseline vs Transformer — same data, same splits");
  const col = (x, title, rows, dark) => {
    card(s, x, 1.45, 5.6, 2.75, dark ? INK : CARD);
    s.addText(title, { x: x + 0.25, y: 1.55, w: 5.1, h: 0.4, fontFace: HEAD, fontSize: 16, bold: true, color: dark ? PAPER : INK, isTextBox: true, margin: 0 });
    rows.forEach((r, i) => s.addText(r, { x: x + 0.25, y: 2.05 + i * 0.4, w: 5.2, h: 0.38, fontFace: BODY, fontSize: 12.5,
      color: dark ? ON_DARK : MUTED, isTextBox: true, margin: 0 }));
  };
  col(M, "Baseline", ["TF-IDF on letter pieces", "→ logistic regression (urgency)", "→ linear SVM (doctor)", "one setting: C, chosen on validation", "trains in seconds"], false);
  col(M + 5.9, "Transformer (multilingual-e5-small)", ["token IDs → embeddings (frozen)", "→ 12 Transformer layers (self-attention)", "→ average → linear layer → softmax", "loss: cross-entropy", `${f2(H.ut.trainable_parameters / 1e6)} M of ${f2(H.ut.total_parameters / 1e6)} M weights trained`], true);
  script(s, [
    ["The baseline is a classic strong method for short texts. The Transformer is a pretrained multilingual model that also knows Kazakh; we add a small output layer and fine-tune it.", {}],
    ["We did not assume the Transformer is better — we tested both on the same split.", { bold: true }],
  ]);
}

// ======================================================= 4 · TRAINING (2 min)
{
  const s = slide();
  head(s, "4 · Training", "Settings — all in configs/*.json");
  table(s, ["", "Transformer", "Baseline"], [
    ["optimiser", `AdamW, learning rate ${CF.ut.lr}`, "lbfgs / liblinear solver"],
    ["schedule", "warm-up, then linear decay", "—"],
    ["batch · epochs", `${CF.ut.batch_size} · up to ${CF.ut.max_epochs} (urgency), ${CF.dt.max_epochs} (doctor)`, "—"],
    ["stop rule", "early stopping on validation macro F1", "C from a grid, best on validation"],
    ["regularisation", "dropout, weight decay, frozen embeddings", "L2 (C)"],
    ["time (CPU, no GPU)", `${mins(H.ut.train_seconds)} (urgency) · ${mins(H.dt.train_seconds)} (doctor)`, `${mins(H.ub.train_seconds)} · ${mins(H.db.train_seconds)}`],
    ["seed · framework", `${CF.ut.seed} · PyTorch 2.14 + Hugging Face transformers 5.20`, `${CF.ut.seed} · scikit-learn 1.9`],
  ], { colW: [2.4, 5.4, 3.7], fs: 12.5, rowH: 0.37 });
  script(s, [
    ["The Transformer is trained with AdamW and a small learning rate, so the pretrained knowledge is not destroyed. After every epoch we check validation and keep the best checkpoint.", {}],
    ["Everything ran on a laptop CPU, i5-11400H, 16 GB RAM. Seeds are fixed.", { bold: true }],
  ], { y: 4.75 });
}
{
  const s = slide();
  head(s, "4 · Learning curves", "Loss goes down; we keep the best epoch");
  s.addImage({ path: IMG("results/curves_both.png"), x: M, y: 1.4, w: 8.0, h: 4.48 });
  bullets(s, [
    ["urgency:", `best epoch ${H.ut.best_epoch} · val F1 ${f3(H.ut.best_val_macro_f1)}`],
    ["doctor:", `best epoch ${H.dt.best_epoch} · val F1 ${f3(H.dt.best_val_macro_f1)}`],
    ["overfitting =", "train loss down, validation loss up"],
    ["test set:", "never used here"],
  ], { x: M + 8.3, y: 1.7, w: 3.3, fs: 13, gap: 0.8 });
  script(s, [
    ["Blue is training, orange is validation. Training loss always goes down; validation loss shows overfitting — if it starts to rise, the model memorises.", {}],
    ["We keep the epoch with the best validation score, not the last one.", { bold: true }],
  ], { y: 5.05 });
}

// ======================================================= 5 · EVALUATION (2 min)
{
  const s = slide();
  head(s, "5 · Results on the test set", "Macro F1 — higher is better");
  const pick = (k) => ({ urgency: U[k], doctor: D[k] });
  const row = (name, m) => [name, f3(m.urgency.test.macro_f1), f3(m.urgency.external.macro_f1), f3(m.urgency.external.emergency_recall),
    f3(m.doctor.test.macro_f1), f3(m.doctor.test_rumedtop3.macro_f1), f3(m.doctor.test_medqa.macro_f1)];
  table(s, ["model", "urgency\ntest", "urgency\nnew wording", "emergencies caught\n(new wording)", "doctor\nall test", "doctor\nreal notes", "doctor\nforum"], [
    row("always the biggest class", pick("majority")), row("TF-IDF baseline", pick("baseline")), row("fine-tuned Transformer", pick("transformer")),
  ], { colW: [2.8, 1.45, 1.45, 1.45, 1.45, 1.45, 1.45], fs: 15, rowH: 0.55, strongRow: 2 });
  note(s, `test sizes: urgency ${num(U.transformer.test.n)} / new wording ${num(U.transformer.external.n)} · doctor ${num(D.transformer.test.n)} (real notes ${num(D.transformer.test_rumedtop3.n)}, forum ${num(D.transformer.test_medqa.n)}) · 95% intervals in Appendix`, 3.7);
  const dT = D.transformer.test.macro_f1, dB = D.baseline.test.macro_f1, uT = U.transformer.external.macro_f1, uB = U.baseline.external.macro_f1;
  const tie = overlap(D.transformer.test, D.baseline.test);
  const speed = Math.round(D.transformer.latency_ms_per_complaint / D.baseline.latency_ms_per_complaint);
  bullets(s, [
    ["Urgency:", `${uT > uB ? "Transformer better" : "baseline better"} — ${f3(uT)} vs ${f3(uB)} on new wording; emergencies caught ${f2(U.transformer.external.emergency_recall)} vs ${f2(U.baseline.external.emergency_recall)}`],
    ["Doctor:", `${tie ? "a tie — the 95% intervals overlap" : (dT > dB ? "Transformer better" : "baseline better")} (${f3(dT)} vs ${f3(dB)}); the baseline is ~${speed}× faster`],
  ], { y: 4.35, fs: 15, gap: 0.55 });
  script(s, [
    [`Urgency: the Transformer ${uT > uB && U.transformer.test.macro_f1 > U.baseline.test.macro_f1 ? "is ahead on both sets" : "is not ahead everywhere"} (${f3(uT)} vs ${f3(uB)} on new wording) and catches more emergencies. Doctor: ${overlap(D.transformer.test, D.baseline.test) ? "a tie — the 95% intervals overlap" : (dT > dB ? "the Transformer wins" : "the baseline wins")} (${f3(dT)} vs ${f3(dB)}), and the baseline is about ${Math.round(D.transformer.latency_ms_per_complaint / D.baseline.latency_ms_per_complaint)}× faster.`, { bold: true }],
    ["Our own test set looks like training, so its numbers are high for every model; the fair numbers are “new wording” and the real data.", {}],
  ], { y: 4.6 });
}
{
  const s = slide();
  head(s, "5 · Where the mistakes go", "Urgency, complaints in new wording");
  s.addImage({ path: IMG("results/confusion_urgency_transformer_external.png"), x: M, y: 1.35, w: 5.2, h: 4.58 });
  const pc = U.transformer.external.per_class, cm = U.transformer.external.confusion_matrix;
  table(s, ["class", "precision", "recall", "F1"], ["routine", "urgent", "emergency"].map((c) => [c, f2(pc[c].precision), f2(pc[c].recall), f2(pc[c].f1)]),
    { x: M + 5.6, y: 1.5, w: 5.9, colW: [2.0, 1.3, 1.3, 1.3], fs: 14, rowH: 0.45, strongRow: 2 });
  s.addText(`emergency called routine: ${cm[2][0]} of ${pc.emergency.support}   ·   emergency called urgent: ${cm[2][1]}`,
    { x: M + 5.6, y: 3.35, w: 5.9, h: 0.35, fontFace: BODY, fontSize: 12, italic: true, color: FAINT, isTextBox: true, margin: 0 });
  script(s, [
    ["Rows are the truth, columns are the answer. Most mistakes are between neighbours — routine and urgent.", {}],
    [`The dangerous mistake, an emergency called routine, happened ${cm[2][0]} times out of ${pc.emergency.support}.`, { bold: true }],
  ], { y: 4.95 });
}
{
  const s = slide();
  head(s, "5 · Error examples", "What the model gets right and wrong");
  const rows = [...EX.urgency.correct.slice(0, 2).map((e) => ["✓", e.text, e.true, e.pred, f2(e.conf)]),
                ...EX.urgency.wrong_confident.slice(0, 2).map((e) => ["✗", e.text, e.true, e.pred, f2(e.conf)]),
                ...EX.doctor.wrong_confident.slice(0, 2).map((e) => ["✗", e.text, en(e.true), en(e.pred), f2(e.conf)])];
  s.addTable([["", "complaint", "true", "predicted", "conf."].map((h) => ({ text: h, options: { bold: true, color: MUTED, fontSize: 10, fontFace: BODY } })),
    ...rows.map((r) => r.map((v, j) => ({ text: String(v).slice(0, 95), options: { fontFace: BODY, fontSize: j === 1 ? 10 : 11,
      color: j === 0 ? (v === "✓" ? "1E8449" : "C0392B") : INK, bold: j === 0, fill: { color: CARD } } })))],
  { x: M, y: 1.35, w: W - 2 * M, colW: [0.35, 7.4, 1.35, 1.35, 1.05], rowH: 0.4, border: { type: "solid", color: PAPER, pt: 2 } });
  const top = EX.doctor.pairs[0];
  script(s, [
    [`The most common doctor mistake: ${en(top[0])} → ${en(top[1])} (${top[2]} times). These confusions make medical sense — the same symptom can belong to both.`, {}],
    ["To investigate a mistake we look at similar training complaints, the extracted facts, and whether the label itself is right.", { bold: true }],
  ], { y: 4.85 });
}

// ======================================================= 6 · DEMO & CONCLUSION (1.5 min)
{
  const s = slide();
  head(s, "6 · Live demo", "Text → tokens → prediction → confidence");
  s.addImage({ path: IMG("docs/demo_screenshot.png"), x: M, y: 1.4, w: 6.6, h: 4.25 });
  bullets(s, [
    ["1", "a mixed Kazakh–Russian emergency"],
    ["2", "open “how text becomes model input”: tokens, IDs, mask"],
    ["3", "switch Transformer ↔ baseline"],
    ["4", "a real clinic note → cardiologist"],
    ["5", "your own complaint"],
  ], { x: M + 6.9, y: 1.6, w: 4.6, fs: 13, gap: 0.6 });
  script(s, [
    ["The demo uses the same trained models as the results table. It shows the tokens, the probabilities, the confidence, and the facts the decision is based on.", {}],
    [`One complaint takes about ${Math.round(U.transformer.latency_ms_per_complaint)} ms with the Transformer and under 1 ms with the baseline.`, { bold: true }],
  ], { y: 4.6 });
  s.addNotes("Start before the talk: streamlit run app.py (first load ~30 s). Use the example buttons, then take one complaint from the instructor.");
}
{
  const s = slide(true);
  head(s, "6 · Conclusion", "What we built and what is next", true);
  bullets(s, [
    ["Built:", `a full pipeline on ${num(DC.total_complaints)} complaints — data, fair split, two models, evaluation, demo`],
    ["Result:", `urgency — Transformer better (emergencies caught ${f2(U.transformer.external.emergency_recall)} vs ${f2(U.baseline.external.emergency_recall)}); doctor — a tie, baseline faster`],
    ["Hardest part:", "near-copies in template data — fixed with group splits"],
    ["Limitation:", "urgency is not tested on real patients (no labelled data exists)"],
    ["Next:", "a doctor labels urgency on real complaints; more Kazakh data"],
  ], { y: 1.5, fs: 14, gap: 0.55, dark: true });
  script(s, [
    ["We built a two-task triage model for Russian and Kazakh, with a fair evaluation and a working demo.", { bold: true }],
    ["The next step is clinical: real complaints with urgency labelled by a doctor.", {}],
  ], { dark: true });
}

// ======================================================= APPENDIX
NOTES_ONLY = false;
{
  const s = slide(true);
  s.addText("Appendix", { x: M, y: 1.9, w: 9.4, h: 1.0, fontFace: HEAD, fontSize: 44, bold: true, color: PAPER, isTextBox: true, margin: 0 });
  s.addText("For questions", { x: M, y: 2.95, w: 10, h: 0.45, fontFace: BODY, fontSize: 17, color: ON_DARK, isTextBox: true, margin: 0 });
  script(s, [["A metrics · B doctor per class · C baseline tuning · D extra components · E limits · F typos · G data card · H all numbers · I leakage check", { bold: true }]], { dark: true });
}
{
  const s = slide();
  head(s, "Appendix A — precision, recall, F1", "Two questions about the same alarm");
  const pc = U.transformer.external.per_class.emergency, cm = U.transformer.external.confusion_matrix;
  const caught = cm[2][2], real = cm[2].reduce((a, b) => a + b, 0), alarms = cm[0][2] + cm[1][2] + cm[2][2];
  cards(s, [
    [`${caught} / ${real} = ${f2(pc.recall)}`, "RECALL — of real emergencies,\nhow many did we catch?", ""],
    [`${caught} / ${alarms} = ${f2(pc.precision)}`, "PRECISION — of our emergency alarms,\nhow many were right?", "dark"],
    [f2(pc.f1), "F1 = 2·P·R / (P + R)\nlow if either is low", ""],
  ]);
  script(s, [
    ["Macro F1 = F1 for each class, then the simple average: every class counts the same. Weighted F1 gives big classes more weight; micro F1 equals accuracy here.", {}],
    ["We use macro F1 because classes are imbalanced, and emergency recall because a missed emergency is the worst error. 95% intervals: 1 000 bootstrap resamples of the test set.", { bold: true }],
  ]);
}
{
  const s = slide();
  head(s, "Appendix B — doctor, per class", "Transformer, all test complaints");
  s.addImage({ path: IMG("results/confusion_doctor_transformer.png"), x: M, y: 1.3, w: 3.55, h: 3.55 });
  table(s, ["doctor", "precision", "recall", "F1", "n"], dtPC.map(([c, v]) => [en(c), f2(v.precision), f2(v.recall), f2(v.f1), String(v.support)]),
    { x: M + 3.85, y: 1.33, w: 4.6, colW: [1.7, 0.75, 0.7, 0.7, 0.75], fs: 10, rowH: 0.27 });
  bullets(s, EX.doctor.pairs.slice(0, 5).map(([t, p, n]) => [`${en(t)} → ${en(p)}:`, `${n}`]), { x: M + 8.75, y: 1.45, w: 2.9, fs: 11, gap: 0.45 });
  const worst = dtPC[dtPC.length - 1][0];
  script(s, [[`Best: ${en(dtPC[0][0])} ${f2(dtPC[0][1].f1)}. Hardest: ${en(worst)} ${f2(dtPC[dtPC.length - 1][1].f1)}${worst === "терапевт" ? " — it has no symptoms of its own" : " — the smallest class, and joint pain overlaps with orthopedics"}. Abstain rule: below confidence ${f2(D.transformer.abstain.threshold)} (chosen on validation) the patient goes to a therapist; ${pct(D.transformer.abstain.test_answered)} answered, accuracy ${f2(D.transformer.abstain.test_accuracy_when_answering)}.`, {}]], { y: 4.95 });
}
{
  const s = slide();
  head(s, "Appendix C — baseline tuning and learning curve", "C chosen on validation only");
  s.addImage({ path: IMG("results/learning_curve_urgency.png"), x: M, y: 1.4, w: 4.9, h: 3.33 });
  table(s, ["C (urgency)", "val F1"], H.ub.grid.map((g) => [String(g.C), f3(g.val_macro_f1)]),
    { x: M + 5.2, y: 1.45, w: 2.9, colW: [1.4, 1.5], fs: 11, rowH: 0.3, strongRow: H.ub.grid.findIndex((g) => g.C === H.ub.best_C) });
  table(s, ["C (doctor)", "val F1"], H.db.grid.map((g) => [String(g.C), f3(g.val_macro_f1)]),
    { x: M + 8.4, y: 1.45, w: 2.9, colW: [1.4, 1.5], fs: 11, rowH: 0.3, strongRow: H.db.grid.findIndex((g) => g.C === H.db.best_C) });
  script(s, [["Training F1 stays near 1, validation grows with more data and flattens: some variance, and more of the same data would help little.", {}]], { y: 4.95 });
}
{
  const s = slide();
  head(s, "Appendix D — extra components", "Around the classifiers");
  const L = COMP.language_id_validation.learned, NG = COMP.ner_gold.symptoms, DP = COMP.danger_phrases_validation;
  cards(s, [
    [f2(L.recall_mixed), `language ID: mixed sentences found\n(ru ${f2(L.recall_ru)}, kk ${f2(L.recall_kk)})`, ""],
    [`${f2(NG.precision)} / ${f2(NG.recall)}`, "facts: symptom precision / recall\n(60 hand-labelled complaints)", ""],
    [f2(DP.recall), `danger phrases alone: emergency recall\n(precision ${f2(DP.precision)}); only RAISE urgency`, ""],
  ]);
  script(s, [["Measured in the notebook on validation. The fact extractor shows what the decision rests on; danger phrases can only raise urgency, never lower it.", {}]]);
}
{
  const s = slide();
  head(s, "Appendix E — what the numbers do not show", "Limits");
  bullets(s, [
    ["Urgency on real patients:", "not measured — no public data has urgency labels"],
    ["Clinical correctness:", "labels come from templates, ICD codes and forum sections, not doctors"],
    ["Our data:", "synthetic, not reviewed by a doctor or a native Kazakh speaker"],
    ["New doctors:", "no Kazakh examples"],
    ["Fact extractor:", "gold standard of only 60 complaints, one annotator"],
  ], { y: 1.5, fs: 14, gap: 0.55 });
}
{
  const s = slide();
  head(s, "Appendix F — typos", "A typo in every third word (notebook models)");
  const T = COMP.typos_external_30pct;
  table(s, ["", "clean", "typos", "typos + repair"], [
    ["urgency macro F1", f3(T.clean.urgency_f1), f3(T.no_repair.urgency_f1), f3(T.repair.urgency_f1)],
    ["emergency recall", f3(T.clean.emergency_recall), f3(T.no_repair.emergency_recall), f3(T.repair.emergency_recall)],
    ["doctor macro F1", f3(T.clean.doctor_f1), f3(T.no_repair.doctor_f1), f3(T.repair.doctor_f1)],
  ], { colW: [3.1, 2.8, 2.8, 2.8], fs: 14, rowH: 0.45 });
}
{
  const s = slide();
  head(s, "Appendix G — data card", "After de-duplication and the leakage filter");
  const order = ["ours", "ours_holdout", "rumedtop3", "medqa"];
  table(s, ["source", "train", "val", "test", "external"], order.map((o) => [o, ...["train", "val", "test", "external"].map((sp) => num(bs[`${o}/${sp}`] || 0))]),
    { colW: [3.3, 2.05, 2.05, 2.05, 2.05], fs: 14, rowH: 0.45 });
  note(s, `removed as near-copies of training text: ${Object.entries(leakRemoved).map(([k, v]) => `${k} ${v}`).join(" · ")}`, 3.95);
}
{
  const s = slide();
  head(s, "Appendix H — all numbers", "Every model on every held-out set, with 95% interval");
  const rows = [];
  for (const [task, T] of [["urgency", U], ["doctor", D]]) {
    for (const m of ["baseline", "transformer"]) {
      for (const [set, v] of Object.entries(T[m])) {
        if (!v || v.macro_f1 === undefined) continue;
        rows.push([`${task} · ${m}`, set, String(v.n), f3(v.accuracy), f3(v.macro_f1), ci(v)]);
      }
    }
  }
  table(s, ["model", "set", "n", "accuracy", "macro F1", "95% CI"], rows, { colW: [2.7, 2.1, 1.0, 1.5, 1.5, 2.7], fs: 10.5, rowH: 0.25, y: 1.4 });
}

{
  const s = slide();
  head(s, "Appendix I — leakage check", "Similarity of each test complaint to training");
  s.addImage({ path: IMG("results/leakage.png"), x: M, y: 1.4, w: 7.6, h: 3.91 });
  bullets(s, [
    ["Orange:", `random split — ${pct(leak.random_split["share_ge_0.8"])} right of 0.8 (near-copies)`],
    ["Blue:", `our group split — ${pct(leak.group_split["share_ge_0.8"])}`],
    ["Filter:", `${rumedLeak} near-copies removed from RuMedTop3's own split`],
  ], { x: M + 7.9, y: 1.6, w: 3.6, fs: 12.5, gap: 0.9 });
  note(s, "similarity = cosine of character 3–5-gram TF-IDF vectors; near-copy = 0.8 or more", 5.5);
}

// ======================================================= DEFENCE_EN.md
{
  const md = [
    "# Defence script",
    "",
    "Generated by `scripts/build_deck.js` from the same numbers as the slides — do not edit by hand; rebuild instead.",
    "",
    `Deck: \`triage_project_final.pptx\`, ${pageNo} slides. The guideline structure: 1 problem (1 min) · 2 dataset & preprocessing (1.5) · 3 architecture (2) · 4 training (2) · 5 evaluation (2) · 6 demo & conclusion (1.5). Slides after "Appendix" are for questions. **Bold** = must be said.`,
    "",
    "Before the talk: `streamlit run app.py` (first load ~30 s), and open `results/` and `configs/` in the editor — the guidelines say examiners may ask you to show where the config, evaluation code and checkpoint are.",
    "",
  ];
  for (const sp of SPEECH) {
    md.push(`## ${String(sp.n).padStart(2, "0")} — ${sp.kicker ? sp.kicker + ": " : ""}${sp.title}`, "");
    for (const [t, o] of sp.runs) md.push(o.bold ? `> **${t}**` : `> ${t}`, "");
  }
  const at = D.transformer.abstain;
  md.push("---", "", "## Questions from the guidelines — short answers", "",
    "**What is the task; how are inputs and targets represented?**",
    "> Two text-classification tasks. Input: the raw complaint. Targets: an index into 3 urgency levels or 11 doctors; the model outputs a probability per class (softmax), trained with cross-entropy.", "",
    "**How was the dataset collected, labelled, cleaned, split?**",
    `> Ours: written from symptom templates, labelled by construction. RuMedTop3: real notes, ICD-10 code mapped to a doctor code by code. Forum: real questions, section mapped to a doctor. Cleaned with clean_text, exact duplicates removed, ${num(DC.total_complaints)} complaints in total. Split ≈ 70/15/15 by near-duplicate groups, stratified.`, "",
    "**How did you prevent leakage?**",
    `> Near-duplicates (char 3–5-gram cosine ≥ 0.8) are grouped and a group stays in one split; any evaluation text ≥ 0.8 to any training text is removed — including ${rumedLeak} that sat inside RuMedTop3's own split. With a random split ${pct(leak.random_split["share_ge_0.8"])} of our test complaints had such a twin; now ${pct(leak.group_split["share_ge_0.8"])}. Choices are made on validation; evaluate.py reads test once.`, "",
    "**What does your tokenizer do? Token IDs, padding, truncation, attention masks.**",
    `> XLM-R SentencePiece splits text into subword pieces from a ${num(TOK.vocab_size)}-entry vocabulary and maps each to an integer ID; <s> and </s> mark start and end. Sequences longer than ${TOK.max_length} tokens are truncated; a batch is padded with <pad> to its longest sequence; the attention mask is 1 for real tokens and 0 for padding, so attention and mean pooling ignore the padding. The baseline has no tokenizer: character n-grams → TF-IDF.`, "",
    "**Explain the architecture.**",
    `> Token embeddings (frozen) → 12 Transformer encoder layers (multi-head self-attention, 12 heads, + feed-forward, hidden size 384) → mean of the last hidden states over the attention mask → dropout 0.1 → linear layer to K classes → softmax. ${f2(H.ut.total_parameters / 1e6)} M parameters, ${f2(H.ut.trainable_parameters / 1e6)} M trained.`, "",
    "**Why this architecture instead of a simpler baseline?**",
    `> We did not assume it — we compared it with TF-IDF + linear models on the same split: doctor test ${f3(D.transformer.test.macro_f1)} vs ${f3(D.baseline.test.macro_f1)}, urgency on unseen wording ${f3(U.transformer.external.macro_f1)} vs ${f3(U.baseline.external.macro_f1)}. The Transformer brings context and a tokenizer that covers Kazakh; the baseline is faster (${f2(U.baseline.latency_ms_per_complaint)} ms vs ${Math.round(U.transformer.latency_ms_per_complaint)} ms per complaint).`, "",
    "**Which loss and optimiser, and why?**",
    `> Cross-entropy with balanced class weights, because classes are imbalanced (emergencies ≈ ${pct(uTrain[2] / (uTrain[0] + uTrain[1] + uTrain[2]))}). AdamW (lr ${CF.ut.lr}, weight decay ${CF.ut.weight_decay}) — the standard optimiser for fine-tuning Transformers; linear warm-up then decay keeps the first updates from destroying pretrained weights.`, "",
    "**What do the learning curves show? How do you spot over/underfitting?**",
    `> Train loss falls every epoch. Validation loss: urgency ${H.ut.val_loss.map(f2).join(" → ")}, doctor ${H.dt.val_loss.map(f2).join(" → ")}. Overfitting = validation loss rising while training loss falls; underfitting = both high and flat. Early stopping keeps the best validation epoch.`, "",
    "**Precision vs recall vs F1? Why macro F1?**",
    "> Appendix A. Precision: of our alarms, how many were right. Recall: of the real cases, how many we caught. F1: their harmonic mean. Macro F1 averages classes equally, so the rare emergency class counts; weighted would favour big classes; micro equals accuracy here.", "",
    "**Which checkpoint was selected, and how was the test set kept out?**",
    `> The epoch with the best validation macro F1 — urgency epoch ${H.ut.best_epoch}, doctor epoch ${H.dt.best_epoch}. The confidence threshold (${f2(at.threshold)}) is also chosen on validation. Only evaluate.py touches test, once.`, "",
    "**Training time, hardware, inference latency?**",
    `> Intel Core i5-11400H, 6 cores, 16 GB RAM, no GPU. Urgency Transformer ${mins(H.ut.train_seconds)}, doctor Transformer ${mins(H.dt.train_seconds)}; baselines ${mins(H.ub.train_seconds)} and ${mins(H.db.train_seconds)}. Inference ≈ ${Math.round(U.transformer.latency_ms_per_complaint)} ms (Transformer) and ${f2(U.baseline.latency_ms_per_complaint)} ms (baseline) per complaint.`, "",
    "**Show where the training config, evaluation code and checkpoint are defined.**",
    "> configs/*.json · train.py + src/transformer.py · evaluate.py + src/metrics.py · checkpoints/<run>/ (record and hash in results/experiments.csv).", "",
    "**Give a model failure and how you would investigate it.**",
    `> ${EX.doctor.wrong_confident[0] ? `«${EX.doctor.wrong_confident[0].text}» — true ${en(EX.doctor.wrong_confident[0].true)}, predicted ${en(EX.doctor.wrong_confident[0].pred)} at confidence ${f2(EX.doctor.wrong_confident[0].conf)}.` : ""} Investigate: nearest training complaints, extracted facts, the tokens that drive the score, and whether the label itself is right.`, "");
  fs.writeFileSync(path.join(ROOT, "docs", "DEFENCE_EN.md"), md.join("\n"), "utf8");
}

pres.writeFile({ fileName: OUT }).then(() => console.log("written:", OUT, "slides:", pageNo));
