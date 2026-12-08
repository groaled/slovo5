"""Работа со словарём: подготовка, загрузка и выбор загаданного слова."""

import random
import re
from datetime import date
from pathlib import Path

from .exceptions import SlovoError
from .rules import WORD_LENGTH


class DictionaryError(SlovoError):
    """Исключение при ошибках чтения, записи или проверки словаря."""


def normalize_word(word: str) -> str:
    """Приводит слово к единому формату: убирает пробелы, нижний регистр, ё->е.

    Args:
        word: Исходная строка со словом.

    Returns:
        Нормализованное слово.
    """
    return word.strip().lower().replace("ё", "е")


def is_valid_word(word: str) -> bool:
    """Проверяет, состоит ли слово ровно из пяти строчных русских букв.

    Args:
        word: Нормализованное слово для проверки.

    Returns:
        True, если слово подходит для словаря, иначе False.
    """
    return re.fullmatch(rf"[а-я]{{{WORD_LENGTH}}}", word) is not None


def load_words(path: Path) -> list[str]:
    """Загружает словарь из текстового файла, очищая и удаляя повторы.

    Args:
        path: Путь к текстовому файлу словаря в кодировке UTF-8.

    Returns:
        Отсортированный список уникальных слов из пяти русских букв.

    Raises:
        DictionaryError: Если файл нельзя прочитать или в нём нет
            ни одного подходящего слова.
    """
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
        raise DictionaryError(f"Не нашлось подходящих слов в файле {path}")
    return sorted(words)


def prepare_dictionary(raw_path: Path, out_path: Path) -> int:
    """Отбирает подходящие слова из исходного файла и сохраняет чистый словарь.

    Args:
        raw_path: Путь к исходному списку слов (TXT, UTF-8).
        out_path: Путь для сохранения очищенного словаря.

    Returns:
        Количество сохранённых уникальных слов.

    Raises:
        DictionaryError: Если исходный файл нельзя прочитать, в нём нет
            подходящих слов или не удалось записать итоговый файл.
    """
    words = load_words(raw_path)
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as file:
            file.write("\n".join(words) + "\n")
    except (OSError, UnicodeError) as error:
        raise DictionaryError(
            f"Не удалось записать в файл {out_path}"
        ) from error
    return len(words)


def pick_secret(words: list[str], seed: int | None = None) -> str:
    """Выбирает случайное загаданное слово из словаря.

    Args:
        words: Список слов словаря.
        seed: Зерно генератора случайных чисел для воспроизводимости.

    Returns:
        Выбранное слово из словаря.

    Raises:
        DictionaryError: Если передан пустой словарь.
    """
    if not words:
        raise DictionaryError("В словаре нет слов")
    rng = random.Random(seed)
    return rng.choice(words)


def daily_secret(words: list[str], day: date) -> str:
    """Выбирает «слово дня», одинаковое для всех игроков в указанную дату.

    Args:
        words: Список слов словаря.
        day: Календарная дата.

    Returns:
        Загаданное слово для указанного дня.

    Raises:
        DictionaryError: Если передан пустой словарь.
    """
    if not words:
        raise DictionaryError("В словаре нет слов")
    rng = random.Random(526742)
    shuffled = sorted(words)
    rng.shuffle(shuffled)
    index = day.toordinal() % len(shuffled)
    return shuffled[index]
