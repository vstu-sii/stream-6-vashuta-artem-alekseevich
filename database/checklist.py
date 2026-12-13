"""Local SQLite storage operation for one designer confirmation."""
import sqlite3


def accept_batch(db: sqlite3.Connection, project_id, designer_id, proposals, expected_version):
    proposals = tuple(proposals)
    if not proposals or len(set(proposals)) != len(proposals):
        raise ValueError("select distinct proposals")
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("BEGIN IMMEDIATE")
    try:
        current = db.execute(
            "SELECT COALESCE(MAX(number), 0) FROM checklist_version WHERE project_id=?",
            (project_id,),
        ).fetchone()[0]
        if current != expected_version:
            raise ValueError("stale checklist")
        number = current + 1
        db.execute(
            "INSERT INTO checklist_version (project_id, number, approved_by, approved_at) "
            "VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
            (project_id, number, designer_id),
        )
        for proposal_id in proposals:
            item = db.execute(
                "SELECT edit_id, base_version FROM proposal WHERE id=? AND project_id=?",
                (proposal_id, project_id),
            ).fetchone()
            if item is None:
                raise ValueError("unknown proposal")
            edit_id, base_version = item
            db.execute(
                "INSERT INTO checklist_change VALUES (?, ?, ?, ?, ?)",
                (project_id, number, proposal_id, edit_id, base_version + 1),
            )
            db.execute("INSERT INTO approval VALUES (?, ?)", (proposal_id, designer_id))
        db.commit()
        return number
    except BaseException:
        db.rollback()
        raise
