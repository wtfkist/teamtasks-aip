"""Собрать локальный справочник HTML с помощью pydoc из корня проекта."""

import importlib
import inspect
import pydoc
import re
import sys
from html import escape
from pathlib import Path

TEMPLATE = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Задачи команды · Справочник Python</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#162c46;background:#eef3f8;
font:16px/1.6 "Segoe UI",sans-serif}header{background:#162c46;color:white}
main,header div{max-width:980px;margin:auto;padding:28px}
header b{color:#68edc1;letter-spacing:1px}h1,h2,h3{line-height:1.2}
nav{display:flex;flex-wrap:wrap;gap:12px}nav a{color:white;padding:5px 14px;
border:1px solid #6f98bd;text-decoration:none;border-radius:6px}
nav a:hover{background:#255cd6}h2{font-size:30px;margin:25px 0 8px}
h3{margin:32px 0 10px;color:#0b7056}dl{background:white;border-radius:10px;
border:1px solid #dae4ed;overflow:hidden}
dt{background:#f8fbff;padding:14px 20px;
color:#2551a5;overflow-wrap:anywhere;border-bottom:1px solid #e3ebf2;
font:16px/1.5 Consolas,monospace}dd{margin:0;padding:16px 20px}
span.code{line-height:1.8}em{color:#506883;font-style:normal}
a{color:#2256bf}code{color:#0a6658;font-size:15px}p{margin:8px 0}
@media print{body{background:white}dl{break-inside:avoid}nav{display:none}}
</style></head>
<body><header id="top"><div><b>ЗАДАЧИ КОМАНДЫ &nbsp; / &nbsp; PYDOC</b>
<h1>Справочник по коду</h1>
<nav><a href="#main">Запуск и действия</a><a href="#storage">База данных</a>
<a href="#ui">Интерфейс</a></nav></div></header><main>"""


def fields(html):
    """Выделить поля reST в HTML, созданном pydoc.

    :param str html: Описание функции или класса.
    :return: Фрагмент HTML с подписями на русском языке.
    """
    html = html.replace("&nbsp;", " ")
    html = re.sub(r"</?a\b[^>]*>", "", html)
    for field, name in (("ivar", "Поле"), ("raises", "Исключение"),
                        ("param", "Параметр")):
        html = re.sub(f":{field} ([^:]+):",
                      rf"<em>{name}</em> <code>\1</code> —", html)
    return html.replace(":return:", "<em>Результат</em> —")


def describe(module):
    """Сформировать раздел для собственных объектов одного модуля.

    :param module: Загруженный модуль приложения.
    :return: Описание модуля, классов, функций и методов в HTML.
    """
    name = module.__name__
    renderer = pydoc.HTMLDoc()
    parts = [f'<h2 id="{name}">{name}.py</h2>',
             f"<p>{escape(pydoc.getdoc(module))}</p>"]
    for obj in vars(module).values():
        if getattr(obj, "__module__", None) != name:
            continue
        if inspect.isfunction(obj):
            parts.append(fields(renderer.docroutine(obj)))
        elif inspect.isclass(obj):
            parts.append(f"<h3>Класс {obj.__name__}</h3>")
            doc = escape(pydoc.getdoc(obj)).replace("\n", "<br>")
            parts.append(fields(doc))
            for method in vars(obj).values():
                if inspect.isfunction(method):
                    parts.append(fields(renderer.docroutine(method)))
    parts.append('<p><a href="#top">К оглавлению ↑</a></p>')
    return "\n".join(parts)


if __name__ == "__main__":
    sys.path.insert(0, ".")
    sections = [describe(importlib.import_module(name))
                for name in ("main", "storage", "ui")]
    output = Path("docs/index.html")
    output.parent.mkdir(exist_ok=True)
    page = TEMPLATE + "\n".join(sections) + "</main></body></html>"
    output.write_text(page, encoding="utf-8", newline="\n")
    print(output.as_posix())
