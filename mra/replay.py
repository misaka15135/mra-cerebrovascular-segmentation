"""Local review receipts. No model calls, new M1 branches or source edits during replay."""

from __future__ import annotations

import re
from pathlib import Path

from .common import array_hash, digest, read_json


class ReplayError(ValueError):
    """The archived review does not apply to the current evidence."""


def review_request(expert, evidence, log, *, caller="M4", operation=None, protected=None):
    """Keep compact evidence references instead of embedding ROI arrays in JSON."""
    issue = evidence["issue"]
    request = dict(
        expert=expert,
        caller=caller,
        parent=log["parent"],
        issue_id=issue["id"],
        segment_ids=issue["segment_ids"],
        node_ids=issue["node_ids"],
        roi_ras=issue["roi_ras"],
        question=issue["question"] if operation is None else operation,
        start_ijk=evidence["start_ijk"],
        roi_shape=list(evidence["mask"].shape),
        evidence_hashes={key: array_hash(evidence[key]) for key in ("tof", "p0", "mask")},
    )
    if expert == "M3":
        request["anchors"] = evidence["anchors"]
    if protected is not None:
        request["protected_hash"] = digest(protected)
    if log["route"]:
        request["previous_reply_hash"] = digest(log["route"][-1]["reply"])
    return request


def record_reply(log, request, answer):
    """Bind synchronous callbacks locally. Reject an explicitly mismatched response ID."""
    request_id = digest(request)
    if not isinstance(answer, dict) or answer.get("request_id", request_id) != request_id:
        raise ValueError("invalid response or mismatched request_id")
    entry = dict(expert=request["expert"], request=request, reply={**answer, "request_id": request_id})
    if entry["expert"] == "M1":
        entry["caller"] = request["caller"]
    log["route"].append(entry)


class Archive:
    """Replay one completed rule-based demo using its original parent versions."""

    def __init__(self, root, run_id):
        if not re.fullmatch(r"[0-9a-f]{32}", run_id):
            raise ReplayError("expected one local M4 run ID")
        self.run_id = run_id
        self.folder = Path(root) / "m4" / run_id
        self.start = read_json(self.folder / "start.json")
        self.result = read_json(self.folder / "export/result.json")
        if (
            not isinstance(self.start, dict)
            or not isinstance(self.result, dict)
            or self.start.get("run_id") != run_id
            or self.result.get("run_id") != run_id
            or self.start.get("receipt_format") != 1
            or self.start.get("demo") is not True
            or self.result.get("demo") is not True
            or self.start.get("full_audit") is not False
            or self.result.get("status") != "draft"
        ):
            raise ReplayError("replay requires a completed demo with rule-based screening and receipts")

    def tables(self, refs):
        version = refs["case_version"]
        if not isinstance(version, str) or not re.fullmatch(r"c_[0-9a-f]{64}", version):
            raise ReplayError("invalid archived case version")
        folder = self.folder / "versions" / version
        graph, labels = read_json(folder / "graph.json"), read_json(folder / "labels.json")
        if "c_" + digest([graph, labels]) != version:
            raise ReplayError("archived graph or labels changed")
        return graph, labels

    def begin(self, number, log):
        self.expected = read_json(self.folder / "attempts" / f"{number:05}.json")
        if any(self.expected[k] != log[k] for k in ("parent", "issue_id")):
            raise ReplayError("stale case version or issue")

    def answer(self, request, log):
        position = len(log["route"])
        if position >= len(self.expected["route"]):
            raise ReplayError("missing expert receipt")
        entry = self.expected["route"][position]
        if (
            not isinstance(entry, dict)
            or entry.get("expert") != request["expert"]
            or digest(entry.get("request")) != digest(request)
            or not isinstance(entry.get("reply"), dict)
            or entry["reply"].get("request_id") != digest(request)
        ):
            raise ReplayError("stale request, target or receipt ID")
        return entry["reply"]

    def image_answer(self, request, log, masks):
        answer = self.answer(request, log)
        call_id = answer["call_id"]
        if not isinstance(call_id, str) or not re.fullmatch(r"[0-9a-f]{32}", call_id):
            raise ReplayError("invalid M1 call ID")
        archived = read_json(masks.out / "calls" / f"{call_id}.json")
        if (
            digest(archived) != digest(answer)
            or answer["parent"] != request["parent"]["mask_version"]
            or answer["source"] != request["caller"]
            or answer["question"] != request["question"]
            or answer["issue_id"] != request["issue_id"]
            or answer["roi_ras"] != request["roi_ras"]
            or digest(answer["protected_ijk"]) != request["protected_hash"]
        ):
            raise ReplayError("M1 receipt does not match the recorded edit")
        if answer["committed"]:
            if answer["mask_version"] != "m_" + call_id:
                raise ReplayError("wrong M1 child version")
            masks.check_lineage(answer["mask_version"], read_json(masks.out / "handoff.json"))
        return answer

    def verify(self, log):
        if digest(self.expected) != digest(log):
            raise ReplayError("review route, candidate or validation outcome diverged")

    def finish(self, case, attempts, unresolved, history_hash):
        issues = read_json(self.folder / "export/issues.json")
        if (
            any(self.result[k] != value for k, value in case.refs().items())
            or attempts != self.result["attempts"]
            or len(unresolved) != self.result["unresolved"]
            or digest(issues) != digest(dict(**case.refs(), issues=unresolved))
            or self.result["history_hash"] != history_hash
        ):
            raise ReplayError("replayed case diverged from the recorded result")
