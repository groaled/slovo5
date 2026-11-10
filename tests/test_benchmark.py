"""Тесты для модуля бенчмарка slovo5.benchmark."""

from pathlib import Path
import pytest

from slovo5.benchmark import (
    BenchmarkError,
    ReportError,
    export_csv,
    format_table,
    play_bot,
    run_benchmark,
)
from slovo5.solver import NoCandidatesError

SMALL_WORDS = [
    "книга",
    "кабак",
    "кабан",
    "кошка",
    "сосна",
    "маска",
    "палка",
    "банан",
]


def test_play_bot_all_strategies_positive():
    """Каждая стратегия отгадывает слово из маленького словаря."""
    for strategy in ("random", "freq", "smart"):
        moves = play_bot("книга", SMALL_WORDS, strategy=strategy, seed=1)
        assert 1 <= len(moves) <= 6
        assert moves[-1] == "книга"


def test_play_bot_secret_not_in_words_raises():
    """Если загаданного слова нет в словаре, возникает NoCandidatesError."""
    with pytest.raises(NoCandidatesError):
        play_bot("туман", SMALL_WORDS, strategy="smart", seed=1)


def test_run_benchmark_positive():
    """Возвращается строка на каждую стратегию со всеми нужными ключами."""
    rows = run_benchmark(
        SMALL_WORDS,
        strategies=["random", "freq", "smart"],
        games=4,
        seed=42,
    )
    assert len(rows) == 3
    for row in rows:
        assert row["games"] == 4
        assert 0.0 <= row["win_rate"] <= 1.0
        assert "distribution" in row
        assert sum(row["distribution"].values()) == 4


def test_run_benchmark_invalid_params_raises():
    """Некорректное число игр или пустые стратегии вызывают BenchmarkError."""
    with pytest.raises(BenchmarkError):
        run_benchmark(SMALL_WORDS, strategies=["smart"], games=0)

    with pytest.raises(BenchmarkError):
        run_benchmark(SMALL_WORDS, strategies=[], games=5)


def test_format_table_contains_strategies():
    """Текстовая таблица содержит заголовки и названия стратегий."""
    rows = run_benchmark(SMALL_WORDS, strategies=["smart"], games=2, seed=1)
    table = format_table(rows)
    assert "strategy" in table
    assert "smart" in table


def test_export_csv_positive(tmp_path: Path):
    """CSV-файл создаётся, заголовок и строки совпадают с ожидаемыми."""
    rows = run_benchmark(
        SMALL_WORDS,
        strategies=["random", "smart"],
        games=3,
        seed=1,
    )
    csv_path = tmp_path / "out" / "bench.csv"
    export_csv(rows, csv_path)

    assert csv_path.exists()
    lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
    assert lines[0] == (
        "strategy;games;win_rate;avg_attempts;max_attempts;time_s"
    )
    assert len(lines) == 3
    assert lines[1].startswith("random;3;")
    assert lines[2].startswith("smart;3;")


def test_export_csv_directory_raises(tmp_path: Path):
    """Передача существующей папки вместо файла вызывает ReportError."""
    rows = run_benchmark(SMALL_WORDS, strategies=["smart"], games=2, seed=1)
    with pytest.raises(ReportError):
        export_csv(rows, tmp_path)
