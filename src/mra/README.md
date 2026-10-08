# 新实现接口约定

按 `data/`、`geometry/`、`models/`、`decoding/`、`evaluation/` 分层。这里只是开发边界，暂未实现新模型。旧包保持在 `previous/`，不得把目录占位写成算法完成。

数据层输出病例manifest与标签覆盖。几何层统一患者物理坐标，保留原grid、完整affine/变换、polyline和segment映射。模型层输出统一ID的Top-K及概率；解码层保存原Top-1、修改理由、KEEP状态与最终标签；评价层要求冻结split和run_manifest，隔离诊断oracle。
