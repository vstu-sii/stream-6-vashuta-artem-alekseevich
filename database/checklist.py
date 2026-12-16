"""Local SQLite storage operation for one designer confirmation."""

import sqlite3


def accept_batch(
    db: sqlite3.Connection, project_id, designer_id, proposals, expected_version, *, batch_id=None
):
    proposals = tuple(proposals)
    if not proposals or len(set(proposals)) != len(proposals):
        raise ValueError("select distinct proposals")
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("BEGIN IMMEDIATE")
    try:
        if batch_id is not None:
            previous = _check_analysis(
                db, project_id, batch_id, designer_id, proposals, expected_version
            )
            if previous is not None:
                db.commit()
                return previous
        elif db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='analysis_item'"
        ).fetchone() and any(
            db.execute("SELECT 1 FROM analysis_item WHERE proposal_id=?", (pid,)).fetchone()
            for pid in proposals
        ):
            raise ValueError("analysis requires batch_id")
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


def _check_analysis(db, project_id, batch_id, designer_id, proposals, expected_version):
    """Replay only the same designer's exact selection, even after later edits."""
    rows = db.execute(
        """
        SELECT i.proposal_id, a.base_number, c.number, v.approved_by
        FROM analysis_item i JOIN analysis a USING(project_id,batch_id)
        JOIN project_member m ON m.project_id=i.project_id
        LEFT JOIN checklist_change c ON c.proposal_id=i.proposal_id
        LEFT JOIN checklist_version v ON v.project_id=c.project_id AND v.number=c.number
        WHERE i.project_id=? AND i.batch_id=? AND m.user_id=? AND m.role='designer'
    """,
        (project_id, batch_id, designer_id),
    ).fetchall()
    if not rows or not set(proposals).issubset({row[0] for row in rows}):
        raise ValueError("unknown or unauthorized selection")
    if rows[0][1] != expected_version:
        raise ValueError("wrong base version")
    accepted = {pid: (number, owner) for pid, _, number, owner in rows if number is not None}
    if not accepted:
        return None
    if accepted != dict.fromkeys(proposals, (expected_version + 1, designer_id)):
        raise ValueError("batch already confirmed")
    return expected_version + 1
