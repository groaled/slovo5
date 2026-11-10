"""Тесты для модуля консольного интерфейса (slovo5/console.py)."""

import pytest

from slovo5.console import (
    DisplayError,
    assist_loop,
    colorize,
    play_loop,
    render_board,
    render_keyboard,
    watch_loop,
)
from slovo5.rules import InvalidGuessError, score_guess
from slovo5.solver import NoCandidatesError


class FakeGame:
    """Имитация класса Game для изолированного тестирования play_loop."""

    def __init__(
        self,
        secret: str = "книга",
        words: list[str] | None = None,
        max_attempts: int = 6,
    ) -> None:
        self.secret = secret
        self.words = set(words or ["книга", "кабак", "сосна", "банан"])
        self.max_attempts = max_attempts
        self.history: list[tuple[str, tuple[int, ...]]] = []
        self._states: dict[str, int] = {}

    @property
    def is_won(self) -> bool:
        return bool(self.history and self.history[-1][0] == self.secret)

    @property
    def is_over(self) -> bool:
        return self.is_won or len(self.history) >= self.max_attempts

    def letter_states(self) -> dict[str, int]:
        return dict(self._states)

    def guess(self, word: str) -> tuple[int, ...]:
        if len(word) != 5:
            raise InvalidGuessError("Слово должно состоять из 5 букв")
        if word not in self.words:
            raise InvalidGuessError(f"Слова '{word}' нет в словаре")
        pattern = score_guess(word, self.secret)
        self.history.append((word, pattern))
        for letter, status in zip(word, pattern):
            self._states[letter] = max(self._states.get(letter, 0), status)
        return pattern


class FakeSolver:
    """Имитация класса Solver для тестирования assist_loop и watch_loop."""

    def __init__(self, candidates: list[str]) -> None:
        self.candidates = list(candidates)

    def suggest(self) -> str:
        if not self.candidates:
            raise NoCandidatesError("Нет доступных кандидатов")
        return self.candidates[0]

    def update(self, guess: str, pattern: tuple[int, ...]) -> None:
        filtered = [
            word for word in self.candidates
            if score_guess(guess, word) == pattern
        ]
        if not filtered:
            raise NoCandidatesError("Подсказки противоречат друг другу")
        self.candidates = filtered


def test_colorize_plain():
    """Тест форматирования слова без цвета по схеме Wordle."""
    res = colorize("кабак", (2, 1, 0, 0, 0), use_color=False)
    assert res == "[К](А) Б  А  К "


def test_colorize_color():
    """Тест форматирования слова с ANSI-кодами colorama."""
    res = colorize("книга", (2, 2, 2, 2, 2), use_color=True)
    assert "\x1b[42m" in res
    assert "\x1b[0m" in res
    assert "К" in res


def test_colorize_length_mismatch():
    """Несовпадение длины слова и подсказки вызывает DisplayError."""
    with pytest.raises(DisplayError):
        colorize("кот", (2, 2, 2, 2, 2), use_color=False)


def test_colorize_invalid_status():
    """Неизвестный код статуса вызывает DisplayError."""
    with pytest.raises(DisplayError):
        colorize("книга", (2, 1, 0, 9, 0), use_color=False)


def test_render_keyboard_green_plain():
    """Буква со статусом 'зелёный' отображается на клавиатуре как [К]."""
    board = render_keyboard({"к": 2, "а": 1}, use_color=False)
    assert "[К]" in board
    assert "(А)" in board


def test_render_keyboard_invalid_status():
    """Неизвестный статус на клавиатуре вызывает DisplayError."""
    with pytest.raises(DisplayError):
        render_keyboard({"к": 7}, use_color=False)


def test_render_board():
    """Отрисовка доски показывает сделанные попытки и пустые строки."""
    game = FakeGame()
    game.guess("кабак")
    board = render_board(game, use_color=False)
    lines = board.split("\n")
    assert len(lines) == 6
    assert "[К](А) Б  А  К " in lines[0]
    assert lines[1] == "_ _ _ _ _"


def test_play_loop_win():
    """Игровой цикл завершается победой при отгадывании слова."""
    game = FakeGame(secret="книга")
    answers = iter(["кот", "кабак", "книга"])
    output = []

    won = play_loop(
        game,
        read=lambda _: next(answers),
        write=output.append,
        use_color=False,
    )

    assert won is True
    assert any("Не засчитано" in line for line in output)
    assert any("Победа" in line for line in output)


def test_play_loop_loss():
    """При исчерпании 6 попыток фиксируется поражение."""
    game = FakeGame(secret="книга")
    answers = iter(["сосна"] * 6)
    output = []

    won = play_loop(
        game,
        read=lambda _: next(answers),
        write=output.append,
        use_color=False,
    )

    assert won is False
    assert any("Поражение" in line for line in output)
    assert any("книга" in line for line in output)


def test_play_loop_eof():
    """Прерывание ввода (EOFError) прерывает партию без ошибок."""
    game = FakeGame()

    def raise_eof(_):
        raise EOFError

    output = []
    won = play_loop(game, read=raise_eof, write=output.append)
    assert won is False
    assert any("партия прервана" in line for line in output)


def test_assist_loop_success():
    """Режим помощника советует слово и завершается при разгадке."""
    solver = FakeSolver(["кабак", "книга"])
    answers = iter([
        "",         # согласиться на совет 'кабак'
        "20000",    # подсказка
        "книга",    # ввести 'книга'
        "22222",    # отгадано
    ])
    output = []

    assist_loop(
        solver,
        read=lambda _: next(answers),
        write=output.append,
        use_color=False,
    )

    assert any("Слово отгадано!" in line for line in output)


def test_assist_loop_stop():
    """Команда 'стоп' корректно завершает режим помощника."""
    solver = FakeSolver(["книга"])
    answers = iter(["стоп"])
    output = []

    assist_loop(
        solver,
        read=lambda _: next(answers),
        write=output.append,
        use_color=False,
    )
    assert len(output) > 0


def test_assist_loop_invalid_inputs_and_contradiction():
    """Помощник обрабатывает неверный ввод и противоречивые подсказки."""
    solver = FakeSolver(["кабак", "книга"])
    answers = iter([
        "кот",          # не 5 букв
        "",             # принимаем 'кабак'
        "200",          # неверный формат подсказки
        "00000",        # подсказка, исключающая всех
        "стоп",
    ])
    output = []

    assist_loop(
        solver,
        read=lambda _: next(answers),
        write=output.append,
        use_color=False,
    )

    assert any("Не засчитано" in line for line in output)
    assert any("Некорректная подсказка" in line for line in output)
    assert any("противоречат" in line for line in output)


def test_watch_loop():
    """Режим наблюдения проводит партию бота и возвращает число ходов."""
    solver = FakeSolver(["сосна", "кабак", "книга"])
    output = []

    steps = watch_loop(
        solver,
        secret="книга",
        write=output.append,
        use_color=False,
    )

    assert steps == 2
    assert any("Бот отгадал слово «книга»" in line for line in output)
