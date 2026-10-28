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
    return re.fullmatch(rf"^[а-я]{{{WORD_LENGTH}}}$", word) is not None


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
