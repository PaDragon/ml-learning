import sys
from pathlib import Path

# корень проекта — чтобы тесты импортировали app.core где бы ни был запущен pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
