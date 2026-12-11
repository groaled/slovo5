"""Командная строка «Слово5»: разбор аргументов и запуск команд.

Каждая подкоманда argparse связана со своей функцией ``cmd_*``.
Функция ``main`` перехватывает ошибки проекта, печатает понятное
сообщение и возвращает код завершения.
"""

import argparse
import sys
from datetime import date
from pathlib import Path

from . import console, stats
from .benchmark import export_csv, format_table, run_benchmark
from .charts import LABELS, plot_attempts
from .dictionary import (
    daily_secret,
    load_words,
    normalize_word,
    pick_secret,
    prepare_dictionary,
)
from .exceptions import SlovoError
from .game import Game
from .solver import STRATEGIES, Solver

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_INTERRUPTED = 130


def build_parser() -> argparse.ArgumentParser:
    """Создаёт разбор аргументов со всеми подкомандами.

    Returns:
        Готовый ArgumentParser; у каждой подкоманды в ``handler``
        записана функция, которая её выполняет.
    """
    parser = argparse.ArgumentParser(
        prog="slovo5",
        description="Слово5 — Wordle на русском языке и бот-решатель.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    prepare = commands.add_parser(
        "prepare", help="подготовить словарь из списка слов")
    prepare.add_argument("--raw", type=Path, required=True,
                         help="исходный список слов (TXT, UTF-8)")
    prepare.add_argument("--output", type=Path, required=True,
                         help="куда сохранить готовый словарь")
    prepare.set_defaults(handler=cmd_prepare)

    play = commands.add_parser("play", help="сыграть партию")
    _add_words_argument(play)
    _add_secret_arguments(play, with_daily=True)
    play.add_argument("--hard", action="store_true",
                      help="сложный режим: использовать открытые подсказки")
    play.add_argument("--stats", type=Path,
                      help="файл статистики JSON, куда записать партию")
    _add_color_argument(play)
    play.set_defaults(handler=cmd_play)

    assist = commands.add_parser(
        "assist", help="получать советы бота для игры в другом приложении")
    _add_words_argument(assist)
    _add_strategy_argument(assist)
    _add_color_argument(assist)
    assist.set_defaults(handler=cmd_assist)

    watch = commands.add_parser("watch", help="смотреть, как играет бот")
    _add_words_argument(watch)
    _add_secret_arguments(watch, with_daily=False)
    _add_strategy_argument(watch)
    _add_color_argument(watch)
    watch.set_defaults(handler=cmd_watch, daily=False)

    bench = commands.add_parser("bench", help="сравнить стратегии бота")
    _add_words_argument(bench)
    bench.add_argument("--strategies", nargs="+", choices=STRATEGIES,
                       help="какие стратегии сравнить (по умолчанию все)")
    bench.add_argument("--games", type=int, default=100,
                       help="число партий на стратегию (по умолчанию 100)")
    bench.add_argument("--seed", type=int, default=0,
                       help="зерно выбора загаданных слов (по умолчанию 0)")
    bench.add_argument("--csv", type=Path, help="сохранить таблицу в CSV")
    bench.add_argument("--chart", type=Path, help="сохранить график в PNG")
    bench.set_defaults(handler=cmd_bench)

    player = commands.add_parser("stats", help="показать статистику игрока")
    player.add_argument("--stats", type=Path, required=True,
                        help="файл статистики JSON")
    player.add_argument("--chart", type=Path, help="сохранить график в PNG")
    player.set_defaults(handler=cmd_stats)
    return parser


def _add_words_argument(parser: argparse.ArgumentParser) -> None:
    """Добавляет обязательный путь к словарю.

    Args:
        parser: Разбор аргументов подкоманды.
    """
    parser.add_argument("--words", type=Path, required=True,
                        help="словарь: одно слово из пяти букв на строке")


def _add_secret_arguments(parser: argparse.ArgumentParser,
                          with_daily: bool) -> None:
    """Добавляет взаимоисключающие способы выбрать загаданное слово.

    Args:
        parser: Разбор аргументов подкоманды.
        with_daily: Добавить ли вариант «слово дня».
    """
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--secret", help="загаданное слово (для проверки)")
    group.add_argument("--seed", type=int,
                       help="зерно для повторяемого выбора слова")
    if with_daily:
        group.add_argument("--daily", action="store_true",
                           help="слово дня, одно и то же для всех")


def _add_strategy_argument(parser: argparse.ArgumentParser) -> None:
    """Добавляет выбор стратегии бота.

    Args:
        parser: Разбор аргументов подкоманды.
    """
    parser.add_argument("--strategy", choices=STRATEGIES, default="smart",
                        help="стратегия бота (по умолчанию smart)")


def _add_color_argument(parser: argparse.ArgumentParser) -> None:
    """Добавляет флаг режима без цвета.

    Args:
        parser: Разбор аргументов подкоманды.
    """
    parser.add_argument("--no-color", action="store_true",
                        help="без цвета; подсказки видны по знакам "
                             "[К] (К) -К-")


def choose_secret(words: list[str], args: argparse.Namespace) -> str:
    """Выбирает загаданное слово по аргументам --secret, --daily и --seed.

    Без этих аргументов слово выбирается случайно.

    Args:
        words: Слова словаря.
        args: Аргументы командной строки.

    Returns:
        Загаданное слово.

    Raises:
        SlovoError: Если слова из --secret нет в словаре.
        DictionaryError: Если словарь пуст.
    """
    if args.secret is not None:
        secret = normalize_word(args.secret)
        if secret not in words:
            raise SlovoError(f"Слова «{args.secret}» нет в словаре")
        return secret
    if args.daily:
        return daily_secret(words, date.today())
    return pick_secret(words, args.seed)


def cmd_prepare(args: argparse.Namespace) -> None:
    """Готовит словарь: оставляет слова из пяти русских букв без повторов.

    Args:
        args: Аргументы командной строки (raw, output).

    Raises:
        DictionaryError: Если исходный файл нельзя прочитать, в нём нет
            подходящих слов или результат нельзя записать.
    """
    count = prepare_dictionary(args.raw, args.output)
    print(f"Словарь сохранён в {args.output}. Слов: {count}")


def cmd_play(args: argparse.Namespace) -> None:
    """Проводит партию и, если указан --stats, записывает её результат.

    Args:
        args: Аргументы командной строки (words, secret, seed, daily,
            hard, stats, no_color).

    Raises:
        SlovoError: Если словарь, загаданное слово или файл статистики
            некорректны.
    """
    words = load_words(args.words)
    game = Game(choose_secret(words, args), words, hard=args.hard)
    won = console.run_play(game, use_color=not args.no_color)
    if won is None:
        print("Партия прервана, в статистику она не попадёт.")
        return
    attempts = len(game.history)
    if won:
        print(f"Победа! Слово «{game.secret}» отгадано "
              f"{console.from_attempt(attempts)}.")
    else:
        print(f"Поражение. Было загадано слово «{game.secret}».")
    if args.stats is not None:
        record = stats.load_stats(args.stats)
        stats.record_game(record, game.secret, won, attempts, args.hard)
        stats.save_stats(record, args.stats)
        print(f"Результат записан в {args.stats}")


def cmd_assist(args: argparse.Namespace) -> None:
    """Запускает помощника для игры в другом приложении.

    Args:
        args: Аргументы командной строки (words, strategy, no_color).

    Raises:
        SlovoError: Если словарь некорректен.
    """
    solver = Solver(load_words(args.words), args.strategy)
    console.run_assist(solver, use_color=not args.no_color)


def cmd_watch(args: argparse.Namespace) -> None:
    """Показывает, как бот отгадывает загаданное слово.

    Args:
        args: Аргументы командной строки (words, secret, seed, strategy,
            no_color).

    Raises:
        SlovoError: Если словарь или загаданное слово некорректны.
    """
    words = load_words(args.words)
    secret = choose_secret(words, args)
    solver = Solver(words, args.strategy, seed=args.seed)
    moves = console.run_watch(solver, secret, use_color=not args.no_color)
    if moves is not None:
        print(f"Бот ({args.strategy}) отгадал слово «{secret}». "
              f"Ходов: {moves}")


def cmd_bench(args: argparse.Namespace) -> None:
    """Сравнивает стратегии бота и сохраняет отчёты.

    Args:
        args: Аргументы командной строки (words, strategies, games, seed,
            csv, chart).

    Raises:
        SlovoError: Если параметры неверны или отчёт нельзя сохранить.
    """
    words = load_words(args.words)
    strategies = args.strategies or list(STRATEGIES)
    print(f"Стратегии: {', '.join(strategies)}. Партий на стратегию: "
          f"{args.games}. Подождите, это может занять время.", flush=True)
    rows = run_benchmark(words, strategies, args.games, args.seed)
    print(format_table(rows))
    if args.csv is not None:
        export_csv(rows, args.csv)
        print(f"Таблица сохранена в {args.csv}")
    if args.chart is not None:
        distributions = {row["strategy"]: row["distribution"]
                         for row in rows}
        plot_attempts(distributions, args.chart, "Сравнение стратегий бота")
        print(f"График сохранён в {args.chart}")


def format_summary(summary: dict) -> str:
    """Оформляет статистику игрока текстом с гистограммой попыток.

    Args:
        summary: Итоги из ``stats.summarize``: played, wins, win_rate,
            current_streak, max_streak и distribution.

    Returns:
        Многострочный текст для вывода в консоль.
    """
    distribution = {str(key): value
                    for key, value in summary["distribution"].items()}
    lines = [
        f"Сыграно партий: {summary['played']}",
        f"Побед: {summary['wins']} ({summary['win_rate']:.0%})",
        f"Текущая серия побед: {summary['current_streak']}",
        f"Лучшая серия побед: {summary['max_streak']}",
        "Распределение попыток (X — поражение):",
    ]
    for label in LABELS:
        count = distribution.get(label, 0)
        lines.append(f"  {label} | {'#' * count} {count}")
    return "\n".join(lines)


def cmd_stats(args: argparse.Namespace) -> None:
    """Показывает статистику игрока и при необходимости рисует график.

    Args:
        args: Аргументы командной строки (stats, chart).

    Raises:
        SlovoError: Если файл статистики повреждён или график
            нельзя построить.
    """
    record = stats.load_stats(args.stats)
    summary = stats.summarize(record)
    print(format_summary(summary))
    if args.chart is not None:
        plot_attempts({"Игрок": summary["distribution"]}, args.chart,
                      "Статистика игрока")
        print(f"График сохранён в {args.chart}")


def main(argv: list[str] | None = None) -> int:
    """Разбирает аргументы и выполняет команду.

    Ошибки в аргументах argparse обрабатывает сам: печатает подсказку
    и завершает программу с кодом 2.

    Args:
        argv: Аргументы без имени программы; None — взять из sys.argv.

    Returns:
        Код завершения: 0 — успех, 1 — ошибка программы,
        130 — прервано через Ctrl+C.
    """
    args = build_parser().parse_args(argv)
    try:
        args.handler(args)
    except SlovoError as err:
        print(f"Ошибка: {err}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        print("\nПрервано пользователем", file=sys.stderr)
        return EXIT_INTERRUPTED
    return EXIT_OK
