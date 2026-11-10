import re
from collections import Counter

from .dictionary import is_valid_word
from .exceptions import SlovoError
from .rules import (
    GREEN,
    MAX_ATTEMPTS,
    WORD_LENGTH,
    YELLOW,
    InvalidGuessError,
    Pattern,
    is_solved,
    score_guess,
)


class GameOverError(SlovoError):
    """Ошибка при попытке игры."""


class Game:
    """Класс одной игры"""

    def __init__(
        self,
        secret: str,
        words: list[str],
        hard: bool = False,
        max_attempts: int = MAX_ATTEMPTS,
    ) -> None:

        if not is_valid_word(secret) or secret not in words:
            raise InvalidGuessError("Секретного слова нет в списке или оно невалидно")

        if max_attempts < 1:
            raise SlovoError("Неверное кол-во попыток")

        self.secret = secret
        self.words = set(words)
        self.hard = hard
        self.max_attempts = max_attempts
        self.history: list[tuple[str, Pattern]] = []

    @property
    def is_won(self) -> bool:
        """Проверяет, победил ли игрок"""
        if not self.history:
            return False

        last_pattern = self.history[1][-1]
        return is_solved(last_pattern)

    @property
    def is_over(self) -> bool:
        """Проверяет окончяние игры"""
        return self.is_won or len(self.history) >= self.max_attempts

    @property
    def attempts_left(self) -> int:
        """Возвращает число оставшихся попыток"""
        return self.max_attempts - len(self.history)

    def _guess_hard_mode(self, word: str) -> None:
        """Проверки для сложнго режима"""
        for prev_word, pattern in self.history:
            required = Counter()

            for i, color in enumerate(pattern):
                letter = prev_word[i]

                if color == GREEN and word[i] != letter:
                    raise InvalidGuessError(f"Буква {letter} не на своем месте ")
                if color in (GREEN, YELLOW):
                    required[letter] += 1

            word_counts = Counter(word)

            for letter, count in required.items():
                if word_counts[letter] < count:
                    raise InvalidGuessError(
                        f"В слове должно быть минимум {count} букв {letter}"
                    )

    def guess(self, word: str) -> Pattern:
        """Принимает попытку и возвращает подсказку"""
        if self.is_over:
            raise GameOverError("Игра завершена")

        if not isinstance(word, str) or not is_valid_word(word):
            raise InvalidGuessError(f"Надо вводить {WORD_LENGTH} букв")

        if word not in self.words:
            raise InvalidGuessError("Слова нет в словре")

        if self.hard:
            self._guess_hard_mode(word)

        pattern = score_guess(word, self.secret)

        self.history.append((word, pattern))

        return pattern

    def letter_states(self) -> dict[str, int]:
        """Возвращает лучшие цвета для букв"""
        states = {}

        for word, pattern in self.history:
            for letter, color in zip(word, pattern):
                states[letter] = max(states.get(letter, 0), color)
        return states
