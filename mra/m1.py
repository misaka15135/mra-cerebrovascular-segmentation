"""Connected-component queue, local expert interface and immutable mask history."""

from __future__ import annotations

import re
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

import nibabel as nib
import numpy as np
from scipy import ndimage as ndi

from .common import (
    array_hash,
    binary,
    box_ras,
    box_slices,
    check_grid,
    ijk,
    load_volume,
    metadata,
    read_json,
    save_nii,
    write_json,
)

QUESTION = "目标小分量是误分、需连接的血管，还是证据不足应保留？"


def components(mask, model, margin=3, connectivity=26):
    if connectivity not in (6, 18, 26) or not isinstance(margin, int) or margin < 0:
        raise ValueError("use connectivity 6/18/26 and a nonnegative voxel margin")
    structure = ndi.generate_binary_structure(3, {6: 1, 18: 2, 26: 3}[connectivity])
    labels, _ = ndi.label(mask, structure)
    rows = []
    for index, box in enumerate(ndi.find_objects(labels), 1):
        pts = np.argwhere(labels[box] == index)
        low = np.array([s.start for s in box])
        high = np.array([s.stop for s in box])
        dist = np.sum((pts - pts.mean(0)) ** 2, axis=1)
        center = low + pts[dist.argmin()]  # IJK order breaks ties
        start = np.maximum(0, low - margin)
        stop = np.minimum(mask.shape, high + margin)
        rows.append(
            dict(
                id_ijk=center.tolist(),
                volume=len(pts),
                bounds_ijk=[low.tolist(), (high - 1).tolist()],
                roi_ras=box_ras(model, start, stop),
            )
        )
    return sorted(rows, key=lambda r: (r["volume"], r["id_ijk"]))


def demo_expert(context):
    """One deliberately simple policy, enabled only by explicit request."""
    row = context["component"]
    if row and row["volume"] == 1 and context["mask"].sum() == 1:
        return dict(negative_ijk=[row["id_ijk"]], reason="演示规则，去除孤立单体素")
    return dict(reason="演示规则无充分依据，保留父版")


class PromptedExpert:
    """Connect an ROI-local point provider and an interactive segmenter on the same grid."""

    def __init__(self, prompt, segment):
        self.prompt, self.segment = prompt, segment

    def __call__(self, context):
        points = self.prompt(context)
        patch = context["mask"]
        pos = ijk(points.get("positive_local", []), patch.shape)
        neg = ijk(points.get("negative_local", []), patch.shape)
        response = dict(reason=points["reason"])
        if len(pos) or len(neg):
            result = self.segment(context["tof"], patch, pos, neg)
            start = context["start_ijk"]
            response.update(
                positive_ijk=(pos + start).tolist(),
                negative_ijk=(neg + start).tolist(),
                patch=binary(result, patch.shape),
            )
        return response


def validate_change(parent, candidate, roi, protected):
    child = binary(candidate, parent.shape)
    changed = child != parent
    count = int(changed.sum())
    return dict(
        inside_roi=int(changed[roi].sum()) == count,
        protected=bool(child[tuple(protected.T)].all()),
        different=array_hash(parent) != array_hash(child),
        changed_voxels=count,
    )


class Masks:
    def __init__(self, root):
        self.root = Path(root)
        self.space, self.initial = metadata(root)
        self.model = self.space["model"]
        self.out = self.root / "m1"
        self.tof = load_volume(root, "aligned", self.model, self.space["aligned_hash"])
        self.p0 = load_volume(root, "P0", self.model, self.initial["probability_hash"])
        self.tof.flags.writeable = self.p0.flags.writeable = False

    def path(self, version):
        if version == "B0":
            return self.root / "s0/B0.nii.gz"
        if not re.fullmatch(r"m_[0-9a-f]{32}", version):
            raise ValueError("invalid mask version")
        return self.out / "masks" / version / "mask.nii.gz"

    def load(self, version):
        path = self.path(version)
        meta = self.initial if version == "B0" else read_json(path.with_name("version.json"))
        image = nib.load(path)
        check_grid(image, self.model)
        mask = binary(np.asarray(image.dataobj), self.model["shape"])
        if (
            meta["mask_hash"] != array_hash(mask)
            or meta["mask_version"] != version
            or meta["space_hash"] != self.initial["space_hash"]
        ):
            raise ValueError("mask version or content does not match this case")
        mask.flags.writeable = False
        return mask

    def check_lineage(self, version, handoff):
        if handoff["grid_id"] != self.space["grid_id"]:
            raise ValueError("M1 handoff grid mismatch")
        seen = set()
        while version != handoff["mask_version"]:
            if version == "B0" or version in seen:
                raise ValueError("mask does not descend from the M1 handoff")
            seen.add(version)
            meta = read_json(self.path(version).with_name("version.json"))
            call = read_json(self.out / "calls" / f"{version[2:]}.json")
            if (
                not call["committed"]
                or call["mask_version"] != version
                or call["parent"] != meta["parent"]
                or call["candidate_hash"] != meta["mask_hash"]
                or meta["space_hash"] != self.initial["space_hash"]
            ):
                raise ValueError("broken M1 history")
            version = meta["parent"]
        if array_hash(self.load(version)) != handoff["mask_hash"]:
            raise ValueError("M1 handoff hash mismatch")

    def review(
        self,
        parent,
        source,
        roi_ras,
        question,
        *,
        expert=None,
        protected_ijk=(),
        positive_ijk=(),
        negative_ijk=(),
        candidate=None,
        reason="",
        issue_id=None,
        request_id=None,
    ):
        """A supplied candidate is a whole-grid mask. Prompts always use global model IJK."""
        return self._attempt(
            self.load(parent),
            parent,
            source,
            roi_ras,
            question,
            expert=expert,
            protected_ijk=protected_ijk,
            issue_id=issue_id,
            request_id=request_id,
            proposal=dict(
                positive_ijk=positive_ijk, negative_ijk=negative_ijk, candidate=candidate, reason=reason
            ),
        )

    def _attempt(
        self,
        mask,
        parent,
        source,
        roi_ras,
        question,
        *,
        expert,
        proposal=None,
        protected_ijk=(),
        component=None,
        seen=(),
        issue_id=None,
        request_id=None,
    ):
        if source not in ("M2", "M4", "baseline") or not isinstance(question, str) or not question.strip():
            raise ValueError("source and question required")
        if any(value is not None and not isinstance(value, str) for value in (issue_id, request_id)):
            raise ValueError("issue_id and request_id must be strings")
        box = box_slices(self.model, roi_ras)
        protected = ijk(protected_ijk, mask.shape)
        if not mask[tuple(protected.T)].all():
            raise ValueError("protected points must belong to the parent")
        token = uuid4().hex
        patch = mask[box]
        record = dict(
            call_id=token,
            source=source,
            parent=parent,
            issue_id=issue_id,
            roi_ras=np.asarray(roi_ras, dtype=float).tolist(),
            question=question,
            component=component,
            start_ijk=[s.start for s in box],
            protected_ijk=protected.tolist(),
            features=dict(
                parent_voxels=int(patch.sum()),
                tof_mean=float(self.tof[box].mean()),
                p0_mean=float(self.p0[box].mean()),
            ),
        )
        record.update(mask_version=parent, committed=False, positive_ijk=[], negative_ijk=[])
        if request_id is not None:
            record["request_id"] = request_id
        try:
            if expert:
                proposal = expert(
                    {
                        **deepcopy(record),
                        "tof": self.tof[box].copy(),
                        "p0": self.p0[box].copy(),
                        "mask": patch.copy(),
                        "model": deepcopy(self.model),
                    }
                )
            if not isinstance(proposal, dict):
                raise ValueError("expected an image expert response")
            if not isinstance(proposal.get("reason", ""), str):
                raise ValueError("M1 reason must be text")
            if proposal.get("request_id", request_id) != request_id:
                raise ValueError("mismatched M1 request_id")
            self._evaluate(record, proposal, mask, box, protected, seen)
        except (ValueError, KeyError, TypeError, RuntimeError) as exc:
            record.update(
                checks={"valid_proposal": False}, reason=f"未提交候选 ({type(exc).__name__}) {exc}"
            )
        record["mask_path"] = self.path(record["mask_version"]).relative_to(self.root).as_posix()
        write_json(self.out / "calls" / f"{token}.json", record)
        return record

    def _evaluate(self, record, proposal, mask, box, protected, seen):
        pos = ijk(proposal.get("positive_ijk", []), mask.shape)
        neg = ijk(proposal.get("negative_ijk", []), mask.shape)
        record.update(
            positive_ijk=pos.tolist(), negative_ijk=neg.tolist(), reason=proposal.get("reason", "")
        )
        child = proposal.get("candidate")
        if "patch" in proposal:
            child = mask.copy()
            child[box] = binary(proposal["patch"], mask[box].shape)
        if child is None and not len(pos) and not len(neg):
            record.update(checks=None, reason=record["reason"] or "未提出修改，保留父版")
        else:
            if child is None:
                child = mask.copy()
                child[tuple(pos.T)] = 1
                child[tuple(neg.T)] = 0
            child = binary(child, mask.shape)
            checks = validate_change(mask, child, box, protected)
            checks["prompts"] = bool(child[tuple(pos.T)].all() and not child[tuple(neg.T)].any())
            state = array_hash(child)
            checks["no_cycle"] = state not in seen
            record.update(checks=checks, candidate_hash=state)
            failures = [k for k, v in checks.items() if v is False]
            if failures:
                record["reason"] = "校验失败 " + ", ".join(failures)
            else:
                token = record["call_id"]
                version = "m_" + token
                path = self.path(version)
                path.parent.mkdir(parents=True, exist_ok=False)
                save_nii(path, child, self.model["ijk_to_ras"])
                write_json(
                    path.with_name("version.json"),
                    dict(
                        mask_version=version,
                        parent=record["parent"],
                        call_id=token,
                        mask_hash=state,
                        space_hash=self.initial["space_hash"],
                    ),
                )
                record.update(mask_version=version, committed=True)

    def baseline(self, *, deta=8, margin=3, connectivity=26, expert=None):
        """No automatic edits without an expert. Complete only once for this case."""
        handoff = self.out / "handoff.json"
        if handoff.exists():
            raise FileExistsError("M1 baseline already completed")
        if not isinstance(deta, int) or deta < 1:
            raise ValueError("deta must be a positive integer")
        version = "B0"
        history, seen = [], set()
        run = uuid4().hex
        while True:
            previous = version
            mask = self.load(version)
            seen.add(array_hash(mask))
            rows = components(mask, self.model, margin, connectivity)
            write_json(self.out / "components" / run / f"{version}.json", rows)
            for row in rows:
                if row["volume"] >= deta:
                    break
                result = self._attempt(
                    mask,
                    version,
                    "baseline",
                    row["roi_ras"],
                    QUESTION,
                    component=row,
                    seen=seen,
                    expert=expert,
                    proposal={},
                )
                history.append(result["call_id"])
                if result["committed"]:
                    version = result["mask_version"]
                    break
            if version == previous:
                break
        record = dict(
            mask_version=version,
            grid_id=self.space["grid_id"],
            mask_path=self.path(version).relative_to(self.root).as_posix(),
            mask_hash=array_hash(mask),
            deta=deta,
            margin=margin,
            connectivity=connectivity,
            component_run=run,
            calls=history,
            demo=self.initial["demo"] or expert is demo_expert,
        )
        write_json(handoff, record)
        return record
