# CyberRAG｜中文网络安全防御问答

课程方向 01 NLP。围绕备份恢复、数据分级流转、日志留存、权限复核、终端更新，把**教学模拟制度**与**通用防御科普**分开检索。数据和推理都留在本机，不需要云端 API Key。模拟制度中的数字不能作为合规依据。

## V12：答辩排练与演示预检

- [可编辑 PPT（含逐页备注）](defense/CyberRAG-V12.pptx) · [PDF 备用版](defense/CyberRAG-V12.pdf) · [约 6 分 25 秒讲稿](defense/speech.md) · [30 问与 3 项练习](defense/questions.md)。本版只增加演示和学习材料，不改变 V11 算法或成绩。请向老师确认 AI 辅助范围，按真实贡献说明并亲自核验结果。
- **从已装好资源的项目目录启动**：先关闭旧服务，双击 `demo_check.bat`，必要项通过后按 Y 启动或 N 退出。若看到可选项异常，先检查是否影响所选演示。预检本身不下载、不打开服务；进入 `start.bat` 后若资源被移走，原启动器可能尝试下载。ZIP 不含模型，不能直接替代已配好的项目目录。
- `python -B preflight.py` 只检查版本、资源文件、看板 JSON 和端口可用性，不验证权重内容、显存、驱动或浏览器；`python -B -m unittest test_preflight` 测试预检逻辑。启动后先按下文 V10 两问演练，再切换到[数值归属看板](http://127.0.0.1:8765/dashboard#attribution)。演示失败时使用 PDF 和报告中的已有结果并说明非实时演示。
- 重新生成幻灯片和讲稿：`python defense/build_slides.py`（额外依赖 `python-pptx==1.0.2`）；导出 PDF：`python defense/export_pdf.py`（Windows PowerPoint、pywin32）。生成脚本会覆盖同名文件，手改前请另存。这些工具不属于运行问答服务的依赖。

![本地首页](demo-v11.png)

## V11：数值归属、资料出处与复现

1. 打开[数值归属实验](http://127.0.0.1:8765/dashboard#attribution)。Qwen3-4B 在相同 48 个合成输入上直接生成，基础提示与条件核对提示的严格正确数为 26 和 42。基础提示另有 8 次语义正确但格式不符，详见报告第 14 节。此实验不改变网页选句逻辑。
2. 在“校园 · 140 篇”中选择“公开资料”，查看新增 8 条 Apple 与 FTC 防护问答。展开证据可查看英文原题名和来源。现共有 5,400 条教学模拟制度、140 篇科普（120 篇附官方来源）。下文篇数为历史版本配置。
3. 装好 V5 的 4B Vulkan 配置后，先关闭本地 Demo，再运行 `python evaluate_attribution.py`。首测保留在 `results/attribution.json`、`results/attribution.jsonl`，重跑输出到 `results/reproduced/`。运行 `python -m unittest -v test_attribution test_support test_provenance test_ablation test_multi test_documents test_personal test_v3` 检查 32 项测试。
4. **从 Git 克隆目录**运行 `python check_archive.py`：导出 HEAD 到临时目录，联网安装依赖，执行 `pip check`，重建语料和稀疏索引，测试离线 Web 接口。`--reuse-python` 跳过新环境安装。此检查不下载模型，不验证 GPU 部署；仅解压 ZIP 时没有 Git 历史，请按下文常规安装步骤启动。

![数值归属实验](dashboard-v11.png)

![架构图](results/architecture-v11.svg)

## V10：文档问答的证据核验

1. 双击 `start.bat`，在[问答页](http://127.0.0.1:8765)点击“文档问答”，同时选取 `examples/备份计划.txt`、`examples/日志规范.md`，在输入框下方切换到 **严格核验**。先问“异地备份时间和日志归档周期分别是什么？”，再问“异地备份时间是何时，异地备份费用是多少钱？”。第二问缺费用，严格模式会提示补充资料或拆分问题，不附上部分证据。
2. `POST /ask` 在个人文档请求中传 `strategy=strict`。单文件沿用原文排序，多文件先精简，再按规则检查时间、费用等属性。发现缺项时返回空 `sources` 及 `missing_attributes`；未召回时直接提示证据不足。文档不交给聊天模型。未识别的属性可能漏判，已有原文也可能被误拒，默认仍为完整检索。
3. [证据核验看板](http://127.0.0.1:8765/dashboard#support) 分开显示新题与既有开发题。60 道新题上，精简基线到严格核验：严格正确 26 → 39，缺依据正确拒答 1/30 → 16/30，有依据误拒 2/30 → 6/30。全文属性检查仅为实验对照。详见报告第 13 节。
4. 安装下文依赖与 BGE 资源并构建本地索引，运行 `python evaluate_support.py`。首测保存在 `results/support.json` 和 `results/support.jsonl`，重跑写入 `results/reproduced/`。`python -m unittest -v test_support test_provenance test_ablation test_multi test_documents test_personal test_v3` 运行 30 项检查，`python check_web.py` 检查接口和 Chrome。

![证据核验对照](dashboard-v10.png)

## V9：精简引用与原文匹配

- 上传 2–5 份资料后，在输入框下面选择“完整检索”（默认）或“精简引用”。`POST /ask` 的 `strategy` 分别是 `v7`、`adaptive`。后者过滤部分较弱的新增来源，不改变第一条，也不负责判断问题能否回答。单文件策略不变。
- “原文匹配”只表示摘录、位置标签和引用编号符合本地返回的证据，不证明切题或事实正确。公共科普允许按顺序摘取整句；个人文档逐段核对；核对失败时不展示该答复。缺少语义模型时 Web 端仅摘录首条检索结果。
- [精简引用看板](http://127.0.0.1:8765/dashboard#adaptive) 展示新题和开发题两组数据。新题严格正确 39/48 → 40/48，但两种配置的缺依据正确拒答均为 0/6。请点开引用，确认问题所需内容确实存在。
- 校园模式现为 132 篇科普（112 篇带官方链接），另有 5,400 条模拟制度。新增 12 条见 `resources/campus_plus.jsonl`。下文 V8 篇数对应历史版本。
- `python evaluate_adaptive.py` 重跑时写入 `results/reproduced/`，不覆盖首测。`python -m unittest -v test_provenance test_ablation test_multi test_documents test_personal test_v3` 运行 25 项测试。安装完整模型环境后运行 `python check_web.py` 检查 Chrome 和接口。

![精简引用对照](dashboard-v9.png)

## V8：校园安全、长输入与消融

- V8 当时提供 **校园 · 120 篇**，首页选择“校园安全”分类。该模式在扩展库上增加 25 条来自 12 个官方页面的校园问答。`profile=campus` 可浏览 100 条附具体官方链接的推荐题。原 20 篇通用科普和 5,400 条模拟制度仍在，总计 5,520 条。历史检索配置不变；新增条目未纳入 V6 盲测。
- [消融视图](http://127.0.0.1:8765/dashboard#ablation) 对比 3 种检索策略与 1、3、5 段返回上限。运行 `python evaluate_ablation.py`，已有结果时新文件写入 `results/reproduced/`。216 行是同一批 24 题的组合计分，不是 216 道新题。`python -m unittest test_ablation` 检查计分和策略实现。
- [长上下文视图](http://127.0.0.1:8765/dashboard#long) 展示模型对合成长记录的直接定位测试。安装 `setup_model.py` 和 `setup_v5.py` 中的资源，关闭 Demo 后执行 `python evaluate_long.py`。`python evaluate_long.py --cpu` 可使用小模型 CPU 配置替代。脚本会重写 `results/long-context.json`，先备份要保留的结果。它不读取个人文件或实际会话。
- 看板展示首轮：长输入 6/6、短输入 1/6。`python evaluate_long.py --verify` 用新种子先长后短复核（长 2/3、短 1/3），另测无目标对照：长输入给出无依据编号，短输入多输出句号。见 `results/long-verify.json` 和报告第 11.2 节，不宜只引用首轮成绩。
- 日常 4B 和长输入 0.6B 为不同配置。运行 `python run.py --long` 使用小模型和 Vulkan 的 35,840 token 窗口；显存不足时用 `python run.py --cpu`。长输入测试不等同于多文档问答能力。

## V7：实验看板与多文件问答

1. 启动后打开 [问答页](http://127.0.0.1:8765)，点击右上角的 [实验看板](http://127.0.0.1:8765/dashboard)。V8 的七个视图读取 `results/` 的离线结果，不收集对话。不同实验不要合并计分。
2. 点击“文档问答”，按住 Ctrl 同时选择 `examples/备份计划.txt` 和 `examples/日志规范.md`，提问“异地备份时间和日志归档周期分别是什么？”。点击编号核对各文件第 3 行。示例为教学虚构资料。
3. 每次选择 1–5 份不同名的文件，每份 ≤2 MiB，合计 ≤6 MiB，单份仍有下述 V5 解析限制。每轮携带全部文件，在本机内存中解析。多文件模式最多展示 5 段，每份最多 2 段；不交给聊天模型生成综合结论。一次只选一份时沿用 V5 检索。`POST /ask` 的 `documents` 为 `[{"name":"文件名.txt","data":"纯Base64"}]`，不能与旧的 `document` 同用。
4. `python evaluate_multi.py` 复现 24 题文件检索比较，`python -m unittest -v test_multi test_personal test_documents test_v3` 运行 16 项测试，`python check_web.py` 检查浏览器与接口。详见报告第 10 节。多文件查询仍有多引无关文件的风险，请逐条核对。

![实验看板](dashboard-v7.png)

## V6：公共科普检索模式

输入框下方可切换：**标准**（默认，70 篇，先召回后重排）、**快速**（同样 70 篇，V5 检索）、**扩展**（95 篇，含 `resources/learn.jsonl` 新增的 25 篇）。篇数只计算科普，另有三种模式共用的 5,400 条模拟制度。首页推荐列表只收录直接附官方链接的 50 或 75 篇。切换不影响个人文档。`POST /ask` 和 `GET /library` 支持 `profile=standard|fast|expanded`，前者用 JSON 字段，后者用查询参数。

新电脑请运行下方安装命令，包括 `python setup_v6.py`，下载并校验 [BGE-Reranker-base ONNX 量化版](https://huggingface.co/Xenova/bge-reranker-base)，约 296 MB。未安装重排器时 `start.bat` 不自动下载它，网页只提供快速模式。V6 先按语义与字词分数取前 6 篇，补入三个分项各自的首选，去重后最多 9 篇。重排分数不是事实正确概率。

复现实验：先装好 `python setup_v5.py` 的 4B 配置、BGE 向量模型与重排模型，停止 Web 服务，再运行 `python evaluate_faq.py`。实验不需要外部 API。48 道新题中，快速、标准、扩展分别严格正确 37、41、40 道，中位耗时分别 296、820、829 毫秒。见报告第 9 节和 `results/faq-comparison.json`、`results/faq-comparison.jsonl`。另 16 道用于调参的题目见 `results/faq-dev.jsonl`，不能与独立题合并计分。

## V5：本地文档与会话管理

- 完成下方 Windows 安装流程后，可另运行 `python setup_v5.py` 安装 [Qwen3-4B Q4_K_M](https://huggingface.co/Qwen/Qwen3-4B-GGUF) 与 llama.cpp Vulkan 运行器，需约 2.6 GB 额外空间。已下载 4B 时，双击 `start.bat` 或运行 `python run.py` 优先将 18 层放到 Vulkan0 上，失败时尝试 CPU 小模型。`python run.py --cpu` 强制长窗口配置；`python run.py --offline` 仅检索。模型不随 Git 或压缩包分发。
- V5 的单文件路径支持选择 **一份** TXT、MD 或有文字层的 PDF（≤2 MiB、≤10 万字符、≤300 块、PDF ≤50 页；不支持加密和纯扫描 PDF）。每次提问把该文件发送至本机 FastAPI 重新解析。文档采用关键词初筛、BGE 重排，直接返回至多 3 段原文和行号或页码，不转发给聊天模型，不混用公共知识库。仅处理可信文件，不建议输入秘密或个人敏感信息。
- 会话支持新建、切换、改名和删除。默认刷新即清空；点击“仅内存”可选择将普通会话明文存到该浏览器。文档会话不写入 localStorage；“清空对话”保留当前文件，“删除”移除会话。共享设备不要开持久化。不要将此服务暴露到公网。
- 停止服务后 `python compare_profiles.py` 运行两种部署配置的 16 题对照；结果在 `results/profiles.json`。`python -m unittest -v test_documents test_personal test_v3` 运行 13 项接口、解析和检索测试。`python check_web.py` 在临时端口运行，标准路径的 Chrome 存在时也验证文档引用与浏览器保存隔离。

## V4：多轮问答与分类浏览

首页 `/library` 包含 50 条可按分类及标题搜索的推荐题，来自 `resources/defense.jsonl` 和 `resources/guide.jsonl`。所有推荐题均附官方来源；50 个标题精确匹配检查只验证入口映射。加上原有 5,420 条，共 5,470 条。制度查询请先试“模拟内规：订单库、核心交易，能否恢复？”，再点“本地快照”“校验失败”。条件冲突时可点选一个状态或输入“更正为……”；不同场景建议先清空对话。

- `python evaluate_dialogues.py`：重现 30 组制度对话的冻结 V3.1/V4 对比，不调用生成模型。V4 全程正确 24/30，V3.1 为 15/30。`results/dialogues.jsonl` 有完整轨迹。测试后增加的权限冲突修补在比较时关闭。
- `python check_web.py`：检查 50 条标题、三轮补答与冲突回归；如安装了标准路径的 Windows Chrome，会用隔离配置重建桌面和 [390 像素窄屏截图](demo-v7-narrow.png)。模拟视口不是手机真机。
- `dialogue.py` 包含 V4 的字段识别与多轮逻辑。首轮推荐题可用 `GET /library` 获取，`POST /ask` 的 `suggestions` 为可点击补充条件，`missing` 下标 0–3 对应各类制度的四项要求。

## V3.1（历史版本）：日常防护与制度追问

`states.py` 增加制度状态的口语匹配。执行 `python -m unittest test_v3` 做本机回归；执行 `python evaluate_states.py` 比较 V3/V3.1 的制度检索与追问，不运行生成模型。第二批 30 题中，V3.1 的完整制度命中为 9/20，缺条件追问 10/10。第一批 35 题用于诊断后不再视为 V3.1 的独立测试。详见报告第 6 节。

- 首页使用“换一组问题”浏览新例子，点击回答的 `[1]` 展开原文。`resources/defense.jsonl` 新增 25 条中文改写，逐条附 FTC、Apple 或 Google 的来源链接。原 5,420 条与原始稀疏索引不变，V3 额外加载 25 条，总计 5,445 条。
- 试问“模拟内规：订单库、核心交易、本地快照”，再补充“演练通过”。制度分支匹配四项标签及同义词，不完整或有歧义会追问，匹配后展示原文。词表使用 `make_data.py` 中的 `ASK`，因此旧制度题只能作为开发数据。
- 科普分支用 [BGE-small-zh-v1.5 的 ONNX 量化版](https://huggingface.co/Xenova/bge-small-zh-v1.5) 对 45 篇科普的标题和全文编码，按语义相似度与字词重合度排序。Qwen 返回句子编号而非事实改写，程序保留限制句，编号无效就展示全文。即使句子完全来自原文，也可能选错文档或丢失语境。
- `setup_bge.py` 将固定版本的权重和词表下载到 `runtime/bge` 并核验。未安装 BGE 时直接执行 `run.py` 会走 V2；`start.bat` 会自动补齐 BGE 文件。已安装 V2 的用户请先升级 `requirements.txt` 中的依赖，建议使用独立虚拟环境。
- V3 对照实验：停止 Demo 后运行 `python evaluate_holdout.py`。以 `tests/holdout.jsonl` 的固定摘要检查 35 道独立生成的新题，运行 V2 与 V3 两个完整系统，结果写到 `results/holdout.jsonl` 和 `results/holdout.json`。其中 `generated` 仅统计模式以 Qwen 开头的响应；V3 对应选句，非自由生成。新题不覆盖新增 25 条科普，另有一条新增文档的接口冒烟测试。

## Windows x64 复现

建议 Python 3.10.9，至少 4 GB 可用内存，2 GB 可用磁盘，含 `curl.exe`。第一次安装需联网访问 PyPI、GitHub 和 Hugging Face。以下在项目目录用 cmd 执行：

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python make_data.py
python indexer.py
python -S setup_model.py
python -S setup_bge.py
python setup_v6.py
python run.py
```

打开 [Web Demo](http://127.0.0.1:8765) 或 [接口文档](http://127.0.0.1:8765/docs)。已有环境的电脑可双击 `start.bat`。退出在命令窗口按 Ctrl+C。模型服务仅监听 `127.0.0.1:18089`，单并发；不要直接暴露到公网。离线无权重时 `python run.py --offline` 不自动启动模型，若模型端口没有服务则只摘录原文。端口冲突时先关掉上一次启动的程序。

基础 CPU 模型为[官方 Qwen3-0.6B-GGUF Q8_0](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF)，运行器为 [llama.cpp b6500](https://github.com/ggml-org/llama.cpp/releases/tag/b6500) CPU 版，下载后校验 SHA-256。首次下载不等于训练。本实验使用冻结模型、无微调，不需要训练脚本；`indexer.py` 拟合 IDF 并持久化稀疏向量。`runtime/` 与可重建的 `data/` 不进 Git。更改语料后必须重新生成和建索引。

## 怎样演示

1. 提问“什么是多因素认证？”，追问“那密码和安全问题算吗？”，点击 `[1]` 比较原文。清空对话后本页历史清除。
2. 提问“模拟内规：订单库、核心交易、本地快照、演练通过，怎么处理？”，再删掉一个条件观察拒答。模拟数值来自本项目规则表，引用网址只说明框架背景。
3. 提问“明天上海会下雨吗？”验证域外拒答。检索分是排序值，不是正确概率。不要输入真实个人信息、生产日志或密钥。

## 复现实验

先停止 Demo，在已激活的环境依次运行 `python evaluate.py` 和 `python evaluate_v2.py`，不要同时运行。前者比较基线和 V1，后者运行历史版本 V2 并对三版执行规则审计，新增 `results/v2.jsonl`、`v2.json`、`follow-v2.json` 和 `audit*.json`。首轮会启动独立模型进程，先检查接口、多轮和长提示词分词长度，再运行两版各 188 题。输出 `results/smoke.json`、`predictions.jsonl`、`metrics.json` 和 `comparison.svg`。长提示词只验证构造与分词，不代表通过长距离推理准确性测试。`python audit.py` 可单独重做基线和 V1 审计。CPU 型号会影响耗时及个别生成结果。

- `make_data.py`：固定种子，生成 5,420 条文档和 148 道问答。`evaluate.py` 另构造 40 道不同 ID 的条件齐全对照题。
- `indexer.py`：NFKC 清理、去重、滑窗切块、字符 2/3-gram 和英文词、TF-IDF 归一化、SciPy 稀疏向量库。
- `rag.py`：向量检索、词汇归一、分区和条件匹配、追问改写、证据提示、生成与回退。模型回答并非一定正确，尤其要核对条件与否定词。
- `app.py` 与 `index.html`：FastAPI 和无外部依赖的中文对话界面。`POST /ask` 示例：`{"question":"什么是最小权限？","history":[]}`。历史只应含之前轮次的 `role` 和 `content`。

## 提交

实验报告：[sz2615026-唐钰林-01-NLP.md](sz2615026-唐钰林-01-NLP.md)。复制项目到课程仓库个人提交目录，按课程仓库当前 PR 模板填写，标题 `[作业01-NLP] sz2615026 唐钰林 - 领域特定RAG问答系统`。本地地址仅适用于运行程序的电脑，不能当作公共演示链接。
