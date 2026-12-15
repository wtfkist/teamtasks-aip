"""Проверки правил ввода, SQL-запросов и сохранности данных."""

import sqlite3

import pytest

from storage import Store, clean_name, interval, moment, parse_number, people


@pytest.fixture
def store():
    """Каждый тест получает новую независимую базу."""
    db = Store(":memory:")
    yield db
    db.close()


@pytest.mark.parametrize("value, expected", [
    (" 17 ", 17), (1, 1), ("007", 7), (2**63 - 1, 2**63 - 1),
])
def test_number(value, expected):
    assert parse_number(value) == expected


@pytest.mark.parametrize("value", [
    "", " ", 0, -3, "1.5", "²", None, 2**63, "4" * 5000,
])
def test_bad_number(value):
    with pytest.raises(ValueError):
        parse_number(value)


@pytest.mark.parametrize("text, end, expected", [
    ("2028-02-29", False, "2028-02-29 00:00"),
    ("2028-02-29", True, "2028-02-29 23:59"),
    (" 2026-01-03 14:27 ", True, "2026-01-03 14:27"),
])
def test_moment(text, end, expected):
    assert moment(text, end) == expected


@pytest.mark.parametrize("text", [
    "", "2026-02-29", "31.01.2026", "2026-12-15 24:00",
    "2026-1-02 14:30", "2026-01-02 00:60", "2026-01-02 0:30",
])
def test_wrong_moment(text):
    with pytest.raises(ValueError):
        moment(text)


def test_period_order_and_limits():
    assert interval("2026-01-01", "2026-01-01") == (
        "2026-01-01 00:00", "2026-01-01 23:59"
    )
    with pytest.raises(ValueError, match="позже"):
        interval("2026-01-01 00:01", "2026-01-01 00:00")


def test_names_and_duplicates():
    assert clean_name("  Анна   В. ") == "Анна В."
    assert people("Анна В., АННА   В., Олег") == {
        "анна в.": "Анна В.", "олег": "Олег"
    }
    with pytest.raises(ValueError):
        clean_name("Анна, Олег")


@pytest.mark.parametrize("names", ["", "  ", "Пётр,", ",Саша", "А,  ,Б"])
def test_empty_name(names):
    with pytest.raises(ValueError):
        people(names)


def test_new_record(store):
    number = store.save("  Зачёт  ", "2026-12-18", "Иван, ИВАН")
    assert dict(store.get(str(number))) == {
        "id": 1, "title": "Зачёт", "due": "2026-12-18 23:59",
        "names": "Иван", "done": 0,
    }


@pytest.mark.parametrize("title, due, names", [
    (" ", "2026-12-18", "Лев"),
    ("Текст", "2026-02-30", "Лев"),
    ("Текст", "2026-12-18", ""),
])
def test_bad_create_keeps_database_empty(store, title, due, names):
    with pytest.raises(ValueError):
        store.save(title, due, names)
    assert store.search() == []


def test_search_returns_every_assignee_without_partial_matches(store):
    number = store.save("A", "2026-01-01", "Лена, Анна В., Юля")
    store.save("B", "2026-02-01", "Анна")
    store.save("C", "2026-02-02", "Аннабель")
    rows = store.search(" анНА  в. ")
    assert [row["id"] for row in rows] == [number]
    assert set(rows[0]["names"].split(", ")) == {"Анна В.", "Лена", "Юля"}
    assert [row["title"] for row in store.search("АННА")] == ["B"]
    assert store.search("Ан") == []
    with pytest.raises(ValueError):
        store.search("Анна, Юля")


def test_inclusive_search_and_intersection(store):
    store.save("До", "2026-12-14 23:59", "Олег")
    store.save("Начало", "2026-12-15 00:00", "Олег, Ира")
    store.save("Другой", "2026-12-15 08:15", "Анна")
    store.save("Конец", "2026-12-15 23:59", "Олег")
    store.save("После", "2026-12-16 00:00", "Олег")
    same_day = store.search("Олег", "2026-12-15", "2026-12-15")
    assert [r["title"] for r in same_day] == ["Начало", "Конец"]
    assert len(store.search(end="2026-12-14")) == 1
    assert len(store.search(start="2026-12-16")) == 1
    minute = "2026-12-15 08:15"
    assert store.search("", minute, minute)[0]["title"] == "Другой"
    with pytest.raises(ValueError):
        store.search(start="2026-01-02", end="2026-01-01")


def test_update_replaces_members_and_preserves_status(store):
    number = store.save("A", "2026-11-30", "Лена")
    store.toggle(number)
    saved = store.save("B", "2026-12-01 08:30", "Ким, Павел", number)
    assert saved == number
    assert store.search("Лена") == []
    assert len(store.search()) == 1
    row = store.get(number)
    assert (row["title"], row["due"], row["done"]) == (
        "B", "2026-12-01 08:30", 1
    )
    with pytest.raises(ValueError):
        store.save("C", "2026-12-99", "Павел", number)
    assert dict(store.get(number)) == dict(row)


def test_mid_transaction_error_rolls_back_both_tables(store):
    number = store.save("До", "2026-12-10", "Анна")
    store.db.execute("""
        CREATE TRIGGER reject_name BEFORE INSERT ON people
        WHEN NEW.name = 'Сбой'
        BEGIN SELECT RAISE(ABORT, 'Сбой записи'); END
    """)
    with pytest.raises(sqlite3.IntegrityError):
        store.save("После", "2026-12-11", "Лев, Сбой", number)
    row = store.get(number)
    assert (row["title"], row["names"]) == ("До", "Анна")


def test_toggle_reorders_and_reopens(store):
    a = store.save("A", "2026-01-01", "Саша")
    b = store.save("B", "2026-01-02", "Ира")
    store.toggle(a)
    assert [row["id"] for row in store.search()] == [b, a]
    store.toggle(a)
    assert store.get(a)["done"] == 0


def test_deletion_cascades_and_number_is_not_reused(store):
    old = store.save("A", "2026-05-01", "Олег, Даша")
    store.delete(old)
    assert store.search() == []
    assert store.db.execute("SELECT COUNT(*) FROM people").fetchone()[0] == 0
    assert store.save("B", "2026-05-01", "Даша") > old


def test_unknown_ids_never_change_existing_records(store):
    number = store.save("A", "2026-12-15", "Даша")
    for action in (store.toggle, store.get, store.delete):
        for bad in (None, number + 1):
            with pytest.raises(ValueError):
                action(bad)
    with pytest.raises(ValueError):
        store.save("B", "2026-12-15", "Максим", number + 1)
    assert store.get(number)["title"] == "A"


def test_reopen_file_with_unicode_and_spaces(tmp_path):
    path = tmp_path / "Пример задач.db"
    db = Store(path)
    number = db.save("Тест", "2026-06-03", "О'Брайен")
    db.toggle(number)
    db.close()
    with pytest.raises(sqlite3.ProgrammingError):
        db.search()
    reopened = Store(path)
    try:
        assert reopened.search("О'Брайен")[0]["done"] == 1
    finally:
        reopened.close()


def test_invalid_database(tmp_path):
    with pytest.raises(ValueError):
        Store("   ")
    path = tmp_path / "broken.db"
    path.write_text("Это не база данных SQLite", encoding="utf-8")
    with pytest.raises(sqlite3.DatabaseError):
        Store(path)
