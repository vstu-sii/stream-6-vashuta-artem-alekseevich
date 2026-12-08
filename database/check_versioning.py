"""Run from the repository root: python database/check_versioning.py."""
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from checklist import accept_batch

directory = Path(__file__).parent
schema = (directory / "schema.sql").read_text()
query = (directory / "checklist_at.sql").read_text()
with TemporaryDirectory() as tmp:
    path = Path(tmp) / "check.sqlite"
    db = sqlite3.connect(path)
    db.executescript(schema)
    db.executescript("""
        INSERT INTO project VALUES (1,'demo');
        INSERT INTO message VALUES (1,1,'demo');
        INSERT INTO project_member VALUES (1,'D','designer');
        INSERT INTO edit VALUES (1,1),(2,1),(3,1);
        INSERT INTO proposal VALUES
          (1,1,1,1,0,'active','left'),(2,1,2,1,0,'active','frame'),
          (3,1,1,1,1,'active','center'),(4,1,2,1,0,'cancelled','frame'),
          (5,1,2,1,1,'cancelled','frame'),(6,1,3,1,0,'active','logo');
    """)
    assert accept_batch(db, 1, 'D', [1, 2, 6], 0) == 1
    try:
        accept_batch(db, 1, 'D', [3, 4], 1)
    except sqlite3.IntegrityError as exc:
        assert str(exc) == 'stale proposal'
    else:
        raise AssertionError("stale batch accepted")
    for table, count in [('approval',3), ('revision',3), ('checklist_change',3),
                         ('checklist_version',1)]:
        assert db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0] == count
    print("PASS stale proposal in second position: entire batch rolled back")
    assert accept_batch(db, 1, 'D', [3, 5], 1) == 2
    db.close()
    db = sqlite3.connect(path)
    for number, expected in [(1,['left','frame','logo']), (2,['center','logo'])]:
        rows = db.execute(query, {'project_id':1,'number':number}).fetchall()
        assert [row[1] for row in rows] == expected
        print(f"PASS restored checklist v{number}: {expected}")
    metadata = db.execute(
        "SELECT approved_by, datetime(approved_at) FROM checklist_version ORDER BY number"
    ).fetchall()
    assert len(metadata) == 2 and all(user == 'D' and stamp for user, stamp in metadata)
    print("PASS both confirmed versions retain designer and UTC timestamp")
    assert db.execute('PRAGMA foreign_key_check').fetchall() == []
    db.close()
