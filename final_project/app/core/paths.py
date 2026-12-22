"""Пути к папкам проекта: все пути считаются от корня проекта."""
from pathlib import Path

# app/core/paths.py -> app/core -> app -> корень проекта
PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = PROJECT_ROOT / "models"
DATA_DIR = PROJECT_ROOT / "data"
REPORTS_DIR = PROJECT_ROOT / "reports"
