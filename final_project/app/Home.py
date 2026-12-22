"""DEV-навигатор — точка входа приложения.

Запуск из корня проекта:
    streamlit run app/Home.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # корень проекта

import streamlit as st

from app.core.theme import apply_theme

st.set_page_config(page_title="DEV-навигатор", page_icon=":material/alt_route:", layout="wide")
apply_theme()

PAGES_DIR = Path(__file__).resolve().parent / "views"
pages = [
    st.Page(str(PAGES_DIR / "home.py"), title="Главная", url_path="home", icon=":material/home:", default=True),
    st.Page(str(PAGES_DIR / "assessment.py"), title="Оценка назначения", url_path="assessment", icon=":material/rule:"),
    st.Page(str(PAGES_DIR / "results.py"), title="Результаты моделей", url_path="results", icon=":material/insights:"),
]

# st.navigation возвращает текущую страницу — её нужно запустить вручную
st.navigation(pages, position="top").run()
