"""Validate ticket dependency DAG, completion evidence and research records."""
from pathlib import Path
import json
import sys
from work_orders import read_tickets

ROOT = Path(__file__).resolve().parents[1]

def main():
    tickets = read_tickets(ROOT)
    errors = []
    visiting, visited = set(), set()
    def visit(tid):
        if tid in visiting:
            errors.append(f"Dependency cycle: {tid}")
            return
        if tid in visited:
            return
        visiting.add(tid)
        for dep in tickets[tid][1]["dependencies"]:
            if dep not in tickets:
                errors.append(f"Missing dependency: {tid}->{dep}")
            else:
                visit(dep)
        visiting.remove(tid)
        visited.add(tid)
    for tid, (path, t) in tickets.items():
        visit(tid)
        if t["status"] not in {"todo", "ready", "in_progress", "blocked", "done"}:
            errors.append(f"Invalid status: {tid}")
        if t["status"] == "done" and not (ROOT / t["evidence"]).is_file():
            errors.append(f"Missing completion evidence: {tid}")
        for name in ("task.md", "log.md"):
            if not (path.parent / name).is_file():
                errors.append(f"Missing {tid}/{name}")
        for relative in t["write_paths"]:
            target = (ROOT / relative).resolve()
            if not target.is_relative_to(ROOT):
                errors.append(f"Write path escapes root: {tid}/{relative}")
    papers = json.loads((ROOT / "research/literature.json").read_text(encoding="utf-8"))["entries"]
    if len({p["id"] for p in papers}) != len(papers):
        errors.append("Duplicate literature ID")
    for p in papers:
        for field in ("url", "read_level", "limitations", "action", "ticket"):
            if not p.get(field):
                errors.append(f"Incomplete source {p['id']}: {field}")
        if p["ticket"] not in tickets:
            errors.append(f"Invalid paper ticket: {p['id']}")
    print(json.dumps({"tickets": len(tickets), "literature": len(papers), "errors": errors}, ensure_ascii=False, indent=2))
    return bool(errors)

if __name__ == "__main__":
    sys.exit(main())
