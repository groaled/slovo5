"""Тесты для модуля партии и сложного режима (slovo5/game.py)."""

import pytest

from slovo5.game import Game, GameOverError
from slovo5.rules import InvalidGuessError


def test_game_win():
    """Отгадывание секретного слова приводит к победе."""
    game = Game("книга", ["книга", "кабак", "сосна"])
    assert not game.is_over
    assert not game.is_won
    assert game.attempts_left == 6

    pattern = game.guess("кабак")
    assert pattern == (2, 1, 0, 0, 0)
    assert not game.is_won
    assert not game.is_over
    assert game.attempts_left == 5

    pattern = game.guess("книга")
    assert pattern == (2, 2, 2, 2, 2)
    assert game.is_won
    assert game.is_over


def test_game_loss():
    """После 6 попыток фиксируется поражение, а ход после вызывает ошибку."""
    game = Game("книга", ["книга", "сосна"])
    for _ in range(6):
        game.guess("сосна")
    assert not game.is_won
    assert game.is_over
    assert game.attempts_left == 0
    with pytest.raises(GameOverError):
        game.guess("книга")


def test_game_invalid_guesses():
    """Неверные попытки вызывают InvalidGuessError и не тратят ход."""
    game = Game("книга", ["книга", "сосна"])
    with pytest.raises(InvalidGuessError):
        game.guess("кот")
    with pytest.raises(InvalidGuessError):
        game.guess("банан")
    assert len(game.history) == 0
    assert game.attempts_left == 6


def test_game_hard_mode():
    """Сложный режим обязывает использовать открытые подсказки."""
    game = Game("книга", ["книга", "кабак", "сосна"], hard=True)
    game.guess("кабак")  # 1-я буква 'к' зелёная
    with pytest.raises(InvalidGuessError):
        game.guess("сосна")
