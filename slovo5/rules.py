"""Правила игры Wordle: константы, подсчёт и разбор подсказок."""

import re
from collections import Counter

from .exceptions import SlovoError

WORD_LENGTH = 5
MAX_ATTEMPTS = 6

GRAY = 0
YELLOW = 1
GREEN = 2

Pattern = tuple[int, ...]


class InvalidGuessError(SlovoError):
    """Исключение при некорректной попытке игрока."""


class InvalidPatternError(SlovoError):
    """Исключение при некорректной строке подсказки."""


def parse_pattern(text: str) -> Pattern:
    """Преобразует строку из цифр 0, 1, 2 в кортеж подсказки.

    Args:
        text: Строка длиной ``WORD_LENGTH`` из символов ``"0"``, ``"1"``,
            ``"2"`` (например, ``"20100"``).

    Returns:
        Кортеж целых чисел (``GRAY``, ``YELLOW``, ``GREEN``).

    Raises:
        InvalidPatternError: Если строка не состоит ровно из пяти цифр
            0, 1 или 2.
    """
    if not isinstance(text, str) or not re.fullmatch(
        rf"[012]{{{WORD_LENGTH}}}", text
    ):
        raise InvalidPatternError(f"Нужно ровно {WORD_LENGTH} цифр из 0,1,2")
    return tuple(int(c) for c in text)


def pattern_to_str(pattern: Pattern) -> str:
    """Преобразует кортеж подсказки в строку из цифр.

    Args:
        pattern: Кортеж кодов цветов (``0``, ``1``, ``2``).

    Returns:
        Строковое представление подсказки, например ``"20100"``.
    """
    return "".join(str(clr) for clr in pattern)


def is_solved(pattern: Pattern) -> bool:
    """Проверяет, означает ли подсказка полное отгадывание слова.

    Args:
        pattern: Кортеж подсказки.

    Returns:
        True, если все позиции зелёные, иначе False.
    """
    return pattern.count(GREEN) == WORD_LENGTH


def score_guess(guess: str, secret: str) -> Pattern:
    """Сравнивает попытку с загаданным словом по правилам Wordle.

    Подсчёт выполняется в два прохода с учётом повторяющихся букв:
    сначала отмечаются зелёные совпадения, затем жёлтые по счётчику
    оставшихся букв загаданного слова.

    Args:
        guess: Нормализованное слово-попытка из пяти русских букв.
        secret: Нормализованное загаданное слово из пяти русских букв.

    Returns:
        Кортеж из пяти чисел (``GRAY``, ``YELLOW``, ``GREEN``).

    Raises:
        InvalidGuessError: Если хотя бы одно из слов не является строкой
            из пяти строчных русских букв.
    """
    for word in (guess, secret):
        if not isinstance(word, str) or not re.fullmatch(
            rf"[а-я]{{{WORD_LENGTH}}}", word
        ):
            raise InvalidGuessError(
                f"Нужна строка из русских букв длиной {WORD_LENGTH}"
            )
    result = [GRAY] * WORD_LENGTH
    remaining = Counter()
    for i in range(WORD_LENGTH):
        if guess[i] == secret[i]:
            result[i] = GREEN
        else:
            remaining[secret[i]] += 1
    for i in range(WORD_LENGTH):
        if result[i] == GRAY and remaining[guess[i]] > 0:
            result[i] = YELLOW
            remaining[guess[i]] -= 1
    return tuple(result)
