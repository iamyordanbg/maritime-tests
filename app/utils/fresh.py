"""
app/utils/fresh.py
==================
Страница, която браузърът не пази: при връщане назад от тест идва направо новата, не старата с бутони, които после се сменят.
"""
from flask import make_response


def fresh(html):
    res = make_response(html)
    res.headers['Cache-Control'] = 'no-store'
    return res
