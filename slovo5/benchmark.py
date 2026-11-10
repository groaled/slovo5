"""Модуль бенчмарка: сравнение стратегий бота и экспорт отчёта в CSV."""

from collections import Counter
import csv
from pathlib import Path
import random
import time

from .exceptions import SlovoError
from .rules import MAX_ATTEMPTS, is_solved, score_guess
from .solver import STRATEGIES, Solver, UnknownStrategyError

CSV_FIELDS = (
    "strategy",
    "games",
    "win_rate",
    "avg_attempts",
    "max_attempts",
    "time_s",
)


class BenchmarkError(SlovoError):
    """Исключение при некорректных параметрах запуска бенчмарка."""


class ReportError(SlovoError):
    """Исключение при ошибке сохранения отчёта или построения графика."""


def play_bot(
    secret: str,
    words: list[str],
    strategy: str,
    seed: int | None = None,
) -> list[str]:
    """Проводит одну партию бота против известного загаданного слова.

    Args:
        secret: Загаданное слово из 5 букв.
        words: Список слов словаря.
        strategy: Стратегия выбора слов ('random', 'freq', 'smart').
        seed: Зерно генератора случайных чисел.

    Returns:
        Список сделанных ботом ходов (слов) до отгадывания включительно.

    Raises:
        NoCandidatesError: Если загаданного слова нет в словаре бота.
        UnknownStrategyError: Если передана неизвестная стратегия.
    """
    solver = Solver(words, strategy=strategy, seed=seed)
    moves: list[str] = []
    while True:
        guess = solver.suggest()
        moves.append(guess)
        pattern = score_guess(guess, secret)
        if is_solved(pattern):
            return moves
        solver.update(guess, pattern)


def run_benchmark(
    words: list[str],
    strategies: list[str],
    games: int,
    seed: int = 0,
) -> list[dict]:
    """Запускает серию игр для сравнения стратегий на одних и тех же словах.

    Args:
        words: Словарь доступных слов.
        strategies: Список названий стратегий для сравнения.
        games: Количество партий для каждой стратегии.
        seed: Зерно генератора случайных чисел для выборки слов.

    Returns:
        Список словарей с метриками и распределением попыток каждой стратегии.

    Raises:
        BenchmarkError: Если параметры бенчмарка некорректны.
        UnknownStrategyError: Если среди стратегий есть неизвестная.
    """
    if games < 1:
        raise BenchmarkError("Число партий должно быть не меньше 1")
    if not strategies:
        raise BenchmarkError("Список стратегий не может быть пустым")
    if not words:
        raise BenchmarkError("Словарь пуст")
    for strategy in strategies:
        if strategy not in STRATEGIES:
            raise UnknownStrategyError(f"Неизвестная стратегия: {strategy}")

    rng = random.Random(seed)
    if games <= len(words):
        secrets = rng.sample(words, games)
    else:
        secrets = [rng.choice(words) for _ in range(games)]

    results: list[dict] = []
    for strategy in strategies:
        dist: dict[str, int] = {
            str(i): 0 for i in range(1, MAX_ATTEMPTS + 1)
        }
        dist["X"] = 0
        win_attempts: list[int] = []
        all_attempts: list[int] = []

        start = time.perf_counter()
        for idx, secret in enumerate(secrets):
            moves = play_bot(
                secret,
                words,
                strategy=strategy,
                seed=seed + idx,
            )
            attempts = len(moves)
            all_attempts.append(attempts)
            if attempts <= MAX_ATTEMPTS:
                dist[str(attempts)] += 1
                win_attempts.append(attempts)
            else:
                dist["X"] += 1
        elapsed = time.perf_counter() - start

        wins = len(win_attempts)
        win_rate = round(wins / games, 4)
        avg_attempts = (
            round(sum(win_attempts) / wins, 2) if wins > 0 else 0.0
        )
        max_attempts = max(all_attempts) if all_attempts else 0

        results.append({
            "strategy": strategy,
            "games": games,
            "win_rate": win_rate,
            "avg_attempts": avg_attempts,
            "max_attempts": max_attempts,
            "time_s": round(elapsed, 4),
            "distribution": dict(Counter(dist)),
        })

    return results


def format_table(rows: list[dict]) -> str:
    """Форматирует результаты бенчмарка в виде текстовой таблицы.

    Args:
        rows: Список словарей с результатами из run_benchmark.

    Returns:
        Строка с таблицей результатов для вывода в консоль.
    """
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
    """Сохраняет результаты бенчмарка в CSV-файл с разделителем ';'.

    Args:
        rows: Список словарей с результатами бенчмарка.
        path: Путь к создаваемому CSV-файлу.

    Raises:
        ReportError: Если не удалось записать файл.
    """
    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=CSV_FIELDS,
                delimiter=";",
                extrasaction="ignore",
            )
            writer.writeheader()
            writer.writerows(rows)
    except OSError as err:
        raise ReportError(f"Ошибка записи CSV в файл {target}") from err
