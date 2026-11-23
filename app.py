"""Demo interface for the triage project.

Run:  streamlit run app.py

The app does not re-implement anything. It executes the notebook's own code
cells (up to and including `predict_triage`) once, caches the result, and
calls the same functions the notebook calls. What you see here is exactly
what the notebook computes.
"""
import contextlib
import io
import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # notebook cells draw plots; nothing must pop up here

import numpy as np
import pandas as pd
import streamlit as st

HERE = Path(__file__).resolve().parent
NOTEBOOK = HERE / "triage_project.ipynb"
LAST_CELL_MARKER = "def predict_triage("
PATCH_MARKER = "# The demo executes this cell too."

st.set_page_config(page_title="Triage NLP", page_icon="🩺", layout="wide")


@st.cache_resource(show_spinner="Обучаю модели из ноутбука (≈30 секунд, один раз)…")
def load_notebook():
    cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    code, reached_end = [], False
    for c in cells:
        if c["cell_type"] != "code":
            continue
        src = "".join(c["source"])
        if not reached_end or PATCH_MARKER in src:
            code.append(src)
        if LAST_CELL_MARKER in src:
            reached_end = True
    sys.path.insert(0, str(HERE))  # typo_fix.py lives next to the notebook
    ns = {"display": lambda *a, **k: None, "__name__": "triage_notebook"}
    old_cwd = os.getcwd()
    os.chdir(HERE)  # the notebook reads its CSVs by relative path
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            for src in code:
                exec(compile(src, "triage_project.ipynb", "exec"), ns)
    finally:
        os.chdir(old_cwd)
    import matplotlib.pyplot as plt
    plt.close("all")
    return ns


ns = load_notebook()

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
    "🆕 Поясница (ортопед)": "боль в пояснице после подъёма тяжести",
    "🆕 Жажда (эндокринолог)": "сильная жажда и сухость во рту, похудел за месяц",
    "🆕 Цистит (уролог)": "жжение при мочеиспускании, часто бегаю в туалет",
    "🏥 Реальная запись (RuMedTop3)": "Головную боль, \"мелькание мушек перед глазами\" на фоне "
                                      "повышения цифр АД до 150\\100 мм.рт.ст., учащенное сердцебиение",
}


DOCTOR_MODELS = {
    "11 врачей · наши + 4 645 реальных": ("specialist_pipeline_all", "CONF_THRESHOLD_ALL"),
    "6 врачей · наши + 2 137 реальных": ("specialist_pipeline_mixed", "CONF_THRESHOLD_MIXED"),
    "6 врачей · только наши данные": None,
}


@contextlib.contextmanager
def doctor_model(choice: str):
    """Temporarily point the notebook's functions at the chosen specialist model.

    predict_triage and margin_of read these two globals at call time, so the
    swap changes which model they use, and the finally-block restores it.
    """
    names = DOCTOR_MODELS[choice]
    if names is None:
        yield
        return
    saved = ns["specialist_pipeline"], ns["CONF_THRESHOLD"]
    ns["specialist_pipeline"] = ns[names[0]]
    ns["CONF_THRESHOLD"] = ns[names[1]]
    try:
        yield
    finally:
        ns["specialist_pipeline"], ns["CONF_THRESHOLD"] = saved


def explain(text: str, repair: bool, choice: str):
    """predict_triage plus the model scores behind it, for display only."""
    with doctor_model(choice):
        if repair:
            r = ns["predict_triage_robust"](text)
            clean = ns["clean_text"](ns["typo_fixer"].fix(text))
        else:
            r = ns["predict_triage"](text)
            clean = ns["clean_text"](text)

        urg = ns["urgency_pipeline"]
        proba = pd.Series(urg.predict_proba([clean])[0], index=urg.classes_)

        spec = ns["specialist_pipeline"]
        dec = pd.Series(spec.decision_function([clean])[0], index=spec.classes_)
        margin = float(ns["margin_of"]([clean])[0])
        threshold = ns["CONF_THRESHOLD"]
    return r, proba, dec.sort_values(ascending=False), margin, threshold


# ---------------------------------------------------------------- header
st.title("🩺 Триаж жалоб пациента")
st.caption("Русский · казахский · смешанный текст  →  срочность и профиль врача. "
           "Система **не ставит диагноз** — это осознанное ограничение.")

tab_demo, tab_how, tab_numbers = st.tabs(["Попробовать", "Как это работает", "Результаты"])

# ---------------------------------------------------------------- demo
with tab_demo:
    if "complaint" not in st.session_state:
        st.session_state.complaint = EXAMPLES["🔀 Смешанный: грудь → рука"]

    st.write("**Примеры** (нажмите, чтобы подставить):")
    cols = st.columns(4)
    for i, (label, txt) in enumerate(EXAMPLES.items()):
        if cols[i % 4].button(label, width="stretch"):
            st.session_state.complaint = txt

    text = st.text_area("Жалоба пациента", key="complaint", height=100,
                        placeholder="Опишите, что беспокоит…")
    repair = st.toggle("Исправлять опечатки", value=True,
                       help="Словарь собран только по обучающей части. Казахские слова не трогаются.")
    mixed = st.radio(
        "Модель выбора врача", list(DOCTOR_MODELS), index=0, horizontal=True,
        help="11 врачей: + ортопед, ревматолог, эндокринолог, гинеколог, уролог; F1 0.78 на реальном тесте "
             "(11 классов). 6 врачей + реальные: F1 0.85 на реальных. Только наши: 0.65 на реальных. "
             "Новые 5 врачей выучены только по реальным записям, казахского для них нет.")

    letters = [ch for ch in text.lower() if ch.isalpha()]
    cyr = [ch for ch in letters if "а" <= ch <= "я" or ch in "ёәғқңөұүһі"]
    if letters and len(cyr) / len(letters) < 0.5:
        st.error("**Язык не поддерживается.** Модели обучены только на русском и казахском "
                 "(в том числе смешанном). На английском или латинице ответ был бы "
                 "случайным, поэтому система честно отказывается отвечать.")
    elif text.strip():
        r, proba, dec, margin, threshold = explain(text, repair, mixed)
        if r.get("understood_as"):
            st.info(f"✏️ Исправлены опечатки, понято как: «{r['understood_as']}»")
        badge, color, advice = URGENCY_VIEW[r["urgency"]]

        st.markdown(
            f"""<div style="border-left:8px solid {color};padding:14px 18px;
            border-radius:8px;background:rgba(127,127,127,.08);margin:8px 0 16px">
            <div style="font-size:28px;font-weight:700;color:{color}">{badge}</div>
            <div style="font-size:17px">{advice}</div></div>""",
            unsafe_allow_html=True)

        c1, c2, c3 = st.columns(3)
        c1.metric("Язык", LANG_VIEW.get(r["lang"], r["lang"]))
        c2.metric("Врач", r["specialist"] or "— (скорая)")
        c3.metric("Поднято правилом", "да" if r["raised_by_rule"] else "нет")

        if r["raised_by_rule"]:
            st.warning("Сработала опасная фраза. Правила могут только **повысить** срочность, "
                       "но никогда не понижают её: ложная тревога стоит лишней поездки, "
                       "пропуск может стоить жизни.")

        left, right = st.columns(2)
        with left:
            st.subheader("Что система извлекла")
            e = r["entities"]
            facts = {
                "Симптомы": ", ".join(e["symptoms"]) or "—",
                "Где": ", ".join(e["locations"]) or "—",
                "Как долго": e["duration_text"] or "—",
                "Отрицает": ", ".join(e["negated"]) or "—",
            }
            st.table(pd.DataFrame(facts.items(), columns=["", "значение"]).set_index(""))
            st.caption("Этот слой нужен не ради точности: врач может проверить, "
                       "из чего система исходила, а не верить метке вслепую.")
        with right:
            st.subheader("Уверенность моделей")
            st.write("Срочность (вероятность):")
            st.bar_chart(proba.reindex(["routine", "urgent", "emergency"]).rename("p"),
                         horizontal=True, height=160)
            if r["urgency"] != "emergency":
                st.write(f"Врач: отрыв лучшего класса от второго = **{margin:.2f}** "
                         f"(порог {threshold}, ниже порога — к терапевту)")
                st.bar_chart(dec.head(4).rename("score"), horizontal=True, height=180)
            else:
                st.info("При экстренной срочности врач не выбирается: нужна скорая.")

with tab_how:
    st.subheader("Пять шагов")
    steps = [
        ("1. Очистка текста", "Нижний регистр, сохраняем 9 казахских букв (ә ғ қ ң ө ұ ү һ і). "
                               "Раньше они молча стирались."),
        ("2. Язык", "Модель по написанию каждого слова: на смешанных фразах 0.43 → 0.98 "
                    "по сравнению с правилом по буквам."),
        ("3. Факты (NER)", "Русский — pymorphy3 + Natasha, казахский — основы и суффиксы. "
                           "Отрицание («температуры нет») учитывается отдельно."),
        ("4. Срочность", "TF-IDF по символьным n-граммам (3–5) + логистическая регрессия, "
                         "C выбран на валидации по recall экстренных."),
        ("5. Врач", "TF-IDF + LinearSVC; если модель не уверена (малый отрыв) — к терапевту. "
                    "Порог выбран на валидации."),
    ]
    for title, body in steps:
        st.markdown(f"**{title}** — {body}")
    st.markdown("**Слой безопасности:** опасные фразы на двух языках (регулярки по основам) "
                "могут только повысить срочность до «экстренно».")

    st.subheader("Данные")
    t1, t2, t3 = st.columns(3)
    t1.metric("Наши жалобы", "6 387", help="= 4 470 + 958 + 959, делятся на три части ниже")
    t2.metric("+ отложенные, другими словами", "682", help="отдельный файл, в обучении не участвует")
    t3.metric("+ реальные жалобы (RuMedTop3)", "6 360",
              help="С 11 врачами подходит 6 298 (99%): 4 645 в обучении, 836 для выбора порога, 817 в тесте. "
                   "С 6 врачами подходило 2 953 (46%).")
    st.write("**Как делятся 6 387 наших жалоб:**")
    d1, d2, d3, d4 = st.columns(4)
    d1.metric("Обучение", "4 470")
    d2.metric("Валидация", "958")
    d3.metric("Тест (один раз)", "959")
    d4.metric("Внешняя выборка", "682")
    st.caption("Языки: ru 4 995 · kk 1 067 · mixed 325. Данные синтетические, "
               "врач и носитель казахского их не проверяли — говорим это сами.")

# ---------------------------------------------------------------- numbers
with tab_numbers:
    st.subheader("Какой цифре верить")
    st.write("Каждый шаг вниз убирает одно допущение.")
    ladder = pd.DataFrame({
        "выборка": ["Своя (тест)", "Своя, другими словами", "Реальные жалобы (RuMedTop3)"],
        "выбор врача, F1": [0.976, 0.840, 0.641],
    }).set_index("выборка")
    st.bar_chart(ladder, horizontal=True, height=220)

    st.dataframe(pd.DataFrame([
        ["Срочность, F1 (валидация / тест / внешняя)", "0.988 / 0.983 / 0.757"],
        ["Recall экстренных", "0.982 / 0.982 / 0.791"],
        ["Выбор врача, F1", "0.983 / 0.976 / 0.840"],
        ["Выбор врача на реальных жалобах", "0.641"],
        ["Неделя 4: + реальные жалобы в обучении (отложенная часть RuMedTop3)", "0.647 → 0.851"],
        ["Неделя 4: цена на нашей внешней выборке", "0.840 → 0.814"],
        ["11 врачей: покрытие RuMedTop3", "46% → 99% (6 298 из 6 360)"],
        ["11 врачей: F1 на реальном тесте (817, 11 классов)", "0.779"],
        ["11 врачей: цена на старых 6 врачах (реальный тест)", "0.821 → 0.781"],
        ["Опечатки в 30% слов: срочность F1 без / с исправлением", "0.740 → 0.764"],
        ["Опечатки в 30% слов: recall экстренных без / с исправлением", "0.742 → 0.791"],
        ["Длительность на эталоне: найдено из 22", "11 → 16"],
        ["NER: recall / precision (60 размеченных вручную)", "0.536 / 0.949"],
        ["Опасные фразы отдельно: recall", "0.30 → 0.72"],
        ["Опасные фразы отдельно: precision", "0.87 → 0.75"],
        ["Язык, смешанные фразы: правило → модель", "0.43 → 0.98"],
        ["Эмбеддинги e5 vs наша модель (внешняя)", "0.708 vs 0.757"],
    ], columns=["метрика", "значение"]).set_index("метрика"), width="stretch")
    st.caption("Цифры из прогона ноутбука `triage_project.ipynb`.")
