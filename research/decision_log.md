# 自主决策记录

每条包括时间、问题、选择、依据、备选、影响和复核条件。日期按Asia/Shanghai。

## DEC-001 · 2026-10-09 · 任务目标

用户明确选择“以准确率为准，模型不限”。采用最终三维语义准确率为目标；当前稀疏参考下以段/长度命名为可实施主指标，补充密集区域复核。LLM/基础模型不强制。备选为必须引入某类模型；不采用因用户已明确。

## DEC-002 · 2026-10-09 · 自主推进权限

用户离开期间由Agent自主选择并记录，不反复询问。缺失源代码/专家真值/签署许可仍是真实外部依赖，登记所涉工单后继续其他主线。自动判断不冒充专家审核。

## DEC-003 · 2026-10-09 · 新旧路线隔离

保留六月交付和原数据原样，在新 `src/mra/` 开发。十月报告成绩标作历史结论，不伪称本地S0/E019已可运行。备选为直接改旧包；不采用以保留比较和溯源。

## DEC-004 · 2026-10-09 · 环境

采用独立Python3.10 + CUDA PyTorch2.3.1/cu121复现环境。首次尝试2.8/cu128下载体积3.2GiB且速度慢，随后发现本机已有官方2.3.1/cu121 cp310 wheel；SHA256与官方索引记录一致（bf1438aeb124fc36ae2d6b4b5c76d751d47a9fc3d7b15291b41f0caa8d5bf27b），满足旧包torch>=2.1.2。取消本轮未完成下载，复用wheel。驱动兼容性以实际CUDA测试判断。新方法若需要新torch，在独立环境升级并重新核验，不污染基线。

## DEC-005 · 2026-10-09 · 软件

选择官方稳定版3D Slicer5.12.4而非预览版，下载后核SHA512再本地安装，不打开交互窗口。它用于审查MRB和空间/标签，初期解析无需依赖SlicerVMTK插件；需要插件时再按实际任务安装。安装/下载实际结果见environment状态，不把启动下载写成安装成功。

## DEC-006 · 2026-10-09 · 优化排序

先可信数据和affine，再段级候选与对称路线；引入TOF局部特征与连接评分；以直接多类体素网络作对照。依据为现有代码空间风险和十月Top-5与Top-1差距。备选为直接更换Transformer/Mamba/SAM；目前数据/预算不足以优先支持。若直接体素baseline验证更好，则切换主线。

## DEC-007 · 2026-10-09 · 最终独立评价

既有held-out17已经提供难例和结论用于设计，后续视为回归集；最终采用新的冻结患者划分/外层CV和来源独立验证。备选为反复改进同17例；不采用以防选择偏差。

## DEC-008 · 2026-10-09 · 持续任务与协作

创建当前对话每小时heartbeat，以依赖就绪、可认领、有界工单为入口；角色和锁为多人/Agent预留。不会仅因存在多个角色就自动生成其他聊天。通知仅实质进展、完成、失败或需外部输入时发送。重实验以PID与资源锁防重复。

## DEC-009 · 2026-10-09 · Slicer下载与安装路径修复

官方item下载接口中断（curl18），范围请求亦未被正确满足（aria2 error8）。读取官方Kitware item/files元数据取得对应file下载端点，文件名/大小/SHA512一致，恢复8连接下载。官方Windows安装说明要求ASCII路径，因此安装到用户LocalAppData/Programs/MRA-Slicer-5.12.4，安装包保留工作区software。此为环境适配，不改数据。

## DEC-010 · 2026-10-09 · 本地Git

初始化本地Git供多人协作。工作区所有者与运行账户不同触发dubious ownership；每次命令仅添加该精确目录safe.directory，不改全局信任、不更改用户身份、不开通远端。原始影像/报告/权重与生成缓存由.gitignore排除，哈希清单留本地。

## DEC-011 · 2026-10-09 · 依赖下载

官方PyPI多轮小/大wheel下载较慢，保留核心固定版本并切换清华PyPI镜像下载依赖；CUDA torch已按官方wheel校验并实测4070矩阵计算成功。实际解析/安装版本和依赖检查必须另存，镜像选择不改变试验标签或成绩。跨机器复建可用官方PyPI同版本；不上传任何研究数据。

补记：镜像解析完成后openpyxl下载3次重试仍超时，保留失败日志并恢复官方PyPI缓存重试。不要把镜像路线写成安装成功。

第二次调整：大型科学计算wheel持续缓慢；复用本机已有cp310的numpy1.26.2、pandas2.3.3、scipy1.13.1、scikit-image0.21.0、matplotlib3.10.9、numba0.60/llvmlite0.43，并固定版本。已从skan0.13与nnunet2.6.2实际包METADATA核对版本范围均满足；使用wheel的标准依赖解析，随后以pip check和实际管线验收，版本以最终锁定为准。

## DEC-012 · 2026-10-09 · 标签合同与覆盖阶段

按实际41类表/40输出checkpoint建立独立v1，保留原ID与精确输出索引；OTS属于已知但旧模型不支持，grid不属于血管标签，空和未知均不当背景。原Common-38仍缺失；不猜38类如何裁剪，也不将RSAT/OT/SSS凭拼写合并，未知只忽略并保留复核记录。全部test标签只核验schema，不学习频率权重、阈值或类筛选。

本轮329个Name/VTK数量全部一致，但数量并不证明语义顺序或物理对齐。先完成标签点候选coverage与稀疏target合同，再依WO-005生成临床空间覆盖；WO-004阶段B明确加入WO-005依赖，整体保持未完成。备选为立即把点/曲线投影作体素GT；不采用，防止把空间错误或稀疏覆盖当背景/真值。已知不支持类与支持类同位置冲突也忽略，防止假置信监督。

## DEC-013 · 2026-10-09 · 空间与提取后端

统一世界RAS mm，从NRRD完整direction列/origin构造affine，显式转换LPS，parent矩阵在RAS中按链组合。整数crop直接放回源网格，一般标签网格仅nearest-neighbour。单例7001实测crop offset=(105,27,0)，禁止resize代替空间对齐。

只支持明确inline线性父变换；外部H5/非线性与旧兼容模式拒绝，未来用Slicer适配独立验证。当前1027资产metadata可解析，但实际mask/曲线/锚点只核验7001，后续病例仍需逐例validate。原始文件不改，仅提取必要mask；新NIfTI写mm和coded sform，原缺单位的MRB按明确Slicer约定记录假设。以上是[官方坐标说明](https://slicer.readthedocs.io/en/latest/user_guide/coordinate_systems.html)与[线性transform实现](https://raw.githubusercontent.com/Slicer/Slicer/main/Libs/MRML/Core/vtkMRMLLinearTransformNode.cxx)约束下的工程选择，尚无新准确率证据。

## DEC-014 · 2026-10-09 · 代理覆盖与语料门槛

冻结mra-proxy-projection-v1.2工程规则：逐段密采样、6连通组件内每类毫米距离与离散连线mask检查；未知/空/OTS及问题曲线有效片段只作排除，不填背景。原曲线顶点全在mask但密采样9条越界；没有专家证据，标待复核而非标签错误。首轮直接丢弃问题曲线会让邻近类接管其区域，因此修改为排除证据并保留三轮结果。同类种子排序去重使输入顺序/重复稳定。

7001预设0.3/0.6/1.0mm分别11.56%/38.37%/66.88%覆盖，扩大半径同时扩大冲突；这是敏感性描述，不据该病例选择半径或宣称提升。clinical_accuracy和primary_radius均null，training_ready=false。投影保守欠覆盖和离散保护局限保留在报告。

WO-004结单范围明确为标签后端及单例试点，新增WO-017承接全语料配对、覆盖、排除与复核状态登记；WO-007增加017前置，防止工程原型被误用为已冻结监督。专家未复核的数据可保留为协议明示的弱监督版本，不能改变真值层级。半径/阈值只能在患者隔离开发数据中选择；test10和既有held-out17只作回归。下一优先推进006真实工程基线，无需等待十月缺失材料或重复训练。

## DEC-015 · 2026-10-09 · 六月分割推理适配

原nnUNetTrainer_Vessel未提供，保留官方加载失败；依据plans明确架构和checkpoint实际权重，建立独立plans-defined PlainConvUNet推理适配。严格state_dict、同dataset、除训练batch_size外全部plans字段一致是进入真实单例的门槛。该batch差异为checkpoint=2、外部=1，单tile推理不变；其他差异不可静默绕过。80×192×160短前向有限且约3.09GiB分配峰值后，再进行真实输入推理。兼容不是缺失trainer的完整复现，原trainer等价性null。

保持原patch/spacing/normalization、关闭TTA（原部署配置已关闭），CPU累积、GPU单tile，避免8GB机器大logits驻留。Windows SimpleITK中文路径失败后，采用经输入hash核对的私有本地ASCII暂存和官方reader/writer；不自行换轴或把方向矩阵丢弃，不上传数据。7001使用既有MRB interpTOF导出，原训练成员关系未知，只作工程闭环，不作独立测试。

旧M2/M3/M4按原源码/部署参数运行，spacing-scaled x_mm、gated左右与全局voxel传播的已知风险作为基线局限保留；另输出完整RAS坐标便于后续修正。避免在复现阶段悄悄换成新的组件保护、截断阈值或学习新参数。适配结果可核查产物后才能结单，未生成新准确率。

## DEC-016 · 2026-10-09 · 全语料门槛与负结果接续

198资产/329命名版本只作为工程registry，患者身份与独立数量null；主候选优先newVesNet/VN_skel，alternative登记pending而非重复患者。TOF_isotropic影像角色只在唯一名称和MRML Volume/name一致且无其他影像候选时补充，保留原manifest与自动工程审核类型，不冒称专家复核。

7002整数crop无损，只有3/12819参考顶点不在mask；PDH5T非整数网格重采样330054→329316，曲线mask采样变化且27/18618顶点不在原mask。两例都被原严格门槛拒绝，本轮不生成proxy、不改历史report。它们说明全点覆盖与体素数不变的单例条件不能直接当全语料通用证据，不证明人工标注错误或新精度下降。

下一有界增量在新版本验证：完整物理配对为独立门槛，逐曲线覆盖继续产生保守排除；探索在原mask网格投影、再将target/coverage/conflict同步nearest转换至影像网格，保留-100和未知语义。先合成非整数crop、非等距与旋转、局部越界、邻近不连通例，不凭本次病例选择放宽阈值。源/规则/实现hash变更需新registry并显式引用旧证据，不能静默重写或重跑已存在attempt。WO-017保持未完成、WO-007仍等待冻结清单。

## DEC-017 · 2026-10-09 · 原mask代理与共享nearest索引

采用独立mra-native-mask-grid-proxy-v1：从原MRB与哈希核验缓存重算anchor配对、完整affine往返、非空mask；逐曲线覆盖继续使用冻结v1.2保守投影。原mask前景中心必须在影像FOV内，越界曲线仍排除正监督、有效部分仍为排除证据。历史strict requires_review保留，不重写为passed；新结果命名为engineering unreviewed，专家真值/独立患者数/临床精度仍未知。

target/coverage/conflict/excluded使用同一最近源索引，域外target保持-100；nearest体素cell域[-0.5,size-0.5)明确，不使用旧scipy constant仅中心域。PDH5T新mask330807与SimpleITK整例逐体素一致，旧329316有1491个边界差异；source330054→新影像330807不是体积/拓扑或准确率保持承诺。全点覆盖和体素数量相等不再混作独立物理配对证据，实际覆盖与排除继续报告。

首次整例audit遇目录已存在，第二次整例payload正确但精确浮点边界归因检查失败；跟进曾遇numpy bool序列化失败。均保留独立脚本与失败日志；最终归因只用128*float64_epsilon*最大网格尺寸=1.600e-11 index数值界，world/组合affine求值差2.274e-13 index，1491点全在中心域边界。此界只作诊断，不改变曲线/临床阈值或标签。54测试、48字段与2个audit mask回读通过；不选择半径、不声称新准确率。下一轮新registry模式需显式迁移/引用证据、额外导出网格mask并接续剩余版本，本轮不宣布017完成。

## DEC-018 · 2026-10-09 · 新registry版本与有证据的投影复用

采用mra-corpus-projection-v2/native-mask-grid-v1.1：新病例按源完整affine在native mask投影，默认输出native/image两个binary mask及24代理字段。迁移只进入全新registry，保留原strict状态、每版本historical_states及引用sha。已拒绝几何的病例可以在新版本pending等待独立native核验，不将旧结果改成pass。患者身份/划分未推断，review默认unreviewed，unknown/OTS/冲突/排除合同不改。

7002/PDH5T已存在的v1代理绑定原源、geometry/schema/projection-policy/实现快照和所有字段hash后直接引用，当前版本只重读源/重算物理配对并生成binary mask。记录旧执行policy/快照与新mask执行版本分别属于哪个结果，不把新快照冒称旧投影执行代码。新7003/7011实际完整通过v1.1工程管线，各26字段，strict requires_review仍保留。

为保持下一轮接续hash稳定，先本地提交并回到同一checkout（906d0aa），让Windows Git CRLF物化完成，再冻结新registry；后续只改研究/工单文本。输入集合、引用或快照改变需新版本，不能省略prior字段绕过合同。已完成attempt拒绝重跑，旧runner锁/旧running状态拒绝迁移，缓存改变或clinical promotion拒绝复用。新增7测试（含首次测试补丁错放两行导致NameError，修正后61项通过），失败日志保留。

此轮4例工程产物、173 pending主候选、替代版本未完成，不解锁训练或声称准确率。继续该冻结registry推进，避免每小时重建或重复投影。用户正在运行的Slicer进程与本轮CPU任务无关，保留其交互状态。

## DEC-019 · 2026-10-09 · 拓扑实现迁移先满足稀疏监督合同

官方TopCoW固定提交的损失/骨架/后处理选段不足以直接用于本项目：compound forward未统一传ignore mask，后处理阈值基于体素并可桥接/删除或改写分支；现有代理不是密集语义真值。自主决定按既有WO-012/013先建立masked DiceCE/未知零梯度对照，再在同骨干/数据/预算下消融拓扑项和受影像约束的毫米修复。保留KEEP/unknown与罕见分支，先测假桥/删支/命名伤害，不按论文连通率代替全脑标签准确率。

研究笔记research/20261009_topcow_code_audit.md及原文SHA提供可复查依据；源许可/实际训练预算/患者成员未知，不导入旧环境/权重或复制自定义源码。WO-007依赖与专家真值门槛保持；当前8例仅工程代理未复核，无新训练或准确率。此决定不是选定最终最优模型，后续负结果如实保留。

## DEC-020 · 2026-10-09 · 精确同影像候选与弱监督训练范围

四组跨来源同名包全包hash不同，完整解压影像/type/endian/shape相同的候选共4对，其中2对物理矩阵精确相同，另外两对差1.421e-14/1.137e-13，严格诊断保持不同。未来WO-007按影像内容将四对各自约束为同一泄漏组，不因affine修改而允许内容泄漏；保留源与标注版本，身份独立数仍null，非匹配不认定不同患者，不自动融合冲突标注。工程证据见artifacts/WO-017/20261009-1142-cohort/duplicate_images/report.json与annotation_variants.json。

根据用户澄清，已有带标注训练数据足以继续推进，新管线pending是转换/核验状态。采用research/05_data_readiness.md的任务分层就绪口径：命名曲线用于图/段监督，覆盖代理用于masked弱监督，训练版本经WO-007验收后可仍为human unreviewed，不以缺全体积人工多类真值阻止全部模型训练。最终准确率评价需要符合范围的参考与隔离划分；十月复现材料缺失不阻塞新路线。没有变更半径、临床阈值或冻结源实现，也没有训练/精度提升宣称。

## DEC-021 · 2026-10-09 · 命名左右增强先建立物理与类别合同

采用默认关闭训练镜像及推理mirror TTA，原因是现有41类含明确左右名，而普通torch.flip不交换类别、斜切数组轴不等于患者RAS左右轴。被动数组/affine重排保持患者坐标和标签不变；积极RAS镜像须物理重采样及明确双侧类别映射，TTA还需逆通道置换。14项合成检查通过只确认合同，未转换临床影像或实现生产增强。17双侧名称配对由字典枚举，RSAT/OTS/grid/未知明确拒绝，未配对类别不推断中线或临床含义。

原文选段与本机源码SHA见research/20261009_mirror_augmentation_audit.md。WO-009/010/012待WO-007后以相同split/backbone/seed/预算消融；不因选段代码推断挑战训练设置或声称精度提升。冻结源、环境、半径和先前4对同影像泄漏约束不改。

## DEC-022 · 2026-10-09 · 显式语义通道与空监督更新合同

旧40语义头的model0为ACOMM，采用显式legacy→model映射和包含该类的Dice合同；若WO-012新头引入背景，另立映射并再决定do_bg，不直接沿用旧字典或nnU-Net参数习惯。21合成检查确认ignore位置零梯度、padding/空病例分母不扰动；原CE全空NaN和组合Dice常数-1保留，guard不是生产trainer已完成。RSAT原名及review flag保留，不自动释放或改标签。

3标量AdamW检查证明可微0不等于不更新：衰减/历史动量仍改参数。后续WO-012遇全空batch须显式跳过更新并定义AMP/scheduler/DDP计步，深监督各尺度需共享覆盖/排除合同。先masked DiceCE再WO-013拓扑项，依赖保持。来源阅读更正、SHA及实测见research/20261009_masked_loss_audit.md；没有新临床训练、阈值或准确率。

## DEC-023 · 2026-10-09 · 弱监督基线先全分辨率，深监督单独验收

采用WO-012首个弱监督体素baseline拟关闭深监督、保留全分辨率masked DiceCE；原因是实际nearest-exact只取代表点，22合成检查显示细支/排除可能因相位丢失，wrapper不等长可静默zip截短。不是证明深监督一般错误或临床精度下降，也未修改生产模型。未来同数据/split/backbone/seed的深监督配置需记录auxhead额外参数/资源，严格验证head/target/weights等长、各尺度支持/未知/冲突/排除和空head分母。

保守cell-consensus只为artifact合同，完整同类覆盖才正监督、混合/部分覆盖或排除变ignore；非整除或fractional scale未实现，未当最佳方法。几何块中心与nearest代表点分开；model0=ACOMM合同不变。研究/SHA/实测见research/20261009_deep_supervision_audit.md，AMP/DDP与患者验证仍待验收；无临床训练或新准确率。

## DEC-024 · 2026-10-09 · 保存网格与原始采集分开验收

179场景/TOF头审计与198资产来源索引确认Fudan/旧train来源159份均为保存interpTOF；旧test/onlytof保存类型和网格不同，原采集到保存版本的可复现关系尚未认证。7001缺失输入节点的hamming参数不认证当年执行；未知kernel/原始采集状态保持null/false。WO-006工程实测范围仍为interp输入，既有监督不因采集追溯缺口统一阻塞。

WO-007绑定来源索引并按患者/同内容组冻结；WO-012在同一已存输入上做model-grid最小消融，计划与强度统计只由开发数据取得，完整记录前后affine/插值/逆映射。真实raw/interp对照须取得可对应的原采集资料，禁止由降采样interp制造raw。来源分层不等于扫描仪域或患者独立；WO-014原始输入端到端宣称另验收。依据及固定公开源码SHA见research/20261009_input_provenance_audit.md；未改冻结源/标签/半径或训练。

## DEC-025 · 2026-10-09 · 身份证据与同内容传递约束分开验收

179场景及所选TOF头在识别键范围内未检出身份字段；scene item ID/文件名/Study或Series UID不直接当患者身份。审计不覆盖全部外部材料或19独立NIfTI身份元数据，不能据此宣布全项目无患者信息或缺训练数据。身份分配机构、匿名对应关系、重复采集仍待核实，独立患者数为null。

WO-007后续接入must-link传递闭包和全语料内容去重，先绑定已验证四对同影像内容，即使affine有微小差异也不拆组；不融合标注。198资产当前产生194暂定约束组件，不是194患者，不同组件不保证独立。19项artifact-only守卫通过，尚未赋split或接入生产；缺身份映射可保留明确临时工程可行性分组，但不得宣称患者独立测试。test10/held-out17用途保持，既有标注继续工程登记。依据/公开快照hash/失败记录见research/20261009_patient_grouping_audit.md；未改冻结后端、训练或准确率。

## DEC-026 · 2026-10-09 · 完整体素指纹接续，不以CRC阴性排除泄漏

179份TOF归档CRC/size筛查仅命中已知四对同内容中的两对，不能把CRC、包hash或文件名不同当患者独立证据。沿用已验证decoded-byte/type/endian/shape指纹，缓存用完整source/member/decoder与几何依赖绑定；affine另存、不自动合并标签。20完整指纹（8旧复核引用/12新）及三种真实标量全数组回读作为有界起步，159待查/19 NIfTI后端待实现；患者数与split保持null。

下一轮在新执行版本中按索引pending接续，不能覆盖当前一次性runner或反复重解码种子。WO-007用全部已认证同内容组传递绑组并继续核实患者作用域；单独约束不等于完整患者去重，不把本轮2/4叫全语料召回率。研究、来源读取/失败与SHA见research/20261009_content_identity_audit.md。冻结生产源/config/标签/半径未改，无训练或新准确率。

## DEC-027 · 2026-10-09 · 内容索引按不可覆盖执行链迁移

缓存必须通过源文件、成员、场景/parent、解码器/几何依赖及实际软件版本核验；旧rows和原执行读标志保留，本轮解码列表单独记录。只自动接续已完成索引；失败/中断保留attempt并须显式审计迁移，不凭超时重抢。较小4例主候选批次为实现与核验该接续入口预留时间，未改变模型或阈值。证据research/20261009_content_resume_audit.md及1936工单组合证据。

## DEC-028 · 2026-10-09 · 两歧义输入的下一合同优先正式Segmentation表示

在完整mask比较之前按官方Layer/LabelValue格式和本地旧QC来源，预先登记两份歧义MRB优先唯一单层Binary Segmentation、保留ScalarVolume对照的下一合同设计。不用test覆盖/精度选择强度阈值；多层/非二值/多候选及源或变换不一致时拒绝自动选择，且继续遵守配对/曲线排除规则。该设计不是专家真值，也未实施进冻结v2，旧歧义状态保持。必须先完成当前pending主候选，再以新执行版本和完整source/member/role证据落实，不能照搬旧QC的first-hit文件搜索。来源、预先登记时间和实际比较见research/20261009_mask_role_audit.md及2036组合证据。

## DEC-029 · 2026-10-10 · 首个评价输入冻结主候选，非默认版本明确排除待复核

WO-017验收要求全部候选有通过/拒绝/需复核状态，并不要求每个非默认标注版本都生成代理体积。初始模型沿冻结v2的默认曲线优先级；148个未选alternative及两角色场景的非默认曲线版本应明确写成需geometry复核、排除首个训练/评价监督，保留源/成员hash和角色/复核原因，不当背景或独立患者。若研究版本差异，再建立单独有预算的消融，不为首个基线重复生成全部alternative代理。先在新执行版本落实两源掩码合同、把视野不匹配病例明确排除，随后冻结全资产/全版本状态交接WO-007。此为监督范围选择而非专家真值或几何认证；本轮只有可核验提案，尚未结WO-017或放开训练。目标是避免非必要全版本体素重复计算，同时保留所有未核验来源与限制。
