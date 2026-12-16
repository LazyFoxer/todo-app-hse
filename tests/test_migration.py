"""Upgrade and roll back a populated database isolated from the app."""

import os
import sqlite3
import subprocess
import sys


def test_migration(tmp_path):
    path = tmp_path / "old.db"

    def migrate(action, revision):
        subprocess.run(
            [sys.executable, "-m", "alembic", action, revision],
            check=True,
            env=dict(os.environ, DATABASE_URL=f"sqlite:///{path}"),
        )

    migrate("upgrade", "0001")
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO users VALUES (1,'A','B','demo','hash',0)")
        db.execute("INSERT INTO categories VALUES (3,1,'Study')")
        db.execute("INSERT INTO tasks VALUES (7,1,3,'T','',1,2,NULL,45)")
    migrate("upgrade", "head")
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT * FROM task_categories").fetchall() == [
            (7, 3)
        ]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    migrate("downgrade", "0001")
    with sqlite3.connect(path) as db:
        assert db.execute(
            "SELECT category_id,completed,duration_minutes FROM tasks"
        ).fetchall() == [(3, 1, 45)]
