"""Цветной консольный интерфейс, экранная клавиатура и игровые циклы."""

from collections.abc import Callable
from typing import Any

from colorama import Back, Fore, Style

from .dictionary import is_valid_word, normalize_word
from .exceptions import SlovoError
from .rules import (
    GRAY,
    GREEN,
    WORD_LENGTH,
    YELLOW,
    InvalidGuessError,
    InvalidPatternError,
    is_solved,
    parse_pattern,
    score_guess,
)

try:
    from .solver import NoCandidatesError
except (ImportError, AttributeError):
    class NoCandidatesError(SlovoError):
        """Исключение при отсутствии подходящих кандидатов."""


KEYBOARD_ROWS = ("йцукенгшщзхъ", "фывапролджэ", "ячсмитьбю")

STYLES = {
    GREEN: Back.GREEN + Fore.BLACK,
    YELLOW: Back.YELLOW + Fore.BLACK,
    GRAY: Back.LIGHTBLACK_EX + Fore.WHITE,
}

PLAIN = {
    GREEN: "[{}]",
    YELLOW: "({})",
    GRAY: " {} ",
}


class DisplayError(SlovoError):
    """Исключение при ошибках отрисовки консольного интерфейса."""


def colorize(
    word: str,
    pattern: tuple[int, ...],
    use_color: bool = True,
) -> str:
    """Форматирует слово в цветную строку по заданной подсказке.

    Args:
        word: Слово из 5 букв.
        pattern: Кортеж статусов букв (0 — серый, 1 — жёлтый, 2 — зелёный).
        use_color: Использовать ли ANSI-цвета colorama. Если False,
            буквы оформляются скобками: [К] — зелёный, (А) — жёлтый,
             Б  — серый.

    Returns:
        Отформатированная строка для вывода в консоль.

    Raises:
        DisplayError: Если длины слова и подсказки не совпадают или
            передан неизвестный статус цвета.
    """
    if len(word) != len(pattern):
        raise DisplayError(
            f"Длина слова ({len(word)}) не совпадает с длиной "
            f"подсказки ({len(pattern)})"
        )
    cells = []
    for letter, status in zip(word, pattern):
        if status not in STYLES:
            raise DisplayError(f"Неизвестный статус цвета: {status}")
        if use_color:
            cells.append(
                f"{STYLES[status]} {letter.upper()} {Style.RESET_ALL}"
            )
        else:
            cells.append(PLAIN[status].format(letter.upper()))
    return "".join(cells)


def _key(letter: str, status: int | None, use_color: bool = True) -> str:
    """Форматирует одну клавишу экранной клавиатуры.

    Args:
        letter: Буква клавиши.
        status: Статус буквы (0, 1, 2) или None, если буква ещё не проверялась.
        use_color: Использовать ли цветной вывод.

    Returns:
        Строка из 3 символов, представляющая клавишу.

    Raises:
        DisplayError: Если передан неизвестный статус цвета.
    """
    char = letter.upper()
    if status is None:
        return f" {char} "
    if status not in STYLES:
        raise DisplayError(
            f"Неизвестный статус цвета клавиши '{letter}': {status}"
        )
    if use_color:
        return f"{STYLES[status]} {char} {Style.RESET_ALL}"
    return PLAIN[status].format(char)


def render_keyboard(states: dict[str, int], use_color: bool = True) -> str:
    """Отрисовывает экранную клавиатуру ЙЦУКЕН со статусами букв.

    Args:
        states: Словарь {буква: статус}, где статус — 0, 1 или 2.
        use_color: Использовать ли цветной вывод.

    Returns:
        Строка из 3 рядов клавиатуры, разделённых переводом строки.

    Raises:
        DisplayError: Если для какой-либо буквы передан некорректный статус.
    """
    lines = []
    for indent, row in enumerate(KEYBOARD_ROWS):
        keys = [
            _key(letter, states.get(letter), use_color=use_color)
            for letter in row
        ]
        lines.append(" " * indent + " ".join(keys))
    return "\n".join(lines)


def render_board(game: Any, use_color: bool = True) -> str:
    """Отрисовывает игровое поле со сделанными попытками и пустыми слотами.

    Args:
        game: Объект игры с атрибутами history и max_attempts.
        use_color: Использовать ли цветной вывод.

    Returns:
        Многострочная строка с отображением поля Wordle.
    """
    lines = []
    for word, pattern in game.history:
        lines.append(colorize(word, pattern, use_color=use_color))
    empty_row = " ".join(["_"] * WORD_LENGTH)
    for _ in range(game.max_attempts - len(game.history)):
        lines.append(empty_row)
    return "\n".join(lines)


def play_loop(
    game: Any,
    read: Callable[[str], str] = input,
    write: Callable[[str], None] = print,
    use_color: bool = True,
) -> bool:
    """Проводит интерактивный игровой цикл для отгадывания слова человеком.

    Args:
        game: Экземпляр игры Game.
        read: Функция чтения ввода пользователя (по умолчанию input).
        write: Функция вывода сообщений (по умолчанию print).
        use_color: Использовать ли цветной вывод.

    Returns:
        True, если слово отгадано (победа), иначе False.
    """
    while not game.is_over:
        write(render_board(game, use_color=use_color))
        write(render_keyboard(game.letter_states(), use_color=use_color))
        prompt = f"Попытка {len(game.history) + 1}/{game.max_attempts}: "
        try:
            word = read(prompt)
        except EOFError:
            write("Ввод закончился, партия прервана")
            return False

        try:
            game.guess(word)
        except InvalidGuessError as err:
            write(f"Не засчитано: {err}")

    write(render_board(game, use_color=use_color))
    if game.is_won:
        write(f"Победа! Слово отгадано за {len(game.history)} попыток.")
    else:
        write(f"Поражение. Загаданное слово было: {game.secret}")
    return game.is_won


def assist_loop(
    solver: Any,
    read: Callable[[str], str] = input,
    write: Callable[[str], None] = print,
    use_color: bool = True,
) -> None:
    """Проводит цикл режима помощника для игры во внешнем приложении.

    Args:
        solver: Экземпляр бота Solver.
        read: Функция чтения ввода пользователя (по умолчанию input).
        write: Функция вывода сообщений (по умолчанию print).
        use_color: Использовать ли цветной вывод.
    """
    while True:
        try:
            suggestion = solver.suggest()
        except NoCandidatesError as err:
            write(f"Ошибка: {err}")
            return

        total = len(solver.candidates)
        write(f"Кандидатов: {total}. Совет бота: {suggestion.upper()}")

        try:
            raw_guess = read(
                "Ваше слово (Enter — совет бота, 'стоп' — выход): "
            ).strip()
        except EOFError:
            write("Ввод закончился, партия прервана")
            return

        if raw_guess.lower() == "стоп":
            return

        guess = normalize_word(raw_guess) if raw_guess else suggestion
        if not is_valid_word(guess):
            write(f"Не засчитано: нужно слово из {WORD_LENGTH} русских букв")
            continue

        while True:
            try:
                raw_pattern = read(
                    "Подсказка (5 цифр 0/1/2, 'стоп' — выход): "
                ).strip()
            except EOFError:
                write("Ввод закончился, партия прервана")
                return

            if raw_pattern.lower() == "стоп":
                return

            try:
                pattern = parse_pattern(raw_pattern)
            except InvalidPatternError as err:
                write(f"Некорректная подсказка: {err}")
                continue

            write(f"Ход: {colorize(guess, pattern, use_color=use_color)}")
            if is_solved(pattern):
                write("Слово отгадано!")
                return

            try:
                solver.update(guess, pattern)
                break
            except NoCandidatesError:
                write("Подсказки противоречат друг другу, проверьте ввод")


def watch_loop(
    solver: Any,
    secret: str,
    write: Callable[[str], None] = print,
    use_color: bool = True,
) -> int:
    """Проводит цикл наблюдения за автоматической игрой бота.

    Args:
        solver: Экземпляр бота Solver.
        secret: Загаданное слово из 5 букв.
        write: Функция вывода сообщений (по умолчанию print).
        use_color: Использовать ли цветной вывод.

    Returns:
        Число ходов, потребовавшихся боту для отгадывания.
    """
    step = 0
    while True:
        guess = solver.suggest()
        step += 1
        pattern = score_guess(guess, secret)
        write(f"Ход {step}: {colorize(guess, pattern, use_color=use_color)}")
        if is_solved(pattern):
            write(f"Бот отгадал слово «{secret}» за {step} ходов!")
            return step
        solver.update(guess, pattern)
