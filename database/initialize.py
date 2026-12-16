"""Initialize the local database, upgrading checklist versions created before audit fields."""

import os
import sqlite3
from pathlib import Path


def initialize(db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        columns = {row[1] for row in db.execute("PRAGMA table_info(checklist_version)")}
        if columns and "approved_by" not in columns:
            db.execute("ALTER TABLE checklist_version ADD COLUMN approved_by TEXT")
            db.execute("ALTER TABLE checklist_version ADD COLUMN approved_at TEXT")
            db.execute("""
                UPDATE checklist_version AS v SET approved_by = (
                    SELECT CASE WHEN COUNT(DISTINCT a.designer_id) = 1 THEN MIN(a.designer_id) END
                    FROM checklist_change c JOIN approval a ON a.proposal_id = c.proposal_id
                    WHERE c.project_id = v.project_id AND c.number = v.number
                ) WHERE v.number > 0
            """)
    directory = Path(__file__).parent
    schema = (directory / "schema.sql").read_text(encoding="utf-8")
    # Rebuild CHECK constraints inside one transaction, preserving child references.
    db.execute("PRAGMA foreign_keys = OFF")
    try:
        db.executescript("BEGIN IMMEDIATE;")
        old = db.execute("SELECT sql FROM sqlite_master WHERE name='proposal'").fetchone()
        statements = ""
        if old and "needs_clarification" not in old[0]:
            statements = (directory / "migrations/004_states.sql").read_text(encoding="utf-8")
        statements += schema.split("BEGIN;", 1)[1].rsplit("COMMIT;", 1)[0]
        # executescript would implicitly commit the existing transaction.
        query = ""
        for line in statements.splitlines(keepends=True):
            query += line
            if sqlite3.complete_statement(query):
                db.execute(query)
                query = ""
        if query.strip() or db.execute("PRAGMA foreign_key_check").fetchone():
            raise sqlite3.IntegrityError("incomplete migration or broken references")
        db.commit()
    finally:
        if db.in_transaction:
            db.rollback()
        db.execute("PRAGMA foreign_keys = ON")


if __name__ == "__main__":
    initialize(sqlite3.connect(os.environ["DB_PATH"]))
