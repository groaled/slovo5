import argparse
from pathlib import Path

import pytest

from slovo5 import cli, console, stats
from slovo5.exceptions import SlovoError

WORDS = ["книга", "кабак", "крупа", "сосна", "маска", "банан"]
SUMMARY = {
    "played": 5,
    "wins": 4,
    "win_rate": 0.8,
    "current_streak": 1,
    "max_streak": 3,
    "distribution": {"2": 1, "3": 2, "4": 1, "X": 1},
}


@pytest.fixture
def words_file(tmp_path):
    """Создаёт маленький словарь во временной папке."""
    path = tmp_path / "words.txt"
    path.write_text("\n".join(WORDS) + "\n", encoding="utf-8")
    return path


def make_args(**values):
    """Собирает аргументы для choose_secret без разбора командной строки."""
    args = {"secret": None, "seed": None, "daily": False}
    args.update(values)
    return argparse.Namespace(**args)


def test_parser_play_arguments():
    args = cli.build_parser().parse_args(
        ["play", "--words", "data/words.txt", "--daily", "--hard"])

    assert args.words == Path("data/words.txt")
    assert args.daily and args.hard and not args.no_color
    assert args.handler is cli.cmd_play


def test_parser_rejects_wrong_arguments():
    parser = cli.build_parser()

    with pytest.raises(SystemExit):
        parser.parse_args(["play", "--words", "w.txt", "--seed", "1",
                           "--daily"])
    with pytest.raises(SystemExit):
        parser.parse_args(["assist", "--words", "w.txt",
                           "--strategy", "magic"])
    with pytest.raises(SystemExit):
        parser.parse_args(["fly"])


def test_choose_secret_variants():
    assert cli.choose_secret(WORDS, make_args(secret=" КНИГА ")) == "книга"
    first = cli.choose_secret(WORDS, make_args(seed=7))
    assert cli.choose_secret(WORDS, make_args(seed=7)) == first
    assert cli.choose_secret(WORDS, make_args(daily=True)) in WORDS


def test_choose_secret_unknown_word():
    with pytest.raises(SlovoError):
        cli.choose_secret(WORDS, make_args(secret="ветер"))


def test_prepare_command(tmp_path, capsys):
    raw = tmp_path / "raw.txt"
    raw.write_text("Ёжики\nКНИГА\nкнига\nкот\nhello\n", encoding="utf-8")
    output = tmp_path / "out" / "words.txt"

    code = cli.main(["prepare", "--raw", str(raw), "--output", str(output)])

    assert code == 0
    assert output.read_text(encoding="utf-8").split() == ["ежики", "книга"]
    assert "Слов: 2" in capsys.readouterr().out


def test_prepare_command_missing_file(tmp_path, capsys):
    code = cli.main(["prepare", "--raw", str(tmp_path / "nope.txt"),
                     "--output", str(tmp_path / "words.txt")])

    assert code == 1
    assert "Ошибка" in capsys.readouterr().err


def test_play_command_records_stats(words_file, tmp_path, monkeypatch,
                                    capsys):
    saved = {}

    def fake_run_play(game, use_color):
        game.guess("кабак")
        game.guess("книга")
        return True

    monkeypatch.setattr(console, "run_play", fake_run_play)
    monkeypatch.setattr(stats, "load_stats", lambda path: {"games": []},
                        raising=False)
    monkeypatch.setattr(stats, "record_game",
                        lambda record, *game: record["games"].append(game),
                        raising=False)
    monkeypatch.setattr(stats, "save_stats",
                        lambda record, path: saved.update(record=record,
                                                          path=path),
                        raising=False)
    stats_path = tmp_path / "stats.json"

    code = cli.main(["play", "--words", str(words_file), "--secret", "книга",
                     "--stats", str(stats_path)])

    assert code == 0
    assert saved["record"]["games"] == [("книга", True, 2, False)]
    assert saved["path"] == stats_path
    assert "отгадано со 2-й попытки" in capsys.readouterr().out


def test_play_command_quit_early(words_file, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(console, "run_play",
                        lambda game, use_color: calls.append(use_color))
    monkeypatch.setattr(stats, "save_stats",
                        lambda record, path: calls.append(path),
                        raising=False)

    code = cli.main(["play", "--words", str(words_file), "--no-color",
                     "--stats", "stats.json"])

    assert code == 0
    assert calls == [False]
    assert "прервана" in capsys.readouterr().out


def test_play_command_missing_dictionary(tmp_path, capsys):
    code = cli.main(["play", "--words", str(tmp_path / "nope.txt")])

    assert code == 1
    assert "Ошибка" in capsys.readouterr().err


def test_assist_command(words_file, monkeypatch):
    seen = {}
    monkeypatch.setattr(console, "run_assist",
                        lambda solver, use_color: seen.update(
                            solver=solver, color=use_color))

    code = cli.main(["assist", "--words", str(words_file), "--no-color"])

    assert code == 0
    assert seen["solver"].strategy == "smart"
    assert seen["color"] is False


def test_assist_command_empty_dictionary(tmp_path, capsys):
    empty = tmp_path / "empty.txt"
    empty.write_text("кот\nhello\n", encoding="utf-8")

    assert cli.main(["assist", "--words", str(empty)]) == 1
    assert "Ошибка" in capsys.readouterr().err


def test_watch_command(words_file, monkeypatch, capsys):
    monkeypatch.setattr(console, "run_watch",
                        lambda solver, secret, use_color: 3)

    code = cli.main(["watch", "--words", str(words_file), "--secret",
                     "книга", "--strategy", "freq"])

    assert code == 0
    assert "Бот (freq) отгадал слово «книга». Ходов: 3" in (
        capsys.readouterr().out)


def test_watch_command_unknown_secret(words_file, capsys):
    code = cli.main(["watch", "--words", str(words_file), "--secret",
                     "ветер"])

    assert code == 1
    assert "нет в словаре" in capsys.readouterr().err


def test_bench_command(words_file, tmp_path, capsys):
    csv_path = tmp_path / "reports" / "bench.csv"
    chart_path = tmp_path / "images" / "bench.png"

    code = cli.main(["bench", "--words", str(words_file), "--strategies",
                     "freq", "random", "--games", "4", "--csv", str(csv_path),
                     "--chart", str(chart_path)])

    assert code == 0
    assert csv_path.read_text(encoding="utf-8").startswith("strategy;games")
    assert chart_path.stat().st_size > 0
    assert "freq" in capsys.readouterr().out


def test_bench_command_bad_games(words_file, capsys):
    code = cli.main(["bench", "--words", str(words_file), "--games", "0"])

    assert code == 1
    assert "Ошибка" in capsys.readouterr().err


def test_stats_command(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(stats, "load_stats", lambda path: {"games": []},
                        raising=False)
    monkeypatch.setattr(stats, "summarize", lambda record: SUMMARY,
                        raising=False)
    chart = tmp_path / "stats.png"

    code = cli.main(["stats", "--stats", str(tmp_path / "stats.json"),
                     "--chart", str(chart)])

    out = capsys.readouterr().out
    assert code == 0
    assert "Сыграно партий: 5" in out
    assert "Побед: 4 (80%)" in out
    assert chart.exists()


def test_stats_command_broken_file(tmp_path, monkeypatch, capsys):
    def broken(path):
        raise SlovoError("файл статистики повреждён")

    monkeypatch.setattr(stats, "load_stats", broken, raising=False)

    code = cli.main(["stats", "--stats", str(tmp_path / "stats.json")])

    assert code == 1
    assert "повреждён" in capsys.readouterr().err


def test_format_summary():
    text = cli.format_summary(SUMMARY)

    assert "  3 | ## 2" in text
    assert "  X | # 1" in text


def test_format_summary_no_games():
    empty = {"played": 0, "wins": 0, "win_rate": 0.0, "current_streak": 0,
             "max_streak": 0, "distribution": {}}

    text = cli.format_summary(empty)

    assert "Побед: 0 (0%)" in text
    assert "  1 |  0" in text


def test_main_ctrl_c(words_file, monkeypatch, capsys):
    def interrupt(game, use_color):
        raise KeyboardInterrupt

    monkeypatch.setattr(console, "run_play", interrupt)

    assert cli.main(["play", "--words", str(words_file)]) == 130
    assert "Прервано" in capsys.readouterr().err
