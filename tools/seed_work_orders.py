"""Create first-round tickets once; never overwrite an existing ticket or log."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
# id, slug, title, priority, role, dependencies, write paths, objective, acceptance, resource
ROWS = [
 ("000", "handover", "项目接手与研究系统", 0, "coordinator", [], ["research/01_current_state.md", "research/04_roadmap.md"],
  "理解两代方案、数据、代码和资源，建立研究/协作入口。", "现状审计、路线规划、工单协议和调度规则可读且证据明确。", None),
 ("001", "environment", "Python与CUDA环境安装及工程烟雾测试", 0, "engineering", ["WO-000"], ["environment/", "tools/environment_check.py", "tools/smoke_legacy.py"],
  "隔离安装旧包实际依赖，核验GPU、权重加载及M2至M4接口。", "uv pip check通过；CUDA计算、关键导入和合成M2/M3/M4通过；完整M1限制记录；冻结版本。", "gpu"),
 ("002", "missing_baseline", "十月正式基线与ThreeLoss材料登记", 0, "coordinator", ["WO-000"], ["research/baseline_materials.md"],
  "补齐S0/E019、epoch596、Common-38、冻结split、逐病例表和原ThreeLoss训练器。", "逐项有来源/哈希/许可/版本；缺失项可独立阻塞，不妨碍新基线。不得伪造权重或声称已复现。", None),
 ("003", "corpus_manifest", "全语料角色识别、重复候选与manifest", 0, "data", ["WO-000"], ["src/mra/data/manifest.py", "tools/corpus_manifest.py", "tests/test_manifest.py"],
  "列出所有MRB/NIfTI，识别image/mask/曲线候选，核验同名重复并登记患者未知项。", "manifest含源路径/hash或指纹、来源/候选角色/审核状态；4同名候选逐项核对；空占位不当GT；不解压全部场景。", None),
 ("004", "labels", "统一标签字典与稀疏监督覆盖", 0, "data", ["WO-003"], ["src/mra/data/labels.py", "configs/labels/", "tests/test_labels.py"],
  "规范新旧命名，剔除网格占位，区分背景/未知/未标注和类别映射。", "41表/40输出/38目标差异可审计；覆盖掩码与冲突记录；缺失Common-38时建立独立版本，不冒称一致。", None),
 ("005", "physical_space", "患者空间、裁剪网格与中心线对齐", 0, "geometry", ["WO-003"], ["src/mra/geometry/space.py", "src/mra/data/extract.py", "tests/test_space.py"],
  "完整NRRD方向/原点、NIfTI affine、LPS/RAS及MRML父变换对齐。", "1例真实image/mask/曲线一致；可逆点转换；旋转/反射/非等距/裁剪测试；未处理parent transform不能悄悄忽略。", None),
 ("006", "legacy_reproduction", "六月端到端推理复现及限制", 0, "engineering", ["WO-001", "WO-005"], ["tools/run_legacy.py", "configs/legacy/"],
  "原始TOF到mask/graph/命名/体素，保留原权重/配置。", "单例所有产物shape/affine/label验证、命令与权重哈希；自定义trainer缺失则验证架构推理适配或标明M1阻塞，不使用阈值mask冒充正式分割。", "gpu"),
 ("007", "evaluation", "冻结患者划分与分层评价实现", 0, "evaluation", ["WO-004", "WO-005"], ["src/mra/evaluation/", "configs/splits/", "tests/test_evaluation.py", "research/03_evaluation_protocol.md"],
  "落实患者隔离、长度/类/体素/拓扑/校准指标，记录真值层级。", "split检查阻止泄漏；已披露17例作回归；病例bootstrap；unknown与background分离；数值合成例验证加权与空类；协议冻结hash。", None),
 ("008", "segment_baseline", "段级几何GraphSAGE可比基线", 1, "model", ["WO-004", "WO-005", "WO-007"], ["src/mra/models/segment_sage.py", "src/mra/geometry/segments.py", "configs/segment_baseline/"],
  "从自动mask构段图，物理几何特征、患者隔离训练、输出Top-5。", "polyline/段/junction合同；短训练可跑；候选覆盖与段/长度Top-1；无S0源码时称新段级baseline；统计只用train。", "gpu"),
 ("009", "symmetric_routes", "A2双侧联合路线与置信度保护", 1, "decoding", ["WO-008"], ["src/mra/decoding/routes.py", "configs/routes/", "tests/test_routes.py"],
  "共享左右评分，保留入口候选与KEEP/ABSENT/UNCONNECTED，避免整片单向翻转。", "镜像一致性；开发集双侧A2/伤害/修正/risk-coverage；与同候选SAGE比较；先验证后冻结，不用测试调阈值。", None),
 ("010", "image_graph", "局部TOF与段级几何图融合", 1, "model", ["WO-008"], ["src/mra/models/image_graph.py", "src/mra/data/patches.py", "configs/image_graph/"],
  "沿真实polyline采样局部patch，融合影像与几何用于候选分类。", "同自动mask/段/split，单因素比较；采样物理一致；显存实测；P1/P2/SCA及A2逐类；不用reference影像通道泄漏。", "gpu"),
 ("011", "connection_scoring", "keep/add/cut连接真实性离线评分", 1, "model", ["WO-008"], ["src/mra/models/connections.py", "configs/connections/", "research/connection_review.md"],
  "先构合成桥/裂诊断，再以局部TOF验证真实连接候选。", "7056/7070仅回归；真实专家审核另登记；先只评分无自动cut；保护变异；修改覆盖与伤害可核对。", "gpu"),
 ("012", "voxel_baseline", "直接多类三维体素网络对照", 1, "model", ["WO-004", "WO-005", "WO-007"], ["src/mra/models/voxel.py", "configs/voxel/"],
  "建立TOF+自动mask两通道小预算nnU-Net/ResEnc，稀疏监督ignore未标注。", "显存预算适配、监督覆盖与输入全自动；与图路线同split和数据；代理指标与密集审核分开；训练标签与教师无跨split泄漏。", "gpu"),
 ("013", "topology_ablation", "同骨干拓扑分割与接口消融", 2, "model", ["WO-007", "WO-008"], ["src/mra/models/topology_losses.py", "configs/topology/"],
  "比较DiceCE/clDice/cbDice，必要时局部迭代修复而非全模型堆叠。", "同骨干/预算/数据；分割+假桥/断裂+下游命名；改进Dice但不改善命名如实负结果；不自动删除非Willis环。", "gpu"),
 ("014", "independent_validation", "胜出方案跨折与独立域验证", 2, "evaluation", ["WO-008", "WO-009", "WO-012"], ["configs/validation/", "research/final_validation.md"],
  "在新冻结患者划分上做配对统计和来源分层，保留失败案例。", "外层fold训练/统计/阈值隔离；CI、每类/病例、覆盖/成本；独立域身份及标签核对；无提升不宣称成功。", "gpu"),
 ("015", "literature_update", "2026方法深读与持续查新", 3, "research", ["WO-000"], ["research/literature.json", "research/search_log.md", "research/literature_notes/"],
  "优先深读CoW2026、AC2RUNet及TopBrain2.0，把新证据转成最小实验。", "至少两份可复核文献卡，含任务/输入/类别/划分/代码/预算/局限；403不冒充读取；完成后建下一轮带日期工单，不空转重复。", None),
 ("016", "slicer", "3D Slicer安装与场景核验", 1, "engineering", ["WO-000"], ["tools/install_slicer.ps1", "tools/slicer_probe.py"],
  "安装官方稳定Slicer，核验MRB、命名与空间；初次下载中断后断点续传。", "SHA512与官方值一致；Slicer.exe存在、版本/无GUI脚本成功；仅把自动软件核验称作核验，不冒称专家判读。", None),
]

def main():
    for number, slug, title, priority, role, deps, paths, goal, acceptance, resource in ROWS:
        folder = ROOT / "work_orders" / f"{number}_{slug}"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "ticket.json"
        if path.exists():
            continue
        status = "done" if number == "000" else "blocked" if number == "002" else "todo"
        ticket = dict(schema_version=1, id=f"WO-{number}", title=title, status=status, priority=priority,
                      role=role, owner=None, dependencies=deps, write_paths=paths, resource=resource,
                      evidence="research/01_current_state.md" if number == "000" else "",
                      blocker="本地缺十月实现/权重/38类字典/冻结划分及ThreeLoss训练器，公开仓库无法访问；不影响新建基线。" if number == "002" else "")
        path.write_text(json.dumps(ticket, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        text = f"# WO-{number} · {title}\n\n状态事实源：[ticket.json](ticket.json)。角色：{role}；优先级P{priority}；依赖：{', '.join(deps) or '无'}。\n\n## 目标\n\n{goal}\n\n## 验收\n\n{acceptance}\n\n## 可写路径\n\n" + "\n".join(f"- `{p}`" for p in paths)
        text += "\n\n## 实施与记录\n\n先读research协议并原子认领；输出到artifacts/WO-" + number + "/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。\n\n## 预算与停止\n\n重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。\n"
        (folder / "task.md").write_text(text, encoding="utf-8")
        (folder / "log.md").write_text(f"# WO-{number} 执行记录\n\n## 2026-10-09 · codex-root · 初始化\n\n- 已建立目标、依赖、路径和验收。\n- 状态：{status}；实际执行结果后续追加。\n", encoding="utf-8")
    for sub in ("data", "geometry", "models", "decoding", "evaluation"):
        (ROOT / "src/mra" / sub).mkdir(parents=True, exist_ok=True)
        (ROOT / "src/mra" / sub / ".gitkeep").touch(exist_ok=True)

if __name__ == "__main__":
    main()
