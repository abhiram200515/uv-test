"""
All the database work lives here (Lesson 12).

Keeping the database code in its own file makes app.py shorter and easier to
read. app.py just imports these functions and uses them.
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path


# Our database file. It stores every review we ever analyze.
DB_FILE = Path(__file__).with_name("feedback.db")


def init_db():
    """Create the feedback table the first time we run."""
    with closing(sqlite3.connect(DB_FILE)) as conn:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY,
                    review TEXT,
                    label TEXT,
                    score INTEGER,
                    theme TEXT,
                    service TEXT NOT NULL DEFAULT 'Dining',
                    themes TEXT NOT NULL DEFAULT '[]'
                )
                """
            )
            columns = {
                row[1] for row in conn.execute("PRAGMA table_info(feedback)")
            }
            if "service" not in columns:
                conn.execute(
                    "ALTER TABLE feedback "
                    "ADD COLUMN service TEXT NOT NULL DEFAULT 'Dining'"
                )
            if "themes" not in columns:
                conn.execute(
                    "ALTER TABLE feedback "
                    "ADD COLUMN themes TEXT NOT NULL DEFAULT '[]'"
                )

            old_themes = conn.execute(
                "SELECT id, theme FROM feedback WHERE themes = '[]'"
            ).fetchall()
            for feedback_id, theme in old_themes:
                themes = [theme] if theme else []
                conn.execute(
                    "UPDATE feedback SET themes = ? WHERE id = ?",
                    (json.dumps(themes), feedback_id),
                )


def save_results(results):
    """Write all analyzed reviews into the database."""
    with closing(sqlite3.connect(DB_FILE)) as conn:
        with conn:
            for result in results:
                themes = list(dict.fromkeys(result["themes"]))
                conn.execute(
                    """
                    INSERT INTO feedback (
                        review, label, score, theme, service, themes
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        result["review"],
                        result["label"],
                        result["score"],
                        themes[0],
                        result.get("service", "Dining"),
                        json.dumps(themes),
                    ),
                )


def load_history():
    """Read every review we have saved so far."""
    with closing(sqlite3.connect(DB_FILE)) as conn:
        return conn.execute(
            "SELECT review, label, score, themes, service FROM feedback"
        ).fetchall()
