"""Version-bound audit, sequential expert routing and original-grid export."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from uuid import uuid4

import nibabel as nib
import numpy as np
from scipy.ndimage import affine_transform

from .common import (
    array_hash,
    box_slices,
    canonical_bytes,
    check_grid,
    digest,
    file_hash,
    ijk,
    metadata,
    read_json,
    save_nii,
    write_json,
)
from .handoff import Case, index, rule_issues
from .m1 import Masks, demo_expert, validate_change
from .replay import Archive, ReplayError, record_reply, review_request


def _issue_scope(issue):
    """An ID reused for different vessels cannot stand for a previously known problem."""
    return sorted(issue["segment_ids"]), sorted(issue["node_ids"])


class Audit:
    """Callbacks see detached evidence. Only verified versions become the current case."""

    def __init__(
        self,
        root,
        *,
        rules=None,
        anatomy=None,
        label_expert=None,
        topology_expert=None,
        image_expert=None,
        rebuild=None,
        theta=0.9,
        demo=False,
    ):
        self.masks = Masks(root)
        self.out = Path(root) / "m4" / uuid4().hex
        self._graph_files = {}
        self.rules = rules or {}
        self.anatomy = anatomy
        self.label_expert = label_expert
        self.topology_expert = topology_expert
        self.image_expert = image_expert
        self.rebuild = rebuild
        self.archive = None
        self.theta = theta
        self.demo = demo or self.masks.initial["demo"] or image_expert is demo_expert
        if not 0 <= theta <= 1:
            raise ValueError("anchor threshold must be in [0,1]")

    def _store_graph(self, case, folder):
        """One immutable file per graph per run, with a portable copy fallback."""
        folder.mkdir(parents=True, exist_ok=False)
        target = folder / "graph.json"
        existing = self._graph_files.get(case.graph_hash)
        if existing is not None:
            try:
                target.hardlink_to(existing)
                return
            except OSError:
                # Some removable and network filesystems do not support hard links.
                pass
        with target.open("xb") as stream:
            stream.write(canonical_bytes(case.graph))
        self._graph_files[case.graph_hash] = target

    def _scan(self, case):
        items = list(rule_issues(case, self.rules))
        if self.anatomy is not None:
            reported = self.anatomy(
                deepcopy(
                    dict(**case.refs(), graph=case.graph, labels=case.labels, incident=dict(case.incident))
                )
            )
            items.extend(deepcopy(list(reported)))
        for item in items:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("question"), str)
                or not item["question"].strip()
            ):
                raise ValueError("issue question must be nonempty text")
            for field in ("segment_ids", "node_ids"):
                ids = item.get(field, [])
                if (
                    not isinstance(ids, list)
                    or not all(isinstance(key, str) for key in ids)
                    or len(set(ids)) != len(ids)
                ):
                    raise ValueError(f"invalid issue {field}")
            item.setdefault("node_ids", [])
            if not item.get("segment_ids"):
                item["segment_ids"] = sorted({s for n in item["node_ids"] for s in case.incident[n]})
            if (
                not set(item["segment_ids"]) <= case.segments.keys()
                or not set(item["node_ids"]) <= case.nodes.keys()
                or not all(item[k] for k in ("question", "support", "counter"))
            ):
                raise ValueError("invalid issue evidence or ID")
            box_slices(case.model, item["roi_ras"])
            item["parent"] = case.refs()
        issues = index(items)
        folder = self.out / "versions" / case.version
        self._store_graph(case, folder)
        write_json(folder / "labels.json", case.labels)
        write_json(folder / "issues.json", items)
        return issues

    @classmethod
    def replay(cls, root, run_id):
        archive = Archive(root, run_id)
        audit = cls(root, rules=archive.start["rules"], theta=archive.start["theta"], demo=True)
        audit.archive = archive
        return audit.run(*archive.tables(archive.start))

    def _reply(self, expert, evidence, name, log):
        request = review_request(name, evidence, log)
        if self.archive:
            reply = self.archive.answer(request, log)
        elif expert is None:
            reply = dict(action="uncertain", reason=f"{name} 尚未接入")
        else:
            reply = expert({**deepcopy(evidence), "request_id": digest(request)})
        # A malformed external answer must not make the entire audit history unwritable.
        if not self.archive:
            try:
                canonical_bytes(reply)
            except (ValueError, TypeError):
                reply = dict(action="uncertain", reason=f"{name} 回执含非有限数值或非 JSON 类型，保留父版")
        if (
            not isinstance(reply, dict)
            or not isinstance(reply.get("reason"), str)
            or not reply["reason"].strip()
        ):
            raise ValueError("expert reason required")
        record_reply(log, request, reply)
        return reply

    def _propose(self, case, issue, log):
        targets = issue["segment_ids"]
        if not targets:
            log["reason"] = "未定位到目标段，需人工复核"
            return
        # A rule-only audit or offline replay needs ROI hashes, not a new copy of every
        # node and segment for each issue. M2 is only reached after a live M3 reply.
        request = case.evidence(issue, self.theta, include_graph=self.label_expert is not None)
        log["anchors"] = request["anchors"]
        label = self._reply(self.label_expert, request, "M3", log)
        if label["action"] == "relabel":
            sid = label["segment_id"]
            if sid not in targets or case.rows[sid]["label"] == label["label"]:
                raise ValueError("relabel must change a target segment")
            table = deepcopy(case.labels)
            row = index(table["rows"], "segment_id")[sid]
            row.update(
                label=label["label"],
                reason=label["reason"],
                method="M3-review",
                confidence=label["confidence"],
            )
            # The same frozen parent and decision must give the same version on replay.
            version = "l_" + digest([case.version, issue["id"], table["rows"]])[:32]
            table.update(parent_label_version=table["label_version"], label_version=version)
            # Graph, mask and all other rows are read-only on this path.
            return case.with_labels(table)
        if label["action"] in ("uncertain", "Unknown"):
            log["reason"] = label["reason"]
            return
        if label["action"] != "confirmed":
            raise ValueError("invalid M3 action")

        topology = self._reply(self.topology_expert, request, "M2", log)
        if topology["action"] == "uncertain":
            log["reason"] = topology["reason"]
            return
        if topology["action"] not in ("repair", "confirmed"):
            raise ValueError("invalid M2 action")
        source = "M2" if topology["action"] == "repair" else "M4"
        question = topology["operation"] if source == "M2" else issue["question"]
        protected_ids = set(case.segments) - set(targets)
        protected_ids.update(issue.get("protected_segments", []))
        protected_ids.update(topology.get("protected_segments", []))
        if not protected_ids <= case.segments.keys():
            raise ValueError("unknown protected branch")
        box = box_slices(case.model, issue["roi_ras"])
        lo, hi = [s.start for s in box], [s.stop for s in box]
        protected = []
        for sid in sorted(protected_ids):
            points = case.voxels[sid]
            inside = ((points >= lo) & (points < hi)).all(axis=1)
            protected.extend(points[inside].tolist())
        protected.extend(issue.get("protected_ijk", []))
        protected.extend(topology.get("protected_ijk", []))
        image_request = review_request(
            "M1", request, log, caller=source, operation=question, protected=protected
        )
        if self.archive:
            result = self.archive.image_answer(image_request, log, self.masks)
        else:
            result = self.masks.review(
                case.graph["mask_version"],
                source,
                issue["roi_ras"],
                question,
                expert=self.image_expert,
                protected_ijk=protected,
                issue_id=issue["id"],
                request_id=digest(image_request),
            )
        record_reply(log, image_request, result)
        if not result["committed"]:
            log["reason"] = result["reason"]
            return
        if self.rebuild is None and not (self.archive and self.archive.expected["candidate"]):
            log["reason"] = "缺少 M2 重建与 M3 更新接口，保留病例父版"
            return
        version = result["mask_version"]
        if self.archive:
            graph, labels = self.archive.tables(self.archive.expected["candidate"])
        else:
            graph, labels = self.rebuild(
                dict(
                    mask_version=version,
                    mask=self.masks.load(version).copy(),
                    grid_id=case.graph["grid_id"],
                    model=deepcopy(case.model),
                    issue=deepcopy(issue),
                    parent_graph=deepcopy(case.graph),
                    parent_labels=deepcopy(case.labels),
                )
            )
        log["route"].extend([dict(expert="M2-rebuild"), dict(expert="M3-update")])
        child = Case(self.masks, graph, labels)
        lineage = graph.get("lineage", {})
        if (
            not isinstance(lineage, dict)
            or lineage.keys() != case.segments.keys()
            or any(
                not isinstance(ids, list) or not set(ids) <= child.segments.keys()
                for ids in lineage.values()
            )
        ):
            raise ValueError("M2 must map each previous segment to a list of new segment IDs")
        if (
            graph["mask_version"] != version
            or graph["graph_version"] == case.graph["graph_version"]
            or labels["label_version"] == case.labels["label_version"]
            or graph.get("parent_graph_version") != case.graph["graph_version"]
            or labels.get("parent_label_version") != case.labels["label_version"]
        ):
            raise ValueError("rebuilt graph/labels must reference their new mask and parent versions")
        checks = validate_change(case.mask, child.mask, box, ijk(protected, case.mask.shape))
        log["case_mask_checks"] = checks
        if not all(checks.values()):
            raise ValueError("independent mask check failed")
        return child

    def run(self, graph, labels):
        rules_only = self.archive is None and all(
            callback is None
            for callback in (
                self.anatomy,
                self.label_expert,
                self.topology_expert,
                self.image_expert,
                self.rebuild,
            )
        )
        case = Case(self.masks, deepcopy(graph), deepcopy(labels), allow_legacy_demo=rules_only)
        if self.archive and any(self.archive.start[k] != v for k, v in case.refs().items()):
            raise ReplayError("initial version references differ from the archived parent")
        handoff = case.check_source()
        self.demo |= bool(handoff["demo"] or graph.get("demo") or labels.get("demo"))
        issues = self._scan(case)
        write_json(
            self.out / "start.json",
            dict(
                **case.refs(),
                run_id=self.out.name,
                rules=self.rules,
                theta=self.theta,
                demo=self.demo,
                full_audit=self.anatomy is not None,
                receipt_format=1,
                replayed_from=self.archive.run_id if self.archive else None,
            ),
        )
        attempts = 0
        history_hash = digest([case.refs(), self.rules, self.theta])
        # Every accepted revision strictly shrinks the set of stable issue IDs.
        # Retry previous unresolved issues when their context changes.
        while True:
            unresolved = []
            for key, issue in issues.items():
                attempts += 1
                log = dict(issue_id=key, parent=case.refs(), candidate=None, accepted=False, route=[])
                if self.archive:
                    self.archive.begin(attempts, log)
                try:
                    child = self._propose(case, issue, log)
                    if child is not None:
                        log["candidate"] = child.refs()
                        new = self._scan(child)
                        log["new_issues"] = sorted(
                            k
                            for k in new
                            if k not in issues or _issue_scope(new[k]) != _issue_scope(issues[k])
                        )
                        if key in new:
                            log["reason"] = "复筛后目标疑点仍存在"
                        elif log["new_issues"]:
                            log["reason"] = "全图复筛发现新疑点，回退病例父版"
                        else:
                            log.update(accepted=True, reason="目标解除且未产生新疑点")
                            self.demo |= bool(child.graph.get("demo") or child.labels.get("demo"))
                            case, issues = child, new
                except ReplayError:
                    raise
                except (ValueError, KeyError, TypeError, RuntimeError, OSError) as exc:
                    log["reason"] = f"复核失败，保留父版 ({type(exc).__name__}) {exc}"
                if self.archive:
                    self.archive.verify(log)
                history_hash = digest([history_hash, log])
                write_json(self.out / "attempts" / f"{attempts:05}.json", log)
                if log["accepted"]:
                    break
                unresolved.append({**issue, "reason": log["reason"]})
            else:
                break
        if self.archive:
            self.archive.finish(case, attempts, unresolved, history_hash)
        return self._export(case, unresolved, attempts, history_hash)

    def _export(self, case, unresolved, attempts, history_hash):
        space, _ = metadata(self.masks.root)
        # Check the exact stored graph bytes without parsing a second full voxel mapping.
        folder = self.out / "versions" / case.version
        if file_hash(folder / "graph.json") != case.graph_hash:
            raise ValueError("frozen graph changed")
        mask = self.masks.load(case.graph["mask_version"])
        if array_hash(mask) != case.graph["mask_hash"]:
            raise ValueError("frozen mask changed")
        frozen = case.with_labels(read_json(folder / "labels.json"))
        if frozen.version != case.version:
            raise ValueError("frozen case changed")
        dense = np.zeros_like(mask, dtype=np.uint8)
        del mask
        for sid, points in frozen.voxels.items():
            dense[tuple(points.T)] = frozen.codes[frozen.rows[sid]["label"]]
        original = self.masks.root / "s0" / space["original"]
        if file_hash(original) != space["original_hash"]:
            raise ValueError("frozen original changed")
        native = nib.load(original)
        check_grid(native, space["native"])
        output = affine_transform(
            dense,
            np.asarray(space["native_to_model"]),
            output_shape=native.shape,
            order=0,
            mode="grid-constant",
        )
        blockers = []
        if self.demo:
            blockers.append("含演示输入或模拟模块")
        if frozen.legacy_demo:
            blockers.append("旧演示标签缺少 graph_hash，无法确认图与标签的绑定")
        if self.anatomy is None:
            blockers.append("只运行了规则筛查，尚缺全图专家复核")
        if unresolved:
            blockers.append("存在未决问题")
        if not np.any(output):
            blockers.append("原网格前景为空")
        if space["native_unit"] == "unknown":
            blockers.append("原图未声明空间单位，暂按毫米解释")
        status = "draft" if blockers else "final"
        result = dict(
            **frozen.refs(),
            run_id=self.out.name,
            status=status,
            blockers=blockers,
            attempts=attempts,
            history_hash=history_hash,
            output_hash=array_hash(output),
            unresolved=len(unresolved),
            demo=self.demo,
            segmentation=f"{status}.nii.gz",
            label_codes=frozen.codes,
        )
        if self.archive:
            if result["output_hash"] != self.archive.result["output_hash"]:
                raise ReplayError("replayed voxel labels differ from the recorded result")
            result["replayed_from"] = self.archive.run_id
        # Publish the three files together only after re-opening and validating the NIfTI.
        staging = self.out / "pending"
        staging.mkdir()
        path = staging / result["segmentation"]
        save_nii(path, output, native.affine)
        check_grid(nib.load(path), space["native"])
        write_json(staging / "issues.json", dict(**frozen.refs(), issues=unresolved))
        write_json(staging / "result.json", result)
        target = staging.rename(self.out / "export")
        return dict(result, output=str(target))
