# 完整体素指纹与低成本候选筛查 · 2026-10-09

本轮建立198资产内容身份索引，覆盖179个MRB保存TOF；完整指纹20份，其中8份旧结果经当前完整包SHA及场景/父变换重验后引用，12份新结果按四来源各3份流式读取。余159个MRB pending，19独立NIfTI暂未实现身份后端。不存在已核实的独立患者计数或训练split。实际Python3.10.20及118包与冻结锁一致，pynrrd1.1.3与旧缓存相同；实际版本绑定content_environment_binding.json，不能只凭helper代码SHA忽略未来依赖版本变化。

## 新证据与范围

179份live ZIP TOF成员的CRC/file_size与初始manifest一致。全语料CRC+size仅形成7128/7142两对候选，但既有完整decoded-payload指纹早已确认7126/7127也同内容。CRC阴性不能放行拆分；此处2/4只是已知四对上的诊断，不是全语料去重召回率。共同内层目录名也只找到原四对，文件名/目录名不能证明独立患者。

ZIP CRC针对归档成员去除外层ZIP压缩后的文件字节；这个成员是带未压缩NRRD头及可能gzip编码数据的NRRD文件，仍不是已解码体素序列。修改gzip元数据或affine头会改NRRD CRC，同时保持完整体素内容。CRC相同仍只是32位校验，须进一步核验完整指纹，不能直接宣称身份相同。

沿用先前已测试的8MiB块流式fingerprint函数，只接受scalar3D/gzip或raw、明确type/endian/shape和完整字节数；detached/skip/未知编码不猜。这里raw是NRRD编码，不认证原始采集关系（DEC-024）。键包含complete payload SHA、type、endian、shape及固定ordering。affine/parent另存，不因微小矩阵改动解除同内容must-link；不做数值/字节序/type别名归一化。阴性哈希也不能排除同患者重采集、重采样或改变编码表示。

本轮内容审计19项合同/元数据检查、完整复核19项通过。12新指纹中的float/short/unsigned short各1例以pynrrd完整数组F-order SHA、shape和byte count核验；没有重解码旧8份，也不把所有20份称为本轮独立双解码。测试范围不是模型精度。

当前20份完整指纹产生4个同内容组：

- Fudan82_usable/7126_TOF.mrb / Data0713_116/label_data4train/7126_TOF.mrb
- Fudan82_usable/7127_TOF.mrb / Data0713_116/label_data4train/7127_TOF.mrb
- Fudan82_usable/7128_TOF.mrb / Data0713_116/label_data4train/7128_TOF.mrb
- Fudan82_usable/7142_TOF.mrb / Data0713_116/label_data4train/7142_TOF.mrb

所有组仅作同split约束；患者ID/独立数/实际split仍null，标注版本不合并，旧冻结corpus-v2、标签schema和半径不变。完整索引及进程命令、PID、版本、SHA在artifacts/WO-017/20261009-1836-cohort/。

## 原始来源阅读

- [python_zipfile.html](https://docs.python.org/3.10/library/zipfile.html)：ZipInfo CRC/file_size and read-only open excerpts; current docs 3.10.22 distinct from installed3.10.20; not whole chapter。本地快照SHA `de77af41520f92c1cc284910585ebba709f03497c6b47d5b932f34a94e55759d`。
- [nrrd_format.html](https://teem.sourceforge.net/nrrd/format.html)：NRRD encoding/gzip/header/endian excerpts from web find; later web open internal errors; not entire spec。本地快照SHA `43ca6102cc998e0191e225d7954278547d491e29b74a132b3118571d85a8b0d5`。

NRRD文档web find的encoding/header/endian节选可读，后续按行open返回Internal Error；不冒充阅读全文。当前Python文档显示3.10.22，实际环境仍3.10.20；没有因文档版本升级环境。public_sources逐条保存读取层级和下载结果，完整页面保存也不等于阅读全文。公开资料不含病例身份或影像上传。

## 后续最小工单增量

WO-017/007后续显式接续此索引的pending：在新输出/执行版本中按source/member/decoder及几何依赖重验引用，完整hash缓存不通过CRC代替校验；小批量流式解码、保持每行状态和失败。当前content_audit.py是一次性起步runner，不能原样重跑覆盖或重复原12例。19个NIfTI另实现身份后端后才纳入适用训练/测试宇宙；未参与的无语义影像不自动成为背景，也不阻塞已有MRB监督登记。

WO-007合并旧四约束与新已认证同内容组，按传递闭包冻结；再核实患者分配作用域/匿名对应表。不能把不同组件或不同哈希当独立患者。现有test10/held-out17仅工程登记/既定回归，未用于本轮阈值选择。先完成主候选与alternative/歧义清单，后释放可评价的曲线/覆盖代理训练输入。没有新模型训练、半径选择或准确率提升。
