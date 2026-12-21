import json
import sqlite3
from contextlib import contextmanager

from email_validator import validate_email

from src.config import DB

STATES = ["Open", "In progress", "Resolved"]


@contextmanager
def connect(path=DB):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS cases(
    ref TEXT PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
    email TEXT, question TEXT, reason TEXT, context TEXT,
    status TEXT DEFAULT 'Open', notes TEXT DEFAULT '')""")
            db.execute(
                "CREATE TABLE IF NOT EXISTS feedback (id TEXT PRIMARY KEY, helpful INTEGER, sources TEXT)"
            )
            yield db
    finally:
        db.close()


def submit(ref, email, question, reason, context, path=DB):
    email = validate_email(email, check_deliverability=False).normalized
    if not question.strip():
        raise ValueError("Enter a question for support.")
    with connect(path) as db:
        db.execute(
            "INSERT OR IGNORE INTO cases(ref,email,question,reason,context) VALUES(?,?,?,?,?)",
            (ref, email, question.strip(), reason, json.dumps(context)),
        )
    return ref


def cases(path=DB):
    with connect(path) as db:
        return [
            dict(r)
            for r in db.execute("SELECT * FROM cases ORDER BY created DESC,rowid DESC")
        ]


def update(ref, status, notes, path=DB):
    with connect(path) as db:
        current = db.execute("SELECT status FROM cases WHERE ref=?", (ref,)).fetchone()[
            0
        ]
        if STATES.index(status) - STATES.index(current) not in (0, 1):
            raise ValueError("Refresh this request to see its current status.")
        db.execute(
            "UPDATE cases SET status=?,notes=? WHERE ref=?", (status, notes, ref)
        )


def feedback(key, value, ids):
    with connect() as db:
        db.execute(
            "INSERT OR REPLACE INTO feedback VALUES(?,?,?)",
            (key, value, json.dumps(ids)),
        )
