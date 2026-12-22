"""Метрики и таблицы, сохранённые ноутбуком в models/metrics.json."""
import functools
import json

from app.core.paths import MODELS_DIR


@functools.lru_cache(maxsize=1)
def load_metrics(path=str(MODELS_DIR / "metrics.json")):
    with open(path, encoding="utf-8") as file:
        return json.load(file)
