"""Модуль построения графиков распределения попыток на matplotlib."""

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt

from .exceptions import SlovoError
from .rules import MAX_ATTEMPTS

matplotlib.use("Agg")

LABELS = tuple(str(i) for i in range(1, MAX_ATTEMPTS + 1)) + ("X",)


class ReportError(SlovoError):
    """Исключение при ошибке построения или сохранения графика."""


def _prepare_shares(
    distributions: dict[str, dict],
) -> dict[str, list[float]]:
    """Проверяет входные распределения и переводит числа партий в доли.

    Args:
        distributions: Словарь вида {имя_серии: {попытка: количество}}.

    Returns:
        Словарь вида {имя_серии: список_долей_по_LABELS}.

    Raises:
        ReportError: Если данные пусты или сумма партий не положительна.
    """
    if not distributions:
        raise ReportError("Нет данных для построения графика")

    prepared: dict[str, list[float]] = {}
    for name, dist in distributions.items():
        if not dist:
            raise ReportError(f"Пустое распределение для '{name}'")
        normalized = {str(key): int(val) for key, val in dist.items()}
        total = sum(normalized.values())
        if total <= 0:
            raise ReportError(f"Нет сыгранных партий для '{name}'")
        prepared[name] = [
            normalized.get(label, 0) / total for label in LABELS
        ]
    return prepared


def plot_attempts(
    distributions: dict[str, dict],
    output: Path,
    title: str,
) -> None:
    """Строит столбчатую диаграмму распределения попыток и сохраняет в PNG.

    Args:
        distributions: Словарь распределений попыток по стратегиям или играм.
        output: Путь для сохранения итогового PNG-файла.
        title: Заголовок диаграммы.

    Raises:
        ReportError: Если входные данные пусты или файл нельзя записать.
    """
    shares_map = _prepare_shares(distributions)
    target = Path(output)
    if target.is_dir():
        raise ReportError(f"Путь '{target}' является директорией")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    try:
        count = len(shares_map)
        width = 0.8 / count
        base_positions = list(range(len(LABELS)))

        for idx, (name, shares) in enumerate(shares_map.items()):
            offset = (idx - (count - 1) / 2) * width
            positions = [pos + offset for pos in base_positions]
            ax.bar(positions, shares, width=width, label=name)

        ax.set_xticks(base_positions)
        ax.set_xticklabels(LABELS)
        ax.set_ylim(0.0, 1.05)
        ax.set_xlabel("Число попыток (X — не отгадано)")
        ax.set_ylabel("Доля партий")
        ax.set_title(title)
        ax.legend()
        ax.grid(axis="y", linestyle="--", alpha=0.5)
        fig.tight_layout()

        target.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(target, dpi=120)
    except (OSError, ValueError) as err:
        raise ReportError(
            f"Не удалось сохранить график в файл {target}"
        ) from err
    finally:
        plt.close(fig)
