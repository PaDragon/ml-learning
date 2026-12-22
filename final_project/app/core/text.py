"""Определение проекта по заголовку задачи: токенизация, нейросеть LSTM, ответ с вариантами.

Нейросеть обучена в ноутбуке notebooks/dev_navigator_models.ipynb; веса и словарь лежат
в models/. Стоп-слова сохранены вместе с моделью, поэтому интернет не нужен.
"""
import functools
import json

import numpy as np
import pymorphy3
import torch
import torch.nn as nn

from app.core.paths import MODELS_DIR

PAD, UNK = "<PAD>", "<UNK>"
TOP_K = 3            # сколько проектов показываем
CLOSE_GAP = 0.15     # разница вероятностей меньше этой — два проекта считаются близкими


class TextLSTM(nn.Module):
    def __init__(self, vocab_size, n_classes, embedding_dim=32, hidden_dim=32):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embedding_dim, padding_idx=0)
        self.lstm = nn.LSTM(embedding_dim, hidden_dim, batch_first=True)
        self.fc = nn.Linear(hidden_dim, n_classes)

    def forward(self, x):
        embedded = self.embedding(x)
        output, _ = self.lstm(embedded)
        # скрытое состояние на последнем настоящем слове (дальше идут <PAD>)
        last_word = (x != 0).sum(dim=1) - 1
        last_hidden = output[torch.arange(len(output)), last_word]
        return self.fc(last_hidden)


@functools.lru_cache(maxsize=1)
def load_model(weights_path=str(MODELS_DIR / "text_lstm.pt"), meta_path=str(MODELS_DIR / "text_meta.json")):
    """Загружает веса нейросети, словарь и список проектов."""
    with open(meta_path, encoding="utf-8") as file:
        meta = json.load(file)
    model = TextLSTM(len(meta["vocab"]), len(meta["labels"]),
                     embedding_dim=meta["embedding_dim"], hidden_dim=meta["hidden_dim"])
    state = torch.load(weights_path, map_location="cpu")
    model.load_state_dict(state)
    model.eval()
    meta["stopwords"] = frozenset(meta["stopwords"])
    meta["morph"] = pymorphy3.MorphAnalyzer()
    return {"model": model, **meta}


def tokenize(text, bundle):
    """Слова в нижнем регистре, без знаков препинания и стоп-слов, в начальной форме."""
    tokens = []
    for word in text.lower().split():
        word = word.strip(".,:;!?«»()")
        if word and word not in bundle["stopwords"]:
            tokens.append(bundle["morph"].parse(word)[0].normal_form)
    return tokens


def encode(tokens, bundle):
    """Строка фиксированной длины: номер слова из словаря, пустые места — <PAD>."""
    vocab, max_len = bundle["vocab"], bundle["max_len"]
    matrix = np.zeros((1, max_len), dtype=np.int64)
    for j, token in enumerate(tokens[:max_len]):
        matrix[0, j] = vocab.get(token, vocab[UNK])
    return torch.tensor(matrix)


def predict_project(text, bundle):
    """Ответ по заголовку: три лучших проекта с вероятностями и предупреждения."""
    tokens = tokenize(text, bundle)
    result = {"tokens": tokens, "top": [], "warning": None, "close": False}
    if not tokens:
        result["warning"] = "В заголовке нет слов — введите название задачи."
        return result

    unknown = sum(1 for token in tokens if token not in bundle["vocab"])
    if unknown == len(tokens):
        result["warning"] = "Ни одно слово заголовка нейросеть не знает — надёжность ответа низкая."

    with torch.no_grad():
        logits = bundle["model"](encode(tokens, bundle))
        probabilities = torch.softmax(logits, dim=1).numpy()[0]

    order = np.argsort(probabilities)[::-1][:TOP_K]
    for label in order:
        code = bundle["labels"][label]
        project = bundle["projects"][code]
        result["top"].append({
            "code": code,
            "name": project["name"],
            "description": project["description"],
            "probability": float(probabilities[label]),
        })
    if len(result["top"]) > 1 and result["top"][0]["probability"] - result["top"][1]["probability"] < CLOSE_GAP:
        result["close"] = True
    result["unknown_share"] = unknown / len(tokens)
    return result
