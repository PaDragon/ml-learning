"""Модель прогноза нарушения SLA: загрузка, подготовка признаков, оценка назначения.

Модель обучена в ноутбуке notebooks/dev_navigator_models.ipynb и сохранена в models/sla_model.joblib
вместе с масштабировщиком и списком признаков. Здесь модель только загружается и отвечает.
"""
import functools

import joblib
import numpy as np
import pandas as pd

from app.core.paths import MODELS_DIR

# границы групп риска (вероятность нарушения SLA)
LOW_RISK, HIGH_RISK = 0.4, 0.7
GROUP_COLORS = {"низкий": "#34D399", "средний": "#FBBF24", "высокий": "#F87171"}

# варианты полей формы и их подписи в интерфейсе
TASK_TYPES = {"development": "Разработка", "incident": "Инцидент"}
ROLES = {
    "backend": "Бэкенд-разработчик",
    "design": "Дизайнер",
    "frontend": "Фронтенд-разработчик",
    "fullstack": "Фулстек",
    "qa": "QA",
    "release_manager": "Release-менеджер",
}

# исходные поля назначения (в этом порядке приложение передаёт их в модель)
INPUT_COLUMNS = ["task_type", "developer_role", "experience_years", "story_points", "priority",
                 "has_high_priority", "allowed_days", "assignment_seq"]
NUMBER_COLUMNS = ["experience_years", "story_points", "priority", "allowed_days", "assignment_seq"]

# подписи признаков для блока «что повлияло на оценку»
FEATURE_LABELS = {
    "allowed_days": "Срок SLA",
    "story_points": "Оценка задачи (story points)",
    "experience_years": "Опыт исполнителя",
    "assignment_seq": "Номер назначения по счёту",
    "priority": "Приоритет задачи",
    "has_high_priority": "Метка высокого приоритета",
    "task_type_incident": "Тип задачи: инцидент",
    "developer_role_design": "Роль: дизайнер",
    "developer_role_frontend": "Роль: фронтенд-разработчик",
    "developer_role_fullstack": "Роль: фулстек",
    "developer_role_qa": "Роль: QA",
    "developer_role_release_manager": "Роль: release-менеджер",
}

# что можно изменить в параметрах, чтобы снизить риск: (название, поле, минимум)
# взят единственный параметр, который надёжно меняет оценку модели при любых остальных значениях
SCENARIOS = [
    ("Передать задачу исполнителю с опытом 6 лет и больше", "experience_years", 6),
]


@functools.lru_cache(maxsize=1)
def load_model(path=str(MODELS_DIR / "sla_model.joblib")):
    """Загружает всё, что сохранено ноутбуком: модель, масштабировщик, список признаков."""
    bundle = joblib.load(path)
    bundle["dummy_rules"] = [tuple(rule) for rule in bundle["dummy_rules"]]
    return bundle


def risk_group(probability):
    """Группа риска по вероятности нарушения: низкий / средний / высокий."""
    if probability < LOW_RISK:
        return "низкий"
    if probability < HIGH_RISK:
        return "средний"
    return "высокий"


def to_frame(**inputs):
    """Одно назначение -> таблица из одной строки с исходными полями."""
    return pd.DataFrame([{column: inputs[column] for column in INPUT_COLUMNS}])


def build_features(bundle, frame):
    """Матрица признаков: числовые поля масштабируются, one-hot берутся как есть."""
    frame = frame.copy()
    for column in NUMBER_COLUMNS:
        frame[column] = frame[column].astype(float)
    frame["has_high_priority"] = frame["has_high_priority"].astype(int)
    # one-hot: колонка равна 1, когда исходное поле равно сохранённому значению
    for source, column, value in bundle["dummy_rules"]:
        frame[column] = (frame[source].astype(str) == value).astype(int)
    num_cols = bundle["num_cols"]
    scaled = pd.DataFrame(bundle["scaler"].transform(frame[num_cols]), columns=num_cols, index=frame.index)
    rest = frame[[c for c in bundle["columns"] if c not in num_cols]]
    return pd.concat([scaled, rest], axis=1)[bundle["columns"]]


def predict(bundle, frame):
    """Вероятность нарушения SLA для каждой строки таблицы с исходными полями."""
    return bundle["model"].predict_proba(build_features(bundle, frame))[:, 1]


def assess(bundle, **inputs):
    """Оценка одного назначения: вероятность, группа риска, ответ по порогу."""
    probability = float(predict(bundle, to_frame(**inputs))[0])
    return {
        "probability": probability,
        "group": risk_group(probability),
        "breach_expected": probability >= bundle["threshold"],
        "threshold": bundle["threshold"],
    }


def explain(bundle, **inputs):
    """Что повлияло на оценку: вклад каждого признака по логистической регрессии.

    У SVM нет коэффициентов, поэтому влияние признаков считает логистическая регрессия,
    обученная на тех же данных. Вклад = коэффициент × значение признака
    (больше нуля — повышает риск, меньше — понижает).
    """
    features = build_features(bundle, to_frame(**inputs))
    coefficients = np.ravel(bundle["explainer"].coef_)
    table = pd.DataFrame({
        "Признак": [FEATURE_LABELS.get(c, c) for c in features.columns],
        "Вклад": features.iloc[0].values * coefficients,
    })
    return table.sort_values("Вклад", key=np.abs, ascending=False).reset_index(drop=True)


def scenarios(bundle, **inputs):
    """Проверка «а если»: как меняется вероятность при изменении одного параметра."""
    base = assess(bundle, **inputs)["probability"]
    rows = []
    for title, key, value in SCENARIOS:
        low, high = bundle["limits"][key]
        changed = dict(inputs)
        changed[key] = max(low, min(high, max(inputs[key], value)))
        applied = changed[key] != inputs[key]
        probability = assess(bundle, **changed)["probability"] if applied else base
        rows.append({
            "Сценарий": title,
            "Применено": applied,
            "Вероятность": probability,
            "Группа": risk_group(probability),
            "Изменение": probability - base if applied else 0.0,
        })
    return base, rows


def _plural(number, one, few, many):
    """Слово в нужной форме: 1 год, 2 года, 5 лет."""
    number = int(number)
    if number % 100 in (11, 12, 13, 14):
        return many
    remainder = number % 10
    if remainder == 1:
        return one
    return few if 2 <= remainder <= 4 else many


def input_summary(**inputs):
    """Параметры назначения одной строкой — для журнала и заключения."""
    years, days = inputs["experience_years"], inputs["allowed_days"]
    parts = [
        TASK_TYPES[inputs["task_type"]],
        ROLES[inputs["developer_role"]],
        f"опыт {years} {_plural(years, 'год', 'года', 'лет')}",
        f"оценка задачи {inputs['story_points']}",
        f"приоритет {inputs['priority']}",
        f"срок {days} {_plural(days, 'день', 'дня', 'дней')}",
        f"назначение № {inputs['assignment_seq']}",
    ]
    if inputs["has_high_priority"]:
        parts.append("высокий приоритет")
    return ", ".join(parts)
