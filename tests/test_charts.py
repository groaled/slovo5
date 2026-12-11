"""Тесты для модуля построения графиков slovo5.charts."""

from pathlib import Path
import pytest

from slovo5.charts import ReportError, plot_attempts


def test_plot_attempts_creates_png(tmp_path: Path):
    """График сохраняется в непустой PNG-файл для нескольких стратегий."""
    distributions = {
        "random": {1: 0, 2: 1, 3: 2, 4: 3, 5: 2, 6: 1, "X": 1},
        "smart": {"1": 1, "2": 3, "3": 4, "4": 2, "5": 0, "6": 0, "X": 0},
    }
    out_file = tmp_path / "images" / "bench.png"
    plot_attempts(distributions, out_file, title="Сравнение стратегий")

    assert out_file.exists()
    assert out_file.stat().st_size > 0


def test_plot_attempts_empty_raises(tmp_path: Path):
    """Пустой словарь распределений или нулевая сумма дают ReportError."""
    out_file = tmp_path / "empty.png"
    with pytest.raises(ReportError):
        plot_attempts({}, out_file, title="Пустой график")

    with pytest.raises(ReportError):
        plot_attempts(
            {"smart": {"1": 0, "2": 0, "X": 0}},
            out_file,
            title="Нули",
        )


def test_plot_attempts_invalid_path_raises(tmp_path: Path):
    """Попытка сохранить график в папку вместо файла вызывает ReportError."""
    distributions = {"smart": {"3": 5, "4": 5}}
    with pytest.raises(ReportError):
        plot_attempts(distributions, tmp_path, title="Ошибка записи")
