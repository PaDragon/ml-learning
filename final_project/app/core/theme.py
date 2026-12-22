"""Общее оформление приложения: палитра, стили, вспомогательные элементы."""
import matplotlib.pyplot as plt
import streamlit as st

# палитра — та же, что в презентации проекта
BG = "#0B1220"
CARD = "#152035"
BORDER = "#26344D"
TEXT = "#E6EDF7"
MUTED = "#94A3B8"
TEAL = "#2DD4BF"
GROUP_COLORS = {"низкий": "#34D399", "средний": "#FBBF24", "высокий": "#F87171"}
GROUP_LABELS = {"низкий": "Низкий риск", "средний": "Средний риск", "высокий": "Высокий риск"}

_CSS = f"""
<style>
    .block-container {{ padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1320px; }}
    h1 {{ letter-spacing: -0.02em; }}
    h2, h3 {{ letter-spacing: -0.01em; }}
    [data-testid="stMetric"] {{
        background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px;
        padding: 14px 18px;
    }}
    [data-testid="stMetricLabel"] p {{ color: {MUTED}; }}
    div[data-testid="stVerticalBlockBorderWrapper"] > div {{
        border-color: {BORDER} !important; border-radius: 14px;
    }}
    div[data-testid="stToast"] {{ background: {CARD}; color: {TEXT}; }}
    .risk-badge {{ border-radius: 16px; padding: 20px 24px; border: 1px solid; }}
    .risk-badge .label {{ font-size: 13px; font-weight: 600; letter-spacing: 0.12em; text-transform: uppercase; }}
    .risk-badge .value {{ font-size: 46px; font-weight: 700; line-height: 1.15; color: {TEXT}; }}
    .risk-badge .note {{ font-size: 14px; color: {MUTED}; }}
    .rec-item {{ border-left: 3px solid {TEAL}; padding: 2px 0 2px 14px; margin: 0 0 14px 0; }}
    .rec-item .title {{ font-weight: 600; color: {TEXT}; margin-bottom: 2px; }}
    .rec-item .body {{ color: {MUTED}; font-size: 15px; }}
    .token {{ display: inline-block; margin: 0 6px 6px 0; padding: 3px 10px; border-radius: 999px;
             font-size: 13px; border: 1px solid {BORDER}; }}
</style>
"""

# параметры графиков matplotlib под тёмную тему приложения
_PLOT_RC = {
    "figure.facecolor": CARD, "axes.facecolor": CARD, "axes.edgecolor": BORDER,
    "axes.labelcolor": TEXT, "text.color": TEXT, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.titlecolor": TEXT, "axes.titleweight": "bold", "grid.color": BORDER,
    "font.family": "DejaVu Sans", "font.size": 10,
}


def apply_theme():
    """Подключает стили — вызывается на каждой странице."""
    st.markdown(_CSS, unsafe_allow_html=True)


def dark_plot():
    """Контекст для графиков matplotlib: тёмный фон и светлый текст."""
    return plt.rc_context(_PLOT_RC)


def risk_badge(group, probability):
    """Крупный цветной блок с вероятностью и группой риска."""
    color = GROUP_COLORS[group]
    st.markdown(
        f'<div class="risk-badge" style="background:{color}22; border-color:{color};">'
        f'<div class="label" style="color:{color};">{GROUP_LABELS[group]}</div>'
        f'<div class="value">{probability:.0%}</div>'
        f'<div class="note">вероятность нарушения SLA</div></div>',
        unsafe_allow_html=True,
    )


def recommendation_item(title, body):
    """Одна рекомендация: заголовок и пояснение."""
    st.markdown(f'<div class="rec-item"><div class="title">{title}</div>'
                f'<div class="body">{body}</div></div>', unsafe_allow_html=True)


def token_list(tokens, known):
    """Слова заголовка: знакомые модели — с акцентом, незнакомые — серые."""
    if not tokens:
        return
    parts = []
    for token in tokens:
        color = TEAL if token in known else MUTED
        parts.append(f'<span class="token" style="color:{color};">{token}</span>')
    st.markdown('<div style="margin-top:6px;">' + "".join(parts) + "</div>", unsafe_allow_html=True)
