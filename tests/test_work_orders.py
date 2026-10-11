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

    def test_retired_ready_ticket_cannot_be_claimed(self):
        path, ticket = work.read_tickets(self.root)["WO-A"]
        for lifecycle in ("reference", "superseded"):
            ticket.update(status="ready", lifecycle=lifecycle)
            work.write_json(path, ticket)
            with self.assertRaises(RuntimeError):
                work.claim(self.root, "WO-A", "alice")
            self.assertFalse(work.lock_path(self.root, "WO-A").exists())
            self.assertEqual(work.read_tickets(self.root)["WO-A"][1]["status"], "ready")

    def test_retiring_blocker_does_not_fake_dependency_completion(self):
        path, ticket = work.read_tickets(self.root)["WO-A"]
        ticket.update(status="blocked", lifecycle="reference", blocker="old source absent")
        work.write_json(path, ticket)
        with self.assertRaises(RuntimeError):
            work.claim(self.root, "WO-C", "alice")
        self.assertEqual(work.read_tickets(self.root)["WO-A"][1]["blocker"], "old source absent")

    def test_parallel_work_can_start_but_signoff_requires_upstream_delivery(self):
        path, ticket = work.read_tickets(self.root)["WO-B"]
        ticket.update(write_paths=["metrics"], completion_dependencies=["WO-A"])
        work.write_json(path, ticket)
        work.claim(self.root, "WO-B", "metrics-owner")
        proof = self.root / "proof.json"
        proof.write_text("{}", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            work.finish(self.root, "WO-B", "metrics-owner", "done", "proof.json")
        self.assertTrue(work.lock_path(self.root, "WO-B").exists())
        work.claim(self.root, "WO-A", "data-owner")
        work.finish(self.root, "WO-A", "data-owner", "done", "proof.json")
        work.finish(self.root, "WO-B", "metrics-owner", "done", "proof.json")

    def test_board_separates_history_and_next_has_only_active_tickets(self):
        for tid, (path, ticket) in work.read_tickets(self.root).items():
            ticket.update(title=tid, priority=0, role="test")
            if tid == "WO-B":
                ticket.update(lifecycle="superseded")
            work.write_json(path, ticket)
        work.board(self.root)
        rendered = (self.root / "work_orders/README.md").read_text(encoding="utf-8")
        live, history = rendered.split("## 历史参考与被替代工单")
        self.assertNotIn("[WO-B]", live)
        self.assertIn("[WO-B]", history)
        tickets = work.read_tickets(self.root)
        self.assertEqual([tid for tid, (_, t) in tickets.items() if work.ready(self.root, t, tickets)], ["WO-A"])

if __name__ == "__main__":
    unittest.main()
