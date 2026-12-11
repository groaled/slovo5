"""Интерфейс «Слово5» в терминале на Textual.

Три режима — три приложения: ``PlayApp`` (партия человека),
``AssistApp`` (бот подсказывает слово для игры в другом приложении)
и ``WatchApp`` (бот отгадывает слово сам). Функции ``run_play``,
``run_assist`` и ``run_watch`` запускают их из командной строки.
"""

import os

from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.content import Content
from textual.widgets import Button, Footer, Header, Input, Static

from .dictionary import is_valid_word, normalize_word
from .exceptions import SlovoError
from .game import Game
from .rules import (
    GRAY,
    GREEN,
    MAX_ATTEMPTS,
    WORD_LENGTH,
    YELLOW,
    InvalidGuessError,
    InvalidPatternError,
    Pattern,
    is_solved,
    parse_pattern,
    score_guess,
)
from .solver import NoCandidatesError, Solver

KEYBOARD_ROWS = ("йцукенгшщзхъ", "фывапролджэ", "ячсмитьбю")
# Латинская клавиша -> русская буква на той же клавише в раскладке ЙЦУКЕН;
# вторая пара строк — те же клавиши с нажатым Shift.
LATIN_TO_CYRILLIC = str.maketrans(
    "qwertyuiop[]asdfghjkl;'zxcvbnm,.`" + '{}:"<>~',
    "йцукенгшщзхъфывапролджэячсмитьбюё" + "хъжэбюё",
)
STATUS_CLASSES = {GRAY: "gray", YELLOW: "yellow", GREEN: "green"}
PLAIN_MARKS = {GRAY: "-{}-", YELLOW: "({})", GREEN: "[{}]"}
WATCH_DELAY = 0.8


class DisplayError(SlovoError):
    """Ошибка вывода: неизвестный цвет буквы или подсказка не той длины."""


def key_to_letter(character: str | None) -> str | None:
    """Переводит нажатую клавишу в строчную русскую букву.

    Работает при любой раскладке: латинская клавиша заменяется русской
    буквой с той же клавиши ЙЦУКЕН, а «ё» — на «е», как в словаре.

    Args:
        character: Символ нажатой клавиши или None для служебных клавиш.

    Returns:
        Русская буква или None, если клавиша не означает букву.
    """
    if not character or len(character) != 1:
        return None
    letter = normalize_word(character.lower().translate(LATIN_TO_CYRILLIC))
    if "а" <= letter <= "я":
        return letter
    return None


def from_attempt(number: int) -> str:
    """Возвращает фразу «с N-й попытки» с правильным предлогом.

    Перед «второй» предлог меняется: «со 2-й попытки», но «с 3-й».

    Args:
        number: Номер попытки, начиная с 1.

    Returns:
        Фраза для сообщения о победе.
    """
    preposition = "со" if number == 2 else "с"
    return f"{preposition} {number}-й попытки"


def tile_label(letter: str, status: int | None, use_color: bool) -> str:
    """Возвращает надпись для плитки поля или клавиши.

    В цветном режиме это заглавная буква. Без цвета статус виден
    по знакам: ``[К]`` — зелёный, ``(К)`` — жёлтый, ``-К-`` — серый.

    Args:
        letter: Буква или пустая строка для пустой плитки.
        status: Цвет буквы (GRAY, YELLOW, GREEN) или None, если он
            ещё неизвестен.
        use_color: Показываются ли цвета.

    Returns:
        Текст надписи.

    Raises:
        DisplayError: Если статус не GRAY, YELLOW или GREEN.
    """
    if status is not None and status not in STATUS_CLASSES:
        raise DisplayError(f"Неизвестный цвет буквы: {status}")
    text = letter.upper()
    if use_color or status is None or not text:
        return text
    return PLAIN_MARKS[status].format(text)


class Tile(Static):
    """Клетка игрового поля.

    Attributes:
        letter: Показанная буква или пустая строка.
        status: Цвет буквы или None, если буква ещё не проверена.
    """

    def __init__(self) -> None:
        """Создаёт пустую клетку."""
        super().__init__(markup=False)
        self.letter = ""
        self.status: int | None = None

    def show(self, letter: str, status: int | None, use_color: bool) -> None:
        """Показывает букву и красит клетку по её цвету.

        Args:
            letter: Буква или пустая строка.
            status: Цвет (GRAY, YELLOW, GREEN) или None для набираемой
                буквы.
            use_color: Показываются ли цвета.

        Raises:
            DisplayError: Если статус неизвестен.
        """
        self.update(tile_label(letter, status, use_color))
        self.letter = letter
        self.status = status
        self.remove_class("typed", *STATUS_CLASSES.values())
        if status is not None:
            self.add_class(STATUS_CLASSES[status])
        elif letter:
            self.add_class("typed")


class Board(Vertical):
    """Игровое поле: строки по пять клеток, при нужде добавляются новые.

    Attributes:
        rows: Сколько строк видно сразу.
        use_color: Показываются ли цвета.
        grid: Клетки поля по строкам.
    """

    def __init__(self, rows: int, use_color: bool, **kwargs) -> None:
        """Создаёт поле.

        Args:
            rows: Сколько строк видно сразу.
            use_color: Показываются ли цвета.
            **kwargs: Параметры Textual (id, classes).
        """
        super().__init__(**kwargs)
        self.rows = rows
        self.use_color = use_color
        self.grid: list[list[Tile]] = []

    def compose(self) -> ComposeResult:
        """Создаёт начальные строки поля.

        Yields:
            Строки клеток.
        """
        for _ in range(self.rows):
            yield self._new_row()

    def _new_row(self) -> Horizontal:
        """Создаёт строку из пяти клеток и запоминает её клетки.

        Returns:
            Контейнер строки.
        """
        tiles = [Tile() for _ in range(WORD_LENGTH)]
        self.grid.append(tiles)
        return Horizontal(*tiles, classes="board-row")

    def show_word(
        self, row: int, word: str, pattern: Pattern | None = None
    ) -> None:
        """Показывает слово в строке поля.

        Args:
            row: Номер строки, начиная с 0.
            word: Слово или его начало, не длиннее пяти букв.
            pattern: Подсказка к слову или None, пока слово набирается.

        Raises:
            DisplayError: Если слово длиннее строки или подсказка
                не совпадает со словом по длине.
        """
        if len(word) > WORD_LENGTH:
            raise DisplayError(f"Слово длиннее {WORD_LENGTH} букв: {word}")
        if pattern is not None and len(pattern) != len(word):
            raise DisplayError("Подсказка не совпадает со словом по длине")
        while len(self.grid) <= row:
            self.mount(self._new_row())
        statuses = list(pattern) if pattern else [None] * WORD_LENGTH
        letters = word.ljust(WORD_LENGTH)
        for tile, letter, status in zip(self.grid[row], letters, statuses):
            tile.show(letter.strip(), status, self.use_color)
        # Новая строка появляется на экране только после перерисовки.
        self.call_after_refresh(self.grid[row][0].scroll_visible)


class KeyButton(Button):
    """Клавиша экранной клавиатуры.

    Клавиша не принимает фокус, иначе Enter нажимал бы её вместо
    отправки слова.
    """

    can_focus = False


class Keyboard(Vertical):
    """Экранная клавиатура ЙЦУКЕН с лучшими известными цветами букв.

    Attributes:
        use_color: Показываются ли цвета.
    """

    def __init__(self, use_color: bool, **kwargs) -> None:
        """Создаёт клавиатуру.

        Args:
            use_color: Показываются ли цвета.
            **kwargs: Параметры Textual (id, classes).
        """
        super().__init__(**kwargs)
        self.use_color = use_color

    def compose(self) -> ComposeResult:
        """Создаёт три ряда клавиш; в нижнем ещё «Ввод» и «Стереть».

        Yields:
            Ряды клавиш.
        """
        for number, row in enumerate(KEYBOARD_ROWS):
            keys = [
                KeyButton(Content(letter.upper()), name=letter,
                          id=f"key-{ord(letter)}", compact=True)
                for letter in row
            ]
            if number == len(KEYBOARD_ROWS) - 1:
                keys.insert(0, KeyButton(Content("Ввод"), name="enter",
                                         id="key-enter", compact=True,
                                         classes="wide"))
                keys.append(KeyButton(Content("Стереть"), name="erase",
                                      id="key-erase", compact=True,
                                      classes="wide"))
            yield Horizontal(*keys, classes="keyboard-row")

    def show_states(self, states: dict[str, int]) -> None:
        """Красит буквенные клавиши по их лучшему известному цвету.

        Args:
            states: Словарь «буква → цвет» из ``Game.letter_states``.

        Raises:
            DisplayError: Если в словаре есть неизвестный цвет.
        """
        for button in self.query(KeyButton):
            if button.has_class("wide"):
                continue
            status = states.get(button.name)
            button.label = Content(
                tile_label(button.name, status, self.use_color))
            button.remove_class(*STATUS_CLASSES.values())
            if status is not None:
                button.add_class(STATUS_CLASSES[status])


class SlovoApp(App):
    """Общая основа режимов: оформление, заголовок и строка сообщений."""

    TITLE = "Слово5"
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [Binding("escape", "quit", "Выход")]
    CSS = """
    #main { padding: 1 2; }
    Board, Keyboard { width: 100%; height: auto; }
    .board-row, .keyboard-row, #inputs {
        width: 100%;
        height: auto;
        align-horizontal: center;
    }
    Tile {
        width: 7;
        height: 3;
        margin-right: 1;
        content-align: center middle;
        text-style: bold;
        border: tall $panel-lighten-2;
    }
    Tile.typed { border: tall $accent; }
    Tile.green { background: #538d4e; border: tall #538d4e; color: white; }
    Tile.yellow { background: #b59f3b; border: tall #b59f3b; color: white; }
    Tile.gray { background: #3a3a3c; border: tall #3a3a3c; color: white; }
    .keyboard-row { margin-top: 1; }
    KeyButton { width: 5; min-width: 5; margin-right: 1; }
    KeyButton.wide { width: 9; min-width: 9; }
    KeyButton.green { background: #538d4e; color: white; }
    KeyButton.yellow { background: #b59f3b; color: white; }
    KeyButton.gray { background: #3a3a3c; color: $text-muted; }
    #message, #advice {
        width: 100%;
        text-align: center;
        margin: 1 0;
    }
    #message.error { color: $error; text-style: bold; }
    #advice { text-style: bold; }
    #inputs Input { width: 30; }
    """

    def say(self, text: str, error: bool = False) -> None:
        """Показывает сообщение под полем.

        Args:
            text: Текст сообщения.
            error: Выделить ли сообщение как ошибку.
        """
        message = self.query_one("#message", Static)
        message.update(text)
        message.set_class(error, "error")


class PlayApp(SlovoApp):
    """Партия человека: буквы набираются на клавиатуре или мышью.

    Приложение возвращает True при победе, False при поражении
    и None, если игрок вышел до конца партии.

    Attributes:
        game: Партия из модуля game.
        typed: Буквы текущей, ещё не отправленной попытки.
    """

    BINDINGS = SlovoApp.BINDINGS + [
        Binding("enter", "submit", "Отправить"),
        Binding("backspace", "erase", "Стереть"),
    ]

    def __init__(self, game: Game) -> None:
        """Создаёт приложение для партии.

        Args:
            game: Партия из модуля game.
        """
        super().__init__()
        self.game = game
        self.typed = ""
        self.sub_title = "Сложный режим" if game.hard else "Игра"

    def compose(self) -> ComposeResult:
        """Строит экран: поле, строку сообщений и клавиатуру.

        Yields:
            Виджеты экрана.
        """
        yield Header()
        with VerticalScroll(id="main"):
            yield Board(self.game.max_attempts, not self.no_color)
            yield Static("Наберите слово из пяти букв и нажмите Enter",
                         id="message", markup=False)
            yield Keyboard(not self.no_color)
        yield Footer()

    def on_key(self, event: events.Key) -> None:
        """Добавляет к попытке букву с нажатой клавиши.

        Args:
            event: Событие нажатия клавиши.
        """
        letter = key_to_letter(event.character)
        if letter is not None:
            self.type_letter(letter)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Обрабатывает щелчок по экранной клавиатуре.

        Args:
            event: Событие нажатия кнопки.
        """
        if event.button.name == "enter":
            self.action_submit()
        elif event.button.name == "erase":
            self.action_erase()
        else:
            self.type_letter(event.button.name)

    def type_letter(self, letter: str) -> None:
        """Добавляет букву к текущей попытке, если в строке есть место.

        Args:
            letter: Строчная русская буква.
        """
        if self.game.is_over or len(self.typed) >= WORD_LENGTH:
            return
        self.typed += letter
        self.query_one(Board).show_word(len(self.game.history), self.typed)

    def action_erase(self) -> None:
        """Стирает последнюю набранную букву."""
        if self.game.is_over or not self.typed:
            return
        self.typed = self.typed[:-1]
        self.query_one(Board).show_word(len(self.game.history), self.typed)

    def action_submit(self) -> None:
        """Отправляет попытку, а после конца партии закрывает игру."""
        if self.game.is_over:
            self.exit(self.game.is_won)
            return
        try:
            pattern = self.game.guess(self.typed)
        except InvalidGuessError as err:
            self.say(f"Не засчитано: {err}", error=True)
            return
        row = len(self.game.history) - 1
        self.query_one(Board).show_word(row, self.typed, pattern)
        self.query_one(Keyboard).show_states(self.game.letter_states())
        self.typed = ""
        if self.game.is_won:
            self.say(f"Победа {from_attempt(row + 1)}! Enter — выйти")
        elif self.game.is_over:
            self.say(f"Попытки кончились. Было загадано «{self.game.secret}». "
                     "Enter — выйти", error=True)
        else:
            self.say(f"Осталось попыток: {self.game.attempts_left}")


class AssistApp(SlovoApp):
    """Помощник: бот советует слова для игры в другом приложении.

    Игрок вводит слово, которое отправил в своей игре, и подсказку
    цифрами: 2 — зелёный, 1 — жёлтый, 0 — серый.

    Attributes:
        solver: Бот из модуля solver.
        attempts: Сколько попыток уже введено.
        finished: Закончена ли работа помощника.
    """

    SUB_TITLE = "Помощник"

    def __init__(self, solver: Solver) -> None:
        """Создаёт приложение помощника.

        Args:
            solver: Бот из модуля solver.
        """
        super().__init__()
        self.solver = solver
        self.attempts = 0
        self.finished = False

    def compose(self) -> ComposeResult:
        """Строит экран: совет, поле и поля ввода.

        Yields:
            Виджеты экрана.
        """
        yield Header()
        with VerticalScroll(id="main"):
            yield Static(id="advice", markup=False)
            yield Board(MAX_ATTEMPTS, not self.no_color)
            with Horizontal(id="inputs"):
                yield Input(placeholder="слово", id="word",
                            max_length=WORD_LENGTH)
                yield Input(placeholder="подсказка, например 20100",
                            id="pattern", max_length=WORD_LENGTH,
                            restrict=r"[012]*")
            yield Static("Введите подсказку из своей игры и нажмите Enter",
                         id="message", markup=False)
        yield Footer()

    def on_mount(self) -> None:
        """Показывает первый совет бота."""
        self.advise()

    def advise(self) -> None:
        """Показывает совет бота и подставляет его в поле «слово»."""
        suggestion = self.solver.suggest()
        self.query_one("#advice", Static).update(
            f"Совет бота: {suggestion.upper()} · "
            f"кандидатов: {len(self.solver.candidates)}")
        self.query_one("#word", Input).value = suggestion
        pattern_input = self.query_one("#pattern", Input)
        pattern_input.value = ""
        pattern_input.focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Переходит от слова к подсказке или отправляет попытку.

        Args:
            event: Событие нажатия Enter в поле ввода.
        """
        if event.input.id == "word":
            self.query_one("#pattern", Input).focus()
        else:
            self.submit()

    def submit(self) -> None:
        """Сообщает боту слово с подсказкой и показывает новый совет."""
        if self.finished:
            return
        word = normalize_word(self.query_one("#word", Input).value)
        if not is_valid_word(word):
            self.say("Слово должно состоять из пяти русских букв", error=True)
            return
        try:
            pattern = parse_pattern(self.query_one("#pattern", Input).value)
            if not is_solved(pattern):
                self.solver.update(word, pattern)
        except (InvalidPatternError, NoCandidatesError) as err:
            self.say(str(err), error=True)
            return
        self.query_one(Board).show_word(self.attempts, word, pattern)
        self.attempts += 1
        if is_solved(pattern):
            self.finish(f"Слово «{word}» отгадано! Esc — выйти")
        elif self.attempts >= MAX_ATTEMPTS:
            self.finish("Шесть попыток использованы. Esc — выйти")
        else:
            self.advise()
            self.say(f"Принято: {word.upper()}. Попытка {self.attempts + 1}")

    def finish(self, text: str) -> None:
        """Заканчивает работу помощника и блокирует поля ввода.

        Args:
            text: Итоговое сообщение.
        """
        self.finished = True
        for field in self.query(Input):
            field.disabled = True
        self.say(text)


class WatchApp(SlovoApp):
    """Наблюдение: бот отгадывает слово, ходы появляются по очереди.

    Приложение возвращает число ходов бота или None, если вышли раньше.

    Attributes:
        solver: Бот из модуля solver.
        secret: Загаданное слово.
        delay: Пауза между ходами в секундах.
        moves: Сколько ходов уже сделано.
        finished: Закончил ли бот игру.
        solved: Отгадал ли бот слово.
    """

    SUB_TITLE = "Наблюдение"
    BINDINGS = SlovoApp.BINDINGS + [Binding("enter", "close", "Закрыть")]

    def __init__(self, solver: Solver, secret: str,
                 delay: float = WATCH_DELAY) -> None:
        """Создаёт приложение наблюдения.

        Args:
            solver: Бот из модуля solver.
            secret: Загаданное слово.
            delay: Пауза между ходами в секундах.
        """
        super().__init__()
        self.solver = solver
        self.secret = secret
        self.delay = delay
        self.moves = 0
        self.finished = False
        self.solved = False

    def compose(self) -> ComposeResult:
        """Строит экран: поле и строку сообщений.

        Yields:
            Виджеты экрана.
        """
        yield Header()
        with VerticalScroll(id="main"):
            yield Board(MAX_ATTEMPTS, not self.no_color)
            yield Static(f"Бот ({self.solver.strategy}) думает…",
                         id="message", markup=False)
        yield Footer()

    def on_mount(self) -> None:
        """Запускает таймер ходов бота."""
        self.timer = self.set_interval(self.delay, self.next_move)

    def next_move(self) -> None:
        """Делает один ход бота и показывает его на поле."""
        before = len(self.solver.candidates)
        try:
            guess = self.solver.suggest()
            pattern = score_guess(guess, self.secret)
            if not is_solved(pattern):
                self.solver.update(guess, pattern)
        except SlovoError as err:
            self.stop(f"Бот не может продолжить: {err}", error=True)
            return
        self.query_one(Board).show_word(self.moves, guess, pattern)
        self.moves += 1
        if is_solved(pattern):
            self.solved = True
            self.stop(f"Бот отгадал «{self.secret}». Ходов: {self.moves}. "
                      "Enter — выйти")
        else:
            self.say(f"Ход {self.moves}: {guess.upper()} · кандидатов было "
                     f"{before}, осталось {len(self.solver.candidates)}")

    def stop(self, text: str, error: bool = False) -> None:
        """Останавливает ходы бота и показывает итог.

        Args:
            text: Итоговое сообщение.
            error: Выделить ли сообщение как ошибку.
        """
        self.timer.stop()
        self.finished = True
        self.say(text, error)

    def action_close(self) -> None:
        """Закрывает наблюдение после конца игры."""
        if self.finished:
            self.exit(self.moves if self.solved else None)


def use_color_mode(use_color: bool) -> None:
    """Включает режим без цвета по стандарту NO_COLOR.

    Textual сам переводит интерфейс в оттенки серого, если задана
    переменная окружения NO_COLOR (https://no-color.org). Её нужно
    задать до создания приложения.

    Args:
        use_color: Показывать ли цвета.
    """
    if not use_color:
        os.environ["NO_COLOR"] = "1"


def run_play(game: Game, use_color: bool = True) -> bool | None:
    """Запускает партию в терминале.

    Args:
        game: Партия из модуля game.
        use_color: Показывать ли цвета.

    Returns:
        True при победе, False при поражении, None, если игрок вышел.
    """
    use_color_mode(use_color)
    return PlayApp(game).run()


def run_assist(solver: Solver, use_color: bool = True) -> None:
    """Запускает помощника в терминале.

    Args:
        solver: Бот из модуля solver.
        use_color: Показывать ли цвета.
    """
    use_color_mode(use_color)
    AssistApp(solver).run()


def run_watch(solver: Solver, secret: str,
              use_color: bool = True) -> int | None:
    """Запускает наблюдение за ботом в терминале.

    Args:
        solver: Бот из модуля solver.
        secret: Загаданное слово.
        use_color: Показывать ли цвета.

    Returns:
        Число ходов бота или None, если бот не доиграл.
    """
    use_color_mode(use_color)
    return WatchApp(solver, secret).run()
