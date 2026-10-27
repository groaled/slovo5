"""Начальные тесты каркаса интерфейса."""

import pytest

from slovo5.cli import main


def test_help(capsys):
    """Общая справка показывает все шесть команд."""
    with pytest.raises(SystemExit) as error:
        main(["--help"])
    assert error.value.code == 0
    output = capsys.readouterr().out
    for command in ("prepare", "play", "assist", "watch", "bench", "stats"):
        assert command in output


def test_not_implemented(capsys):
    """Незавершённая команда возвращает понятную ошибку, а не traceback."""
    assert main(["play", "--words", "data/words.txt"]) == 1
    assert "пока не реализована" in capsys.readouterr().err
