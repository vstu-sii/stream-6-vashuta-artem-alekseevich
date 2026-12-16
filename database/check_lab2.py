"""Regression checks for old checklist data and AI drafts. Run from repository root."""

import sqlite3
from pathlib import Path

from checklist import accept_batch
from initialize import initialize

directory = Path(__file__).parent
query = (directory / "checklist_at.sql").read_text(encoding="utf-8")
db = sqlite3.connect(":memory:")
# Recreate the narrower pre-LR2 status constraints and populate a confirmed version.
schema = (directory / "schema.sql").read_text(encoding="utf-8")
legacy = schema.split("CREATE UNIQUE INDEX IF NOT EXISTS proposal_project_id")[0]
legacy = legacy.replace(", 'changed'", "").replace(", 'needs_clarification'", "")
db.executescript(legacy + "COMMIT;")
db.executescript("""
    INSERT INTO project VALUES (1,'demo'),(2,'other');
    INSERT INTO project_member VALUES (1,'D','designer'),(1,'C','client');
    INSERT INTO message VALUES (1,1,'white'),(2,1,'blue'),(3,1,'green'),(4,2,'secret');
    INSERT INTO edit VALUES (1,1);
    INSERT INTO proposal VALUES (1,1,1,1,0,'active','white');
""")
assert accept_batch(db, 1, "D", [1], 0) == 1
initialize(db)
initialize(db)


def reject(operation):
    try:
        operation()
    except (ValueError, sqlite3.IntegrityError):
        db.rollback()
    else:
        raise AssertionError("invalid operation succeeded")


db.executescript("""
    INSERT INTO analysis VALUES (1,'B1',1,1,'hash1','{"clarifications":["blue or green?"]}');
    INSERT INTO batch_message VALUES (1,'B1',0,2,'A'),(1,'B1',1,3,'B');
    INSERT INTO proposal VALUES (2,1,1,2,1,'needs_clarification','white');
    INSERT INTO analysis_item VALUES (1,'B1','R1',2,'changed');
    INSERT INTO proposal_source VALUES (1,2,2,'blue'),(1,2,3,'green');
""")
reject(lambda: db.execute("INSERT INTO proposal_source VALUES (1,2,4,'secret')"))
reject(lambda: db.execute("INSERT INTO proposal_source VALUES (1,2,2,'wrong')"))
reject(lambda: db.execute("INSERT INTO analysis VALUES (1,'B1',2,1,'other','{}')"))
reject(lambda: accept_batch(db, 1, "C", [2], 1, batch_id="B1"))
reject(lambda: accept_batch(db, 1, "D", [2], 1))
assert accept_batch(db, 1, "D", [2], 1, batch_id="B1") == 2
db.executescript("""
    INSERT INTO analysis VALUES (1,'B2',2,2,'hash2','{}');
    INSERT INTO proposal VALUES (3,1,1,2,2,'changed','blue');
    INSERT INTO analysis_item VALUES (1,'B2','R1',3,'changed');
""")
reject(lambda: accept_batch(db, 1, "D", [3], 2, batch_id="B2"))
db.executescript("INSERT INTO proposal_source VALUES (1,3,2,'blue');")
assert accept_batch(db, 1, "D", [3], 2, batch_id="B2") == 3
assert accept_batch(db, 1, "D", [2], 1, batch_id="B1") == 2
assert db.execute("SELECT COUNT(*) FROM checklist_version").fetchone()[0] == 3
for version, expected in [(1, ["white"]), (2, []), (3, ["blue"])]:
    assert [r[1] for r in db.execute(query, {"project_id": 1, "number": version})] == expected
assert db.execute("PRAGMA foreign_key_check").fetchall() == []
db.close()
print("PASS migration, scope, citations, roles, transitions, approval replay, history")
