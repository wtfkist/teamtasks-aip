"""Хранение задач и исполнителей в SQLite. Сроки имеют точность до минуты."""

import sqlite3
from datetime import datetime


def parse_number(value):
    """Проверить номер перед передачей в SQLite.

    :param value: Номер задачи как строка или целое число.
    :return: Положительное целое, помещающееся в INTEGER SQLite.
    :raises ValueError: Номер неверен или вне диапазона.
    """
    text = str(value).strip()
    if not text.isdecimal() or len(text) > 19:
        raise ValueError("Введите целый номер задачи.")
    number = int(text)
    if not 0 < number < 2**63:
        raise ValueError("Номер должен быть от 1 до 9223372036854775807.")
    return number


def moment(text, end=False):
    """Проверить дату и привести её к формату, пригодному для сравнения.

    :param str text: Дата ГГГГ-ММ-ДД с необязательным временем ЧЧ:ММ.
    :param bool end: При отсутствии времени взять конец дня вместо начала.
    :return: Строка ГГГГ-ММ-ДД ЧЧ:ММ.
    :raises ValueError: Неверный формат или несуществующая дата.
    """
    text = text.strip()
    if len(text) == 10:
        text += " 23:59" if end else " 00:00"
    try:
        value = datetime.strptime(text, "%Y-%m-%d %H:%M")
    except ValueError as error:
        raise ValueError("Введите дату как 2026-12-20 или "
                         "2026-12-20 14:30.") from error
    if value.isoformat(" ", "minutes") != text:
        raise ValueError("Нужен формат ГГГГ-ММ-ДД или ГГГГ-ММ-ДД ЧЧ:ММ.")
    return text


def interval(start, end):
    """Подготовить обе границы периода поиска.

    :param str start: Начало или пустая строка.
    :param str end: Окончание или пустая строка.
    :return: Пара строк с первой и последней допустимыми минутами.
    :raises ValueError: Неверная дата или обратный порядок границ.
    """
    left = moment(start) if start.strip() else "0001-01-01 00:00"
    right = moment(end, end=True) if end.strip() else "9999-12-31 23:59"
    if left > right:
        raise ValueError("Начало периода позже его окончания.")
    return left, right


def clean_name(text):
    """Привести пробелы в одном имени к единому виду.

    :param str text: Имя либо пустой поисковый запрос.
    :return: Строка без лишних пробелов.
    :raises ValueError: Для поиска указано несколько исполнителей.
    """
    name = " ".join(text.split())
    if "," in name:
        raise ValueError("Для поиска укажите только одного исполнителя.")
    return name


def people(text):
    """Убрать лишние пробелы и повторные имена с учётом кириллицы.

    :param str text: Имена исполнителей через запятую.
    :return: Словарь, где ключ — имя без учёта регистра, значение — оригинал.
    :raises ValueError: Одно из имён пустое.
    """
    result = {}
    for part in text.split(","):
        name = clean_name(part)
        if not name:
            raise ValueError("Укажите имена через запятую без пропусков.")
        result.setdefault(name.casefold(), name)
    return result


class Store:
    """База задач одного окна программы.

    :ivar db: Соединение sqlite3.Connection с доступом по именам полей.
    """

    def __init__(self, path):
        """Открыть файл и создать отсутствующие таблицы.

        :param path: Путь к файлу SQLite или строка «:memory:».
        :return: None.
        :raises ValueError: Вместо пути передана пустая строка.
        :raises sqlite3.Error: Базу нельзя открыть или подготовить.
        """
        if not str(path).strip():
            raise ValueError("Укажите имя файла базы данных.")
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.executescript("""
                PRAGMA foreign_keys = ON;
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    due TEXT NOT NULL,
                    done INTEGER NOT NULL DEFAULT 0 CHECK(done IN (0, 1))
                );
                CREATE TABLE IF NOT EXISTS people (
                    task_id INTEGER NOT NULL REFERENCES tasks(id)
                        ON DELETE CASCADE,
                    key TEXT NOT NULL,
                    name TEXT NOT NULL,
                    PRIMARY KEY (task_id, key)
                );
            """)
        except sqlite3.Error:
            self.db.close()
            raise

    def close(self):
        """Закрыть соединение с базой.

        :return: None.
        """
        self.db.close()

    def save(self, title, due, names, number=None):
        """Добавить задачу или сохранить её заполненную форму целиком.

        :param str title: Описание задачи.
        :param str due: Дедлайн, без времени подразумевается 23:59.
        :param str names: Один или несколько исполнителей через запятую.
        :param int number: Номер для изменения или None для создания.
        :return: Целый номер сохранённой задачи.
        :raises ValueError: Некорректные данные или неизвестный номер.
        :raises sqlite3.Error: Сбой записи. Изменения откатываются вместе.
        """
        title = title.strip()
        if not title:
            raise ValueError("Введите описание задачи.")
        due = moment(due, end=True)
        members = people(names)
        with self.db:
            if number is None:
                cursor = self.db.execute(
                    "INSERT INTO tasks(title, due) VALUES (?, ?)", (title, due)
                )
                number = cursor.lastrowid
            else:
                number = parse_number(number)
                cursor = self.db.execute(
                    "UPDATE tasks SET title=?, due=? WHERE id=?",
                    (title, due, number),
                )
                if not cursor.rowcount:
                    raise ValueError("Задача не найдена.")
                self.db.execute(
                    "DELETE FROM people WHERE task_id=?", (number,)
                )
            for key, name in members.items():
                self.db.execute(
                    "INSERT INTO people VALUES (?, ?, ?)", (number, key, name)
                )
        return number

    def search(self, user="", start="", end="", number=None):
        """Найти задачи по точному имени, включительным границам и номеру.

        :param str user: Полное имя. Пустая строка снимает условие.
        :param str start: Начало интервала или пустая строка.
        :param str end: Конец интервала или пустая строка.
        :param int number: Номер одной задачи или None для всех номеров.
        :return: Список строк SQLite с полями id, title, due, done и names.
        :raises ValueError: Ошибка даты, порядка границ, имени или номера.
        :raises sqlite3.Error: Чтение из базы невозможно.
        """
        left, right = interval(start, end)
        if number is not None:
            number = parse_number(number)
        key = clean_name(user).casefold()
        query = """
            SELECT t.*, group_concat(p.name, ', ') AS names
            FROM tasks AS t JOIN people AS p ON t.id = p.task_id
            WHERE t.due BETWEEN ? AND ?
              AND (? IS NULL OR t.id = ?)
              AND (? = '' OR t.id IN (
                  SELECT task_id FROM people WHERE key = ?
              ))
            GROUP BY t.id
            ORDER BY t.done, t.due, t.id
        """
        params = (left, right, number, number, key, key)
        cursor = self.db.execute(query, params)
        return cursor.fetchall()

    def get(self, number):
        """Получить данные для редактора независимо от фильтров.

        :param number: Номер как строка или целое число.
        :return: Одна строка sqlite3.Row с теми же полями, что в search.
        :raises ValueError: Номер неверен или задача не найдена.
        :raises sqlite3.Error: Базу не удалось прочитать.
        """
        if number is None:
            raise ValueError("Укажите номер задачи.")
        rows = self.search(number=number)
        if not rows:
            raise ValueError("Задача не найдена.")
        return rows[0]

    def toggle(self, number):
        """Сменить статус на противоположный.

        :param int number: Номер задачи.
        :return: None.
        :raises ValueError: Номер неверен или не найден.
        :raises sqlite3.Error: Не удалось изменить статус.
        """
        number = parse_number(number)
        with self.db:
            cursor = self.db.execute(
                "UPDATE tasks SET done=1-done WHERE id=?", (number,)
            )
            if not cursor.rowcount:
                raise ValueError("Задача не найдена.")

    def delete(self, number):
        """Удалить задачу вместе с привязками исполнителей.

        :param int number: Номер задачи.
        :return: None.
        :raises ValueError: Номер неверен или не найден.
        :raises sqlite3.Error: Не удалось удалить задачу.
        """
        number = parse_number(number)
        with self.db:
            cursor = self.db.execute("DELETE FROM tasks WHERE id=?", (number,))
            if not cursor.rowcount:
                raise ValueError("Задача не найдена.")
