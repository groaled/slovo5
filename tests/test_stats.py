"""Тесты для модуля статистики игрока (slovo5/stats.py)."""

from pathlib import Path
import pytest

from slovo5.stats import (
    StatsError,
    load_stats,
    record_game,
    save_stats,
    summarize,
)


def test_load_stats_empty(tmp_path: Path):
    """Отсутствующий файл возвращает базовую пустую структуру."""
    path = tmp_path / "nonexistent.json"
    data = load_stats(path)
    assert data == {"version": 1, "games": []}


def test_load_stats_corrupted(tmp_path: Path):
    """Повреждённый JSON вызывает StatsError."""
    path = tmp_path / "broken.json"
    path.write_text("{not a json}", encoding="utf-8")
    with pytest.raises(StatsError):
        load_stats(path)


def test_save_and_record_stats(tmp_path: Path):
    """Запись партии и сохранение в файл корректно работают."""
    path = tmp_path / "stats.json"
    stats = load_stats(path)
    record_game(stats, secret="книга", won=True, attempts=4, hard=False)
    save_stats(stats, path)
    assert path.exists()

    loaded = load_stats(path)
    assert len(loaded["games"]) == 1
    assert loaded["games"][0]["secret"] == "книга"


def test_summarize_metrics():
    """Сводные метрики корректно вычисляют процент побед и серии."""
    stats = {
        "version": 1,
        "games": [
            {"won": True, "attempts": 3},
            {"won": True, "attempts": 4},
            {"won": False, "attempts": 6},
            {"won": True, "attempts": 2},
        ],
    }
    summary = summarize(stats)
    assert summary["played"] == 4
    assert summary["wins"] == 3
    assert summary["win_rate"] == 0.75
    assert summary["max_streak"] == 2
    assert summary["current_streak"] == 1
    assert summary["distribution"]["3"] == 1
    assert summary["distribution"]["X"] == 1


def test_summarize_empty():
    """Пустая статистика не вызывает деления на ноль."""
    summary = summarize({"version": 1, "games": []})
    assert summary["played"] == 0
    assert summary["wins"] == 0
    assert summary["win_rate"] == 0.0
