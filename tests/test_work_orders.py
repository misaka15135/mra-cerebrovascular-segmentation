"""Verify exclusion, dependency gating and evidence requirements in isolated roots."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("work_orders", Path(__file__).resolve().parents[1] / "tools/work_orders.py")
work = importlib.util.module_from_spec(spec)
spec.loader.exec_module(work)

class TicketClaims(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for tid, deps, paths in [("WO-A", [], ["src/data"]), ("WO-B", [], ["src/data/parser"]), ("WO-C", ["WO-A"], ["src/model"])]:
            folder = self.root / "work_orders" / tid
            folder.mkdir(parents=True)
            (folder / "ticket.json").write_text(json.dumps({"id": tid, "status": "todo", "dependencies": deps, "write_paths": paths}), encoding="utf-8")
    def tearDown(self):
        self.temp.cleanup()
    def test_exclusive_claim_and_wrong_owner(self):
        work.claim(self.root, "WO-A", "alice")
        with self.assertRaises(RuntimeError):
            work.claim(self.root, "WO-A", "bob")
        with self.assertRaises(RuntimeError):
            work.finish(self.root, "WO-A", "bob", "ready", "")
    def test_overlapping_paths_blocked_but_independent_dependency_opens(self):
        work.claim(self.root, "WO-A", "alice")
        with self.assertRaises(RuntimeError):
            work.claim(self.root, "WO-B", "bob")
        with self.assertRaises(RuntimeError):
            work.claim(self.root, "WO-C", "bob")
        (self.root / "proof.json").write_text("{}", encoding="utf-8")
        work.finish(self.root, "WO-A", "alice", "done", "proof.json")
        work.claim(self.root, "WO-C", "bob")
    def test_done_requires_evidence_and_lock_survives_failure(self):
        work.claim(self.root, "WO-A", "alice")
        with self.assertRaises(RuntimeError):
            work.finish(self.root, "WO-A", "alice", "done", "missing.json")
        self.assertTrue(work.lock_path(self.root, "WO-A").exists())
        work.finish(self.root, "WO-A", "alice", "blocked", "", "source missing")
        self.assertFalse(work.lock_path(self.root, "WO-A").exists())
    def test_lock_path_traversal_rejected(self):
        with self.assertRaises(ValueError):
            work.acquire(self.root, "../outside", "alice")
        with self.assertRaises(ValueError):
            work.acquire(self.root, "valid", "")

if __name__ == "__main__":
    unittest.main()
