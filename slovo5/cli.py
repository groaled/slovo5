"""Командный интерфейс утилиты «Слово5»."""

import argparse
from datetime import date
from pathlib import Path
import sys

import colorama

from .console import assist_loop, play_loop, watch_loop
from .dictionary import (
    daily_secret,
    load_words,
    normalize_word,
    pick_secret,
    prepare_dictionary,
)
from .exceptions import SlovoError
from .rules import MAX_ATTEMPTS, InvalidGuessError

try:
    from .game import Game
except (ImportError, AttributeError):
    from .stubs import Game

try:
    from .stats import load_stats, record_game, save_stats, summarize
except (ImportError, AttributeError):
    from .stubs import load_stats, record_game, save_stats, summarize

try:
    from .solver import STRATEGIES, Solver
except (ImportError, AttributeError):
    from .stubs import STRATEGIES, Solver

try:
    from .benchmark import export_csv, format_table, run_benchmark
except (ImportError, AttributeError):
    from .stubs import export_csv, format_table, run_benchmark

try:
    from .charts import plot_attempts
except (ImportError, AttributeError):
    from .stubs import plot_attempts


def _choose_secret(
    words: list[str],
    secret: str | None = None,
    seed: int | None = None,
    daily: bool = False,
) -> str:
    """Выбирает загаданное слово по заданным аргументам.

    Args:
        words: Список доступных слов словаря.
        secret: Загаданное слово, переданное явно.
        seed: Зерно генератора случайных чисел.
        daily: Флаг режима слова дня.

    Returns:
        Выбранное нормализованное слово из 5 букв.

    Raises:
        InvalidGuessError: Если переданного слова нет в словаре.
    """
    if secret is not None:
        normalized = normalize_word(secret)
        if normalized not in words:
            raise InvalidGuessError(
                f"Секретного слова '{secret}' нет в словаре"
            )
        return normalized
    if daily:
        return daily_secret(words, date.today())
    if seed is not None:
        return pick_secret(words, seed=seed)
    return pick_secret(words)


def cmd_prepare(args: argparse.Namespace) -> int:
    """Обработчик подкоманды prepare."""
    count = prepare_dictionary(args.raw, args.output)
    print(
        f"Словарь успешно подготовлен: {count} слов сохранено в {args.output}"
    )
    return 0


def cmd_play(args: argparse.Namespace) -> int:
    """Обработчик подкоманды play."""
    words = load_words(args.words)
    secret = _choose_secret(
        words,
        secret=args.secret,
        seed=args.seed,
        daily=args.daily,
    )
    game = Game(secret, words, hard=args.hard)
    won = play_loop(game, use_color=not args.no_color)
    if args.stats:
        stats_data = load_stats(args.stats)
        record_game(
            stats_data,
            secret=secret,
            won=won,
            attempts=len(game.history),
            hard=args.hard,
            day=date.today(),
        )
        save_stats(stats_data, args.stats)
    return 0


def cmd_assist(args: argparse.Namespace) -> int:
    """Обработчик подкоманды assist."""
    words = load_words(args.words)
    solver = Solver(words, strategy=args.strategy)
    assist_loop(solver, use_color=not args.no_color)
    return 0


def cmd_watch(args: argparse.Namespace) -> int:
    """Обработчик подкоманды watch."""
    words = load_words(args.words)
    secret = _choose_secret(words, secret=args.secret, seed=args.seed)
    solver = Solver(words, strategy=args.strategy, seed=args.seed)
    watch_loop(solver, secret=secret, use_color=not args.no_color)
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    """Обработчик подкоманды bench."""
    words = load_words(args.words)
    strategies = args.strategies or list(STRATEGIES)
    rows = run_benchmark(
        words=words,
        strategies=strategies,
        games=args.games,
        seed=args.seed,
    )
    table = format_table(rows)
    print(table)
    if args.csv:
        export_csv(rows, args.csv)
        print(f"Отчёт сохранён в CSV: {args.csv}")
    if args.chart:
        dist_map = {row["strategy"]: row["distribution"] for row in rows}
        plot_attempts(dist_map, args.chart, title="Бенчмарк стратегий бота")
        print(f"График сохранён в PNG: {args.chart}")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    """Обработчик подкоманды stats."""
    stats_data = load_stats(args.stats)
    summary = summarize(stats_data)
    print(f"Сыграно партий: {summary['played']}")
    print(f"Побед: {summary['wins']} ({summary['win_rate'] * 100:.1f}%)")
    print(f"Текущая серия: {summary['current_streak']}")
    print(f"Лучшая серия: {summary['max_streak']}")
    print("Распределение попыток:")
    for k in [str(i) for i in range(1, MAX_ATTEMPTS + 1)] + ["X"]:
        print(f"  {k}: {summary['distribution'].get(k, 0)}")
    if args.chart:
        plot_attempts(
            {"Игрок": summary["distribution"]},
            args.chart,
            title="Распределение попыток игрока",
        )
        print(f"График сохранён в PNG: {args.chart}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Создаёт парсер аргументов командной строки."""
    parser = argparse.ArgumentParser(
        prog="slovo5",
        description="Слово5 — Wordle на русском языке и бот-решатель",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    prepare = commands.add_parser("prepare", help="Подготовить словарь")
    prepare.add_argument(
        "--raw",
        type=Path,
        required=True,
        help="Путь к исходному списку слов",
    )
    prepare.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Путь для сохранения чистого словаря",
    )
    prepare.set_defaults(handler=cmd_prepare)

    play = commands.add_parser("play", help="Играть в Wordle")
    play.add_argument(
        "--words",
        type=Path,
        required=True,
        help="Путь к словарю игры",
    )
    secret_mode = play.add_mutually_exclusive_group()
    secret_mode.add_argument("--secret", help="Загаданное слово явно")
    secret_mode.add_argument(
        "--seed",
        type=int,
        help="Зерно случайного выбора слова",
    )
    secret_mode.add_argument(
        "--daily",
        action="store_true",
        help="Режим слова дня",
    )
    play.add_argument(
        "--hard",
        action="store_true",
        help="Сложный режим (обязательно использовать подсказки)",
    )
    play.add_argument(
        "--stats",
        type=Path,
        help="Путь к файлу статистики JSON",
    )
    play.add_argument(
        "--no-color",
        action="store_true",
        help="Отключить цветной вывод",
    )
    play.set_defaults(handler=cmd_play)

    assist = commands.add_parser("assist", help="Получить подсказку бота")
    assist.add_argument(
        "--words",
        type=Path,
        required=True,
        help="Путь к словарю",
    )
    assist.add_argument(
        "--strategy",
        choices=STRATEGIES,
        default="smart",
        help="Стратегия выбора слова (по умолчанию: smart)",
    )
    assist.add_argument(
        "--no-color",
        action="store_true",
        help="Отключить цветной вывод",
    )
    assist.set_defaults(handler=cmd_assist)

    watch = commands.add_parser("watch", help="Смотреть, как играет бот")
    watch.add_argument(
        "--words",
        type=Path,
        required=True,
        help="Путь к словарю",
    )
    watch_mode = watch.add_mutually_exclusive_group()
    watch_mode.add_argument("--secret", help="Загаданное слово явно")
    watch_mode.add_argument(
        "--seed",
        type=int,
        help="Зерно случайного выбора слова",
    )
    watch.add_argument(
        "--strategy",
        choices=STRATEGIES,
        default="smart",
        help="Стратегия выбора слова (по умолчанию: smart)",
    )
    watch.add_argument(
        "--no-color",
        action="store_true",
        help="Отключить цветной вывод",
    )
    watch.set_defaults(handler=cmd_watch)

    bench = commands.add_parser("bench", help="Сравнить стратегии бота")
    bench.add_argument(
        "--words",
        type=Path,
        required=True,
        help="Путь к словарю",
    )
    bench.add_argument(
        "--strategies",
        nargs="+",
        choices=STRATEGIES,
        help="Стратегии для сравнения",
    )
    bench.add_argument(
        "--games",
        type=int,
        default=100,
        help="Количество партий (по умолчанию: 100)",
    )
    bench.add_argument(
        "--seed",
        type=int,
        default=0,
        help="Зерно случайных чисел (по умолчанию: 0)",
    )
    bench.add_argument(
        "--csv",
        type=Path,
        help="Путь для экспорта отчёта в CSV",
    )
    bench.add_argument(
        "--chart",
        type=Path,
        help="Путь для сохранения диаграммы PNG",
    )
    bench.set_defaults(handler=cmd_bench)

    stats = commands.add_parser("stats", help="Посмотреть статистику")
    stats.add_argument(
        "--stats",
        type=Path,
        required=True,
        help="Путь к файлу статистики JSON",
    )
    stats.add_argument(
        "--chart",
        type=Path,
        help="Путь для сохранения диаграммы PNG",
    )
    stats.set_defaults(handler=cmd_stats)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Точка входа CLI: разбор аргументов и выполнение команд."""
    colorama.just_fix_windows_console()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        res = args.handler(args)
        return 0 if res is None else int(res)
    except SlovoError as err:
        print(f"Ошибка: {err}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nПрервано пользователем", file=sys.stderr)
        return 130
