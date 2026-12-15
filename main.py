"""Запуск приложения и обработка действий пользователя."""

import argparse
import sqlite3
import tkinter as tk
from contextlib import closing
from functools import partial
from tkinter import messagebox

from storage import Store
from ui import View


class App:
    """Связь между окном и базой данных.

    :ivar store: Объект Store с операциями над задачами.
    :ivar ui: Набор виджетов View.
    :ivar current: Номер открытой задачи или None в режиме добавления.
    :ivar filters: Кортеж из имени и двух границ последнего успешного поиска.
    """

    def __init__(self, root, store):
        """Показать задачи и связать кнопки с обработчиками.

        :param root: Корневое окно tk.Tk.
        :param Store store: Открытая база данных.
        :return: None.
        """
        self.store = store
        self.ui = View(root)
        self.current = None
        commands = {"new": self.edit, "open": self.open_number,
                    "save": self.save, "toggle": self.toggle,
                    "delete": self.delete, "find": self.find,
                    "reset": self.reset}
        for key, command in commands.items():
            self.ui.buttons[key].configure(command=partial(self.run, command))
        self.ui.table.bind("<<TreeviewSelect>>", partial(self.run, self.pick))
        self.ui.fields["id"].bind(
            "<Return>", partial(self.run, self.open_number)
        )
        self.reset()

    def run(self, action, event=None):
        """Перехватить ошибки команд, вызванных кнопкой или событием Tk.

        :param action: Метод без аргументов.
        :param event: Необязательное событие Tk, переданное через bind.
        :return: None. При ошибке форма остаётся доступной для исправления.
        """
        try:
            action()
        except ValueError as error:
            messagebox.showerror("Проверьте данные", str(error))
        except sqlite3.Error as error:
            messagebox.showerror("Ошибка базы данных", str(error))

    def edit(self, row=None):
        """Заполнить карточку задачи и переключить доступность действий.

        :param row: Запись из базы или None для пустой формы.
        :return: None.
        """
        self.current = row["id"] if row else None
        heading = f"Задача № {self.current}" if row else "Новая задача"
        self.ui.heading.configure(text=heading)
        self.ui.title.delete("1.0", "end")
        table = self.ui.table
        if row:
            self.ui.title.insert("1.0", row["title"])
            table.selection_set(str(self.current))
            table.see(str(self.current))
        else:
            table.selection_remove(*table.selection())
            self.ui.title.focus_set()
        for key in ("due", "names"):
            entry = self.ui.fields[key]
            entry.delete(0, "end")
            if row:
                entry.insert(0, row[key])
        buttons = self.ui.buttons
        buttons["save"]["text"] = "Сохранить изменения" if row else "Добавить"
        for key in ("toggle", "delete"):
            buttons[key]["state"] = "normal" if row else "disabled"
        caption = "Вернуть в работу" if row and row["done"] else "Выполнить"
        buttons["toggle"]["text"] = caption

    def pick(self):
        """Открыть выбранную строку, игнорируя снятие выделения.

        :return: None.
        """
        selected = self.ui.table.selection()
        if selected and int(selected[0]) != self.current:
            self.edit(self.store.get(int(selected[0])))

    def open_number(self):
        """Открыть номер из шапки, даже если его скрывал фильтр.

        :return: None.
        :raises ValueError: Номер неверен или отсутствует в базе.
        """
        entry = self.ui.fields["id"]
        row = self.store.get(entry.get())
        self.reset()
        self.edit(row)
        entry.delete(0, "end")

    def find(self, message=""):
        """Применить заполненные условия поиска одновременно.

        :param str message: Подпись под обновлённым списком.
        :return: None.
        :raises ValueError: Даты не образуют допустимый интервал.
        """
        fields = self.ui.fields
        filters = tuple(fields[key].get() for key in ("user", "start", "end"))
        rows = self.store.search(*filters)
        self.filters = filters
        self.ui.show(rows, message)
        self.edit()

    def reset(self, message=""):
        """Очистить фильтры и показать все задачи.

        :param str message: Необязательная подпись под таблицей.
        :return: None.
        """
        for key in ("user", "start", "end"):
            self.ui.fields[key].delete(0, "end")
        self.find(message)

    def save(self):
        """Добавить или изменить задачу и показать её номер под таблицей.

        :return: None.
        :raises ValueError: Значения формы некорректны.
        """
        title = self.ui.title.get("1.0", "end-1c")
        due = self.ui.fields["due"].get()
        names = self.ui.fields["names"].get()
        number = self.store.save(title, due, names, self.current)
        self.reset(f"Задача № {number} сохранена")

    def toggle(self):
        """Переключить статус, сохранив фильтры поиска.

        :return: None.
        :raises ValueError: Открытая задача уже удалена.
        """
        self.store.toggle(self.current)
        self.ui.show(self.store.search(*self.filters), "Статус изменён")
        self.edit(self.store.get(self.current))

    def delete(self):
        """Удалить открытую задачу после подтверждения.

        :return: None. При отказе ничего не изменяется.
        :raises ValueError: Открытая задача уже удалена.
        """
        if messagebox.askyesno(
            "Удаление задачи", f"Удалить задачу № {self.current}?"
        ):
            self.store.delete(self.current)
            self.ui.show(self.store.search(*self.filters), "Задача удалена")
            self.edit()


def main():
    """Прочитать путь из консоли, запустить окно и закрыть базу при выходе.

    :return: None.
    """
    parser = argparse.ArgumentParser(description="Задачи команды")
    parser.add_argument("--db", default="tasks.db", help="Путь к файлу SQLite")
    args = parser.parse_args()
    root = tk.Tk()
    try:
        with closing(Store(args.db)) as store:
            App(root, store)
            root.mainloop()
    except (ValueError, sqlite3.Error) as error:
        messagebox.showerror("Ошибка базы данных", str(error), parent=root)
        root.destroy()


if __name__ == "__main__":
    main()
