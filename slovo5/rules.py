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
    """Ошибка некоректное слово"""


class InvalidPatternError(SlovoError):
    """Ошибка некоректная подсказка"""


def parse_pattern(text: str) -> Pattern:
    """Перевод строки в патерн"""
    if not isinstance(text, str) or not re.fullmatch(rf"[012]{{{WORD_LENGTH}}}", text):
        raise InvalidPatternError(f"Нужно ровно {WORD_LENGTH} цифр из 0,1,2")
    return tuple(int(c) for c in text)


def pattern_to_str(pattern: Pattern) -> str:
    """Перевод патерна в строку"""
    return "".join(str(clr) for clr in pattern)


def is_solved(pattern: Pattern) -> bool:
    """Проверка решено ли все"""
    return pattern.count(GREEN) == WORD_LENGTH


def score_guess(guess: str, secret: str) -> tuple[int, ...]:
    """Сравнение попытки с загаданым словом"""
    for word in (guess, secret):
        if not isinstance(word, str) or not re.fullmatch(
            rf"[а-я]{{{WORD_LENGTH}}}", word
        ):
            raise InvalidGuessError(
                f"Нужна строка из русских букв длинной {WORD_LENGTH}"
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
