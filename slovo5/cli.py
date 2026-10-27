"""Командный интерфейс. Пока реализована только справка --help."""

import argparse
import sys

from slovo5.exceptions import SlovoError


def build_parser():
    """Создаёт аргументы и подкоманды CLI по техническому заданию."""
    parser = argparse.ArgumentParser(description="Слово5 — Wordle на русском языке")
    commands = parser.add_subparsers(dest="command", required=True)

    prepare = commands.add_parser("prepare", help="Подготовить словарь")
    prepare.add_argument("--raw", required=True)
    prepare.add_argument("--output", required=True)

    play = commands.add_parser("play", help="Играть в Wordle")
    play.add_argument("--words", required=True)
    secret_mode = play.add_mutually_exclusive_group()
    secret_mode.add_argument("--secret")
    secret_mode.add_argument("--seed", type=int)
    secret_mode.add_argument("--daily", action="store_true")
    play.add_argument("--hard", action="store_true")
    play.add_argument("--stats")
    play.add_argument("--no-color", action="store_true")

    assist = commands.add_parser("assist", help="Получить подсказку бота")
    assist.add_argument("--words", required=True)
    assist.add_argument("--strategy", choices=("random", "freq", "smart"), default="smart")
    assist.add_argument("--no-color", action="store_true")

    watch = commands.add_parser("watch", help="Смотреть, как играет бот")
    watch.add_argument("--words", required=True)
    watch_mode = watch.add_mutually_exclusive_group()
    watch_mode.add_argument("--secret")
    watch_mode.add_argument("--seed", type=int)
    watch.add_argument("--strategy", choices=("random", "freq", "smart"), default="smart")
    watch.add_argument("--no-color", action="store_true")

    bench = commands.add_parser("bench", help="Сравнить стратегии бота")
    bench.add_argument("--words", required=True)
    bench.add_argument("--strategies", nargs="+", choices=("random", "freq", "smart"))
    bench.add_argument("--games", type=int, default=100)
    bench.add_argument("--seed", type=int, default=0)
    bench.add_argument("--csv")
    bench.add_argument("--chart")

    stats = commands.add_parser("stats", help="Посмотреть статистику")
    stats.add_argument("--stats", required=True)
    stats.add_argument("--chart")

    return parser


def main(argv=None):
    """Обрабатывает аргументы. Реальную логику команд добавят участники."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        raise SlovoError(
            f"Команда '{args.command}' пока не реализована. "
            "Сейчас работает только --help."
        )
    except SlovoError as err:
        print(f"Ошибка: {err}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nПрервано пользователем", file=sys.stderr)
        return 130
