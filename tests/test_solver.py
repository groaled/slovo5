"""Тесты для модуля бота-решателя slovo5.solver."""

import pytest

from slovo5.solver import (
    NoCandidatesError,
    Solver,
    UnknownStrategyError,
    expected_remaining,
    filter_candidates,
    frequency_score,
    letter_frequencies,
)

SMALL_WORDS = [
    "книга",
    "кабак",
    "кабан",
    "кошка",
    "сосна",
    "маска",
    "палка",
    "банан",
]


def test_filter_candidates_positive():
    """После 'кабак' с подсказкой (2, 1, 0, 0, 0) остаётся 'книга'."""
    result = filter_candidates(SMALL_WORDS, "кабак", (2, 1, 0, 0, 0))
    assert "книга" in result
    assert "сосна" not in result


def test_filter_candidates_negative_empty():
    """Невозможная для словаря подсказка возвращает пустой список."""
    result = filter_candidates(SMALL_WORDS, "книга", (0, 0, 0, 0, 0))
    assert result == []


def test_solver_init_unknown_strategy():
    """Неизвестная стратегия вызывает UnknownStrategyError."""
    with pytest.raises(UnknownStrategyError):
        Solver(SMALL_WORDS, strategy="magic")


def test_solver_suggest_positive():
    """Совет входит в число кандидатов; единственный\
 возвращается сам."""
    for strategy in ("random", "freq", "smart"):
        solver = Solver(SMALL_WORDS, strategy=strategy, seed=42)
        suggestion = solver.suggest()
        assert suggestion in solver.candidates

    single_solver = Solver(["книга"], strategy="smart")
    assert single_solver.suggest() == "книга"


def test_solver_update_positive():
    """После update список кандидатов сокращается,\
 загаданное слово остаётся."""
    solver = Solver(SMALL_WORDS, strategy="smart")
    initial_count = len(solver.candidates)
    solver.update("кабак", (2, 1, 0, 0, 0))
    assert len(solver.candidates) < initial_count
    assert "книга" in solver.candidates


def test_solver_update_contradiction_raises_and_preserves():
    """При противоречивой подсказке ошибка,\
 список не меняется."""
    solver = Solver(SMALL_WORDS, strategy="smart")
    solver.update("кабак", (2, 1, 0, 0, 0))
    before = list(solver.candidates)

    with pytest.raises(NoCandidatesError):
        solver.update("кабак", (0, 0, 0, 0, 0))

    assert solver.candidates == before


def test_frequency_score_positive():
    """Слово с разными частыми буквами набирает\
 больше слова с повторами."""
    words = ["кабан", "кабак", "книга", "кошка"]
    freq = letter_frequencies(words)
    assert frequency_score("книга", freq) > frequency_score("кабак", freq)


def test_choose_freq_empty_raises():
    """Пустой список кандидатов в частотной стратегии вызывает ошибку."""
    solver = Solver([], strategy="freq")
    with pytest.raises(NoCandidatesError):
        solver._choose_freq()


def test_expected_remaining_positive():
    """На словаре из 4 слов расчёт совпадает с ручным подсчётом."""
    words = ["книга", "кабак", "кабан", "сосна"]
    # Для 'книга' против ['книга', 'кабак', 'кабан', 'сосна']:
    # 'книга' -> (2, 2, 2, 2, 2) (1 слово)
    # 'кабак' -> (2, 0, 0, 0, 1) (1 слово)
    # 'кабан' -> (2, 0, 0, 0, 2) (1 слово)
    # 'сосна' -> (0, 0, 0, 0, 2) (1 слово)
    # Все 4 группы по 1 слову: (1^2 + 1^2 + 1^2 + 1^2) / 4 = 1.0
    assert expected_remaining("книга", words) == pytest.approx(1.0)


def test_expected_remaining_empty_raises():
    """Пустой список кандидатов в expected_remaining вызывает ошибку."""
    with pytest.raises(NoCandidatesError):
        expected_remaining("книга", [])
