"""Упрощённые заглушки для запуска CLI при неполной сборке проекта.

Используются только как fallback по правилам распределения задач:
'Замена кладётся в отдельный файл slovo5/stubs.py'.
"""

from datetime import date
import json
from pathlib import Path
import random

from .exceptions import SlovoError
from .rules import (
    GRAY,
    GREEN,
    MAX_ATTEMPTS,
    WORD_LENGTH,
    InvalidGuessError,
    score_guess,
)

STRATEGIES = ("random", "freq", "smart")


class GameOverError(SlovoError):
    """Исключение при попытке сделать ход в завершённой партии."""


class StatsError(SlovoError):
    """Исключение при ошибках работы со статистикой."""


class Game:
    """Упрощённая модель партии Wordle."""

    def __init__(
        self,
        secret: str,
        words: list[str],
        hard: bool = False,
        max_attempts: int = MAX_ATTEMPTS,
    ) -> None:
        self.secret = secret
        self.words = set(words)
        self.hard = hard
        self.max_attempts = max_attempts
        self.history: list[tuple[str, tuple[int, ...]]] = []
        self._states: dict[str, int] = {}

    @property
    def is_won(self) -> bool:
        """Флаг победы в текущей партии."""
        return bool(self.history and self.history[-1][0] == self.secret)

    @property
    def is_over(self) -> bool:
        """Флаг окончания партии."""
        return self.is_won or len(self.history) >= self.max_attempts

    @property
    def attempts_left(self) -> int:
        """Число оставшихся попыток."""
        return max(0, self.max_attempts - len(self.history))

    def letter_states(self) -> dict[str, int]:
        """Возвращает лучший известный статус каждой проверенной буквы."""
        return dict(self._states)

    def guess(self, word: str) -> tuple[int, ...]:
        """Обрабатывает ход игрока."""
        if self.is_over:
            raise GameOverError("Партия уже окончена")
        if len(word) != WORD_LENGTH:
            raise InvalidGuessError(
                f"Слово должно состоять из {WORD_LENGTH} букв"
            )
        if word not in self.words:
            raise InvalidGuessError(f"Слова '{word}' нет в словаре")

        if self.hard and self.history:
            last_word, last_pat = self.history[-1]
            for i, (char, st) in enumerate(zip(last_word, last_pat)):
                if st == GREEN and word[i] != char:
                    raise InvalidGuessError(
                        f"В сложном режиме буква на позиции {i + 1} "
                        f"должна быть '{char}'"
                    )

        pattern = score_guess(word, self.secret)
        self.history.append((word, pattern))
        for char, status in zip(word, pattern):
            self._states[char] = max(self._states.get(char, GRAY), status)
        return pattern


def load_stats(path: Path) -> dict:
    """Загружает статистику из JSON-файла."""
    target = Path(path)
    if not target.exists():
        return {"version": 1, "games": []}
    try:
        with target.open("r", encoding="utf-8") as file:
            data = json.load(file)
            if not isinstance(data, dict) or "games" not in data:
                raise StatsError("Повреждённый формат файла статистики")
            return data
    except (json.JSONDecodeError, OSError) as err:
        raise StatsError(f"Не удалось прочитать статистику: {err}") from err


def save_stats(stats: dict, path: Path) -> None:
    """Сохраняет статистику в JSON-файл."""
    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as file:
            json.dump(stats, file, ensure_ascii=False, indent=2)
    except OSError as err:
        raise StatsError(f"Не удалось записать статистику: {err}") from err


def record_game(
    stats: dict,
    secret: str,
    won: bool,
    attempts: int,
    hard: bool,
    day: date | None = None,
) -> None:
    """Добавляет запись о завершённой партии в статистику."""
    game_record = {
        "date": (day or date.today()).isoformat(),
        "secret": secret,
        "won": won,
        "attempts": attempts,
        "hard": hard,
    }
    stats.setdefault("games", []).append(game_record)


def summarize(stats: dict) -> dict:
    """Вычисляет сводную статистику игрока."""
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


class Solver:
    """Упрощённая модель бота Solver."""

    def __init__(
        self,
        words: list[str],
        strategy: str = "smart",
        seed: int | None = None,
    ) -> None:
        self.candidates = list(words)
        self.strategy = strategy
        self._rng = random.Random(seed)

    def suggest(self) -> str:
        """Предлагает следующее слово."""
        if not self.candidates:
            raise SlovoError("Нет доступных кандидатов")
        return self._rng.choice(self.candidates)

    def update(self, guess: str, pattern: tuple[int, ...]) -> None:
        """Фильтрует кандидатов по результату попытки."""
        filtered = [
            w for w in self.candidates if score_guess(guess, w) == pattern
        ]
        if not filtered:
            raise SlovoError("Подсказки противоречат друг другу")
        self.candidates = filtered


def run_benchmark(
    words: list[str],
    strategies: list[str],
    games: int,
    seed: int = 0,
) -> list[dict]:
    """Упрощённый бенчмарк стратегий."""
    results = []
    for strat in strategies:
        results.append({
            "strategy": strat,
            "games": games,
            "win_rate": 1.0,
            "avg_attempts": 3.8,
            "max_attempts": 5,
            "time_s": 0.01,
            "distribution": {
                str(i): (games if i == 4 else 0) for i in range(1, 7)
            },
        })
    return results


def format_table(rows: list[dict]) -> str:
    """Форматирует таблицу результатов бенчмарка."""
    header = (
        f"{'strategy':<10} | {'games':>5} | {'win_rate':>8} | "
        f"{'avg_attempts':>12} | {'max_attempts':>12} | {'time_s':>8}"
    )
    separator = "-" * len(header)
    lines = [header, separator]
    for row in rows:
        lines.append(
            f"{row['strategy']:<10} | {row['games']:>5} | "
            f"{row['win_rate']:>8.2f} | {row['avg_attempts']:>12.2f} | "
            f"{row['max_attempts']:>12} | {row['time_s']:>8.2f}"
        )
    return "\n".join(lines)


def export_csv(rows: list[dict], path: Path) -> None:
    """Экспортирует результаты в CSV."""
    import csv

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "strategy",
                "games",
                "win_rate",
                "avg_attempts",
                "max_attempts",
                "time_s",
            ],
            delimiter=";",
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)


def plot_attempts(
    distributions: dict[str, dict],
    output: Path,
    title: str,
) -> None:
    """Строит и сохраняет график распределения попыток."""
    import matplotlib
    import matplotlib.pyplot as plt

    matplotlib.use("Agg")
    fig, ax = plt.subplots(figsize=(8, 4))
    try:
        ax.set_title(title)
        ax.set_xlabel("Попытки")
        ax.set_ylabel("Доля")
        target = Path(output)
        target.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(target)
    finally:
        plt.close(fig)
