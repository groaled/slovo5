import asyncio

import pytest
from textual.widgets import Input

from slovo5.console import (
    AssistApp,
    Board,
    DisplayError,
    PlayApp,
    WatchApp,
    from_attempt,
    key_to_letter,
    tile_label,
)
from slovo5.game import Game
from slovo5.rules import GRAY, GREEN, YELLOW
from slovo5.solver import Solver

WORDS = ["книга", "кабак", "крупа", "сосна", "маска", "банан"]


def run_app(app, scenario):
    """Запускает приложение без терминала и выполняет сценарий.

    Args:
        app: Приложение Textual.
        scenario: Асинхронная функция, которая получает Pilot.

    Returns:
        Значение, с которым приложение завершилось.
    """
    async def runner():
        async with app.run_test(size=(90, 34)) as pilot:
            await scenario(pilot)
        return app.return_value

    return asyncio.run(runner())


def message(app):
    """Возвращает текст строки сообщений приложения."""
    return str(app.query_one("#message").render())


async def wait_finished(app, pilot):
    """Ждёт, пока бот в режиме наблюдения закончит игру."""
    for _ in range(300):
        await pilot.pause(0.01)
        if app.finished:
            return


def test_key_to_letter_any_layout():
    assert key_to_letter("к") == "к"
    assert key_to_letter("К") == "к"
    assert key_to_letter("r") == "к"
    assert key_to_letter(",") == "б"
    assert key_to_letter("ё") == "е"


def test_key_to_letter_not_a_letter():
    for character in (None, "", "1", " ", "\r", "кк"):
        assert key_to_letter(character) is None


def test_from_attempt_preposition():
    assert from_attempt(2) == "со 2-й попытки"
    assert from_attempt(3) == "с 3-й попытки"
    assert from_attempt(1) == "с 1-й попытки"


def test_tile_label_marks():
    assert tile_label("к", GREEN, use_color=True) == "К"
    assert tile_label("к", GREEN, use_color=False) == "[К]"
    assert tile_label("к", YELLOW, use_color=False) == "(К)"
    assert tile_label("к", GRAY, use_color=False) == "-К-"
    assert tile_label("к", None, use_color=False) == "К"


def test_tile_label_unknown_status():
    with pytest.raises(DisplayError):
        tile_label("к", 7, use_color=True)


def test_board_rejects_wrong_input():
    board = Board(6, use_color=True)

    with pytest.raises(DisplayError):
        board.show_word(0, "книга", (2, 2))
    with pytest.raises(DisplayError):
        board.show_word(0, "кораблик")


def test_play_win():
    game = Game("книга", WORDS)
    app = PlayApp(game)

    async def scenario(pilot):
        await pilot.press(*"кабак", "enter")
        statuses = [tile.status for tile in app.query_one(Board).grid[0]]
        assert statuses == [GREEN, YELLOW, GRAY, GRAY, GRAY]
        await pilot.press(*"книга", "enter")
        assert "Победа со 2-й попытки" in message(app)
        await pilot.press("enter")

    assert run_app(app, scenario) is True
    assert len(game.history) == 2


def test_play_invalid_words_do_not_count():
    game = Game("книга", WORDS)
    app = PlayApp(game)

    async def scenario(pilot):
        await pilot.press(*"кот", "enter")
        assert app.query_one("#message").has_class("error")
        await pilot.press("backspace", "backspace", "backspace")
        await pilot.press(*"ветер", "enter")
        assert "нет в словаре" in message(app)
        assert game.attempts_left == 6
        await pilot.press("escape")

    assert run_app(app, scenario) is None


def test_play_latin_layout_and_mouse():
    game = Game("книга", WORDS)
    app = PlayApp(game)

    async def scenario(pilot):
        await pilot.press("r", "f", ",", "f", "r")
        assert app.typed == "кабак"
        await pilot.click("#key-erase")
        assert app.typed == "каба"
        await pilot.click(f"#key-{ord('к')}")
        await pilot.click("#key-enter")
        assert game.history == [("кабак", (2, 1, 0, 0, 0))]
        assert app.query_one(f"#key-{ord('к')}").has_class("green")
        assert app.query_one(f"#key-{ord('а')}").has_class("yellow")
        assert app.query_one(f"#key-{ord('б')}").has_class("gray")

    run_app(app, scenario)


def test_play_loss_shows_secret():
    game = Game("книга", WORDS, max_attempts=2)
    app = PlayApp(game)

    async def scenario(pilot):
        await pilot.press(*"сосна", "enter", *"маска", "enter")
        assert "«книга»" in message(app)
        await pilot.press(*"банан")
        assert app.typed == ""
        await pilot.press("enter")

    assert run_app(app, scenario) is False


def test_play_without_color(monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    app = PlayApp(Game("книга", WORDS))

    async def scenario(pilot):
        await pilot.press(*"кабак", "enter")
        labels = [str(tile.render()) for tile in app.query_one(Board).grid[0]]
        assert labels == ["[К]", "(А)", "-Б-", "-А-", "-К-"]

    run_app(app, scenario)


def test_assist_narrows_candidates():
    solver = Solver(WORDS, "freq")
    app = AssistApp(solver)

    async def scenario(pilot):
        assert app.query_one("#word", Input).value in WORDS
        app.query_one("#word", Input).value = "кабак"
        await pilot.press(*"21000", "enter")
        assert sorted(solver.candidates) == ["книга", "крупа"]
        assert app.attempts == 1
        assert "кандидатов: 2" in str(app.query_one("#advice").render())
        app.query_one("#word", Input).value = "книга"
        await pilot.press(*"22222", "enter")
        assert app.finished
        assert app.query_one("#pattern", Input).disabled

    run_app(app, scenario)


def test_assist_rejects_bad_input():
    solver = Solver(WORDS, "freq")
    app = AssistApp(solver)

    async def scenario(pilot):
        app.query_one("#word", Input).value = "кот"
        await pilot.press(*"21000", "enter")
        assert "пяти русских букв" in message(app)
        app.query_one("#word", Input).value = "кабак"
        app.query_one("#pattern", Input).value = ""
        await pilot.press(*"2100", "enter")
        assert app.query_one("#message").has_class("error")
        await pilot.press("0", "enter")
        assert app.attempts == 1
        app.query_one("#word", Input).value = "кабак"
        await pilot.press(*"00000", "enter")
        assert "противоречат" in message(app)
        assert sorted(solver.candidates) == ["книга", "крупа"]

    run_app(app, scenario)


def test_watch_bot_solves():
    app = WatchApp(Solver(WORDS, "random", seed=3), "банан", delay=0.01)

    async def scenario(pilot):
        await wait_finished(app, pilot)
        last_row = app.query_one(Board).grid[app.moves - 1]
        assert [tile.status for tile in last_row] == [GREEN] * 5
        await pilot.press("enter")

    moves = run_app(app, scenario)
    assert moves == app.moves >= 1


def test_watch_secret_not_in_dictionary():
    app = WatchApp(Solver(WORDS, "freq"), "ветер", delay=0.01)

    async def scenario(pilot):
        await wait_finished(app, pilot)
        assert app.query_one("#message").has_class("error")
        await pilot.press("enter")

    assert run_app(app, scenario) is None
