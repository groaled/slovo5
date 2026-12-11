"""Тесты для модуля работы со словарём slovo5.dictionary."""

from datetime import date
from pathlib import Path

import pytest

from slovo5.dictionary import (
    DictionaryError,
    daily_secret,
    is_valid_word,
    load_words,
    normalize_word,
    pick_secret,
    prepare_dictionary,
)


def test_normalize_word():
    assert normalize_word("  ЁЖИКИ  ") == "ежики"


def test_is_valid_word():
    assert is_valid_word("книга") is True
    assert is_valid_word("кот") is False


def test_load_words(tmp_path: Path):
    words_file = tmp_path / "words.txt"
    words_file.write_text(
        "Ёжики\nКНИГА\nкнига\nкот\nhello\nсосна\n",
        encoding="utf-8",
    )

    assert load_words(words_file) == ["ежики", "книга", "сосна"]


def test_load_words_missing_file(tmp_path: Path):
    with pytest.raises(DictionaryError):
        load_words(tmp_path / "missing.txt")


def test_load_words_no_valid_words(tmp_path: Path):
    empty = tmp_path / "empty.txt"
    empty.write_text("кот\nhello\n12345\n", encoding="utf-8")

    with pytest.raises(DictionaryError):
        load_words(empty)


def test_prepare_dictionary(tmp_path: Path):
    raw = tmp_path / "raw.txt"
    raw.write_text(
        "Ёжики\nКНИГА\nкнига\nкот\nhello\nсосна\n",
        encoding="utf-8",
    )
    out = tmp_path / "out" / "words.txt"

    count = prepare_dictionary(raw, out)

    assert count == 3
    assert out.read_text(encoding="utf-8").splitlines() == [
        "ежики",
        "книга",
        "сосна",
    ]


def test_prepare_dictionary_missing_file(tmp_path: Path):
    with pytest.raises(DictionaryError):
        prepare_dictionary(tmp_path / "missing.txt", tmp_path / "out.txt")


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


def test_daily_secret_empty():
    with pytest.raises(DictionaryError):
        daily_secret([], date(2026, 10, 28))
