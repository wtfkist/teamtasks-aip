"""Внешний вид окна. Обработчики кнопок подключаются в main.py."""

import tkinter as tk
from tkinter import ttk

INK = "#162c46"
MUTED = "#536881"
BLUE = "#255cd6"
WHITE = "#ffffff"
PAGE = "#eef3f8"
SOFT = "#e7effe"
FONT = ("Segoe UI", 11)
BOLD = ("Segoe UI", 10, "bold")


def label(parent, text, font=BOLD, color=INK):
    """Создать надпись на фоне родительского блока.

    :param parent: Контейнер Tk.
    :param str text: Подпись.
    :param tuple font: Гарнитура, размер и начертание.
    :param str color: Цвет текста.
    :return: Виджет tk.Label без размещения.
    """
    return tk.Label(parent, text=text, font=font, fg=color,
                    bg=parent["bg"], anchor="w")


def field(parent, width):
    """Создать однострочное поле со сменой рамки при фокусе.

    :param parent: Контейнер Tk.
    :param int width: Желаемая ширина в символах.
    :return: Виджет tk.Entry без размещения.
    """
    return tk.Entry(parent, width=width, font=FONT, fg=INK, relief="flat",
                    highlightthickness=1, highlightbackground="#c9d5e4",
                    highlightcolor=BLUE)


def task_table(parent):
    """Добавить прокручиваемую таблицу со статусами.

    :param parent: Контейнер в левой части окна.
    :return: Объект ttk.Treeview с одиночным выбором строки.
    """
    style = ttk.Style(parent)
    style.theme_use("clam")
    style.configure("Treeview", font=FONT, rowheight=39, foreground=INK,
                    background=WHITE, fieldbackground=WHITE, borderwidth=0)
    style.configure("Treeview.Heading", font=BOLD, padding=(4, 9),
                    background="#e1eaf4", foreground=MUTED, relief="flat")
    style.map("Treeview", background=[("selected", "#d9e8ff")],
              foreground=[("selected", "#144296")])
    columns = {"№": 48, "Описание": 205, "Исполнители": 144,
               "Дедлайн": 148, "Статус": 105}
    table = ttk.Treeview(parent, columns=list(columns), show="headings",
                         selectmode="browse", height=7)
    for name, width in columns.items():
        anchor = "w" if name in ("Описание", "Исполнители") else "center"
        table.heading(name, text=name, anchor=anchor)
        table.column(name, width=width, anchor=anchor, stretch=anchor == "w")
    table.tag_configure("done", foreground="#11745c", background="#edf9f4")
    table.tag_configure("even", background="#f6f9fd")
    scroll = ttk.Scrollbar(parent, command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    table.pack(fill="both", expand=True)
    return table


class View:
    """Виджеты окна планировщика.

    :ivar buttons: Словарь кнопок по названию действия.
    :ivar fields: Словарь однострочных полей по назначению.
    :ivar title: Многострочное поле описания.
    :ivar heading: Заголовок редактора с номером открытой задачи.
    :ivar table: Таблица, идентификатор строки совпадает с номером в БД.
    :ivar status: Подпись со счётчиками и результатом действия.
    """

    def __init__(self, root):
        """Собрать шапку, редактор, фильтры и таблицу.

        :param root: Главное окно tk.Tk.
        :return: None.
        """
        self.buttons = {}
        self.fields = {}
        root.title("Задачи команды")
        root.configure(bg=PAGE)
        top = tk.Frame(root, bg=INK, padx=22, pady=17)
        top.pack(fill="x")
        label(top, "✓", ("Segoe UI", 20, "bold"), "#58e3b2").pack(side="left")
        label(top, "Задачи команды", ("Segoe UI", 17, "bold"),
              WHITE).pack(side="left", padx=10)
        self.button(top, "new", "+  Новая задача", BLUE, WHITE).pack(
            side="right", padx=(18, 0))
        self.button(top, "open", "Открыть").pack(side="right")
        self.fields["id"] = field(top, 7)
        self.fields["id"].pack(side="right", padx=8, ipady=5)
        label(top, "№ задачи", color=WHITE).pack(side="right")
        body = tk.Frame(root, bg=PAGE)
        body.pack(fill="both", expand=True, padx=20, pady=20)
        self.editor(body)
        self.filters(body)
        self.status = label(body, "", color=MUTED)
        self.status.pack(side="bottom", fill="x", pady=(10, 0))
        self.table = task_table(body)
        root.update_idletasks()
        root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())
        root.geometry("1180x680")

    def button(self, parent, key, text, bg=SOFT, fg=BLUE):
        """Создать кнопку и запомнить её для подключения команды.

        :param parent: Контейнер для кнопки.
        :param str key: Ключ действия в buttons.
        :param str text: Подпись на кнопке.
        :param str bg: Цвет фона.
        :param str fg: Цвет текста.
        :return: Созданная кнопка tk.Button.
        """
        self.buttons[key] = tk.Button(
            parent, text=text, font=BOLD, bg=bg, fg=fg, cursor="hand2",
            activebackground="#ccdefb", activeforeground=INK, relief="flat",
            borderwidth=0, padx=12, pady=7, disabledforeground="#8997a9",
        )
        return self.buttons[key]

    def editor(self, parent):
        """Разместить справа поля карточки и кнопки работы с задачей.

        :param parent: Общий контейнер под шапкой.
        :return: None.
        """
        card = tk.Frame(parent, bg=WHITE, padx=20, pady=16)
        card.pack(side="right", fill="y", padx=(18, 0))
        self.heading = label(card, "", ("Segoe UI", 15, "bold"))
        self.heading.pack(fill="x")
        label(card, "Описание").pack(anchor="w", pady=(14, 5))
        self.title = tk.Text(card, font=FONT, width=32, height=4, wrap="word",
                             relief="flat", fg=INK, padx=5, pady=5,
                             highlightthickness=1, highlightcolor=BLUE,
                             highlightbackground="#c9d5e4")
        self.title.pack(fill="x")
        for key, text, hint in (
            ("due", "Дедлайн", "Например, 2026-12-20 14:30"),
            ("names", "Исполнители", "Одно имя или несколько через запятую"),
        ):
            label(card, text).pack(anchor="w", pady=(14, 5))
            self.fields[key] = field(card, 28)
            self.fields[key].pack(fill="x", ipady=6)
            label(card, hint, ("Segoe UI", 9), MUTED).pack(anchor="w", pady=3)
        self.button(card, "save", "", BLUE, WHITE).pack(fill="x", pady=(16, 8))
        self.button(card, "toggle", "Выполнить").pack(fill="x")
        self.button(card, "delete", "Удалить задачу", WHITE, "#b33347").pack(
            fill="x", pady=(6, 0))

    def filters(self, parent):
        """Разместить поиск по имени и границам периода.

        :param parent: Общий контейнер под шапкой.
        :return: None.
        """
        bar = tk.Frame(parent, bg=WHITE, padx=12, pady=12)
        bar.pack(fill="x", pady=(0, 14))
        for key, text in (("user", "Исполнитель"), ("start", "С даты"),
                          ("end", "По дату включительно")):
            box = tk.Frame(bar, bg=WHITE)
            box.pack(side="left", fill="x", expand=True, padx=4)
            label(box, text, color=MUTED).pack(anchor="w", pady=(0, 4))
            self.fields[key] = field(box, 16)
            self.fields[key].pack(fill="x", ipady=5)
        self.button(bar, "find", "Найти", BLUE, WHITE).pack(
            side="left", anchor="s", padx=6)
        self.button(bar, "reset", "Сбросить").pack(side="left", anchor="s")

    def show(self, rows, message=""):
        """Обновить строки таблицы и счётчики по результатам поиска.

        :param rows: Список задач из Store.search.
        :param str message: Сообщение о последнем действии.
        :return: None.
        """
        self.table.delete(*self.table.get_children())
        for index, row in enumerate(rows):
            tag = "done" if row["done"] else ("even" if index % 2 else "odd")
            status = "Готово" if row["done"] else "В работе"
            title = " ".join(row["title"].split())
            values = (row["id"], title, row["names"], row["due"], status)
            self.table.insert("", "end", iid=row["id"], values=values,
                              tags=(tag,))
        done = sum(row["done"] for row in rows)
        info = f"Показано задач  {len(rows)}     •     Выполнено  {done}"
        suffix = "     |     " + message if message else ""
        self.status.configure(text=info + suffix)
