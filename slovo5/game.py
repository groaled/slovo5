"""Игровая партия Wordle: учёт попыток, сложный режим и цвета букв."""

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
    """Исключение при попытке сделать ход после окончания партии."""


class Game:
    """Состояние одной игровой партии Wordle.

    Attributes:
        secret: Загаданное слово.
        words: Множество допустимых слов словаря.
        hard: Включён ли сложный режим.
        max_attempts: Максимальное число попыток.
        history: Список пар ``(попытка, подсказка)`` в порядке ходов.
    """

    def __init__(
        self,
        secret: str,
        words: list[str],
        hard: bool = False,
        max_attempts: int = MAX_ATTEMPTS,
    ) -> None:
        """Создаёт новую партию.

        Args:
            secret: Загаданное слово (должно входить в словарь).
            words: Список допустимых слов словаря.
            hard: Использовать ли сложный режим.
            max_attempts: Максимальное число попыток (не меньше 1).

        Raises:
            InvalidGuessError: Если загаданного слова нет в словаре или
                оно имеет неверный формат.
            SlovoError: Если ``max_attempts`` меньше 1.
        """
        if not is_valid_word(secret) or secret not in words:
            raise InvalidGuessError(
                "Секретного слова нет в списке или оно невалидно"
            )

        if max_attempts < 1:
            raise SlovoError("Неверное количество попыток")

        self.secret = secret
        self.words = set(words)
        self.hard = hard
        self.max_attempts = max_attempts
        self.history: list[tuple[str, Pattern]] = []

    @property
    def is_won(self) -> bool:
        """Проверяет, отгадано ли загаданное слово.

        Returns:
            True, если последняя попытка полностью совпала с загадкой.
        """
        if not self.history:
            return False

        last_pattern = self.history[-1][1]
        return is_solved(last_pattern)

    @property
    def is_over(self) -> bool:
        """Проверяет, завершена ли партия победой или исчерпанием попыток.

        Returns:
            True, если партия окончена, иначе False.
        """
        return self.is_won or len(self.history) >= self.max_attempts

    @property
    def attempts_left(self) -> int:
        """Возвращает число оставшихся попыток.

        Returns:
            Количество неиспользованных попыток.
        """
        return self.max_attempts - len(self.history)

    def _guess_hard_mode(self, word: str) -> None:
        """Проверяет соблюдение правил сложного режима для новой попытки.

        Args:
            word: Проверяемое слово-попытка.

        Raises:
            InvalidGuessError: Если попытка не использует открытые ранее
                зелёные или жёлтые буквы.
        """
        for prev_word, pattern in self.history:
            required = Counter()

            for i, color in enumerate(pattern):
                letter = prev_word[i]

                if color == GREEN and word[i] != letter:
                    raise InvalidGuessError(
                        f"Буква {letter} не на своём месте"
                    )
                if color in (GREEN, YELLOW):
                    required[letter] += 1

            word_counts = Counter(word)

            for letter, count in required.items():
                if word_counts[letter] < count:
                    raise InvalidGuessError(
                        f"В слове должно быть минимум {count} букв {letter}"
                    )

    def guess(self, word: str) -> Pattern:
        """Принимает очередную попытку игрока и возвращает подсказку.

        Args:
            word: Слово-попытка из пяти строчных русских букв.

        Returns:
            Кортеж подсказки (``GRAY``, ``YELLOW``, ``GREEN``).

        Raises:
            GameOverError: Если партия уже завершена.
            InvalidGuessError: Если слово неверной длины, отсутствует
                в словаре или нарушает правила сложного режима.
        """
        if self.is_over:
            raise GameOverError("Игра завершена")

        if not isinstance(word, str) or not is_valid_word(word):
            raise InvalidGuessError(f"Надо вводить {WORD_LENGTH} букв")

        if word not in self.words:
            raise InvalidGuessError("Слова нет в словаре")

        if self.hard:
            self._guess_hard_mode(word)

        pattern = score_guess(word, self.secret)

        self.history.append((word, pattern))

        return pattern

    def letter_states(self) -> dict[str, int]:
        """Возвращает лучший известный цвет для каждой проверенной буквы.

        Returns:
            Словарь вида ``{буква: максимальный_код_цвета}``.
        """
        states = {}

        for word, pattern in self.history:
            for letter, color in zip(word, pattern):
                states[letter] = max(states.get(letter, 0), color)
        return states
