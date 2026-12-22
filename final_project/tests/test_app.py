"""Автотесты приложения: модели повторяют ответы ноутбука, страницы открываются, ввод обрабатывается.

Запуск из корня проекта:  pytest -q
"""
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.core import recommendations, sla, text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
METRICS = json.loads((PROJECT_ROOT / "models" / "metrics.json").read_text(encoding="utf-8"))
PAGES = ["views/home.py", "views/assessment.py", "views/results.py"]


@pytest.fixture(scope="module")
def sla_model():
    return sla.load_model()


@pytest.fixture(scope="module")
def text_model():
    return text.load_model()


# ------------------------------------------------------------------ модель прогноза SLA

def test_sla_repeats_notebook_answers(sla_model):
    """Вероятности приложения совпадают с вероятностями, сохранёнными ноутбуком."""
    for case in METRICS["checks"]["sla"]:
        assessed = sla.assess(sla_model, **case["inputs"])
        assert assessed["probability"] == pytest.approx(case["probability"], abs=1e-3), case["inputs"]
        assert 0.0 <= assessed["probability"] <= 1.0


def test_risk_group_bounds():
    assert sla.risk_group(0.0) == "низкий"
    assert sla.risk_group(0.399) == "низкий"
    assert sla.risk_group(0.4) == "средний"
    assert sla.risk_group(0.699) == "средний"
    assert sla.risk_group(0.7) == "высокий"
    assert sla.risk_group(1.0) == "высокий"


def test_every_task_type_and_role_gives_an_answer(sla_model):
    """Любое сочетание полей формы даёт вероятность от 0 до 1 — приложение не падает."""
    for task_type in sla.TASK_TYPES:
        for role in sla.ROLES:
            for experience, points, days in ((0, 13, 1), (8, 1, 10)):
                assessed = sla.assess(sla_model, task_type=task_type, developer_role=role,
                                      experience_years=experience, story_points=points, priority=3,
                                      has_high_priority=True, allowed_days=days, assignment_seq=3)
                assert 0.0 <= assessed["probability"] <= 1.0


def test_experience_lowers_risk(sla_model):
    """Главный фактор из данных: у опытного исполнителя вероятность нарушения заметно ниже."""
    probabilities = [sla.assess(sla_model, task_type="development", developer_role="qa",
                                experience_years=years, story_points=5, priority=3, has_high_priority=False,
                                allowed_days=3, assignment_seq=1)["probability"]
                     for years in (0, 1, 2, 3, 4, 5, 6, 8)]
    assert max(probabilities[:3]) - min(probabilities[-2:]) > 0.5
    for role in sla.ROLES:
        junior = sla.assess(sla_model, task_type="development", developer_role=role, experience_years=2,
                            story_points=5, priority=3, has_high_priority=False, allowed_days=3,
                            assignment_seq=1)["probability"]
        senior = sla.assess(sla_model, task_type="incident", developer_role=role, experience_years=6,
                            story_points=5, priority=3, has_high_priority=True, allowed_days=3,
                            assignment_seq=1)["probability"]
        assert senior < junior, role


def test_explanation_and_scenarios(sla_model):
    inputs = dict(task_type="incident", developer_role="design", experience_years=1, story_points=8,
                  priority=4, has_high_priority=True, allowed_days=2, assignment_seq=2)
    explanation = sla.explain(sla_model, **inputs)
    assert len(explanation) == len(sla_model["columns"])
    assert explanation["Признак"].iloc[0] == "Опыт исполнителя"   # самый сильный вклад
    base, rows = sla.scenarios(sla_model, **inputs)
    assert len(rows) == len(sla.SCENARIOS)
    for row in rows:
        assert 0.0 <= row["Вероятность"] <= 1.0
        if row["Применено"]:
            assert row["Вероятность"] < base, row["Сценарий"]   # сценарии снижают риск
    # сценарии снижают риск при любых остальных параметрах
    for role in sla.ROLES:
        for task_type in sla.TASK_TYPES:
            for days in (1, 5, 10):
                base, rows = sla.scenarios(sla_model, task_type=task_type, developer_role=role,
                                           experience_years=5, story_points=13, priority=3,
                                           has_high_priority=False, allowed_days=days, assignment_seq=4)
                assert all(row["Вероятность"] < base for row in rows if row["Применено"]), (role, task_type, days)


def test_recommendations_for_every_group():
    inputs = dict(task_type="incident", developer_role="qa", experience_years=1, story_points=9,
                  priority=5, has_high_priority=True, allowed_days=1, assignment_seq=3)
    for group, probability in (("высокий", 0.9), ("средний", 0.5), ("низкий", 0.1)):
        items = recommendations.build_recommendations(inputs, probability, group, 0.75)
        assert items, group
        assert all(title and body for title, body in items)
    high = recommendations.build_recommendations(inputs, 0.9, "высокий", 0.75)
    assert len(high) >= 5


# ------------------------------------------------------------------ модель «проект по заголовку»

def test_text_repeats_notebook_answers(text_model):
    for case in METRICS["checks"]["text"]:
        result = text.predict_project(case["title"], text_model)
        best = result["top"][0]
        assert text_model["labels"].index(best["code"]) == case["top_label"], case["title"]
        assert best["probability"] == pytest.approx(case["probability"], abs=1e-3)


def test_text_top_variants(text_model):
    result = text.predict_project("Инцидент: неверные показания датчика уровня топлива на АЗС", text_model)
    assert len(result["top"]) == 3
    probabilities = [variant["probability"] for variant in result["top"]]
    assert probabilities == sorted(probabilities, reverse=True)
    assert sum(probabilities) <= 1.0 + 1e-6
    for variant in result["top"]:
        assert variant["name"] and variant["description"]


def test_text_empty_and_unknown_input(text_model):
    """Пустой ввод даёт подсказку, незнакомые слова — предупреждение; исключений нет."""
    for value in ("", "   ", "«»", "!!!"):
        result = text.predict_project(value, text_model)
        assert result["warning"] and result["top"] == []

    unknown = text.predict_project("qwe rty asd", text_model)
    assert unknown["warning"] and len(unknown["top"]) == 3

    long_title = text.predict_project("Инцидент: " + "датчик " * 100, text_model)
    assert len(long_title["top"]) == 3

    digits = text.predict_project("12345 67890", text_model)
    assert digits["top"] == [] or len(digits["top"]) == 3


# ------------------------------------------------------------------ страницы приложения

def open_app(page):
    app = AppTest.from_file(str(PROJECT_ROOT / "app" / "Home.py"), default_timeout=300)
    app.switch_page(page)
    app.run()
    return app


@pytest.mark.parametrize("page", PAGES)
def test_page_opens_without_errors(page):
    app = open_app(page)
    assert not [exception.value for exception in app.exception]
    assert not [error.value for error in app.error]


def test_home_shows_quality():
    app = open_app("views/home.py")
    labels = [metric.label for metric in app.metric]
    assert "F1 модели риска" in labels
    assert "Топ-2 нейросети" in labels


def test_assessment_flow():
    """Сценарий руководителя: пустой ввод → подсказка; заголовок → проект; пример → оценка; журнал."""
    app = open_app("views/assessment.py")
    assert app.info, "пустой заголовок должен давать подсказку"

    app.text_input(key="task_title").set_value("Инцидент: неверные показания датчика уровня топлива на АЗС")
    app.run()
    assert not app.info and not app.warning
    assert "ZAPADTOP-IOT" in " ".join(part.value for part in app.markdown)

    app.button[0].click().run()   # «Пример: рискованное назначение»
    shown = " ".join(part.value for part in app.markdown)
    assert "Высокий риск" in shown
    assert "Разобрать в первую очередь" in shown

    log_button = next(button for button in app.button if button.label == "Добавить в журнал")
    log_button.click().run()
    assert len(app.dataframe) >= 2
    entry = app.dataframe[-1].value["Параметры"].iloc[0]          # строка журнала — с правильными формами слов
    assert "опыт 1 год, оценка задачи 8" in entry and "срок 3 дня" in entry


def test_assessment_unknown_title():
    app = open_app("views/assessment.py")
    app.text_input(key="task_title").set_value("zzz xxx ccc vvv")
    app.run()
    assert not [exception.value for exception in app.exception]
    assert app.warning


def test_results_shows_metrics():
    app = open_app("views/results.py")
    values = [metric.value for metric in app.metric]
    assert "0.826" in values            # F1 модели риска на test
    assert "0.868" in values            # Accuracy нейросети на test
