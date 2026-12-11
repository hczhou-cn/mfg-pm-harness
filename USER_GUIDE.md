# mfg-pm-harness v2.0 使用说明书（操作手册）

> 本手册面向**产品经理、B 端解决方案架构师与一人公司独立开发者**，带你从 0 上手这套「通用内核 + 可插拔领域包 + 弹性赛道 + 自动化门控」的产品工程化交付系统。

---

## 目录
1. [一图看懂 Harness v2.0 核心架构](#1-一图看懂-harness-v20-核心架构)
2. [选型决策表：1 分钟选对 Pack / Track / Stack](#2-选型决策表1-分钟选对-pack--track--stack)
3. [五大高频实战场景（对话话术 + CLI 命令）](#3-五大高频实战场景对话话术--cli-命令)
4. [人机协同 SOP：每阶段你只需要做什么](#4-人机协同-sop每阶段你只需要做什么)
5. [停靠交付、工时报价与多项目并行管理](#5-停靠交付工时报价与多项目并行管理)
6. [进阶扩展：3 分钟定制你自己的行业领域包](#6-进阶扩展3-分钟定制你自己的行业领域包)
7. [全量 CLI 命令速查与常见问题（FAQ）](#7-全量-cli-命令速查与常见问题faq)

---

## 1. 一图看懂 Harness v2.0 核心架构

这套框架的核心思想是：**把“从模糊想法到可运行软件”的过程，拆成可检验、可随时停靠打包、可追溯变更的标准化流水线**，同时避免拿重型工业规范去拖慢轻量产品。

```mermaid
flowchart LR
    IN["原始痛点 / 会议纪要 / 已有PRD / 老代码"] --> INIT["init_project.py 或 import_project.py"]
    INIT --> CFG["选定组合: Domain Pack + Track + Stack"]
    CFG --> S0["00_intake\n需求立项"]
    S0 -->|"enterprise"| S1["01_brd\n商业立项"]
    S1 --> S2["02_prd\n工程PRD"]
    S0 -->|"standard"| S2
    S2 --> S3["03_prototype\n高保真原型"]
    S0 -->|"lite"| S3
    S3 -->|"enterprise"| S4["04_testcases\n测试与UAT"]
    S4 --> S5["05_app\n全栈代码与测试"]
    S3 -->|"lite / standard"| S5
    S0 & S1 & S2 & S3 & S4 & S5 -. "每阶段 gate_check.py 自检 + PM 拍板" .-> EXP["export_bundle.py\n任意阶段停靠打包 / 工时报价 / PPT大纲"]
    EXP -. "1→N 需求变更" .-> IMP["impact.py\nRTM 影响分析 + 生成 CR 单"]
```

### 你只需记住 5 个核心概念
| 概念 | 一句话解释 | 对应位置 |
| :--- | :--- | :--- |
| **Domain Pack（领域包）** | 决定 Agent 遵循什么行业铁律、门控检查哪些章节、默认工时系数是多少 | `packs/<pack>/` |
| **Track（赛道）** | 决定跑哪些阶段（轻量 3 阶段 / 标准 4 阶段 / 企业全套 6 阶段） | `lite` / `standard` / `enterprise` |
| **Stack（技术栈预设）** | 决定 `05_app` 全栈编码采用哪种架构与运行方式 | `stacks/<stack>.md` |
| **Stage-Gate（门控）** | 每阶段必须先跑 `gate_check.py` 过自动化质量门禁，再由你拍板，严禁 Agent 越级狂飙 | `scripts/gate_check.py` |
| **RTM（需求追溯矩阵）** | 串联 `PAIN → BR → FR → UI → TC → 代码` 的总账，用来防漏需求、估工时、查变更影响 | `projects/<slug>/rtm.csv` |

---

## 2. 选型决策表：1 分钟选对 Pack / Track / Stack

随时可以运行 `python3 scripts/init_project.py --list-presets` 查看全部预设。日常按下面三张表直接选即可：

### 2.1 选领域包（`--pack`）
| 你要做什么项目 | 推荐 Pack | 默认赛道 | 默认技术栈 | 内置核心约束 |
| :--- | :--- | :---: | :---: | :--- |
| MES / QMS / WMS / APS / 整车 COP 等工厂工业软件 | `mfg-b2b` | `enterprise` | `python-sqlite` | 三流合一、多级工厂隔离、批次追溯、异常逆向流、PC/PDA 双端 |
| CRM / OA / HR / 财务 / 供应链门户 / 商业 SaaS | `b2b-saas` | `standard` | `fastapi-react` | 多租户隔离、RBAC+审计、批量导入导出、Webhook/OpenAPI |
| AI Agent / 知识库 RAG / Copilot / 智能工作流 | `ai-native` | `standard` | `nextjs-supabase` | 确定性分层、Golden Eval 基准、HITL 人机接管、成本/延迟预算 |
| 一人公司 MicroSaaS / 效率小工具 / C 端验证产品 | `indie-mvp` | `lite` | `nextjs-supabase` | 单一 Core Aha 闭环、空状态引导、极简范围、零包袱速发 |

### 2.2 选赛道（`--track`）
| 赛道 | 经过的阶段 | 适用时机 |
| :--- | :--- | :--- |
| `lite` | `00_intake → 03_prototype → 05_app` | 自己做独立小工具、快速验证想法、半天到一天出可运行 Demo |
| `standard` | `00_intake → 02_prd → 03_prototype → 05_app` | 常规商业软件开发、外包移交、客户售前方案与交互演示 |
| `enterprise` | `00_intake → 01_brd → 02_prd → 03_prototype → 04_testcases → 05_app` | 主机厂/大客户项目、需要立项 ROI 论证与正式 UAT 签字验收 |

> **灵活调整**：哪怕一开始选了 `lite`，做到一半发现客户要补正式 PRD 或测试用例，随时可以运行 `python3 scripts/gate_check.py --project <slug> --set-track standard`（或 `enterprise`）原地升级赛道！

### 2.3 选技术栈（`--stack`）
| 技术栈预设 | 适用场景 | 特点 |
| :--- | :--- | :--- |
| `python-sqlite` | 工厂局域网离线部署、客户现场零安装 PoC | Python 3.9+ 标准库零外部依赖，一行命令秒启，自带 SQLite 与单元测试 |
| `fastapi-react` | 正规中大型 B 端/SaaS 长期演进 | FastAPI + Pydantic + React/TS/Vite，标准 OpenAPI 文档，易切 PostgreSQL |
| `nextjs-supabase` | 一人公司云端速发、AI 流式交互产品 | Next.js App Router + Tailwind + Supabase/Prisma，易一键部署上线 |

---

## 3. 五大高频实战场景（对话话术 + CLI 命令）

在本工作区打开对话，**最省心的用法是直接用自然语言指挥 Agent**（Agent 会自动调用对应脚本和 Skill）；你也可以随时手动敲 CLI 命令。

### 场景 A：一人公司极速 MVP（最快出活）
- **直接对 Agent 说**：
  > “帮我启动一个新项目 `invoice-snap`（独立开发者发票自动归类助手），用 `indie-mvp` 领域包和 `lite` 赛道，技术栈用 `python-sqlite`，目标做到 `05_app`。核心痛点是我每月整理微信/邮箱里的 PDF 电子发票太耗时，希望能批量拖入自动识别金额税号并导出月度汇总表。”
- **等价初始化命令**：
  ```bash
  python3 scripts/init_project.py \
    --slug invoice-snap \
    --name "独立开发者发票助手" \
    --pack indie-mvp \
    --track lite \
    --stack python-sqlite \
    --stop-at 05_app
  ```
- **流转体验**：Agent 只写一页纸 `00_intake.md` → 你确认后**直接跳过 BRD/PRD** 进入 `03_prototype` → 确认后直接进入 `05_app` 写代码跑测试。

---

### 场景 B：B 端 SaaS / AI 应用售前演示（做到原型停靠 + 出报价）
- **直接对 Agent 说**：
  > “启动一个 `ai-native` 领域包、`standard` 赛道的项目 `ai-kb-copilot`（企业售后知识库 Copilot），先停靠在 `03_prototype` 给客户演示，交付时顺便按 2500 元/人天出一份工时报价和汇报大纲。”
- **等价命令**：
  ```bash
  # 初始化并设定停靠于原型阶段
  python3 scripts/init_project.py \
    --slug ai-kb-copilot \
    --name "企业售后知识库 Copilot" \
    --pack ai-native \
    --track standard \
    --stop-at 03_prototype

  # 原型审批通过后，一键打包 + 生成报价表与 PPT 汇报大纲
  python3 scripts/export_bundle.py \
    --project ai-kb-copilot \
    --up-to 03_prototype \
    --with-estimate \
    --day-rate 2500 \
    --currency CNY
  ```

---

### 场景 C：制造业强合规企业级项目（全 6 阶段闭环）
- **直接对 Agent 说**：
  > “启动一个 `mfg-b2b` + `enterprise` 项目 `mes-stamping-wip`（冲压车间在制品报工与追溯系统），业务域 `MES`，按 6 阶段严格推进，每个阶段停下来给我评审。”
- **等价命令**：
  ```bash
  python3 scripts/init_project.py \
    --slug mes-stamping-wip \
    --name "冲压车间 WIP 报工与追溯系统" \
    --pack mfg-b2b \
    --track enterprise \
    --domain MES \
    --stop-at 05_app
  ```

---

### 场景 D：手里已有现成 PRD / 需求表 / 老代码，中途切入
当你已经从客户、飞书文档或老项目拿到现成资料，**不需要重走 `00_intake` 和 `01_brd`**：
- **导入已有 Markdown PRD，直接做高保真原型**：
  ```bash
  python3 scripts/import_project.py \
    --slug crm-lead-hub \
    --name "B2B 线索管理中心" \
    --pack b2b-saas \
    --track standard \
    --from-file /path/to/customer_prd.md \
    --as-stage 02_prd \
    --start-at 03_prototype
  ```
- **导入已有 CSV 需求表**：`--from-file /path/to/reqs.csv`（自动识别 `fr_id / title / 需求名称 / priority / 优先级` 等列并生成 `rtm.csv`）。
- **接管已有老项目代码目录**：
  ```bash
  python3 scripts/import_project.py \
    --slug legacy-tool-v2 \
    --name "存量效率工具二期改造" \
    --pack indie-mvp \
    --track lite \
    --from-code /path/to/existing_repo \
    --start-at 05_app
  ```
- 导入完成后，直接告诉 Agent：**“检查 `crm-lead-hub` 自动提取的 `rtm.csv`，然后直接进入 `03_prototype` 阶段。”**

---

### 场景 E：1 → N 需求变更与二期迭代（不改漏任何一处）
项目做完原型或上线后，客户提出改某个需求（比如“特采放行增加二级会签”），先查影响面再动手：
```bash
# 1. 按需求编号或关键词扫描全链路影响面（RTM + 文档 + 原型 + 测试 + 源码）
python3 scripts/impact.py --project qms-iqc-workbench --ids FR-003 --keyword 特采

# 2. 确认要改时，一键生成受控变更单 projects/<slug>/changes/CR-001_xxx.md
python3 scripts/impact.py \
  --project qms-iqc-workbench \
  --ids FR-003 \
  --create-cr "MRB特采增加二级会签"

# 3. 若需回到上游修订 PRD（版本号自动递增 v1.0 -> v1.1）
python3 scripts/gate_check.py \
  --project qms-iqc-workbench \
  --rollback-to 02_prd \
  --comment "执行 CR-001：补充二级会签状态与审批角色"
```
随后告诉 Agent：**“按照 `changes/CR-001_xxx.md` 里的影响文件清单同步更新 PRD、原型、用例和代码，最后跑通全阶段 `gate_check`。”**

---

## 4. 人机协同 SOP：每阶段你只需要做什么

为了降低你的心智负担，每一阶段都遵循固定的**三步闭环**：

1. **Agent 自动产出 + 自检**：Agent 按当前 `pack` 和阶段 Skill 产出交付物，然后自动运行 `gate_check.py`。
   - 出现 **`ERROR`（阻断项）**（如漏了必填章节、残留 `TODO/TBD`、P0 需求没映射原型/用例/代码）：Agent 会自己修到 **PASS**，不拿半成品打扰你。
   - 出现 **`WARNING`（提示项）**（如 `[待确认]` / `[默认假设]` 项、非 P0 未覆盖项）：会汇总到评审卡让你定夺。
2. **你只看《阶段评审摘要卡》并回复选项**：
   - **回复 `A`（通过）**：Agent 冻结当前版本（`v0.1 → v1.0`），自动推进到下一个激活阶段（或到达 `target_stop_stage` 自动停靠）。
   - **回复 `B + 修改意见`**：例如“B，把审批流改成金额超过 5 万才需要总监复核”。Agent 修订后递增草稿版本（`v0.1 → v0.2`）重新自检。
   - **回复 `C`（现在停靠打包）**：立刻在此阶段打包产出离线门户、报价表和 zip。
   - **回复 `D`（改赛道 / 改停靠点 / 回退上游）**：灵活调整节奏。
3. **不想逐阶段停顿怎么办？**
   - 如果你很明确想一口气出成品，可以直接说：**“本项目全自动跑到 `03_prototype` 再停下来给我看，中间默认采用推荐假设”**。Agent 仍会逐阶段跑通 `gate_check.py` 保证质量，但不会每步打断你。

---

## 5. 停靠交付、工时报价与多项目并行管理

### 5.1 打包产出物一览（`projects/<slug>/exports/`）
运行带 `--with-estimate` 的打包命令后，你会得到一个文件夹和同名 `.zip`，里面包含：
- `index.html`：双击即可离线打开的**交付门户页**（展示赛道进度条、所有文档与原型入口、可搜索筛选的 RTM 矩阵、总工时与报价 KPI）。
- `delivery_summary.md`：结构化阶段交付总览与恢复推进命令。
- `effort_estimate.csv`：带 UTF-8 BOM 的 **Excel 工时与报价表**（按 `FR-XXX` 拆分设计/研发/测试人天与小计金额，发给客户或外包团队可直接改系数）。
- `proposal_outline.md`：**PPT / 标书 / 汇报方案大纲**（自动汇总 P0/P1 范围、工作量、预算与技术栈，直接复制到飞书文档或 Slides 即可汇报）。
- 截止停靠阶段的全部文档、原型、测试、代码与变更单（自动过滤 `node_modules`、`__pycache__`、`.DS_Store`）。

### 5.2 停靠后如何恢复继续推进？
比如项目停靠在 `03_prototype` 两周后，客户签单了要继续做全栈开发：
```bash
python3 scripts/gate_check.py --project <slug> --set-stop-at 05_app
```
然后对 Agent 说：**“恢复项目 `<slug>`，继续推进当前阶段”**，它会直接读取 `state.json` 和 `rtm.csv` 无缝续接。

### 5.3 同时盯多个并行项目（Portfolio Dashboard）
一人公司或资深 PM 经常并行 3~5 个项目，随时运行：
```bash
# 终端一眼看清所有项目的领域、赛道、进度、RTM 覆盖率与建议下一步
python3 scripts/dashboard.py

# 导出可视化 HTML 面板（projects/dashboard.html）浏览器打开
python3 scripts/dashboard.py --html

# 按状态或领域包筛选（如只看待评审或已停靠的项目）
python3 scripts/dashboard.py --status awaiting_review
python3 scripts/dashboard.py --pack ai-native
```

---

## 6. 进阶扩展：3 分钟定制你自己的行业领域包

如果你想拓展到新行业（例如跨境电商 `ecommerce`、医疗软件 `healthtech`、低代码插件等），**无需改任何一行 Python 代码**：

1. 在 `packs/` 下新建目录，例如 `packs/ecommerce/`。
2. 复制 `packs/b2b-saas/pack.json` 到 `packs/ecommerce/pack.json`，修改：
   - `pack_id`、`name`、`default_domain`、`valid_domains`
   - `default_track` 与 `default_stack`
   - `stage_required_headings`（定义你希望门控强制检查的文档章节关键词）
   - `estimation_profile`（按你们团队效率调整 P0/P1/P2 的设计/研发/测试默认人天）
3. 新建 `packs/ecommerce/principles.md`，写下 5~8 条该行业的避坑铁律（如库存超卖防扣、订单逆向退款、汇率与税务合规等）。
4. 立刻生效！运行 `python3 scripts/init_project.py --list-presets` 即可看到新包，新建项目直接 `--pack ecommerce`。

---

## 7. 全量 CLI 命令速查与常见问题（FAQ）

### 7.1 CLI 速查表
| 目标 | 命令 |
| :--- | :--- |
| 查看全部领域包/赛道/栈 | `python3 scripts/init_project.py --list-presets` |
| 新建项目 | `python3 scripts/init_project.py --slug <slug> --name "<名>" --pack <pack> --track <track> --stack <stack> --stop-at <stage>` |
| 存量文档/代码中途导入 | `python3 scripts/import_project.py --slug <slug> --name "<名>" --pack <pack> --from-file <file> --as-stage 02_prd --start-at 03_prototype` |
| 跑门控自检并写回状态 | `python3 scripts/gate_check.py --project <slug> --stage <stage\|all> --update-state` |
| 记录 PM 审批通过 | `python3 scripts/gate_check.py --project <slug> --stage <stage> --record-decision approved --comment "<备注>"` |
| 记录打回修订（递增草稿版） | `python3 scripts/gate_check.py --project <slug> --stage <stage> --record-decision changes_requested --comment "<意见>"` |
| 恢复停靠项目 / 切换赛道 | `python3 scripts/gate_check.py --project <slug> --set-stop-at 05_app --set-track enterprise` |
| 变更影响分析 + 生成 CR 单 | `python3 scripts/impact.py --project <slug> --ids FR-001 --create-cr "<变更标题>"` |
| 停靠打包 + 报价表 + 汇报大纲 | `python3 scripts/export_bundle.py --project <slug> --up-to <stage> --with-estimate --day-rate 2000` |
| 多项目总览 + 导出 HTML | `python3 scripts/dashboard.py --html` |
| 运行框架自身自动化回归测试 | `python3 scripts/test_harness.py` |

### 7.2 常见问题（FAQ）
- **Q1：运行 `gate_check.py` 报错 `缺少必填章节`，怎么解决？**
  - 检查对应 `packs/<pack>/pack.json` 中的 `stage_required_headings`，确保 Markdown 标题包含对应关键词组之一即可。
- **Q2：文档里写 `[待确认]` 会导致门控失败吗？**
  - **不会**。`[待确认]` 和 `[默认假设: ...]` 只会触发 `WARNING` 并汇总进评审卡提醒你拍板；但 `TODO`、`TBD`、`待填写`、`{{...}}` 属于阻断型 `ERROR`，必须清理。
- **Q3：以前 v1.0 建的老项目还能用吗？**
  - **完全兼容**。旧项目的 `state.json` 没有 `pack` 和 `track` 字段时，所有 v2.0 脚本会自动将其识别为 `pack=mfg-b2b`、`track=enterprise`，无缝使用 `dashboard.py`、`impact.py` 和工时报价导出。
- **Q4：原型 HTML 需要联网或装 Node 吗？**
  - **不需要**。`03_prototype/index.html` 与 `exports/*/index.html` 均为零外部依赖纯静态网页，发给客户后双击即可离线打开演示。
