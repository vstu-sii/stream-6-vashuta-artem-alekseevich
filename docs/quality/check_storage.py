"""Quality checks for the Delivery SQLite design; no API, LLM or network calls."""
import argparse
import importlib.util
import sqlite3
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DB_DIR = ROOT / "database"


def load_accept_batch():
    spec = importlib.util.spec_from_file_location("delivery_checklist", DB_DIR / "checklist.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.accept_batch


class StorageChecks(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript((DB_DIR / "schema.sql").read_text(encoding="utf-8"))
        self.query = (DB_DIR / "checklist_at.sql").read_text(encoding="utf-8")
        self.accept = load_accept_batch()
        self.db.executescript("""
            INSERT INTO project VALUES (1,'demo'),(2,'other');
            INSERT INTO message VALUES (1,1,'blue'),(2,1,'beige'),(3,2,'other');
            INSERT INTO project_member VALUES (1,'D','designer'),(1,'C','client'),(2,'X','designer');
            INSERT INTO edit VALUES (1,1),(2,1),(3,2);
            INSERT INTO proposal VALUES
              (1,1,1,1,0,'active','blue'),(2,1,2,1,0,'active','logo'),
              (3,1,1,2,1,'active','beige'),(4,1,2,2,0,'cancelled','logo'),
              (5,1,2,2,1,'cancelled','logo'),(6,2,3,3,0,'active','other');
        """)
        self.assertEqual(self.accept(self.db, 1, 'D', [1, 2], 0), 1)

    def read_version(self, number):
        return self.db.execute(self.query, {'project_id': 1, 'number': number}).fetchall()

    def snapshot(self):
        return tuple(self.db.execute(f"SELECT * FROM {table} ORDER BY 1,2").fetchall()
                     for table in ('approval', 'revision', 'checklist_change', 'checklist_version'))

    def test_unaccepted_proposals_do_not_change_working_version(self):
        self.assertEqual(self.read_version(1), [(1, 'blue', 1), (2, 'logo', 1)])
        self.assertEqual(self.read_version(2), [])

    def test_confirm_new_version_and_keep_history(self):
        self.assertEqual(self.accept(self.db, 1, 'D', [3, 5], 1), 2)
        self.assertEqual(self.read_version(1), [(1, 'blue', 1), (2, 'logo', 1)])
        self.assertEqual(self.read_version(2), [(1, 'beige', 2)])
        metadata = self.db.execute('SELECT approved_by, datetime(approved_at) FROM checklist_version WHERE project_id=1 ORDER BY number').fetchall()
        self.assertEqual(len(metadata), 2)
        self.assertTrue(all(author == 'D' and stamp for author, stamp in metadata))
        self.assertEqual(self.db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_stale_second_proposal_rolls_back_whole_batch(self):
        before = self.snapshot()
        with self.assertRaises(sqlite3.IntegrityError):
            self.accept(self.db, 1, 'D', [3, 4], 1)
        self.assertEqual(before, self.snapshot())

    def test_client_or_other_designer_cannot_confirm(self):
        for actor in ('C', 'X'):
            with self.subTest(actor=actor):
                before = self.snapshot()
                with self.assertRaises(sqlite3.IntegrityError):
                    self.accept(self.db, 1, actor, [3], 1)
                self.assertEqual(before, self.snapshot())

    def test_foreign_proposal_rolls_back(self):
        before = self.snapshot()
        with self.assertRaises(ValueError):
            self.accept(self.db, 1, 'D', [3, 6], 1)
        self.assertEqual(before, self.snapshot())

    def test_stale_checklist_and_replay_do_not_duplicate_versions(self):
        self.assertEqual(self.accept(self.db, 1, 'D', [3], 1), 2)
        before = self.snapshot()
        with self.assertRaises(ValueError):
            self.accept(self.db, 1, 'D', [3], 1)
        self.assertEqual(before, self.snapshot())
        # API-level idempotency (returning the prior success) is a separate test.

    def test_duplicate_proposal_does_not_create_version(self):
        before = self.snapshot()
        with self.assertRaises(ValueError):
            self.accept(self.db, 1, 'D', [3, 3], 1)
        self.assertEqual(before, self.snapshot())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo-root', type=Path, default=ROOT)
    args = parser.parse_args()
    DB_DIR = args.repo_root.resolve() / 'database'
    unittest.main(argv=[__file__], verbosity=2)
