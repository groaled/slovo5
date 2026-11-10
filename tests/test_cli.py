"""Тесты для командного интерфейса CLI (slovo5/cli.py)."""

from pathlib import Path
import pytest

from slovo5.cli import build_parser, main


@pytest.fixture
def words_file(tmp_path: Path) -> Path:
    """Создаёт временный словарь для тестирования команд."""
    path = tmp_path / "words.txt"
    path.write_text("книга\nкабак\nсосна\nбанан\nкулак\n", encoding="utf-8")
    return path


def test_help(capsys: pytest.CaptureFixture[str]):
    """Справка --help выводит список всех 6 подкоманд."""
    with pytest.raises(SystemExit) as err:
        main(["--help"])
    assert err.value.code == 0
    output = capsys.readouterr().out
    for cmd in ("prepare", "play", "assist", "watch", "bench", "stats"):
        assert cmd in output


def test_build_parser_valid():
    """Парсер корректно разбирает допустимые аргументы команды play."""
    parser = build_parser()
    args = parser.parse_args([
        "play",
        "--words",
        "data/words.txt",
        "--daily",
        "--hard",
    ])
    assert args.command == "play"
    assert args.words == Path("data/words.txt")
    assert args.daily is True
    assert args.hard is True


def test_build_parser_mutual_exclusion():
    """Одновременное указание --seed и --daily вызывает ошибку argparse."""
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args([
            "play",
            "--words",
            "data/words.txt",
            "--seed",
            "1",
            "--daily",
        ])


def test_build_parser_unknown_command():
    """Неизвестная подкоманда вызывает SystemExit."""
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["foobar"])


def test_main_watch(words_file: Path):
    """Команда watch с корректным словом завершается с кодом 0."""
    code = main([
        "watch",
        "--words",
        str(words_file),
        "--secret",
        "книга",
        "--no-color",
    ])
    assert code == 0


def test_main_file_not_found(capsys: pytest.CaptureFixture[str]):
    """Несуществующий файл словаря возвращает код 1 и сообщение в stderr."""
    code = main(["play", "--words", "data/nonexistent_file.txt"])
    assert code == 1
    err = capsys.readouterr().err
    assert "Ошибка:" in err


def test_main_keyboard_interrupt(
    words_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    """Прерывание по Ctrl+C возвращает код 130 без трейса."""
    def raise_sigint(*_, **__):
        raise KeyboardInterrupt

    monkeypatch.setattr("slovo5.cli.play_loop", raise_sigint)
    code = main([
        "play",
        "--words",
        str(words_file),
        "--secret",
        "книга",
        "--no-color",
    ])
    assert code == 130
    err = capsys.readouterr().err
    assert "Прервано пользователем" in err


def test_cmd_prepare(tmp_path: Path):
    """Команда prepare очищает сырой список и создаёт целевой словарь."""
    raw = tmp_path / "raw.txt"
    raw.write_text("Ёжики\nКНИГА\nкот\nсосна\n", encoding="utf-8")
    out = tmp_path / "clean.txt"

    code = main(["prepare", "--raw", str(raw), "--output", str(out)])
    assert code == 0
    assert out.exists()
    content = out.read_text(encoding="utf-8")
    assert "ежики" in content
    assert "книга" in content
    assert "сосна" in content
    assert "кот" not in content


def test_cmd_bench(words_file: Path, tmp_path: Path):
    """Команда bench проводит сравнение и сохраняет отчёт."""
    csv_file = tmp_path / "bench.csv"
    code = main([
        "bench",
        "--words",
        str(words_file),
        "--games",
        "2",
        "--strategies",
        "random",
        "--csv",
        str(csv_file),
    ])
    assert code == 0
    assert csv_file.exists()


def test_cmd_stats(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """Команда stats выводит статистику игрока в консоль."""
    stats_file = tmp_path / "stats.json"
    stats_file.write_text(
        '{"version": 1, "games": ['
        '{"secret": "книга", "won": true, "attempts": 3, "hard": false}'
        ']}',
        encoding="utf-8",
    )
    code = main(["stats", "--stats", str(stats_file)])
    assert code == 0
    out = capsys.readouterr().out
    assert "Сыграно партий: 1" in out
    assert "Побед: 1 (100.0%)" in out
