import sqlite3

from flask import g

from config import Config


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(
            Config.DATABASE
        )

        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


def close_db(exception=None):
    db = g.pop(
        "db",
        None
    )

    if db is not None:
        db.close()