"""Страница «Результаты моделей»: витрина качества — метрики, параметры обучения, графики.

Все числа берутся из models/metrics.json — его заполняет ноутбук
notebooks/dev_navigator_models.ipynb при обучении моделей.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # корень проекта

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st

from app.core.metrics import load_metrics
from app.core.sla import FEATURE_LABELS
from app.core.text import load_model
from app.core.theme import BG, MUTED, TEAL, TEXT, apply_theme, dark_plot

apply_theme()

metrics = load_metrics()
SLA_KEYS = ["Accuracy", "Precision", "Recall", "F1", "ROC-AUC"]
TEXT_KEYS = ["Accuracy", "Macro F1", "Top-2"]
LINE_COLORS = ["#2DD4BF", "#60A5FA", "#FBBF24", "#F472B6"]


def metric_row(values, keys, help_texts=None):
    """Одна строка карточек-метрик."""
    for column, key in zip(st.columns(len(keys)), keys):
        column.metric(key, f"{values[key]:.3f}", help=(help_texts or {}).get(key))


def number_columns(frame, keys):
    """Настройка числовых колонок таблицы: три знака после точки."""
    return {key: st.column_config.NumberColumn(key, format="%.3f")
            for key in keys if key in frame.columns}


def clean_axes(ax, grid_axis="x"):
    ax.grid(axis=grid_axis)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)


def horizontal_bars(labels, values, title, x_limits, digits=3):
    """Горизонтальные полосы с подписями значений — для сравнения моделей."""
    with dark_plot():
        fig, ax = plt.subplots(figsize=(7, 3.2))
        ax.barh(labels[::-1], values[::-1], color=TEAL)
        for position, value in enumerate(values[::-1]):
            ax.text(value + (x_limits[1] - x_limits[0]) * 0.01, position, f"{value:.{digits}f}",
                    va="center", fontsize=10)
        ax.set_xlim(*x_limits)
        ax.set_title(title, loc="left")
        clean_axes(ax, "x")
        ax.tick_params(axis="y", length=0)
        st.pyplot(fig, clear_figure=True)


def confusion_plot(matrix, title, labels=None):
    """Матрица ошибок в тёмной теме: цвет ячейки — число, подписи читаемы на любом фоне."""
    matrix = np.asarray(matrix)
    size = max(matrix.shape)
    with dark_plot():
        fig, ax = plt.subplots(figsize=(6.4, 4.2 + 0.02 * size * size))
        sns.heatmap(matrix, annot=False, cmap=sns.light_palette(TEAL, as_cmap=True), cbar=False,
                    xticklabels=labels, yticklabels=labels, ax=ax, linewidths=1, linecolor=BG)
        top = matrix.max() or 1
        for row in range(matrix.shape[0]):
            for column in range(matrix.shape[1]):
                share = matrix[row, column] / top
                ax.text(column + 0.5, row + 0.5, str(matrix[row, column]), ha="center", va="center",
                        color=BG if share > 0.5 else TEXT, fontsize=11 if size <= 2 else 8)
        ax.set_xlabel("Ответ модели")
        ax.set_ylabel("Настоящий результат")
        if title:
            ax.set_title(title, loc="left")
        ax.tick_params(length=0)
        st.pyplot(fig, clear_figure=True)


st.title("Результаты моделей")
st.caption("Качество моделей на выборке test (на ней выбирали модель и порог) и на отложенных данных "
           "(в обучении и выборе они не участвовали).")

tab_sla, tab_text, tab_data = st.tabs(["Прогноз нарушения SLA", "Проект по заголовку", "Данные"])

# ------------------------------------------------------------------ модель 1
with tab_sla:
    st.subheader("Метрики итоговой модели")
    st.markdown(f'**Модель:** {metrics["sla"]["model"]}, {metrics["sla"]["n_features"]} признаков, '
                f'порог решения {metrics["sla"]["threshold"]:.1f}.')
    st.markdown("**Выборка test**")
    metric_row(metrics["sla"]["test"], SLA_KEYS, {
        "Recall": "Какую долю нарушений модель находит",
        "Precision": "Какая доля назначений с прогнозом «нарушение» действительно нарушена",
        "ROC-AUC": "Насколько хорошо модель разделяет нарушения и соблюдения срока по вероятности",
    })
    st.markdown("**Отложенные данные**")
    metric_row(metrics["sla"]["forecast"], SLA_KEYS)

    st.subheader("Сравнение моделей")
    st.markdown("Пять моделей с параметрами по умолчанию, выборка test.")
    base = pd.DataFrame(metrics["sla"]["base_results"])
    st.dataframe(base, hide_index=True, width="stretch", column_config=number_columns(base, SLA_KEYS))
    horizontal_bars(list(base["Модель"]), list(base["F1"]), "F1 моделей с параметрами по умолчанию", (0.5, 0.95))

    st.subheader("Подбор параметров")
    left, right = st.columns([2, 3])
    with left:
        st.markdown("Кросс-валидация по обучающей выборке, критерий F1.")
        tuning = pd.DataFrame(metrics["sla"]["tuning"]).rename(columns={"F1 на кросс-валидации": "F1 (CV)"})
        st.dataframe(tuning, hide_index=True, width="stretch", column_config=number_columns(tuning, ["F1 (CV)"]))
    with right:
        st.markdown("Три модели с подобранными параметрами на трёх наборах признаков.")
        sets = pd.DataFrame(metrics["sla"]["sets_results"])
        st.dataframe(sets, hide_index=True, width="stretch",
                     column_config=number_columns(sets, SLA_KEYS + ["Признаков"]))

    st.subheader("Порог решения")
    st.caption("Порог — вероятность, начиная с которой модель отвечает «нарушение». Выбран 0.4: модель находит "
               "больше нарушений, чем при стандартных 0.5, а точность почти не меняется.")
    thresholds = pd.DataFrame(metrics["sla"]["thresholds"])
    left, right = st.columns([3, 2])
    with left:
        with dark_plot():
            fig, ax = plt.subplots(figsize=(7, 3.4))
            for key, color in zip(["F1", "Recall", "Precision"], LINE_COLORS):
                ax.plot(thresholds["Порог"], thresholds[key], marker="o", color=color, label=key)
            ax.axvline(0.4, color=MUTED, linestyle="--", linewidth=1)
            ax.set_ylim(0.7, 1.0)
            ax.set_xticks(thresholds["Порог"])
            ax.set_xlabel("Порог")
            ax.legend(frameon=False, loc="lower left")
            clean_axes(ax, "y")
            st.pyplot(fig, clear_figure=True)
    with right:
        st.dataframe(thresholds, hide_index=True, width="stretch",
                     column_config=number_columns(thresholds, ["Порог", "Accuracy", "Precision", "Recall", "F1"]))

    st.subheader("Матрица ошибок и ROC-кривая")
    left, right = st.columns([1, 1])
    with left:
        st.caption("Отложенные данные: строки — настоящий результат, столбцы — ответ модели.")
        confusion_plot(metrics["sla"]["forecast"]["confusion_matrix"], None, ["в срок", "нарушение"])
    with right:
        st.caption("ROC-кривая, выборка test. Пунктиром — случайное угадывание.")
        roc = pd.DataFrame({"fpr": metrics["sla"]["roc"]["fpr"], "tpr": metrics["sla"]["roc"]["tpr"]})
        with dark_plot():
            fig, ax = plt.subplots(figsize=(6.4, 4.6))
            ax.plot(roc["fpr"], roc["tpr"], color=TEAL, linewidth=2, label=f'модель, ROC-AUC {metrics["sla"]["test"]["ROC-AUC"]:.3f}')
            ax.plot([0, 1], [0, 1], color=MUTED, linestyle="--", linewidth=1, label="случайное угадывание")
            ax.set_xlabel("Доля ложных тревог")
            ax.set_ylabel("Доля найденных нарушений")
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1.02)
            ax.legend(frameon=False, loc="lower right")
            clean_axes(ax, "y")
            st.pyplot(fig, clear_figure=True)

    st.subheader("Что влияет на риск")
    st.caption("Коэффициенты логистической регрессии, обученной на тех же данных: "
               "больше нуля — повышает риск нарушения, меньше — понижает.")
    coefficients = pd.DataFrame(metrics["sla"]["coefficients"])
    coefficients["Признак"] = coefficients["feature"].map(FEATURE_LABELS)
    coefficients = coefficients.set_index("Признак")["value"].sort_values()
    with dark_plot():
        fig, ax = plt.subplots(figsize=(7, 4.6))
        ax.barh(coefficients.index, coefficients.values,
                color=["#F87171" if value > 0 else "#34D399" for value in coefficients])
        ax.axvline(0, color=MUTED, linewidth=0.8)
        ax.set_xlabel("Коэффициент")
        clean_axes(ax, "x")
        ax.tick_params(axis="y", length=0)
        st.pyplot(fig, clear_figure=True)

    st.subheader("Группы риска на отложенных данных")
    groups = pd.DataFrame(metrics["sla"]["risk_groups"])
    check = pd.DataFrame(metrics["sla"]["group_check"])
    groups = groups.merge(check[["group", "breached_share"]], on="group")
    view = pd.DataFrame({
        "Группа": groups["group"].str.capitalize(),
        "Назначений": groups["count"],
        "Доля": groups["share"].map(lambda value: f"{value:.0%}"),
        "Средняя вероятность": groups["mean_probability"].map(lambda value: f"{value:.3f}"),
        "Нарушили SLA по факту": groups["breached_share"].map(lambda value: f"{value:.0%}"),
    })
    st.dataframe(view, hide_index=True, width="stretch")
    st.caption("В группе высокого риска нарушения по факту встречаются в разы чаще, чем в группе низкого, — "
               "значит, деление на группы руководителю можно доверять.")

# ------------------------------------------------------------------ модель 2
with tab_text:
    st.subheader("Метрики нейросети и базы")
    st.markdown(f'**Модель:** Embedding ({metrics["text"]["lstm"]["params"]["embedding_dim"]}) → '
                f'LSTM ({metrics["text"]["lstm"]["params"]["hidden_dim"]}) → Linear '
                f'({len(metrics["text"]["labels"])} проектов).')
    st.markdown("**Выборка test**")
    metric_row(metrics["text"]["lstm"]["test"], TEXT_KEYS, {
        "Macro F1": "F1 по каждому проекту отдельно, затем среднее",
        "Top-2": "Доля случаев, когда правильный проект попал в два первых варианта",
    })
    st.markdown("**Отложенные данные**")
    metric_row(metrics["text"]["lstm"]["forecast"], TEXT_KEYS)

    st.subheader("Сравнение с базой TF-IDF")
    left, right = st.columns([3, 2])
    with left:
        comparison = pd.DataFrame([
            {"Модель": "Нейросеть LSTM", "Выборка": "test", **{k: metrics["text"]["lstm"]["test"][k] for k in TEXT_KEYS}},
            {"Модель": "Нейросеть LSTM", "Выборка": "отложенные данные",
             **{k: metrics["text"]["lstm"]["forecast"][k] for k in TEXT_KEYS}},
            {"Модель": "TF-IDF + логистическая регрессия", "Выборка": "test",
             **{k: metrics["text"]["tfidf"]["test"][k] for k in TEXT_KEYS}},
            {"Модель": "TF-IDF + логистическая регрессия", "Выборка": "отложенные данные",
             **{k: metrics["text"]["tfidf"]["forecast"][k] for k in TEXT_KEYS}},
        ])
        st.dataframe(comparison, hide_index=True, width="stretch", column_config=number_columns(comparison, TEXT_KEYS))
        with dark_plot():
            fig, ax = plt.subplots(figsize=(7, 3.2))
            names = ["Нейросеть LSTM", "TF-IDF + лог. регрессия"]
            test_values = [metrics["text"]["lstm"]["test"]["Accuracy"], metrics["text"]["tfidf"]["test"]["Accuracy"]]
            hold_values = [metrics["text"]["lstm"]["forecast"]["Accuracy"], metrics["text"]["tfidf"]["forecast"]["Accuracy"]]
            positions = np.arange(2)
            ax.bar(positions - 0.18, test_values, width=0.36, color=TEAL, label="test")
            ax.bar(positions + 0.18, hold_values, width=0.36, color="#60A5FA", label="отложенные данные")
            for x, value in list(zip(positions - 0.18, test_values)) + list(zip(positions + 0.18, hold_values)):
                ax.text(x, value + 0.01, f"{value:.3f}", ha="center", fontsize=10)
            ax.set_xticks(positions, names)
            ax.set_ylim(0, 1.15)
            ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
            ax.set_title("Accuracy: доля заголовков с правильно определённым проектом", loc="left")
            ax.legend(frameon=False, loc="upper right", ncols=2, bbox_to_anchor=(1, 1.02))
            clean_axes(ax, "y")
            st.pyplot(fig, clear_figure=True)
    with right:
        st.markdown("**Параметры обучения нейросети**")
        params = metrics["text"]["lstm"]["params"]
        st.table(pd.DataFrame({
            "Параметр": ["Эпох", "Размер батча", "Оптимизатор", "Скорость обучения", "Функция потерь",
                         "Словарь, слов", "Длина заголовка"],
            "Значение": [str(params["epochs"]), str(params["batch_size"]), params["optimizer"],
                         str(params["learning_rate"]), "кросс-энтропия", str(params["vocab_size"]),
                         f'до {params["max_len"]} слов'],
        }))

    st.subheader("Кривая обучения нейросети")
    epochs = np.arange(1, len(metrics["text"]["lstm"]["loss_history"]) + 1)
    c1, c2 = st.columns(2)
    with c1:
        with dark_plot():
            fig, ax = plt.subplots(figsize=(6.4, 3.2))
            ax.plot(epochs, metrics["text"]["lstm"]["loss_history"], color=TEAL, linewidth=2)
            ax.set_xlabel("Эпоха")
            ax.set_title("Функция потерь на обучении", loc="left")
            clean_axes(ax, "y")
            st.pyplot(fig, clear_figure=True)
    with c2:
        with dark_plot():
            fig, ax = plt.subplots(figsize=(6.4, 3.2))
            ax.plot(epochs, metrics["text"]["lstm"]["accuracy_history"], color="#60A5FA", linewidth=2)
            ax.set_xlabel("Эпоха")
            ax.set_ylim(0, 1)
            ax.set_title("Accuracy на выборке test", loc="left")
            clean_axes(ax, "y")
            st.pyplot(fig, clear_figure=True)

    st.subheader("Матрица ошибок нейросети")
    st.caption("Выборка test: строки — настоящий проект, столбцы — ответ нейросети.")
    confusion_plot(metrics["text"]["confusion_matrix"], None, metrics["text"]["labels"])

    st.subheader("Проекты")
    projects = load_model()["projects"]
    counts = metrics["text"]["class_counts"]
    project_table = pd.DataFrame([
        {"Проект": code, "Название": info["name"], "Задач в данных": counts[code]}
        for code, info in projects.items()])
    st.dataframe(project_table, hide_index=True, width="stretch",
                 column_config={"Задач в данных": st.column_config.ProgressColumn(
                     "Задач в данных", min_value=0, max_value=max(counts.values()), format="%d")})

# ------------------------------------------------------------------ данные
with tab_data:
    st.subheader("Данные")
    data, split = metrics["data"], metrics["split"]
    first, second = st.columns(2)
    with first:
        st.markdown("**Назначения исполнителей**")
        st.table(pd.DataFrame({
            "Показатель": ["Назначений", "Задач", "Проектов", "Доля нарушений SLA",
                           "Обучение", "Выборка test", "Отложенные данные"],
            "Значение": [f'{data["assignments"]:,}'.replace(",", " "), str(data["tasks"]), str(data["projects"]),
                         f'{data["breach_share"]:.1%}', str(split["train"]), str(split["test"]),
                         str(split["forecast"])],
        }))
    with second:
        st.markdown("**Тексты задач**")
        st.table(pd.DataFrame({
            "Показатель": ["Задач", "Уникальных заголовков", "Слов в словаре",
                           "Обучение", "Выборка test", "Отложенные данные"],
            "Значение": [str(data["tasks_text"]), str(data["texts"]), str(data["vocab_size"]),
                         str(split["text_train"]), str(split["text_test"]), str(split["text_forecast"])],
        }))

    st.subheader("Высокий риск по исполнителям")
    st.caption("Доля назначений группы высокого риска на отложенных данных.")
    by_role = pd.DataFrame(metrics["sla"]["risk_by_role"])
    by_experience = pd.DataFrame(metrics["sla"]["risk_by_experience"])
    left, right = st.columns(2)
    with left:
        st.markdown("**По роли исполнителя**")
        st.dataframe(by_role.rename(columns={"role": "Роль", "count": "Назначений", "share": "Доля высокого риска"})
                     .assign(**{"Доля высокого риска": lambda frame: frame["Доля высокого риска"].map(lambda v: f"{v:.0%}")}),
                     hide_index=True, width="stretch")
    with right:
        st.markdown("**По опыту исполнителя**")
        st.dataframe(by_experience.rename(columns={"experience": "Опыт", "count": "Назначений",
                                                   "share": "Доля высокого риска"})
                     .assign(**{"Доля высокого риска": lambda frame: frame["Доля высокого риска"].map(lambda v: f"{v:.0%}")}),
                     hide_index=True, width="stretch")

    st.subheader("Признаки модели прогноза SLA")
    st.table(pd.DataFrame({"Признак": metrics["sla"]["features"]}))
    model_params = ", ".join(f"{key} = {value}" for key, value in metrics["sla"]["params"].items()
                             if key in ("C", "gamma", "kernel"))
    st.markdown(f"**Параметры модели:** {model_params}.")
