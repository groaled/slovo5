"""Модуль хранения, загрузки и расчёта статистики игрока в формате JSON."""

from datetime import date
import json
from pathlib import Path

from .exceptions import SlovoError
from .rules import MAX_ATTEMPTS


class StatsError(SlovoError):
    """Исключение при ошибках загрузки, сохранения или структуры статистики."""


def load_stats(path: Path) -> dict:
    """Загружает файл статистики игрока из JSON.

    Если файл не существует, возвращает пустую базовую структуру.

    Args:
        path: Путь к файлу статистики.

    Returns:
        Словарь со структурой статистики: {"version": 1, "games": [...]}.

    Raises:
        StatsError: Если файл повреждён или не соответствует формату JSON.
    """
    target = Path(path)
    if not target.exists():
        return {"version": 1, "games": []}
    try:
        with target.open("r", encoding="utf-8") as file:
            data = json.load(file)
            if (
                not isinstance(data, dict)
                or "games" not in data
                or not isinstance(data["games"], list)
            ):
                raise StatsError("Повреждённый формат файла статистики")
            return data
    except (json.JSONDecodeError, OSError) as err:
        raise StatsError(
            f"Не удалось прочитать статистику из {target}: {err}"
        ) from err


def save_stats(stats: dict, path: Path) -> None:
    """Сохраняет словарь со статистикой игрока в JSON-файл.

    Args:
        stats: Словарь со структурой статистики.
        path: Путь к сохраняемому файлу.

    Raises:
        StatsError: Если запись в файл не удалась из-за системной ошибки.
    """
    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as file:
            json.dump(stats, file, ensure_ascii=False, indent=2)
    except OSError as err:
        raise StatsError(
            f"Не удалось сохранить статистику в {target}: {err}"
        ) from err


def record_game(
    stats: dict,
    secret: str,
    won: bool,
    attempts: int,
    hard: bool,
    day: date | None = None,
) -> None:
    """Добавляет результат завершённой партии в историю статистики.

    Args:
        stats: Словарь со статистикой.
        secret: Загаданное слово в партии.
        won: Флаг победы игрока.
        attempts: Количество сделанных попыток.
        hard: Игралась ли партия в сложном режиме.
        day: Дата партии (по умолчанию сегодня).
    """
    record = {
        "date": (day or date.today()).isoformat(),
        "secret": secret,
        "won": won,
        "attempts": attempts,
        "hard": hard,
    }
    stats.setdefault("games", []).append(record)


def summarize(stats: dict) -> dict:
    """Вычисляет сводные показатели игрока по истории партий.

    Считает количество сыгранных партий, процент побед, текущую и
    максимальную серию побед подряд, а также распределение числа попыток.

    Args:
        stats: Словарь статистики, содержащий список 'games'.

    Returns:
        Словарь с вычисленными метриками: played, wins, win_rate,
        current_streak, max_streak, distribution.
    """
    games = stats.get("games", [])
    played = len(games)
    wins = sum(1 for g in games if g.get("won"))
    win_rate = round(wins / played, 4) if played > 0 else 0.0

    current_streak = 0
    max_streak = 0
    for g in games:
        if g.get("won"):
            current_streak += 1
            max_streak = max(max_streak, current_streak)
        else:
            current_streak = 0

    dist: dict[str, int] = {str(i): 0 for i in range(1, MAX_ATTEMPTS + 1)}
    dist["X"] = 0
    for g in games:
        if g.get("won") and 1 <= g.get("attempts", 0) <= MAX_ATTEMPTS:
            dist[str(g["attempts"])] += 1
        else:
            dist["X"] += 1

    return {
        "played": played,
        "wins": wins,
        "win_rate": win_rate,
        "current_streak": current_streak,
        "max_streak": max_streak,
        "distribution": dist,
    }
