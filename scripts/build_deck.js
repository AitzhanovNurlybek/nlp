// Builds triage_project_final.pptx — the system as it is now: how it works,
// which tests were run, and what each test shows. Every number comes from the
// notebook's latest run. The grey block at the bottom of a slide is the text
// to read out; bold sentences are the ones to say without fail.
//
// Run:  node scripts/build_deck.js   (needs pptxgenjs; see README)

const pptxgen = require("pptxgenjs");
const path = require("path");

const OUT = path.join(__dirname, "..", "triage_project_final.pptx");

const INK = "0D0D0D";
const MUTED = "5A5A5A";
const FAINT = "9E9E9E";
const CARD = "F4F4F4";
const CARD_DARK = "1E1E1E";
const PAPER = "FFFFFF";
const ON_DARK = "D0D0D0";

const HEAD = "Cambria";
const BODY = "Calibri";
const MONO = "Courier New";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.author = "NLP project";
pres.title = "Patient Triage";

const W = 13.3, H = 7.5, M = 0.9;
const SCRIPT_Y = 4.30; // visual above, text to read below
let pageNo = 0;

function slide(dark = false) {
  const s = pres.addSlide();
  pageNo += 1;
  if (dark) s.background = { color: INK };
  if (pageNo > 1) {
    s.addText(String(pageNo).padStart(2, "0"), {
      x: W - 1.05, y: H - 0.62, w: 0.5, h: 0.28,
      fontFace: BODY, fontSize: 10, color: dark ? "4A4A4A" : "C4C4C4",
      align: "right", isTextBox: true, margin: 0,
    });
  }
  return s;
}

function head(s, kicker, title, dark = false) {
  s.addText(kicker.toUpperCase(), {
    x: M, y: 0.32, w: W - 2 * M, h: 0.28,
    fontFace: BODY, fontSize: 10.5, bold: true, charSpacing: 2,
    color: dark ? "7A7A7A" : FAINT, isTextBox: true, margin: 0,
  });
  s.addText(title, {
    x: M, y: 0.62, w: W - 2 * M, h: 0.8,
    fontFace: HEAD, fontSize: 30, bold: true,
    color: dark ? PAPER : INK, isTextBox: true, margin: 0,
  });
}

function script(s, runs, dark = false) {
  s.addShape(pres.ShapeType.roundRect, {
    x: M - 0.12, y: SCRIPT_Y, w: W - 2 * M + 0.24, h: H - SCRIPT_Y - 0.55,
    rectRadius: 0.04,
    fill: { color: dark ? CARD_DARK : CARD },
    line: { color: dark ? CARD_DARK : CARD, width: 0 },
  });
  const items = runs.map(([t, o]) => ({
    text: t,
    options: Object.assign(
      { fontFace: BODY, fontSize: 14, color: dark ? ON_DARK : MUTED, breakLine: true },
      o.bold ? { bold: true, color: dark ? PAPER : INK } : {}),
  }));
  s.addText(items, {
    x: M + 0.18, y: SCRIPT_Y + 0.16, w: W - 2 * M - 0.12, h: H - SCRIPT_Y - 0.88,
    isTextBox: true, margin: 0, valign: "top", lineSpacing: 20, paraSpaceAfter: 6,
  });
}

function dot(s, n, x, y, d = 0.42, dark = false) {
  s.addShape(pres.ShapeType.ellipse, {
    x, y, w: d, h: d,
    fill: { color: dark ? PAPER : INK }, line: { color: dark ? PAPER : INK, width: 0 },
  });
  s.addText(String(n), {
    x, y, w: d, h: d, fontFace: BODY, fontSize: 12, bold: true,
    color: dark ? INK : PAPER, align: "center", valign: "middle", isTextBox: true, margin: 0,
  });
}

function card(s, x, y, w, h, fill) {
  s.addShape(pres.ShapeType.roundRect, {
    x, y, w, h, rectRadius: 0.05, fill: { color: fill }, line: { color: fill, width: 0 },
  });
}

/** A row of number cards. item = [big, label, emphasis]; emphasis: "dark" | "grey" | "" */
function cards(s, items, y = 1.6, h = 1.9, pageDark = false) {
  const n = items.length, gap = 0.3;
  const w = (W - 2 * M - gap * (n - 1)) / n;
  items.forEach(([big, label, em], i) => {
    const x = M + i * (w + gap);
    const dark = em === "dark" || pageDark;
    card(s, x, y, w, h, pageDark ? CARD_DARK : (em === "dark" ? INK : CARD));
    s.addText(big, {
      x: x + 0.28, y: y + 0.18, w: w - 0.4, h: 0.8, fontFace: HEAD,
      fontSize: big.length > 9 ? 24 : 32, bold: true,
      color: em === "grey" ? (pageDark ? "6B6B6B" : FAINT) : (dark ? PAPER : INK),
      isTextBox: true, margin: 0, valign: "middle",
    });
    s.addText(label, {
      x: x + 0.28, y: y + 1.0, w: w - 0.4, h: h - 1.1, fontFace: BODY, fontSize: 11.5,
      color: dark ? ON_DARK : MUTED, lineSpacing: 14, isTextBox: true, margin: 0, valign: "top",
    });
  });
}

/** A simple table: header row + body rows. strong = index of the column to set in bold. */
function table(s, header, rows, { x = M, y = 1.55, w = W - 2 * M, colW, strong = -1 } = {}) {
  const hdr = header.map((t) => ({ text: t, options: { bold: true, color: MUTED, fontSize: 10.5,
    fontFace: BODY, fill: { color: PAPER } } }));
  const body = rows.map((r) => r.map((t, j) => ({ text: String(t), options: {
    fontFace: j === 0 ? BODY : HEAD, fontSize: j === 0 ? 12 : 15, bold: j === strong,
    color: INK, fill: { color: CARD } } })));
  s.addTable([hdr, ...body], { x, y, w, colW, rowH: 0.42, valign: "middle",
    border: { type: "solid", color: PAPER, pt: 2 } });
}

function note(s, text, y = 3.75, dark = false) {
  s.addText(text, { x: M, y, w: W - 2 * M, h: 0.35, fontFace: BODY, fontSize: 12,
    italic: true, color: dark ? "7A7A7A" : FAINT, isTextBox: true, margin: 0 });
}

// ================================================================ 1 title
{
  const s = slide(true);
  s.addText("Patient Triage", { x: M, y: 1.7, w: 10, h: 1.0, fontFace: HEAD, fontSize: 50,
    bold: true, color: PAPER, isTextBox: true, margin: 0 });
  s.addText("Russian · Kazakh · both in one sentence  →  how urgent, and which doctor", {
    x: M, y: 2.8, w: 11, h: 0.45, fontFace: BODY, fontSize: 17, color: ON_DARK, isTextBox: true, margin: 0 });
  script(s, [
    ["A person writes what hurts. The system answers two things: how urgent it is, and which doctor to see.", { bold: true }],
    ["Three urgency levels and eleven doctors. It works on Russian, Kazakh, and complaints that mix both in one sentence. It does not diagnose — that boundary is deliberate.", {}],
  ], true);
}

// ================================================================ 2 how it works
{
  const s = slide();
  head(s, "How it works", "Five steps, and a safety rule");
  const steps = [["Clean the text", "keeps the 9 Kazakh letters"],
                 ["Detect the language", "ru · kk · mixed"],
                 ["Pull out the facts", "what, where, how long, denied"],
                 ["Judge urgency", "routine · urgent · emergency"],
                 ["Choose the doctor", "or a therapist, if unsure"]];
  const cw = 2.18, gap = 0.3;
  steps.forEach(([t, sub], i) => {
    const x = M + i * (cw + gap);
    card(s, x, 1.55, cw, 2.05, CARD);
    dot(s, i + 1, x + 0.25, 1.75, 0.4);
    s.addText(t, { x: x + 0.25, y: 2.3, w: cw - 0.4, h: 0.65, fontFace: HEAD, fontSize: 14.5,
      bold: true, color: INK, isTextBox: true, margin: 0, valign: "top" });
    s.addText(sub, { x: x + 0.25, y: 2.95, w: cw - 0.4, h: 0.5, fontFace: BODY, fontSize: 11,
      color: MUTED, isTextBox: true, margin: 0, valign: "top" });
  });
  note(s, "+ danger phrases in both languages: they can only RAISE urgency, never lower it");
  script(s, [
    ["Five steps. Clean the text. Detect the language. Pull out the facts: what hurts, where, for how long, and what the patient denies. Judge urgency. Choose the doctor — and when the model is not sure, send the patient to a therapist first instead of guessing.", {}],
    ["On top sits a list of danger phrases. It can only raise urgency, never lower it. A false alarm costs a wasted trip; a missed emergency can cost a life. The errors are not symmetrical, so the handling is not either.", { bold: true }],
  ]);
}

// ================================================================ 3 data
{
  const s = slide();
  head(s, "The data", "Our complaints, plus real patients");
  cards(s, [
    ["6 387", "our complaints\n4 470 learn · 958 choose · 959 test", ""],
    ["682", "ours, kept aside —\nsame conditions, different words", ""],
    ["6 360", "real patient complaints (RuMedTop3)\n6 298 used: 4 645 · 836 · 817", "dark"],
  ], 1.55, 1.95);
  note(s, "3 languages: ru 4 995 · kk 1 067 · mixed 325   ·   11 doctors: 6 in our data, 5 more from the real complaints");
  script(s, [
    ["Three sources. 6 387 complaints we wrote ourselves, split into three parts: to learn from, to choose settings, and to test once. 682 more kept aside, describing the same conditions in different words. And 6 360 real patient complaints from RuMedTop3, an open corpus released by Sber's AI lab.", {}],
    ["Our own complaints are synthetic: no doctor and no native Kazakh speaker has reviewed them. That is why the real complaints matter — they are the only text in the project nobody here wrote.", { bold: true }],
  ]);
}

// ================================================================ 4 how we test
{
  const s = slide();
  head(s, "How we test", "Five test sets, five different questions");
  table(s, ["test set", "size", "what it shows"], [
    ["Validation", "958", "used only to choose settings — so not an estimate"],
    ["Test (read once)", "959", "quality on text worded like the training data"],
    ["Kept aside", "682", "quality on the same conditions in different words"],
    ["Real complaints", "817", "quality on text nobody here wrote"],
    ["Gold standard", "60", "the fact layer, checked against hand annotation"],
  ], { colW: [2.6, 1.0, 7.9] });
  script(s, [
    ["Each test set answers a different question. Settings are chosen on validation only, so its score is not an estimate of anything. The test set is read once, at the end. All splits keep the same share of urgency levels and languages.", {}],
    ["The test set is worded like the training data, so it flatters us. The numbers to judge us on are the kept-aside set and the real complaints.", { bold: true }],
  ]);
}

// ================================================================ 5 language
{
  const s = slide();
  head(s, "Step 2 — language", "A model reads the spelling of each word");
  cards(s, [["1.00", "Russian found\n(recall)", ""], ["1.00", "Kazakh found\n(recall)", ""],
            ["0.82", "mixed sentences found\n(recall)", "dark"], ["0.99", "all complaints\n(accuracy)", ""]], 1.55, 1.8);
  note(s, "measured on validation, 958 complaints   ·   «қызуым бар, давление скачет» → mixed", 3.6);
  script(s, [
    ["The language is detected word by word. A small model learned what Russian and Kazakh spelling looks like — which letter sequences occur — so «давление» is recognised as Russian even though every one of its letters also exists in Kazakh.", {}],
    ["Russian and Kazakh are told apart perfectly. Sentences that mix both are the hard case: 82 percent are recognised as mixed. For extracting facts a looser check is used, so a Russian fragment inside a Kazakh sentence still goes through the Russian extractor.", { bold: true }],
  ]);
}

// ================================================================ 6 fact layer
{
  const s = slide();
  head(s, "Step 3 — the facts", "It shows what the decision rests on");
  card(s, M, 1.5, 11.5, 0.55, CARD);
  s.addText("«второй день болит горло, температуры нет»", { x: M + 0.3, y: 1.5, w: 11, h: 0.55,
    fontFace: MONO, fontSize: 13.5, color: INK, isTextBox: true, margin: 0, valign: "middle" });
  [["what hurts", "боль"], ["where", "горло"], ["how long", "второй день"], ["denies", "температура"]]
    .forEach(([k, v], i) => {
      const x = M + i * 2.9;
      s.addText(k.toUpperCase(), { x, y: 2.2, w: 2.7, h: 0.25, fontFace: BODY, fontSize: 9.5,
        bold: true, color: FAINT, charSpacing: 1.2, isTextBox: true, margin: 0 });
      s.addText(v, { x, y: 2.45, w: 2.7, h: 0.45, fontFace: HEAD, fontSize: 18, bold: true,
        color: INK, isTextBox: true, margin: 0 });
    });
  s.addText([
    { text: "Gold standard, 60 complaints:  ", options: { bold: true, color: INK } },
    { text: "symptoms precision 0.95 · recall 0.54     body parts 0.95 · 0.88     duration 16 of 22", options: { color: MUTED } },
  ], { x: M, y: 3.25, w: 11.5, h: 0.4, fontFace: BODY, fontSize: 13, isTextBox: true, margin: 0 });
  note(s, "Russian: dictionary forms (pymorphy3) · Kazakh: stems and endings · typos repaired first", 3.7);
  script(s, [
    ["For every complaint the system pulls out what hurts, where, for how long, and what the patient denies. «Температуры нет» is recognised as denied, not as a symptom. The point is not accuracy: a doctor can check what the decision rests on.", {}],
    ["Checked against 60 complaints we annotated by hand: of the symptoms it reports, 95 percent are right; of all symptoms in the text, it finds 54 percent. It is right about what it says and silent about half of what is there — people describe symptoms in hundreds of ways.", { bold: true }],
  ]);
}

// ================================================================ 7 urgency
{
  const s = slide();
  head(s, "Step 4 — urgency", "Pieces of words, then a logistic regression");
  table(s, ["", "validation", "test", "kept aside"], [
    ["urgency, macro F1", "0.988", "0.983", "0.757"],
    ["emergencies caught (recall)", "0.982", "0.982", "0.791"],
  ], { colW: [4.3, 2.4, 2.4, 2.4], y: 1.6 });
  note(s, "kept aside, by language:  Russian 0.73 · Kazakh 0.77 · mixed 0.93", 2.85);
  note(s, "text → pieces of 3–5 letters (TF-IDF) → logistic regression · setting chosen by emergency recall", 3.3);
  script(s, [
    ["The text is cut into pieces of three to five letters, each piece weighted by how telling it is, and a logistic regression gives a probability for each urgency level. Its setting was chosen on validation by one criterion: catch as many emergencies as possible.", {}],
    ["Judge it on the kept-aside set: 0.76 overall, and 79 percent of emergencies caught on wording it has never seen. The 0.98 on the test set is mostly recognition of familiar phrasing.", { bold: true }],
  ]);
}

// ================================================================ 8 confusion matrix
{
  const s = slide();
  head(s, "Step 4 — where the mistakes go", "The confusion matrix, kept-aside set");
  const hdr = { bold: true, color: MUTED, fontSize: 11, fontFace: BODY, align: "center" };
  const cell = (v, diag) => ({ text: String(v), options: { fontFace: HEAD, fontSize: 18, bold: true,
    align: "center", color: diag ? PAPER : INK, fill: { color: diag ? INK : CARD } } });
  s.addTable([
    [{ text: "true ↓   predicted →", options: hdr }, { text: "routine", options: hdr },
     { text: "urgent", options: hdr }, { text: "emergency", options: hdr }],
    [{ text: "routine (268)", options: hdr }, cell(178, true), cell(85), cell(5)],
    [{ text: "urgent (251)", options: hdr }, cell(40), cell(200, true), cell(11)],
    [{ text: "emergency (163)", options: hdr }, cell(4), cell(30), cell(129, true)],
  ], { x: M, y: 1.5, w: 7.2, colW: [2.1, 1.7, 1.7, 1.7], rowH: 0.6, border: { type: "solid", color: PAPER, pt: 2 } });
  s.addText([
    { text: "Recall = along a row\n", options: { bold: true, color: INK } },
    { text: "129 of 163 emergencies caught = 0.79\n\n", options: { color: MUTED } },
    { text: "Precision = down a column\n", options: { bold: true, color: INK } },
    { text: "129 of 145 alarms correct = 0.89", options: { color: MUTED } },
  ], { x: M + 7.6, y: 1.6, w: 3.9, h: 2.3, fontFace: BODY, fontSize: 13, isTextBox: true, margin: 0, valign: "top" });
  script(s, [
    ["Rows are the truth, columns are what the system said; the dark diagonal is correct. Of 163 real emergencies, 129 were caught, 30 called urgent, 4 routine. Of 145 emergency alarms, 129 were right.", {}],
    ["Almost all mistakes are between neighbouring levels: routine and urgent are confused 125 times, emergency and routine only 9. The most dangerous cell — an emergency called routine — holds 4 of 682.", { bold: true }],
  ]);
}

// ================================================================ 9 safety layer
{
  const s = slide();
  head(s, "The safety layer", "Danger phrases can only raise urgency");
  cards(s, [["0.98", "emergencies caught\nby the model (validation)", "dark"],
            ["0.72", "caught by the danger\nphrases alone", ""],
            ["0.75", "precision of the\ndanger phrases alone", ""]], 1.55, 1.85);
  note(s, "patterns on word stems, Russian and Kazakh: «потерял сознание», «есінен танып қалды», «отдает в левую руку» …", 3.6);
  script(s, [
    ["The danger phrases are patterns on word stems in both languages — loss of consciousness, chest pain into the arm, trouble breathing. If one fires, urgency becomes emergency; it can never be lowered.", {}],
    ["Measured on their own, the phrases catch 72 percent of emergencies; the model catches 98. So the model carries the safety, and the phrases are a backstop for the cases it misses. They raise some false alarms — for triage that is the right direction.", { bold: true }],
  ]);
}

// ================================================================ 10 doctor
{
  const s = slide(true);
  head(s, "Step 5 — the doctor", "Eleven doctors, and «not sure → therapist»", true);
  cards(s, [["0.78", "macro F1 on 817 real\ncomplaints, 11 doctors", ""],
            ["0.80", "our kept-aside set\n(our six doctors)", ""],
            ["0.98", "our validation", "grey"]], 1.55, 1.85, true);
  note(s, "best: gynaecologist 0.93 · dermatologist 0.86 · endocrinologist 0.86 · urologist 0.83    hardest: therapist 0.64", 3.6, true);
  script(s, [
    ["A linear SVM chooses among eleven doctors: the six from our data, plus orthopedist, rheumatologist, endocrinologist, gynaecologist and urologist, learned from real complaints. When the gap between the top two doctors is small, the system does not guess — the patient goes to a therapist first.", {}],
    ["On 817 real complaints it has never seen, macro F1 is 0.78. Specialties with their own vocabulary are easiest; the therapist is hardest, because it has no symptom profile of its own. Most confusion is between neurologist and orthopedist — back pain into the leg, which polyclinics also send to both.", { bold: true }],
  ], true);
}

// ================================================================ 11 which data to train on
{
  const s = slide();
  head(s, "Test — which data to train on", "Both kinds of text are needed");
  table(s, ["doctor model trained on (six doctors)", "real complaints", "our kept-aside set"], [
    ["our complaints only", "0.65", "0.84"],
    ["ours + 2 137 real complaints", "0.85", "0.81"],
    ["real complaints only", "0.86", "0.32"],
  ], { colW: [5.3, 3.1, 3.1], strong: -1 });
  note(s, "macro F1 · real complaints = the part of RuMedTop3 no model was trained on", 3.4);
  script(s, [
    ["We trained the same doctor model on three different data sets and tested each on both kinds of text. Trained on our complaints only, it gets 0.65 on real ones. Add two thousand real complaints, and it gets 0.85 — losing only three points on ours.", {}],
    ["Trained on real notes alone, it gets 0.86 on real text and 0.32 on ours. Clinical notes and booking-form complaints are different kinds of text; a model learns the kind it is shown. That is why the final model is trained on both.", { bold: true }],
  ]);
}

// ================================================================ 12 typos
{
  const s = slide();
  head(s, "Test — typos", "«балит галава» is understood");
  card(s, M, 1.5, 5.3, 0.6, CARD);
  s.addText("«балит галава и тимпиратура уже неделю»", { x: M + 0.25, y: 1.5, w: 5, h: 0.6,
    fontFace: MONO, fontSize: 12, color: INK, isTextBox: true, margin: 0, valign: "middle" });
  s.addText("→ болит голова · температура · уже неделю", { x: M + 0.25, y: 2.2, w: 5.2, h: 0.35,
    fontFace: BODY, fontSize: 12.5, bold: true, color: INK, isTextBox: true, margin: 0 });
  table(s, ["a typo in every 3rd word", "no repair", "repair"], [
    ["urgency, macro F1", "0.740", "0.764"],
    ["emergencies caught", "0.742", "0.791"],
  ], { x: M + 5.8, y: 1.5, w: 5.7, colW: [2.9, 1.4, 1.4], strong: 2 });
  note(s, "on clean text the repair changes nothing · its dictionary comes from the training data only · Kazakh is never changed", 3.4);
  script(s, [
    ["We added a typo to every third word of the kept-aside set. The models barely notice — they read pieces of words — but the fact layer and the danger phrases match whole words, so a spelling repair runs first: an unknown word becomes the nearest known one.", {}],
    ["With the repair, urgency and emergency recall return to their clean-text level, and on clean text nothing changes. Kazakh words are never touched — «танауым», nose, must not become «тамағым», throat.", { bold: true }],
  ]);
}

// ================================================================ 13 simple vs embeddings
{
  const s = slide();
  head(s, "Test — a bigger model", "Pieces of words vs sentence embeddings");
  table(s, ["kept-aside set", "pieces of words (ours)", "e5 embeddings"], [
    ["urgency, macro F1", "0.757", "0.708"],
    ["emergencies caught", "0.791", "0.816"],
    ["doctor, macro F1 (six doctors)", "0.840", "0.755"],
  ], { colW: [4.7, 3.4, 3.4] });
  note(s, "e5-small: a multilingual model that turns a whole sentence into a vector of meaning", 3.4);
  script(s, [
    ["We compared our models with sentence embeddings — a multilingual model that represents meaning rather than spelling. Expectation: meaning should not care how a complaint is worded.", {}],
    ["On urgency and on choosing the doctor, our simpler models win. Our complaints are built from set phrases, so exact words are the strongest clue, and embeddings abstract them away. Embeddings win on catching emergencies and on Kazakh — where exact words help least.", { bold: true }],
  ]);
}

// ================================================================ 14 limitations
{
  const s = slide();
  head(s, "Limitations", "What this system is not");
  ["Our complaints are synthetic; no doctor and no native Kazakh speaker has reviewed them.",
   "Urgency is not tested on real data: the real corpus has diagnoses, not urgency.",
   "The five new doctors have no Kazakh examples.",
   "The gold standard is 60 complaints annotated by one person.",
   "The danger-phrase list is not a medical triage protocol.",
  ].forEach((t, i) => {
    const y = 1.5 + i * 0.52;
    dot(s, i + 1, M, y, 0.36);
    s.addText(t, { x: M + 0.55, y: y - 0.04, w: 11, h: 0.44, fontFace: BODY, fontSize: 13.5,
      color: INK, isTextBox: true, margin: 0, valign: "middle" });
  });
  script(s, [
    ["We state these ourselves. The data we wrote has not been reviewed by a doctor or a native Kazakh speaker. Urgency could not be tested on real complaints, because no public Russian or Kazakh corpus carries urgency labels.", {}],
    ["The next step is clinical: a physician annotating urgency on real complaints, a native speaker reviewing the Kazakh, and a second annotator for the gold standard. The system does not diagnose, and it is not a replacement for a triage protocol.", { bold: true }],
  ]);
}

// ================================================================ 15 demo
{
  const s = slide();
  head(s, "Live demo", "Type a complaint, see the reasoning");
  s.addImage({ path: path.join(__dirname, "demo_screenshot.png"), x: M, y: 1.45, w: 4.2, h: 2.7 });
  [["«второй день болит горло, температуры нет»", "fever is denied, not a symptom"],
   ["«кеудем қысылады, боль отдает в левую руку»", "mixed language → danger phrase → emergency"],
   ["«боль в пояснице после подъёма тяжести»", "one of the new doctors → orthopedist"],
   ["a real clinical note (RuMedTop3)", "blood pressure 150/100 → cardiologist"],
  ].forEach(([t, sub], i) => {
    const y = 1.5 + i * 0.68;
    dot(s, i + 1, M + 4.55, y, 0.36);
    s.addText(t, { x: M + 5.1, y: y - 0.06, w: 6.4, h: 0.3, fontFace: MONO, fontSize: 11,
      color: INK, isTextBox: true, margin: 0 });
    s.addText(sub, { x: M + 5.1, y: y + 0.24, w: 6.4, h: 0.28, fontFace: BODY, fontSize: 11,
      color: MUTED, isTextBox: true, margin: 0 });
  });
  script(s, [
    ["The demo runs the notebook's own code, so what you see is exactly what was measured. It shows the urgency, the doctor, how sure the models are, and the facts the decision rests on.", {}],
    ["Four clicks: a denied symptom, a mixed-language emergency raised by a danger phrase, one of the new doctors, and a real clinical note. English is refused on purpose — the models never saw it.", { bold: true }],
  ]);
  s.addNotes("Start the app BEFORE the talk (run_demo.bat): the first load trains the models, about 30 s. Use the example buttons.");
}

// ================================================================ APPENDIX
{
  const s = slide(true);
  s.addText("Appendix", { x: M, y: 1.9, w: 9.4, h: 1.0, fontFace: HEAD, fontSize: 46,
    bold: true, color: PAPER, isTextBox: true, margin: 0 });
  s.addText("Backup slides — open when a question comes", { x: M, y: 2.95, w: 10, h: 0.45,
    fontFace: BODY, fontSize: 17, color: ON_DARK, isTextBox: true, margin: 0 });
  script(s, [
    ["A — precision and recall   ·   B — F1 and macro F1   ·   C — how the models work   ·   D — words of the fact layer", { bold: true }],
    ["Numbers are for the urgency model on the kept-aside set (682 complaints), unless a slide says otherwise.", {}],
  ], true);
}

// ---------------------------------------------------------------- A
{
  const s = slide();
  head(s, "Appendix A — precision and recall", "Two questions about the same alarm");
  card(s, M, 1.55, 5.5, 2.4, CARD);
  s.addText("RECALL — of the real emergencies, how many did we catch?", { x: M + 0.3, y: 1.7,
    w: 5.0, h: 0.5, fontFace: BODY, fontSize: 11, bold: true, color: MUTED, isTextBox: true, margin: 0 });
  s.addText("129 / 163 = 0.79", { x: M + 0.3, y: 2.25, w: 5.0, h: 0.7, fontFace: HEAD, fontSize: 30,
    bold: true, color: INK, isTextBox: true, margin: 0 });
  s.addText("34 missed: 30 called “urgent”, 4 “routine”", { x: M + 0.3, y: 3.05, w: 5.0,
    h: 0.4, fontFace: BODY, fontSize: 12, color: MUTED, isTextBox: true, margin: 0 });
  card(s, M + 5.9, 1.55, 5.6, 2.4, INK);
  s.addText("PRECISION — when we said “emergency”, how often were we right?", { x: M + 6.2,
    y: 1.7, w: 5.1, h: 0.5, fontFace: BODY, fontSize: 11, bold: true, color: ON_DARK, isTextBox: true, margin: 0 });
  s.addText("129 / 145 = 0.89", { x: M + 6.2, y: 2.25, w: 5.0, h: 0.7, fontFace: HEAD, fontSize: 30,
    bold: true, color: PAPER, isTextBox: true, margin: 0 });
  s.addText("16 false alarms: 5 routine, 11 urgent", { x: M + 6.2, y: 3.05, w: 5.0, h: 0.4,
    fontFace: BODY, fontSize: 12, color: ON_DARK, isTextBox: true, margin: 0 });
  script(s, [
    ["Recall: of all patients who really were emergencies, what share did we catch — 129 of 163, 0.79. Precision: when the system raised the alarm, how often was it right — 129 of 145, 0.89.", {}],
    ["For triage, recall on emergencies matters most: a missed emergency can cost a life, a false alarm costs a trip. That is why the urgency model's setting was chosen by emergency recall. Raising the alarm more often lifts recall and lowers precision — the danger phrases make exactly that trade.", { bold: true }],
  ]);
}

// ---------------------------------------------------------------- B
{
  const s = slide();
  head(s, "Appendix B — F1 and macro F1", "One number that punishes the weaker side");
  s.addText("F1  =  2 × precision × recall  /  (precision + recall)", { x: M, y: 1.55, w: 11.5,
    h: 0.5, fontFace: MONO, fontSize: 17, bold: true, color: INK, isTextBox: true, margin: 0 });
  cards(s, [["0.727", "routine", ""], ["0.707", "urgent", ""], ["0.838", "emergency", ""],
            ["0.757", "macro F1 = the average", "dark"]], 2.25, 1.6);
  script(s, [
    ["F1 combines precision and recall. It is a harmonic mean, so it stays low when either is low: precision 1.0 with recall 0.1 gives F1 of only 0.18. Macro F1 is F1 per class, then averaged with equal weight: (0.727 + 0.707 + 0.838) / 3 = 0.757.", {}],
    ["Emergencies are only 12 percent of our training data. Accuracy counts every patient equally, so the rare, expensive class can be badly missed while accuracy barely moves. Macro F1 gives it equal weight — that is why we report it.", { bold: true }],
  ]);
}

// ---------------------------------------------------------------- C
{
  const s = slide();
  head(s, "Appendix C — how the models work", "Pieces of words, weighted, then a line");
  [["TF-IDF on 3–5 letter pieces", "«болит» → «бол», «оли», «лит», «боли» … A piece frequent in this complaint but rare across all complaints gets a high weight."],
   ["Logistic regression → urgency", "A weight per piece; a probability per level. C = 2.0, chosen on validation by emergency recall; classes balanced."],
   ["Linear SVM → doctor", "Boundaries between eleven doctors. If the gap between the top two scores is below 0.25, the answer is “therapist first”."],
  ].forEach(([t, d], i) => {
    const y = 1.5 + i * 0.9;
    dot(s, i + 1, M, y + 0.03, 0.4);
    s.addText(t, { x: M + 0.6, y, w: 3.8, h: 0.5, fontFace: HEAD, fontSize: 14, bold: true,
      color: INK, isTextBox: true, margin: 0 });
    s.addText(d, { x: M + 4.5, y, w: 7.0, h: 0.8, fontFace: BODY, fontSize: 11.5,
      color: MUTED, isTextBox: true, margin: 0, valign: "top" });
  });
  script(s, [
    ["The text is cut into overlapping pieces of three to five letters. TF-IDF weights each piece: high if it appears in this complaint, low if it appears in every complaint. The models are linear — they add up the weights.", {}],
    ["Why pieces and not words: Russian and Kazakh change endings constantly, and people make typos. «болит», «болела», «балит» still share most of their pieces. The models train in seconds, and every decision can be traced to the pieces behind it.", { bold: true }],
  ]);
}

// ---------------------------------------------------------------- D
{
  const s = slide();
  head(s, "Appendix D — the fact layer", "Words we use about extraction");
  [["Lemma", "the dictionary form: «болела», «болит» → «болеть» (pymorphy3)"],
   ["NER", "finding named things in text — here symptoms, body parts, duration"],
   ["Negation", "«температуры нет» → denied, not a symptom"],
   ["Gold standard", "60 complaints annotated by hand — the answer key"],
   ["Recall here", "of 69 real symptoms, 37 found = 0.54"],
   ["Precision here", "of 39 symptoms reported, 37 were real = 0.95"],
   ["Code-switching", "two languages in one sentence: «кеудем қысылады, боль отдает в руку»"],
  ].forEach(([t, d], i) => {
    const y = 1.45 + i * 0.39;
    s.addText(t, { x: M, y, w: 2.9, h: 0.36, fontFace: HEAD, fontSize: 13, bold: true, color: INK,
      isTextBox: true, margin: 0, valign: "middle" });
    s.addText(d, { x: M + 3.0, y, w: 8.5, h: 0.36, fontFace: BODY, fontSize: 12, color: MUTED,
      isTextBox: true, margin: 0, valign: "middle" });
  });
  script(s, [
    ["For Russian, each word is reduced to its dictionary form with pymorphy3; for Kazakh, where no such tool exists, stems and endings are matched. Negation is handled separately, so a denied symptom is not counted as one.", {}],
    ["Recall 0.54 at precision 0.95: what the layer reports is almost always right, but it misses about half of what is there, because a symptom can be phrased in hundreds of ways.", { bold: true }],
  ]);
}

pres.writeFile({ fileName: OUT }).then(() => console.log("written:", OUT, "slides:", pageNo));
