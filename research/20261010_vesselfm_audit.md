# vesselFM接入核查 · 2026-10-10

官方仓库提交 d33b952223220fb40caa1f4daa4b627256de9508，HF revision dd70bbdd2b9de06b1316b4d1105bda9766c24fd7。这是二类血管分割候选，不提供解剖类别。[论文官方摘要](https://openaccess.thecvf.com/content/CVPR2025/html/Wittmann_vesselFM_A_Foundation_Model_for_Universal_3D_Blood_Vessel_Segmentation_CVPR_2025_paper.html)只读摘要，HTML403，未读全文。

[固定版本推理源码](https://github.com/bwittmann/vesselFM/blob/d33b952223220fb40caa1f4daa4b627256de9508/vesselfm/seg/inference.py)与config/DynUNet配置已读。默认加载失败会回退下载all.pt；[官方模型卡](https://huggingface.co/bwittmann/vesselFM/blob/dd70bbdd2b9de06b1316b4d1105bda9766c24fd7/README.md)说明all包含作者原评价集。拟优先固定base文件/revision/hash，但base也不保证本地或公开测试未参与上游训练；来源需按病例核验。

源码writer仅传spacing。6项微型斜轴、非等距、非零origin合成检查复现位置/方向丢失，CopyInformation对照保留完整几何；只执行AST提取writer函数，没有加载模型。首次本地SimpleITK中文路径写入失败，新v2在ASCII TEMP写/读合成文件后复制字节到本项目，原失败与两个脚本均保留。

官方128³/batch8不是本机8GB实测；官方torch2.5.1、MONAI1.3.2依赖与冻结环境不同。WO-018拟独立环境、batch1、CPU聚合/峰值目标6GiB，固定空间回写后只比较分割器，命名模块/开发划分/后处理保持冻结。训练源README及权重许可的研究/非商业限制和第三方数据条款已登记，许可正文阅读范围明确，不代表全体数据授权已确认。没有下载权重、安装依赖、运行分割或产生新准确率。
