import re
import random
from datetime import date
from pathlib import Path

from .rules import WORD_LENGTH
from .exceptions import SlovoError


class DictionaryError(SlovoError):
    """Ошибка при работе с словарем"""


def normalize_word(word: str) -> str:
    """Перевод в единый формат"""
    return word.strip().lower().replace("ё", "е")


def is_valid_word(word: str) -> bool:
    """Проверка подходит ли слово для словаря"""
    return re.fullmatch(rf"[а-я]{{{WORD_LENGTH}}}", word) is not None


def load_words(path: Path) -> list[str]:
    """Загрузка и очистка словаря"""
    words = set()
    try:
        with open(path, "r", encoding="utf-8") as file:
            for line in file:
                word = normalize_word(line)
                if is_valid_word(word):
                    words.add(word)
    except (OSError, UnicodeError) as error:
        raise DictionaryError(f"Не удалось обработать файл {path}") from error
    if not words:
        raise DictionaryError(f"Не нашлось подходяших слов в файле {path}")
    return sorted(words)


def prepare_dictionary(raw_path: Path, out_path: Path) -> int:
    """Обработка слов из файла и сохранение результата в файл"""
    words = load_words(raw_path)
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as file:
            file.write("\n".join(words) + "\n")
    except (OSError, UnicodeError) as error:
        raise DictionaryError(f"Не удалось записать в файл {out_path}") from error
    return len(words)


def pick_secret(words: list[str], seed: int | None = None) -> str:
    """Выбор случайного слова из словаря"""
    if not words:
        raise DictionaryError("В словаре нет слов")
    rng = random.Random(seed)
    return rng.choice(words)


def daily_secret(words: list[str], day: date) -> str:
    """Выбирает слово дня"""
    if not words:
        raise DictionaryError("В словаре нет слов")
    rng = random.Random(526742)
    shuffled = sorted(words)
    rng.shuffle(shuffled)
    index = day.toordinal() % len(shuffled)
    return shuffled[index]
