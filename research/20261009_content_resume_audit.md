# 完整体素指纹增量接续 · 2026-10-09

WO-017第十二增量：冻结v2接续4份主候选，104个新增NIfTI及8个mask完整回读通过，累计140主候选unreviewed、37 pending；26项最终检查通过。内容索引从20接续到44/179份（20旧结果重验源SHA且未重解码、24新解码），135 MRB pending、19 NIfTI后端未实现；11项迁移保护和16项增量核验通过，4个同内容组保留同split约束。实际118包/冻结源未变；未训练、未选半径或拆分、无新准确率。证据artifacts/WO-017/20261009-1936-cohort/completion_evidence.json。

20旧完整指纹逐行原样保留，重验完整MRB源SHA、TOF成员/场景/parent和解码器依赖及118个实际软件版本，不重新解码旧影像；24新项按四来源各6份pending确定，不依据模型分数。哈希相同保留must-link，哈希不同不证明患者不同，未合并标注。

新执行目录以排他创建防覆盖，输入prior SHA贯穿证据。每次解码前保存attempt，异常保存失败并停止；只有已完成索引可自动继续。部分失败/进程中断的索引须先核验并显式迁移，不能声称实现任意中断后自动恢复。旧row中的当轮标记仍属旧执行，本次以execution.decoded_sources和cached_sources_revalidated区分读取，避免迁移后谎称重复解码。

11项变更/跳过/防覆盖保护检查及16项真实增量核验通过。前轮3种真实type全数组核验沿用，本轮没有重复重读全数组。只有完整字节相同的判断；数值dtype/endian归一化、重采样等价及独立患者识别尚未实现。

[Python官方hashlib文档](https://docs.python.org/3.10/library/hashlib.html?highlight=hexdigest)的hash.update/digest/hexdigest节选确认顺序分块更新与串接字节输入等价；这支持现有流式实现，不是患者身份认证。文档3.10.22与运行时3.10.20分别登记；未阅读全文。页面SHA 61b6af2a4e89a657ca4e5e309ca9d6a0ad871818ffabc923d5ccd08fb489c44f，本地快照及读取层级见source_review.json。

后续最小增量：按本工单新目录继续pending，解码逻辑不变；等完整适用影像内容索引及版本角色清单齐备，WO-007继承全部同内容传递约束并核实患者作用域。无新训练或准确率。
