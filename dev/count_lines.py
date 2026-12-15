"""Подсчитать строки приложения. Выполнять из корня проекта."""

import ast
import io
import tokenize
from pathlib import Path


def count(path):
    """Исключить документацию и содержимое многострочного SQL.

    :param path: Путь к файлу Python.
    :return: Число логических строк и непустых физических строк кода.
    """
    source = path.read_text(encoding="utf-8")
    docs = set()
    data = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)):
            if ast.get_docstring(node) is not None:
                doc = node.body[0]
                docs.update(range(doc.lineno, doc.end_lineno + 1))
    logical = 0
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        line = token.start[0]
        if token.type == tokenize.NEWLINE and line not in docs:
            logical += 1
        if token.type == tokenize.STRING:
            data.update(range(line + 1, token.end[0] + 1))
    physical = 0
    for number, line in enumerate(source.splitlines(), start=1):
        if number in docs or number in data:
            continue
        if line.strip() and not line.lstrip().startswith("#"):
            physical += 1
    return logical, physical


if __name__ == "__main__":
    print("Файл          Логические   Физические")
    total = lines = 0
    for name in ("main.py", "storage.py", "ui.py"):
        amount, rows = count(Path(name))
        total += amount
        lines += rows
        print(f"{name:12} {amount:10} {rows:12}")
    print(f"{'Всего':12} {total:10} {lines:12}")
