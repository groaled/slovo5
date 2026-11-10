"""Модуль игровой логики партии Wordle и сложного режима."""

from collections import Counter

from .dictionary import normalize_word
from .exceptions import SlovoError
from .rules import (
    GRAY,
    GREEN,
    MAX_ATTEMPTS,
    WORD_LENGTH,
    InvalidGuessError,
    Pattern,
    score_guess,
)


class GameOverError(SlovoError):
    """Исключение при попытке сделать ход в уже оконченной партии."""


class Game:
    """Модель партии Wordle с проверками попыток и поддержкой сложного режима.

    Attributes:
        secret: Загаданное слово из 5 букв.
        words: Множество допустимых слов словаря.
        hard: Флаг включения сложного режима.
        max_attempts: Максимальное число допустимых попыток (по умолчанию 6).
        history: Список кортежей (слово, подсказка) сделанных ходов.
    """

    def __init__(
        self,
        secret: str,
        words: list[str],
        hard: bool = False,
        max_attempts: int = MAX_ATTEMPTS,
    ) -> None:
        """Инициализирует новую партию.

        Args:
            secret: Загаданное слово (должно быть в словаре).
            words: Список слов словаря.
            hard: Использовать ли правила сложного режима.
            max_attempts: Максимальное количество попыток.

        Raises:
            InvalidGuessError: Если загаданного слова нет в словаре.
        """
        norm_secret = normalize_word(secret)
        self.words: set[str] = set(words)
        if norm_secret not in self.words:
            raise InvalidGuessError(
                f"Секретного слова '{secret}' нет в словаре"
            )
        self.secret: str = norm_secret
        self.hard: bool = hard
        self.max_attempts: int = max_attempts
        self.history: list[tuple[str, Pattern]] = []
        self._letter_states: dict[str, int] = {}

    @property
    def is_won(self) -> bool:
        """Флаг выигрыша в партии (последняя попытка совпала с загадкой)."""
        return bool(self.history and self.history[-1][0] == self.secret)

    @property
    def is_over(self) -> bool:
        """Флаг завершения партии (победа или исчерпаны все попытки)."""
        return self.is_won or len(self.history) >= self.max_attempts

    @property
    def attempts_left(self) -> int:
        """Количество оставшихся попыток."""
        return max(0, self.max_attempts - len(self.history))

    def letter_states(self) -> dict[str, int]:
        """Возвращает лучший известный статус каждой проверенной буквы.

        Returns:
            Словарь вида {буква: статус}, где статус — 0 (серый),
            1 (жёлтый) или 2 (зелёный).
        """
        return dict(self._letter_states)

    def _check_hard_mode(self, guess: str) -> None:
        """Проверяет соблюдение правил сложного режима Wordle.

        В сложном режиме любая следующая попытка обязана использовать
        все открытые зелёные буквы на их позициях, а также содержать
        все ранее открытые жёлтые буквы в требуемом количестве.

        Args:
            guess: Проверяемое слово-попытка.

        Raises:
            InvalidGuessError: Если нарушено правило сложного режима.
        """
        for word, pattern in self.history:
            required: Counter[str] = Counter()
            for i, (letter, status) in enumerate(zip(word, pattern)):
                if status == GREEN and guess[i] != letter:
                    raise InvalidGuessError(
                        f"{i + 1}-я буква должна быть «{letter}»"
                    )
                if status != GRAY:
                    required[letter] += 1
            for letter, count in required.items():
                if guess.count(letter) < count:
                    raise InvalidGuessError(
                        f"В слове должна быть буква «{letter}»"
                    )

    def guess(self, word: str) -> Pattern:
        """Обрабатывает ход игрока и возвращает подсказку.

        Args:
            word: Слово-попытка игрока.

        Returns:
            Кортеж Pattern со статусами каждой буквы.

        Raises:
            GameOverError: Если партия уже окончена.
            InvalidGuessError: Если попытка не является строкой, имеет
                неверную длину, отсутствует в словаре или нарушает
                требования сложного режима.
        """
        if self.is_over:
            raise GameOverError("Партия уже окончена")
        if not isinstance(word, str):
            raise InvalidGuessError("Попытка должна быть строкой")

        normalized = normalize_word(word)
        if len(normalized) != WORD_LENGTH:
            raise InvalidGuessError(
                f"Слово должно состоять из {WORD_LENGTH} букв"
            )
        if normalized not in self.words:
            raise InvalidGuessError(f"Слова '{normalized}' нет в словаре")

        if self.hard and self.history:
            self._check_hard_mode(normalized)

        pattern = score_guess(normalized, self.secret)
        self.history.append((normalized, pattern))

        for letter, status in zip(normalized, pattern):
            self._letter_states[letter] = max(
                self._letter_states.get(letter, GRAY), status
            )

        return pattern
