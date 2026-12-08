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
    db.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))


if __name__ == "__main__":
    initialize(sqlite3.connect(os.environ["DB_PATH"]))
