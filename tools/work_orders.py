"""Dependency-aware, exclusive ticket claims for people and agents.

Examples: python tools/work_orders.py next
          python tools/work_orders.py claim WO-003 --owner data-alice
          python tools/work_orders.py finish WO-003 --owner data-alice --status done --evidence artifacts/WO-003/run/report.json
No expired lock is silently stolen. Locks are local, not a distributed filesystem service.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]

def now():
    return datetime.now(timezone.utc).isoformat()

def read_tickets(root):
    return {t["id"]: (path, t) for path in (root / "work_orders").glob("*/ticket.json")
            for t in [json.loads(path.read_text(encoding="utf-8"))]}

def write_json(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)

def lock_path(root, name):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise ValueError("Invalid lock name")
    return root / "work_orders/.claims" / name

def acquire(root, name, owner):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner):
        raise ValueError("Owner must contain only ASCII letters, numbers, dot, dash or underscore")
    path = lock_path(root, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.mkdir()
    except FileExistsError:
        raise RuntimeError(f"Already claimed: {name}; inspect lock, never auto-steal")
    try:
        write_json(path / "owner.json", {"owner": owner, "created_utc": now()})
    except BaseException:
        path.rmdir()
        raise
    return path

def release(root, name, owner):
    path = lock_path(root, name)
    meta = json.loads((path / "owner.json").read_text(encoding="utf-8"))
    if meta["owner"] != owner:
        raise RuntimeError("Lock owner mismatch")
    (path / "owner.json").unlink()
    path.rmdir()

@contextmanager
def selection_lock(root, owner):
    acquire(root, "selection", owner)
    try:
        yield
    finally:
        release(root, "selection", owner)

def active(ticket):
    """Lifecycle is orthogonal to execution status; retirement never fakes done."""
    return ticket.get("lifecycle", "active") == "active"

def ready(root, ticket, tickets):
    return active(ticket) and ticket["status"] in {"todo", "ready"} and all(
        tickets[d][1]["status"] == "done" for d in ticket["dependencies"]
    ) and not lock_path(root, ticket["id"]).exists()

def conflict(a, b):
    if a.get("resource") and a.get("resource") == b.get("resource"):
        return True
    return any(x == y or x.startswith(y.rstrip("/") + "/") or y.startswith(x.rstrip("/") + "/")
               for x in a.get("write_paths", []) for y in b.get("write_paths", []))

def claim(root, ticket_id, owner):
    with selection_lock(root, owner):
        tickets = read_tickets(root)
        path, ticket = tickets[ticket_id]
        if not ready(root, ticket, tickets):
            raise RuntimeError("Ticket is not ready; inspect dependencies/status/claim")
        for other_id, (_, other) in tickets.items():
            if other_id != ticket_id and lock_path(root, other_id).exists() and conflict(ticket, other):
                raise RuntimeError(f"Write path or resource conflict: {other_id}")
        acquire(root, ticket_id, owner)
        try:
            ticket.update(status="in_progress", owner=owner, updated_utc=now())
            write_json(path, ticket)
        except BaseException:
            release(root, ticket_id, owner)
            raise

def finish(root, ticket_id, owner, status, evidence, reason=""):
    with selection_lock(root, owner):
        path, ticket = read_tickets(root)[ticket_id]
        meta = json.loads((lock_path(root, ticket_id) / "owner.json").read_text(encoding="utf-8"))
        if meta["owner"] != owner or ticket.get("owner") != owner:
            raise RuntimeError("Only the owner can finish a ticket")
        if status == "done":
            tickets = read_tickets(root)
            if any(tickets[d][1]["status"] != "done" for d in ticket.get("completion_dependencies", [])):
                raise RuntimeError("Completion dependency is not done; implementation may proceed but delivery cannot be signed")
            if not evidence or not (root / evidence).exists():
                raise RuntimeError("Done requires existing local evidence")
        if status == "blocked" and not reason:
            raise RuntimeError("Blocked requires a concrete reason")
        ticket.update(status=status, owner=None, updated_utc=now(), evidence=evidence, blocker=reason)
        write_json(path, ticket)
        release(root, ticket_id, owner)

def board(root):
    tickets = read_tickets(root)
    rows = ["# 工单看板", "", "`ticket.json` 是状态事实源；此表由 `tools/work_orders.py board` 生成。协作规则见 [WORKFLOW](WORKFLOW.md)。", "",
            "当前路线： [outcome-v2](../research/04_roadmap.md)。先读活动队列；历史材料仅作参考。", ""]
    sections = [
        ("活动队列", lambda t: active(t) and t["status"] != "done"),
        ("已完成基础与交付", lambda t: active(t) and t["status"] == "done"),
        ("历史参考与被替代工单（不调度）", lambda t: not active(t)),
    ]
    for title, include in sections:
        rows.extend([f"## {title}", "", "| ID | 工单 | 状态 | 优先级 | 依赖 | 角色 | 生命周期 |", "| --- | --- | --- | --- | --- | --- | --- |", ])
        for tid, (path, t) in sorted(tickets.items()):
            if include(t):
                state = "ready" if ready(root, t, tickets) else t["status"]
                deps = ', '.join(t['dependencies']) or '—'
                if t.get('completion_dependencies'):
                    deps += '; 签收: ' + ', '.join(t['completion_dependencies'])
                rows.append(f"| {tid} | [{t['title']}]({path.parent.name}/task.md) | {state} | {t['priority']} | {deps} | {t['role']} | {t.get('lifecycle', 'active')} |")
        rows.append("")
    (root / "work_orders/README.md").write_text("\n".join(rows).rstrip() + "\n", encoding="utf-8")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["next", "claim", "finish", "board", "lock", "unlock"])
    parser.add_argument("id", nargs="?")
    parser.add_argument("--owner", default="")
    parser.add_argument("--status", choices=["done", "blocked", "ready"], default="done")
    parser.add_argument("--evidence", default="")
    parser.add_argument("--reason", default="")
    args = parser.parse_args()
    if args.command == "next":
        tickets = read_tickets(ROOT)
        selected = sorted([t for _, t in tickets.values() if ready(ROOT, t, tickets)], key=lambda t: (t["priority"], t["id"]))
        print(json.dumps(selected, ensure_ascii=False, indent=2))
    elif args.command == "board":
        with selection_lock(ROOT, args.owner or "board-generator"):
            board(ROOT)
    elif args.command == "claim":
        claim(ROOT, args.id, args.owner)
    elif args.command == "finish":
        finish(ROOT, args.id, args.owner, args.status, args.evidence, args.reason)
    elif args.command == "lock":
        acquire(ROOT, args.id, args.owner)
    else:
        release(ROOT, args.id, args.owner)

if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, KeyError, ValueError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
