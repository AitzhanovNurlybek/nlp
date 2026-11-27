"""Demo interface for the triage project.

Run:  streamlit run app.py

Classifiers: the checkpoints written by train.py (checkpoints/<run>/) —
the reported models, not re-trained copies. Language detection, fact
extraction, danger phrases and typo repair: the notebook's own functions,
executed once from triage_project.ipynb. Numbers on the "Результаты" tab are
read from results/ (written by evaluate.py), so they cannot drift from the
evaluation.
"""
import contextlib
import io
import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from src import transformer  # noqa: E402
from src.data import DOCTORS, URGENCY  # noqa: E402
from src.text import clean_text  # noqa: E402

NOTEBOOK = HERE / "triage_project.ipynb"
st.set_page_config(page_title="Triage NLP", page_icon="🩺", layout="wide")


@st.cache_resource(show_spinner="Загружаю функции ноутбука (язык, факты, опасные фразы)…")
def load_notebook():
    cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    code, reached_end = [], False
    for c in cells:
        if c["cell_type"] != "code":
            continue
        src = "".join(c["source"])
        if not reached_end or "typo_fixer = TypoFixer(" in src:
            code.append(src)
        if "def predict_triage(" in src:
            reached_end = True
    ns = {"display": lambda *a, **k: None, "__name__": "triage_notebook"}
    old = os.getcwd()
    os.chdir(HERE)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            for src in code:
                exec(compile(src, "triage_project.ipynb", "exec"), ns)
    finally:
        os.chdir(old)
    return ns


@st.cache_resource(show_spinner="Загружаю обученные модели…")
def load_models():
    ck = HERE / "checkpoints"
    m = {"baseline": {}, "transformer": {}}
    for task in ["urgency", "doctor"]:
        b = ck / f"{task}_baseline" / "model.joblib"
        if b.exists():
            m["baseline"][task] = joblib.load(b)
        t = ck / f"{task}_transformer"
        if transformer.has_checkpoint(t):
            cfg = json.loads((t / "config.json").read_text())
            labels = URGENCY if task == "urgency" else DOCTORS
            model, tok = transformer.load(cfg, labels, t / "model.pt")
            m["transformer"][task] = (model, tok, cfg)
    metrics = json.loads((HERE / "results" / "metrics.json").read_text(encoding="utf-8"))
    return m, metrics


ns = load_notebook()
MODELS, METRICS = load_models()

DOCTOR_RU = {d: d for d in DOCTORS}
URGENCY_VIEW = {
    "emergency": ("🚨 ЭКСТРЕННО", "#c0392b", "Вызвать скорую / экстренная помощь"),
    "urgent": ("⚠️ СРОЧНО", "#d68910", "Записаться в ближайшие дни"),
    "routine": ("✅ ПЛАНОВО", "#1e8449", "Обычная запись к врачу"),
}
LANG_VIEW = {"ru": "русский", "kk": "казахский", "mixed": "смешанный (ru + kk)"}
EXAMPLES = {
    "🇷🇺 Горло, без температуры": "второй день болит горло, температуры нет",
    "🇷🇺 Инсульт (правило)": "внезапно онемела рука и перекосило лицо, речь смазанная",
    "🇷🇺 С ошибками": "балит галава и тимпиратура уже неделю",
    "🇰🇿 Горло": "Сәлеметсіз бе, үшінші күн тамағым ауырады, жұтынғанда ауырады",
    "🇰🇿 Потеря сознания": "есінен танып қалды, дем ала алмай жатыр",
    "🔀 Смешанный: кашель": "Сәлеметсіз бе, қызуым бар, кашель не проходит уже неделю",
    "🔀 Смешанный: грудь → рука": "кеудем қысылады, боль отдает в левую руку",
    "🇰🇿 Профосмотр": "жыл сайынғы тексеруден өткім келеді",
    "🆕 Поясница": "боль в пояснице после подъёма тяжести",
    "🆕 Жажда": "сильная жажда и сухость во рту, похудел за месяц",
    "🆕 Цистит": "жжение при мочеиспускании, часто бегаю в туалет",
    "🏥 Реальная запись (RuMedTop3)": "Головную боль, \"мелькание мушек перед глазами\" на фоне "
                                      "повышения цифр АД до 150\\100 мм.рт.ст., учащенное сердцебиение",
}
MODEL_NAMES = {"transformer": "Transformer · fine-tuned multilingual-e5-small",
               "baseline": "Baseline · TF-IDF (символьные 3–5-граммы) + LR / SVM"}


def classify(kind, task, text):
    """Return (labels, scores, kind of score) for one complaint."""
    labels = URGENCY if task == "urgency" else DOCTORS
    if kind == "transformer":
        model, tok, cfg = MODELS["transformer"][task]
        p = transformer.predict_proba(model, tok, [text], cfg["max_length"])[0]
        return labels, p, "probability (softmax)"
    model = MODELS["baseline"][task]
    c = clean_text(text)
    if hasattr(model, "predict_proba"):
        return list(model.classes_), model.predict_proba([c])[0], "probability"
    return list(model.classes_), model.decision_function([c])[0], "SVM decision score"


def doctor_confidence(kind, scores):
    s = np.sort(scores)
    return float(s[-1]) if kind == "transformer" else float(s[-1] - s[-2])


def analyse(text, kind, repair):
    fixed = ns["typo_fixer"].fix(text) if repair else text
    ents = ns["extract_entities_any"](fixed)
    lang = ents.pop("lang")
    labs, p, _ = classify(kind, "urgency", fixed)
    urgency = labs[int(np.argmax(p))]
    raised = bool(ns["has_red_flag"](clean_text(fixed)))
    if raised:
        urgency = "emergency"
    out = {"fixed": fixed if fixed != str(text).lower() else None, "entities": ents, "lang": lang,
           "urgency": urgency, "urgency_scores": pd.Series(p, index=labs), "raised": raised}
    if urgency != "emergency":
        dl, ds, dkind = classify(kind, "doctor", fixed)
        conf = doctor_confidence(kind, ds)
        thr = METRICS["doctor"][kind]["abstain"]["threshold"]
        best = dl[int(np.argmax(ds))]
        out.update(doctor=best if conf >= thr else "терапевт (модель не уверена)",
                   doctor_scores=pd.Series(ds, index=dl).sort_values(ascending=False),
                   doctor_kind=dkind, conf=conf, thr=thr)
    return out


def show_input(text, kind):
    """What the model actually receives."""
    c = clean_text(text)
    st.markdown(f"**1. Очищенный текст** (`clean_text`): `{c}`")
    if kind == "transformer":
        model, tok, cfg = MODELS["transformer"]["urgency"]
        enc = tok(transformer.PREFIX + text, truncation=True, max_length=cfg["max_length"])
        toks = tok.convert_ids_to_tokens(enc["input_ids"])
        st.markdown(f"**2. Токенизатор XLM-R (SentencePiece, словарь 250 002)**: на вход подаётся "
                    f"`\"query: \" + сырой текст`, {len(toks)} токенов из максимума {cfg['max_length']} "
                    f"(длиннее — обрезается; в батче короткие дополняются `<pad>`).")
        st.dataframe(pd.DataFrame({"token": toks, "token id": enc["input_ids"],
                                   "attention mask": enc["attention_mask"]}).T.astype(str), width="stretch")
        st.caption("<s> и </s> — служебные токены начала и конца; attention mask = 1 у настоящих токенов, "
                   "0 у паддинга. Дальше: 12 слоёв Transformer → среднее по токенам → Linear → softmax.")
    else:
        vec = MODELS["baseline"]["urgency"].named_steps["tfidf"]
        x = vec.transform([c])
        names = vec.get_feature_names_out()
        top = sorted(zip(x.indices, x.data), key=lambda t: -t[1])[:14]
        st.markdown(f"**2. TF-IDF по символьным 3–5-граммам**: вектор длины {len(names):,}, "
                    f"ненулевых признаков {x.nnz}. Самые весомые:")
        st.dataframe(pd.DataFrame({"n-gram": [f"«{names[i]}»" for i, _ in top],
                                   "weight": [round(float(w), 3) for _, w in top]}).T.astype(str), width="stretch")
        st.caption("Ни токенизатора, ни паддинга: жалоба = один разреженный вектор. "
                   "Дальше: логистическая регрессия (срочность) / линейный SVM (врач).")


# ---------------------------------------------------------------- page
st.title("🩺 Триаж жалоб пациента")
st.caption("Русский · казахский · смешанный текст  →  срочность и врач. Система **не ставит диагноз**.")
tab_demo, tab_how, tab_numbers = st.tabs(["Попробовать", "Как это работает", "Результаты"])

with tab_demo:
    if "complaint" not in st.session_state:
        st.session_state.complaint = EXAMPLES["🔀 Смешанный: грудь → рука"]
    st.write("**Примеры** (нажмите, чтобы подставить):")
    cols = st.columns(4)
    for i, (label, txt) in enumerate(EXAMPLES.items()):
        if cols[i % 4].button(label, width="stretch"):
            st.session_state.complaint = txt
    text = st.text_area("Жалоба пациента", key="complaint", height=100, placeholder="Опишите, что беспокоит…")
    available = [k for k in ["transformer", "baseline"] if len(MODELS[k]) == 2]
    kind = st.radio("Модель", available, format_func=MODEL_NAMES.get, horizontal=True)
    repair = st.toggle("Исправлять опечатки", value=True,
                       help="Словарь собран только по обучающей части. Казахские слова не трогаются.")

    letters = [ch for ch in text.lower() if ch.isalpha()]
    cyr = [ch for ch in letters if "а" <= ch <= "я" or ch in "ёәғқңөұүһі"]
    if letters and len(cyr) / len(letters) < 0.5:
        st.error("**Язык не поддерживается.** Модели обучены только на русском и казахском. "
                 "На английском или латинице ответ был бы случайным, поэтому система отказывается отвечать.")
    elif text.strip():
        r = analyse(text, kind, repair)
        if r["fixed"]:
            st.info(f"✏️ Исправлены опечатки, понято как: «{r['fixed']}»")
        badge, color, advice = URGENCY_VIEW[r["urgency"]]
        st.markdown(f"""<div style="border-left:8px solid {color};padding:14px 18px;border-radius:8px;
            background:rgba(127,127,127,.08);margin:8px 0 16px"><div style="font-size:28px;font-weight:700;
            color:{color}">{badge}</div><div style="font-size:17px">{advice}</div></div>""",
                    unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        c1.metric("Язык", LANG_VIEW.get(r["lang"], r["lang"]))
        c2.metric("Врач", r.get("doctor", "— (скорая)"))
        c3.metric("Поднято опасной фразой", "да" if r["raised"] else "нет")
        if r["raised"]:
            st.warning("Сработала опасная фраза: правила могут только **повысить** срочность.")

        with st.expander("🔎 Как текст превращается во вход модели", expanded=False):
            show_input(r["fixed"] or text, kind)

        left, right = st.columns(2)
        with left:
            st.subheader("Что система извлекла")
            e = r["entities"]
            st.table(pd.DataFrame({"": ["Симптомы", "Где", "Как долго", "Отрицает"],
                                   "значение": [", ".join(e["symptoms"]) or "—", ", ".join(e["locations"]) or "—",
                                                e["duration_text"] or "—", ", ".join(e["negated"]) or "—"]})
                     .set_index(""))
        with right:
            st.subheader("Уверенность модели")
            st.write("Срочность:")
            st.bar_chart(r["urgency_scores"].reindex(URGENCY).rename("p"), horizontal=True, height=150)
            if "doctor_scores" in r:
                st.write(f"Врач — {r['doctor_kind']}; уверенность **{r['conf']:.2f}**, порог {r['thr']:.2f} "
                         f"(подобран на валидации; ниже порога — к терапевту):")
                st.bar_chart(r["doctor_scores"].head(5).rename("score"), horizontal=True, height=190)
            else:
                st.info("При экстренной срочности врач не выбирается: нужна скорая.")

with tab_how:
    card = json.loads((HERE / "results" / "data_card.json").read_text(encoding="utf-8"))
    st.subheader("Конвейер")
    st.markdown("Сырой текст → очистка и исправление опечаток → определение языка → факты (NER) → "
                "векторизация / токенизация → модель → вероятности → правило безопасности и порог уверенности → ответ")
    st.subheader("Данные")
    bs = card["by_source_split"]
    src_total = {s: sum(v for k, v in bs.items() if k.startswith(s + "/"))
                 for s in ["ours", "ours_holdout", "rumedtop3", "medqa"]}
    c = st.columns(4)
    for col, (s, name) in zip(c, [("ours", "Наши жалобы"), ("ours_holdout", "Наши, другими словами"),
                                  ("rumedtop3", "RuMedTop3 (реальные)"), ("medqa", "Форум (реальные)")]):
        col.metric(name, f"{src_total.get(s, 0):,}".replace(",", " "))
    st.metric("Всего жалоб", f"{card['total_complaints']:,}".replace(",", " "))
    st.dataframe(pd.Series(bs, name="жалоб").to_frame(), width="stretch")
    st.caption("Разбиение без утечек: похожие жалобы (косинус символьных n-грамм ≥ 0.8) всегда в одной части; "
               f"убрано из оценки как почти-дубликаты обучающих: {card['leakage_filter_removed']}.")

with tab_numbers:
    st.subheader("Baseline vs Transformer на одних и тех же test-выборках")
    st.markdown((HERE / "results" / "results_table.md").read_text(encoding="utf-8"))
    for f in ["curves_urgency.png", "curves_doctor.png", "learning_curve_urgency.png",
              "confusion_urgency_transformer.png", "confusion_doctor_transformer.png"]:
        p = HERE / "results" / f
        if p.exists():
            st.image(str(p), caption=f)
