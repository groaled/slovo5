"""Модуль бота-решателя: фильтрация кандидатов и стратегии выбора слова."""

from collections import Counter
import random

from .exceptions import SlovoError
from .rules import score_guess

Pattern = tuple[int, ...]
STRATEGIES = ("random", "freq", "smart")
SMART_LIMIT = 500


class NoCandidatesError(SlovoError):
    """Исключение, когда после фильтрации не осталось подходящих слов."""


class UnknownStrategyError(SlovoError):
    """Исключение при передаче неизвестного названия стратегии."""


def filter_candidates(
    candidates: list[str],
    guess: str,
    pattern: Pattern,
) -> list[str]:
    """Отсеивает слова, которые не дают указанную подсказку для попытки.

    Args:
        candidates: Текущий список слов-кандидатов.
        guess: Проверенное слово-попытка.
        pattern: Полученная подсказка (кортеж из 0, 1, 2).

    Returns:
        Новый список слов из candidates, совместимых с подсказкой.
    """
    return [
        word for word in candidates if score_guess(guess, word) == pattern
    ]


def letter_frequencies(candidates: list[str]) -> Counter[str]:
    """Считает, в скольких словах-кандидатах встречается каждая буква.

    Args:
        candidates: Список слов-кандидатов.

    Returns:
        Счётчик Counter, где ключ — буква, а значение — число слов с ней.
    """
    return Counter(letter for word in candidates for letter in set(word))


def frequency_score(word: str, freq: dict[str, int]) -> int:
    """Вычисляет оценку слова как сумму частот его уникальных букв.

    Args:
        word: Оцениваемое слово.
        freq: Словарь или Counter с частотами букв.

    Returns:
        Целое число — суммарная частота уникальных букв слова.
    """
    return sum(freq.get(letter, 0) for letter in set(word))


def expected_remaining(guess: str, candidates: list[str]) -> float:
    """Считает математическое ожидание числа оставшихся кандидатов после хода.

    Кандидаты группируются по подсказке, которую дала бы попытка guess.
    Ожидаемое число оставшихся слов вычисляется по формуле: сумма(n_i^2) / C.

    Args:
        guess: Проверяемое слово-попытка.
        candidates: Список текущих слов-кандидатов.

    Returns:
        Среднее ожидаемое количество оставшихся кандидатов.

    Raises:
        NoCandidatesError: Если список кандидатов пуст.
    """
    if not candidates:
        raise NoCandidatesError("Список кандидатов пуст")
    groups = Counter(score_guess(guess, word) for word in candidates)
    total = len(candidates)
    return sum(count * count for count in groups.values()) / total


class Solver:
    """Бот для отгадывания слова и подсказок игроку.

    Attributes:
        candidates: Текущий список подходящих слов.
        strategy: Выбранная стратегия ('random', 'freq' или 'smart').
    """

    def __init__(
        self,
        words: list[str],
        strategy: str = "smart",
        seed: int | None = None,
    ) -> None:
        """Инициализирует бота со словарём и выбранной стратегией.

        Args:
            words: Исходный список слов словаря.
            strategy: Имя стратегии ('random', 'freq', 'smart').
            seed: Зерно генератора случайных чисел для воспроизводимости.

        Raises:
            UnknownStrategyError: Если указана неизвестная стратегия.
        """
        strategies_map = {
            "random": self._choose_random,
            "freq": self._choose_freq,
            "smart": self._choose_smart,
        }
        try:
            self._chooser = strategies_map[strategy]
        except KeyError as err:
            raise UnknownStrategyError(
                f"Неизвестная стратегия '{strategy}'. "
                f"Доступные: {', '.join(STRATEGIES)}"
            ) from err

        self.candidates: list[str] = list(words)
        self.strategy: str = strategy
        self._rng = random.Random(seed)

    def suggest(self) -> str:
        """Предлагает следующее слово по выбранной стратегии.

        Returns:
            Рекомендуемое слово из списка текущих кандидатов.

        Raises:
            NoCandidatesError: Если не осталось ни одного кандидата.
        """
        if not self.candidates:
            raise NoCandidatesError("Нет доступных слов-кандидатов")
        if len(self.candidates) == 1:
            return self.candidates[0]
        return self._chooser()

    def update(self, guess: str, pattern: Pattern) -> None:
        """Обновляет список кандидатов по результату попытки.

        Если после фильтрации список оказывается пустым, исходный список
        кандидатов не меняется, чтобы в режиме помощника можно было
        повторно ввести корректную подсказку.

        Args:
            guess: Сделанная попытка (слово из 5 букв).
            pattern: Полученная подсказка (кортеж из 0, 1, 2).

        Raises:
            NoCandidatesError: Если подсказка противоречит всем кандидатам.
        """
        filtered = filter_candidates(self.candidates, guess, pattern)
        if not filtered:
            raise NoCandidatesError(
                "Подсказки противоречат друг другу: подходящих слов нет"
            )
        self.candidates = filtered

    def _choose_random(self) -> str:
        """Выбирает случайное слово из текущих кандидатов.

        Returns:
            Случайное слово-кандидат.

        Raises:
            NoCandidatesError: Если список кандидатов пуст.
        """
        if not self.candidates:
            raise NoCandidatesError("Нет доступных слов-кандидатов")
        return self._rng.choice(self.candidates)

    def _choose_freq(self) -> str:
        """Выбирает слово с максимальной суммой частот уникальных букв.

        Returns:
            Слово-кандидат с наибольшей частотной оценкой.

        Raises:
            NoCandidatesError: Если список кандидатов пуст.
        """
        if not self.candidates:
            raise NoCandidatesError("Нет доступных слов-кандидатов")
        freq = letter_frequencies(self.candidates)
        return max(
            self.candidates,
            key=lambda word: frequency_score(word, freq),
        )

    def _choose_smart(self) -> str:
        """Выбирает слово, минимизирующее ожидаемое число оставшихся слов.

        При числе кандидатов больше SMART_LIMIT (500) использует частотную
        стратегию для ускорения первого хода.

        Returns:
            Оптимальное слово-кандидат.

        Raises:
            NoCandidatesError: Если список кандидатов пуст.
        """
        if not self.candidates:
            raise NoCandidatesError("Нет доступных слов-кандидатов")
        if len(self.candidates) == 1:
            return self.candidates[0]
        if len(self.candidates) > SMART_LIMIT:
            return self._choose_freq()
        return min(
            self.candidates,
            key=lambda guess: expected_remaining(guess, self.candidates),
        )
