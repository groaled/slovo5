"""Хранение и расчёт статистики игрока в формате JSON."""

from collections import Counter
from datetime import date
import json
from pathlib import Path

from .exceptions import SlovoError

STATS_VERSION = 1


class StatsError(SlovoError):
    """Исключение при повреждении или ошибке записи файла статистики."""


def _empty_stats() -> dict:
    """Возвращает структуру пустой статистики.

    Returns:
        Словарь с версией формата и пустым списком партий.
    """
    return {"version": STATS_VERSION, "games": []}


def _validate_stats(data: object) -> list[dict]:
    """Проверяет структуру словаря статистики и возвращает список партий.

    Args:
        data: Загруженные или переданные данные статистики.

    Returns:
        Список словарей с записями о партиях.

    Raises:
        StatsError: Если структура данных не соответствует формату.
    """
    if not isinstance(data, dict) or not isinstance(data.get("games"), list):
        raise StatsError("Некорректная структура файла статистики")
    games = data["games"]
    for game in games:
        if (
            not isinstance(game, dict)
            or "won" not in game
            or "attempts" not in game
        ):
            raise StatsError("Повреждена запись о партии в файле статистики")
    return games


def load_stats(path: Path) -> dict:
    """Загружает статистику игрока из JSON-файла.

    Если файл ещё не существует, возвращает пустую статистику.

    Args:
        path: Путь к JSON-файлу статистики.

    Returns:
        Словарь статистики вида ``{"version": 1, "games": [...]}``.

    Raises:
        StatsError: Если файл повреждён, имеет неверную структуру
            или его нельзя прочитать.
    """
    target = Path(path)
    try:
        with target.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        return _empty_stats()
    except (OSError, UnicodeError, json.JSONDecodeError) as err:
        raise StatsError(
            f"Не удалось прочитать файл статистики {target}"
        ) from err
    _validate_stats(data)
    return data


def save_stats(stats: dict, path: Path) -> None:
    """Сохраняет статистику игрока в JSON-файл.

    При необходимости создаёт родительские папки.

    Args:
        stats: Словарь статистики игрока.
        path: Путь для сохранения JSON-файла.

    Raises:
        StatsError: Если данные некорректны или файл нельзя записать.
    """
    _validate_stats(stats)
    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as file:
            json.dump(stats, file, ensure_ascii=False, indent=2)
    except (OSError, TypeError) as err:
        raise StatsError(
            f"Не удалось сохранить статистику в файл {target}"
        ) from err


def record_game(
    stats: dict,
    secret: str,
    won: bool,
    attempts: int,
    hard: bool,
    day: date | None = None,
) -> None:
    """Добавляет результат сыгранной партии в статистику.

    Args:
        stats: Словарь статистики игрока (изменяется на месте).
        secret: Загаданное слово партии.
        won: True, если слово отгадано, иначе False.
        attempts: Число сделанных попыток.
        hard: Использовался ли сложный режим.
        day: Дата партии; если не задана, берётся текущая дата.

    Raises:
        StatsError: Если структура словаря статистики некорректна.
    """
    games = _validate_stats(stats)
    stats.setdefault("version", STATS_VERSION)
    game_day = day if day is not None else date.today()
    games.append(
        {
            "date": game_day.isoformat(),
            "secret": secret,
            "won": bool(won),
            "attempts": int(attempts),
            "hard": bool(hard),
        }
    )


def summarize(stats: dict) -> dict:
    """Вычисляет итоговые показатели по списку сыгранных партий.

    Args:
        stats: Словарь статистики игрока.

    Returns:
        Словарь с ключами ``played`` (сыграно), ``wins`` (побед),
        ``win_rate`` (доля побед от 0.0 до 1.0), ``current_streak``
        (текущая серия побед), ``max_streak`` (лучшая серия побед)
        и ``distribution`` (распределение попыток, ``"X"`` — поражения).

    Raises:
        StatsError: Если структура статистики повреждена.
    """
    games = _validate_stats(stats)
    played = len(games)
    wins = 0
    streak = 0
    max_streak = 0
    distribution: Counter[str] = Counter()
    for game in games:
        if game["won"]:
            wins += 1
            streak += 1
            if streak > max_streak:
                max_streak = streak
            distribution[str(game["attempts"])] += 1
        else:
            streak = 0
            distribution["X"] += 1
    win_rate = wins / played if played else 0.0
    return {
        "played": played,
        "wins": wins,
        "win_rate": win_rate,
        "current_streak": streak,
        "max_streak": max_streak,
        "distribution": dict(distribution),
    }
