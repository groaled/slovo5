import pytest
from datetime import date

from slovo5.dictionary import (
    DictionaryError,
    normalize_word,
    is_valid_word,
    pick_secret,
    daily_secret,
)


def test_normalize_word():
    assert normalize_word("  ЁЖИКИ  ") == "ежики"


def test_is_valid_word():
    assert is_valid_word("книга") is True
    assert is_valid_word("кот") is False


def test_pick_secret():
    words = ["книга", "сосна", "маска"]

    assert pick_secret(words, seed=42) == pick_secret(words, seed=42)


def test_pick_secret_empty():
    with pytest.raises(DictionaryError):
        pick_secret([])


def test_daily_secret():
    words = ["книга", "сосна", "маска"]
    day = date(2026, 10, 28)

    assert daily_secret(words, day) == daily_secret(words, day)
