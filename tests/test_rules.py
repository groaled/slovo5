import pytest

from slovo5.rules import (
    InvalidGuessError,
    InvalidPatternError,
    is_solved,
    parse_pattern,
    pattern_to_str,
    score_guess,
)


def test_score_guess():
    assert score_guess("книга", "книга") == (2, 2, 2, 2, 2)
    assert score_guess("кабак", "книга") == (2, 1, 0, 0, 0)
    assert score_guess("манна", "банан") == (0, 2, 2, 1, 1)


def test_score_guess_invalid():
    with pytest.raises(InvalidGuessError):
        score_guess("кот", "книга")


def test_parse_pattern():
    assert parse_pattern("20100") == (2, 0, 1, 0, 0)


def test_parse_pattern_invalid():
    for text in ("2010", "20130", "abcde"):
        with pytest.raises(InvalidPatternError):
            parse_pattern(text)


def test_pattern_to_str():
    assert pattern_to_str((2, 0, 1, 0, 0)) == "20100"


def test_is_solved():
    assert is_solved((2, 2, 2, 2, 2)) is True
    assert is_solved((2, 1, 2, 2, 2)) is False
