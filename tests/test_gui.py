"""Используем настоящий Tk и SQLite, подменяем только диалоговые окна."""

import sqlite3
import sys
import tkinter as tk
from unittest.mock import Mock, patch

import pytest

from main import App, main
from storage import Store


@pytest.fixture(scope="module")
def desktop():
    """Использовать один интерпретатор Tcl для всех карточек."""
    root = tk.Tk()
    root.withdraw()
    yield root
    root.destroy()


@pytest.fixture
def window(desktop, monkeypatch, tmp_path):
    """Проверять также ошибки, которые Tk обычно выводит только в консоль."""
    root = desktop
    errors = []
    root.report_callback_exception = lambda *args: errors.append(args)
    error = Mock()
    confirm = Mock(return_value=True)
    monkeypatch.setattr("main.messagebox.showerror", error)
    monkeypatch.setattr("main.messagebox.askyesno", confirm)
    store = Store(tmp_path / "test.db")
    try:
        app = App(root, store)
        root.update()
        yield app, root, error, confirm
    finally:
        for child in root.winfo_children():
            child.destroy()
        root.update()
        store.close()
    assert not errors


def enter(app, key, value):
    """Заменить содержимое поля формы."""
    if key == "title":
        app.ui.title.delete("1.0", "end")
        app.ui.title.insert("1.0", value)
    else:
        field = app.ui.fields[key]
        field.delete(0, "end")
        field.insert(0, value)


def add(app, title="Проверка", due="2026-12-15 12:00", names="Ира, Лев"):
    """Создать задачу через те же кнопки, которыми пользуется человек."""
    app.ui.buttons["new"].invoke()
    enter(app, "title", title)
    enter(app, "due", due)
    enter(app, "names", names)
    app.ui.buttons["save"].invoke()


def select(app, root, number):
    """Вызвать событие выделения строки и обработать очередь Tk."""
    app.ui.table.selection_set(str(number))
    root.update()


def test_initial_state_and_inactive_actions(window):
    app, root, error, confirm = window
    assert app.ui.table.get_children() == ()
    assert app.ui.heading["text"] == "Новая задача"
    for key in ("toggle", "delete"):
        assert str(app.ui.buttons[key]["state"]) == "disabled"
        app.ui.buttons[key].invoke()
    confirm.assert_not_called()
    error.assert_not_called()


def test_real_widgets_add_select_and_clear(window):
    app, root, error, _ = window
    add(app, "Строка 1\nСтрока 2")
    assert app.ui.table.get_children() == ("1",)
    assert app.ui.table.set("1", "Описание") == "Строка 1 Строка 2"
    assert "№ 1" in app.ui.status["text"]
    select(app, root, 1)
    assert app.current == 1
    assert app.ui.title.get("1.0", "end-1c") == "Строка 1\nСтрока 2"
    assert app.ui.buttons["save"]["text"] == "Сохранить изменения"
    app.ui.buttons["new"].invoke()
    root.update()
    assert app.current is None
    assert app.ui.table.selection() == ()
    assert app.ui.fields["due"].get() == ""
    error.assert_not_called()


@pytest.mark.parametrize("key, value", [
    ("title", "   "), ("names", "Ира, "), ("due", "2026-02-29"),
])
def test_bad_entry_keeps_the_form(window, key, value):
    app, root, error, _ = window
    fields = {"title": "Проверка", "names": "Ира", "due": "2026-01-02"}
    fields[key] = value
    add(app, **fields)
    error.assert_called_once()
    assert app.ui.fields["names"].get() == fields["names"]
    assert app.ui.title.get("1.0", "end-1c") == fields["title"]
    assert app.store.search() == []
    fixes = {"title": "Тест", "names": "Ира", "due": "2028-02-29"}
    enter(app, key, fixes[key])
    app.ui.buttons["save"].invoke()
    assert len(app.store.search()) == 1


@pytest.mark.parametrize("change_title, change_date", [
    (True, False), (False, True), (True, True),
])
def test_edit_by_typed_number(window, change_title, change_date):
    app, root, error, _ = window
    add(app, "Исходное")
    add(app, "Второе")
    enter(app, "id", "1")
    app.ui.buttons["open"].invoke()
    root.update()
    assert app.current == 1
    assert app.ui.table.selection() == ("1",)
    if change_title:
        enter(app, "title", "Новое")
    if change_date:
        enter(app, "due", "2027-01-01")
    app.ui.buttons["save"].invoke()
    root.update()
    row = app.store.get(1)
    assert row["title"] == ("Новое" if change_title else "Исходное")
    assert row["due"] == ("2027-01-01 23:59" if change_date
                          else "2026-12-15 12:00")
    assert app.store.get(2)["title"] == "Второе"
    assert len(app.store.search()) == 2
    error.assert_not_called()


@pytest.mark.parametrize("text", ["", "9", "1.5", "-1", "9" * 50])
def test_unknown_number_keeps_form(window, text):
    app, root, error, _ = window
    enter(app, "title", "Черновик")
    enter(app, "id", text)
    app.ui.buttons["open"].invoke()
    error.assert_called_once()
    assert app.ui.title.get("1.0", "end-1c") == "Черновик"
    assert app.current is None


def test_filter_no_matches_error_and_reset(window):
    app, root, error, _ = window
    add(app)
    add(app, "Завтра", "2026-12-16", "Лев")
    add(app, "Другая", "2026-12-15", "Нина")
    for key, text in (("user", "лев"), ("start", "2026-12-15"),
                      ("end", "2026-12-15")):
        enter(app, key, text)
    app.ui.buttons["find"].invoke()
    assert app.ui.table.get_children() == ("1",)
    enter(app, "start", "2027-01-01")
    app.ui.buttons["find"].invoke()
    error.assert_called_once()
    assert app.ui.table.get_children() == ("1",)
    enter(app, "start", "")
    enter(app, "user", "Неизвестный")
    app.ui.buttons["find"].invoke()
    assert app.ui.table.get_children() == ()
    app.ui.buttons["reset"].invoke()
    assert len(app.ui.table.get_children()) == 3
    assert all(not app.ui.fields[k].get() for k in ("user", "start", "end"))


def test_open_excluded_task_and_toggle_it_twice(window):
    app, root, error, _ = window
    add(app)
    enter(app, "user", "Иван")
    app.ui.buttons["find"].invoke()
    assert app.ui.table.get_children() == ()
    enter(app, "id", "1")
    app.ui.buttons["open"].invoke()
    for expected in ("Готово", "В работе"):
        app.ui.buttons["toggle"].invoke()
        root.update()
        assert app.ui.table.set("1", "Статус") == expected
        assert app.current == 1
        assert app.ui.table.selection() == ("1",)
    error.assert_not_called()


def test_toggle_keeps_active_filter(window):
    app, root, error, _ = window
    add(app, names="Ира")
    add(app, names="Лев")
    enter(app, "user", "Ира")
    app.ui.buttons["find"].invoke()
    select(app, root, 1)
    app.ui.buttons["toggle"].invoke()
    root.update()
    assert app.ui.table.get_children() == ("1",)
    assert app.ui.buttons["toggle"]["text"] == "Вернуть в работу"
    assert "done" in app.ui.table.item("1", "tags")
    assert app.store.get(1)["done"] == 1
    error.assert_not_called()


def test_delete_cancel_then_confirm_by_number(window):
    app, root, error, confirm = window
    add(app)
    add(app, "Другая")
    enter(app, "id", "1")
    app.ui.buttons["open"].invoke()
    confirm.return_value = False
    app.ui.buttons["delete"].invoke()
    assert len(app.store.search()) == 2
    assert app.current == 1
    confirm.return_value = True
    app.ui.buttons["delete"].invoke()
    root.update()
    assert confirm.call_count == 2
    assert app.ui.table.get_children() == ("2",)
    assert app.current is None
    error.assert_not_called()


def test_sqlite_error_shown_and_window_still_works(window):
    app, root, error, _ = window
    app.store.db.execute("PRAGMA query_only=ON")
    add(app)
    error.assert_called_once()
    assert "базы" in error.call_args.args[0]
    assert app.ui.title.get("1.0", "end-1c") == "Проверка"
    app.store.db.execute("PRAGMA query_only=OFF")
    app.ui.buttons["save"].invoke()
    assert app.ui.table.get_children() == ("1",)


def test_deleted_elsewhere(window):
    app, root, error, _ = window
    add(app)
    select(app, root, 1)
    app.store.delete(1)
    app.ui.buttons["toggle"].invoke()
    error.assert_called_once()
    app.ui.buttons["reset"].invoke()
    assert app.ui.table.get_children() == ()


def test_launch_with_custom_path(tmp_path, monkeypatch):
    path = tmp_path / "Мои задачи.db"
    monkeypatch.setattr(sys, "argv", ["main.py", "--db", path.as_posix()])
    root = tk.Tk()
    root.withdraw()
    root.after(100, root.quit)
    try:
        with patch("main.tk.Tk", return_value=root):
            main()
    finally:
        root.destroy()
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0
    db.close()


def test_startup_error_is_handled(tmp_path, monkeypatch):
    path = tmp_path / "нет папки" / "tasks.db"
    monkeypatch.setattr(sys, "argv", ["main.py", "--db", path.as_posix()])
    with patch("main.messagebox.showerror") as error:
        main()
    error.assert_called_once()
    assert not path.exists()
