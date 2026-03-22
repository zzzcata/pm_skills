import os
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import RealDictCursor
from flask import g

def get_db():
    if "db" not in g:
        g.db = psycopg2.connect(os.environ["DATABASE_URL"])
    return g.db

def close_db(_e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

@contextmanager
def dict_cursor():
    cur = get_db().cursor(cursor_factory=RealDictCursor)
    try:
        yield cur
    finally:
        cur.close()
