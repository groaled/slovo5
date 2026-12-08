from datetime import date
from pathlib import Path
import pytest
from slovo5.stats import (
    StatsError,
    load_stats,
    record_game,
    save_stats,
    summarize,
)


def test_load_stats_missing_file_returns_empty(tmp_path: Path):
    """Если файла нет, возвращается пустая статистика."""
    data = load_stats(tmp_path / "missing.json")
    assert data == {"version": 1, "games": []}


def test_load_stats_broken_json_raises(tmp_path: Path):
    """Битый JSON и неверная структура вызывают StatsError."""
    broken = tmp_path / "broken.json"
    broken.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(StatsError):
        load_stats(broken)
    bad_type = tmp_path / "bad_type.json"
    bad_type.write_text('{"version": 1, "games": 5}', encoding="utf-8")
    with pytest.raises(StatsError):
        load_stats(bad_type)


def test_record_save_and_load_roundtrip(tmp_path: Path):
    """Записанная и сохранённая партия корректно читается обратно."""
    path = tmp_path / "sub" / "stats.json"
    data = load_stats(path)
    record_game(
        data,
        secret="книга",
        won=True,
        attempts=3,
        hard=True,
        day=date(2026, 10, 23),
    )
    save_stats(data, path)
    loaded = load_stats(path)
    assert loaded["games"] == [
        {
            "date": "2026-10-23",
            "secret": "книга",
            "won": True,
            "attempts": 3,
            "hard": True,
        }
    ]


def test_save_stats_directory_raises(tmp_path: Path):
    """Попытка сохранить статистику в папку вместо файла даёт StatsError."""
    with pytest.raises(StatsError):
        save_stats({"version": 1, "games": []}, tmp_path)


def test_summarize_streaks_and_distribution():
    """Победы, серии и распределение считаются за один проход."""
    data = {"version": 1, "games": []}
    results = [
        ("книга", True, 2),
        ("сосна", True, 3),
        ("маска", True, 3),
        ("банан", False, 6),
        ("кабак", True, 4),
    ]
    for secret, won, attempts in results:
        record_game(data, secret, won, attempts, hard=False)
    summary = summarize(data)
    assert summary["played"] == 5
    assert summary["wins"] == 4
    assert summary["win_rate"] == pytest.approx(0.8)
    assert summary["max_streak"] == 3
    assert summary["current_streak"] == 1
    assert summary["distribution"] == {"2": 1, "3": 2, "4": 1, "X": 1}


def test_summarize_empty_no_zero_division():
    """Пустая статистика возвращает нули без ZeroDivisionError."""
    summary = summarize({"version": 1, "games": []})
    assert summary == {
        "played": 0,
        "wins": 0,
        "win_rate": 0.0,
        "current_streak": 0,
        "max_streak": 0,
        "distribution": {},
    }
