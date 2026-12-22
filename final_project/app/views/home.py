"""Главная страница: что это, для кого и как пользоваться."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # корень проекта

import streamlit as st
from streamlit.errors import StreamlitPageNotFoundError

from app.core.metrics import load_metrics
from app.core.theme import apply_theme

apply_theme()

metrics = load_metrics()
sla_test = metrics["sla"]["test"]
high_group = next(row for row in metrics["sla"]["group_check"] if row["group"] == "высокий")
lstm_test = metrics["text"]["lstm"]["test"]

st.title("DEV-навигатор")
st.markdown(
    "Помощник руководителя проекта. Оценивает риск нарушения срока по параметрам назначения "
    "и подсказывает, к какому проекту отнести новую задачу."
)

cards = [
    (":material/timer:", "Оценка риска",
     "По параметрам назначения модель считает вероятность нарушения SLA и относит назначение "
     "к группе риска — низкий, средний или высокий."),
    (":material/checklist:", "Рекомендации",
     "К каждой оценке — список действий: что проверить, кого подключить, как поддержать исполнителя."),
    (":material/alt_route:", "Маршрутизация задачи",
     "По заголовку задачи нейросеть определяет проект и показывает три лучших варианта."),
]
for column, (icon, title, body) in zip(st.columns(3), cards):
    with column:
        with st.container(border=True):
            st.markdown(f":{icon[1:-1]}: **{title}**")
            st.caption(body)

left, right = st.columns([3, 2], gap="large")
with left:
    st.subheader("Как пользоваться")
    st.markdown(
        "1. Откройте **Оценка назначения**.\n"
        "2. Задайте параметры: тип задачи, исполнителя, оценку, приоритет и срок — модель покажет "
        "вероятность нарушения, группу риска и рекомендации.\n"
        "3. Введите название задачи — нейросеть определит проект.\n"
        "4. Добавьте оценку в журнал и скачайте список — его удобно приложить к плану спринта."
    )
    for page, label in (("views/assessment.py", "Открыть оценку назначения"),
                        ("views/results.py", "Посмотреть качество моделей")):
        try:
            st.page_link(page, label=label, icon=":material/arrow_forward:")
        except StreamlitPageNotFoundError:
            pass   # страница открыта напрямую, без навигации приложения

with right:
    st.subheader("Данные")
    data = metrics["data"]
    values = {"Назначений": f"{data['assignments']:,}".replace(",", " "),
              "Задач": f"{data['tasks_text']:,}".replace(",", " "), "Проектов": str(data["projects"]),
              "Нарушений SLA": f"{data['breach_share']:.0%}"}
    for column, name in zip(st.columns(2), values):
        column.metric(name, values[name])

st.subheader("Качество моделей")
st.caption("Метрики на выборке, которая не участвовала в обучении и выборе модели")
columns = st.columns(5)
columns[0].metric("F1 модели риска", f"{sla_test['F1']:.3f}")
columns[1].metric("Находит нарушений", f"{sla_test['Recall']:.1%}")
columns[2].metric("Высокий риск сбывается", f"{high_group['breached_share']:.0%}",
                  help="Доля назначений группы высокого риска, в которых нарушение действительно произошло")
columns[3].metric("Точность нейросети", f"{lstm_test['Accuracy']:.3f}")
columns[4].metric("Топ-2 нейросети", f"{lstm_test['Top-2']:.1%}", help="Верная доля случаев, когда правильный проект попал в два первых варианта нейросети")

st.caption(
    "Модели обучены на данных системы учёта задач разработки ПО. Модель — помощник: окончательное "
    "решение по назначению принимает руководитель."
)
