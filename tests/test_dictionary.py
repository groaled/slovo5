from slovo5.dictionary import (
    normalize_word,
    is_valid_word,
    load_words,
)


def test_normalize_word():
    assert normalize_word(" ЁЖИКИ ") == "ежики"


def test_is_valid_word():
    assert is_valid_word("книга") is True
    assert is_valid_word("кот") is False


def test_load_words(tmp_path):
    file = tmp_path / "words.txt"
    file.write_text(
        "КНИГА\nкнига\nЁЖИКИ\nкот\n",
        encoding="utf-8"
    )

    assert load_words(file) == ["ежики", "книга"]