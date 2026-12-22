"""Рабочая страница: оценка назначения (риск SLA и рекомендации) и проект по заголовку задачи."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # корень проекта

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from app.core import recommendations, sla, text
from app.core.metrics import load_metrics
from app.core.theme import (apply_theme, dark_plot, GROUP_LABELS, MUTED, recommendation_item,
                            risk_badge, TEAL, token_list)

apply_theme()

sla_model = sla.load_model()
text_model = text.load_model()
metrics = load_metrics()
limits = sla_model["limits"]
precision = metrics["sla"]["test"]["Precision"]

st.title("Оценка назначения")
st.caption("Слева — параметры назначения: модель оценит риск нарушения SLA и даст рекомендации. "
           "Справа — название задачи: нейросеть определит проект.")

# готовые наборы параметров — по кнопке заполняют форму
EXAMPLES = {
    "Рискованное назначение": dict(task_type="development", developer_role="qa", experience_years=1,
                                  story_points=8, priority=4, has_high_priority=True, allowed_days=3,
                                  assignment_seq=2),
    "Спокойное назначение": dict(task_type="incident", developer_role="release_manager", experience_years=6,
                                 story_points=3, priority=3, has_high_priority=False, allowed_days=5,
                                 assignment_seq=1),
}
TITLE_EXAMPLES = [
    ("Инцидент на АЗС", "Инцидент: неверные показания датчика уровня топлива на АЗС"),
    ("Документация для котельной", "Документация: суточный расход мазута на котельной"),
    ("Приложение для инспектора", "Интеграция: мобильное приложение инспектора АЗС с журналом операций"),
]

left, right = st.columns([1, 1], gap="large")

# ------------------------------------------------------------------ оценка риска
with left:
    st.subheader("Риск нарушения SLA")

    # значения формы по умолчанию; кнопки-примеры меняют их через session_state
    DEFAULTS = dict(task_type="development", developer_role="backend", experience_years=2, story_points=5,
                    priority=3, has_high_priority=False, allowed_days=3, assignment_seq=1)
    for key, value in DEFAULTS.items():
        st.session_state.setdefault(f"sla_{key}", value)

    example_buttons = st.columns(len(EXAMPLES))
    for column, (name, values) in zip(example_buttons, EXAMPLES.items()):
        if column.button(f"Пример: {name.lower()}", width="stretch"):
            for key, value in values.items():
                st.session_state[f"sla_{key}"] = value

    with st.container(border=True):
        st.markdown("**Параметры назначения**")
        first, second = st.columns(2)
        inputs = {
            "task_type": first.selectbox("Тип задачи", list(sla.TASK_TYPES), key="sla_task_type",
                                         format_func=sla.TASK_TYPES.get),
            "developer_role": second.selectbox("Роль исполнителя", list(sla.ROLES), key="sla_developer_role",
                                               format_func=sla.ROLES.get),
            "experience_years": first.slider("Опыт исполнителя", int(limits["experience_years"][0]),
                                             int(limits["experience_years"][1]), key="sla_experience_years",
                                             help="полных лет"),
            "story_points": second.slider("Оценка задачи", int(limits["story_points"][0]),
                                          int(limits["story_points"][1]), key="sla_story_points",
                                          help="story points"),
            "priority": first.slider("Приоритет задачи", int(limits["priority"][0]), int(limits["priority"][1]),
                                     key="sla_priority", help="1 — низкий, 5 — высокий"),
            "has_high_priority": second.toggle("Метка высокого приоритета", key="sla_has_high_priority"),
            "allowed_days": first.slider("Срок SLA", int(limits["allowed_days"][0]), int(limits["allowed_days"][1]),
                                         key="sla_allowed_days", help="дней"),
            "assignment_seq": second.slider("Номер назначения по счёту", int(limits["assignment_seq"][0]),
                                            int(limits["assignment_seq"][1]), key="sla_assignment_seq",
                                            help="1 — задача назначена впервые"),
        }

    assessed = sla.assess(sla_model, **inputs)
    probability, group = assessed["probability"], assessed["group"]
    verdict = "Модель ждёт нарушение срока" if assessed["breach_expected"] else "Модель нарушения срока не ждёт"
    st.markdown(f'<div style="color:{MUTED}; font-size:14px; margin:6px 0 2px 0;">{verdict} '
                f'(порог решения {assessed["threshold"]:.1f})</div>', unsafe_allow_html=True)
    risk_badge(group, probability)
    st.progress(min(probability, 1.0), text="Ниже 0.4 — низкий риск · от 0.4 до 0.7 — средний · от 0.7 — высокий")

    st.markdown("**Рекомендации**")
    for title, body in recommendations.build_recommendations(inputs, probability, group, precision):
        recommendation_item(title, body)

    with st.expander("Что повлияло на оценку"):
        st.caption("Вклад признаков по логистической регрессии, обученной на тех же данных: "
                   "правее нуля — повышает риск, левее — понижает.")
        contributions = sla.explain(sla_model, **inputs).head(6)
        with dark_plot():
            fig, ax = plt.subplots(figsize=(6.5, 3.2))
            colors = ["#F87171" if value > 0 else "#34D399" for value in contributions["Вклад"]]
            ax.barh(contributions["Признак"], contributions["Вклад"], color=colors)
            ax.axvline(0, color=MUTED, linewidth=0.8)
            ax.set_xlabel("Вклад в оценку")
            ax.grid(axis="x")
            ax.set_axisbelow(True)
            for spine in ("top", "right", "left"):
                ax.spines[spine].set_visible(False)
            st.pyplot(fig, clear_figure=True)

    with st.expander("Что снизит риск"):
        st.caption("Как изменится оценка, если изменить один параметр, а остальные оставить как есть.")
        base_probability, scenario_rows = sla.scenarios(sla_model, **inputs)
        for row in scenario_rows:
            if row["Применено"]:
                st.markdown(f"**{row['Сценарий']}**: вероятность нарушения "
                            f"снизится с {base_probability:.0%} до {row['Вероятность']:.0%} — "
                            f"{GROUP_LABELS[row['Группа']].lower()}.")
            else:
                st.markdown(f"**{row['Сценарий']}** — уже выполнено: у исполнителя достаточно опыта.")
        st.caption("Остальные параметры — оценка задачи, срок и приоритет — оценку модели почти не меняют: "
                   "решают опыт исполнителя и его роль.")

    action1, action2 = st.columns(2)
    if action1.button("Добавить в журнал", width="stretch", type="primary"):
        entry = {"Параметры": sla.input_summary(**inputs), "Вероятность": f"{probability:.0%}",
                 "Группа риска": GROUP_LABELS[group]}
        st.session_state.setdefault("log", []).append(entry)
        st.toast("Оценка добавлена в журнал")
    report = (
        "Заключение по назначению — DEV-навигатор\n\n"
        f"Параметры: {sla.input_summary(**inputs)}\n"
        f"Вероятность нарушения SLA: {probability:.1%}\n"
        f"Группа риска: {GROUP_LABELS[group].lower()}\n"
        f"Ответ модели: {'нарушение прогнозируется' if assessed['breach_expected'] else 'нарушение не прогнозируется'}"
        f" (порог {assessed['threshold']:.1f})\n\nРекомендации:\n"
        + "\n".join(f"{number}. {title}. {body}" for number, (title, body) in enumerate(
            recommendations.build_recommendations(inputs, probability, group, precision), start=1))
    )
    action2.download_button("Скачать заключение", report, file_name="заключение.txt", mime="text/plain",
                            width="stretch")

# ------------------------------------------------------------------ проект по заголовку
with right:
    st.subheader("Проект по заголовку задачи")

    title_examples = st.columns(len(TITLE_EXAMPLES))
    for column, (label, example) in zip(title_examples, TITLE_EXAMPLES):
        if column.button(label, width="stretch", help=example):
            st.session_state["task_title"] = example

    task_title = st.text_input("Название задачи", key="task_title",
                               placeholder="Например: Инцидент: неверные показания датчика уровня топлива на АЗС")

    if not task_title.strip():
        st.info("Введите название задачи — нейросеть определит, к какому проекту она относится.")
    else:
        result = text.predict_project(task_title, text_model)
        if result["warning"]:
            st.warning(result["warning"])
        if result["top"]:
            best = result["top"][0]
            st.markdown(
                f'<div class="risk-badge" style="background:{TEAL}1F; border-color:{TEAL};">'
                f'<div class="label" style="color:{TEAL};">Проект · {best["code"]}</div>'
                f'<div style="font-size:26px; font-weight:700; line-height:1.25; color:#E6EDF7; margin:6px 0;">'
                f'{best["name"]}</div>'
                f'<div class="note">{best["description"]}</div>'
                f'<div class="note" style="margin-top:8px;">уверенность модели — <b style="color:#E6EDF7;">'
                f'{best["probability"]:.0%}</b></div></div>',
                unsafe_allow_html=True,
            )
            if result["close"]:
                st.warning("Два проекта близки по вероятности — по такому названию однозначного ответа нет. "
                           "Проверьте варианты вручную.")
            elif result.get("unknown_share", 0) >= 0.5:
                st.warning("Половина слов или больше нейросети незнакома — надёжность ответа снижена.")

            st.markdown("**Три лучших варианта**")
            variants = pd.DataFrame([{"Проект": f'{variant["name"]} ({variant["code"]})',
                                      "Вероятность": f'{variant["probability"]:.0%}'}
                                     for variant in result["top"]])
            st.dataframe(variants, hide_index=True, width="stretch")

            with st.expander("Какие слова увидела модель"):
                token_list(result["tokens"], text_model["vocab"])
                st.caption("Бирюзовые слова модель знает по обучающей выборке, серые — встречает впервые.")

# ------------------------------------------------------------------ журнал
st.divider()
log_title, log_clear = st.columns([4, 1])
log_title.subheader("Журнал оценок")
log = st.session_state.get("log", [])
if log_clear.button("Очистить журнал", width="stretch") and log:
    st.session_state["log"] = []
    log = []
if not log:
    st.caption("Журнал пуст. Оцените назначение и нажмите «Добавить в журнал».")
else:
    st.dataframe(pd.DataFrame(log), hide_index=True, width="stretch")
    csv = pd.DataFrame(log).to_csv(index=False).encode("utf-8-sig")
    st.download_button("Скачать журнал (CSV)", csv, file_name="journal.csv", mime="text/csv")
