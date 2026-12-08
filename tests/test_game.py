"""Тесты для модуля игровой партии slovo5.game."""

import pytest

from slovo5.game import Game, GameOverError
from slovo5.rules import InvalidGuessError

WORDS = ["книга", "сосна", "маска", "банан"]


def test_init_invalid_secret():
    with pytest.raises(InvalidGuessError):
        Game("ветер", WORDS)


def test_win():
    game = Game("книга", WORDS)

    assert game.guess("книга") == (2, 2, 2, 2, 2)
    assert game.is_won
    assert game.is_over


def test_invalid_guess():
    game = Game("книга", WORDS)

    with pytest.raises(InvalidGuessError):
        game.guess("кот")

    assert game.attempts_left == 6


def test_guess_not_in_dictionary():
    game = Game("книга", WORDS)

    with pytest.raises(InvalidGuessError, match="нет в словаре"):
        game.guess("ветер")

    assert game.attempts_left == 6


def test_game_over():
    game = Game("книга", WORDS, max_attempts=2)

    game.guess("сосна")
    game.guess("маска")

    assert game.is_over
    assert not game.is_won

    with pytest.raises(GameOverError):
        game.guess("книга")


def test_hard_mode():
    game = Game("книга", WORDS, hard=True)

    game.guess("сосна")

    with pytest.raises(InvalidGuessError):
        game.guess("маска")

    assert len(game.history) == 1


def test_hard_mode_valid_guess():
    game = Game("книга", WORDS + ["кабак", "крупа"], hard=True)

    game.guess("кабак")
    pattern = game.guess("крупа")

    assert pattern == (2, 0, 0, 0, 2)
    assert len(game.history) == 2


def test_letter_states():
    game = Game("книга", WORDS + ["кабак"])

    game.guess("кабак")

    assert game.letter_states() == {
        "к": 2,
        "а": 1,
        "б": 0,
    }
