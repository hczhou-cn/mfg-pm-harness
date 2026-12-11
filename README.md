# mfg-pm-harness v2.0 — 通用产品工程化交付 Agent Harness（制造业增强版）

`mfg-pm-harness` 是一套面向 **产品经理、B 端解决方案架构师与一人公司独立开发者** 的端到端软件工程交付框架。v2.0 升级为 **「通用核心引擎 + 可插拔领域包（Domain Packs）+ 三档弹性赛道（Tracks）+ 技术栈预设（Stacks）」** 架构，既完整保留制造业 B 端（MES / QMS / WMS / COP 等）的强合规深度，又能一键泛化到通用 B2B SaaS、AI 原生应用与极速独立产品 MVP。

> 📘 **完整实操手册**：请查看 [USER_GUIDE.md](USER_GUIDE.md)（包含选型决策表、5 大实战场景话术、人机协同 SOP、工时报价、多项目面板与自定义领域包教程）。

---

## 核心能力（v2.0）

- **可插拔领域包（`packs/`）**：核心引擎与行业规范解耦，开箱内置 4 套领域包，按项目自动加载设计铁律、门控章节与工时系数：
  - `mfg-b2b`：制造业 B 端（三流合一、工厂多级组织、批次追溯、异常逆向流、PC/PDA 端侧适配）
  - `b2b-saas`：通用 B 端与多租户 SaaS（组织隔离、RBAC/审计、批量导入导出、Webhook/OpenAPI）
  - `ai-native`：AI 原生与 Agent 产品（确定性分层、Golden Eval 基准、HITL 人机接管、成本与延迟约束）
  - `indie-mvp`：一人公司 / 独立产品极速 MVP（Core Aha 闭环、空状态引导、零包袱速发）
- **三档弹性赛道（`--track`）**：轻重皆宜，避免小项目写重文档：
  - `lite`：`00_intake → 03_prototype → 05_app`（一页纸立项，极速出原型和代码）
  - `standard`：`00_intake → 02_prd → 03_prototype → 05_app`（常规 B 端与售前高频）
  - `enterprise`：`00_intake → 01_brd → 02_prd → 03_prototype → 04_testcases → 05_app`（强合规企业级全闭环）
- **存量文档 / 代码中途切入（`import_project.py`）**：丢进已有 PRD、需求 CSV 或老项目代码目录，自动抽取 `PAIN/BR/FR` 预填 `rtm.csv`，直接从中间阶段开干。
- **变更影响分析与受控迭代（`impact.py`）**：输入任意 `BR/FR/UI/TC` 或关键词，自动扫描 `rtm.csv` 与全仓库文档/源码引用，一键生成 `changes/CR-XXX.md` 变更单。
- **任意阶段停靠打包 + 商务工时报价导出（`export_bundle.py`）**：生成 `delivery_summary.md`、离线门户 `index.html`、Excel 兼容工时报价表 `effort_estimate.csv`、PPT/标书大纲 `proposal_outline.md` 及 `.zip` 压缩包。
- **多项目组合总览面板（`dashboard.py`）**：一条命令掌握所有并行项目的领域、赛道、进度、RTM 覆盖率与下一步动作，支持导出可视化 `projects/dashboard.html`。
- **`05_app` 技术栈预设（`stacks/`）**：内置 `python-sqlite`（零依赖单机/工厂内网）、`fastapi-react`（标准企业前后端分离）与 `nextjs-supabase`（独立 SaaS / AI 云端速发）。

---

## 目录结构

```text
mfg-pm-harness/
├── AGENTS.md                        # v2.0 总控协议（Core + Packs + Tracks + Stage-Gate）
├── packs/                           # 可插拔领域包（pack.json + principles.md）
│   ├── mfg-b2b/                     # 制造业 B 端（默认向后兼容 v1.0）
│   ├── b2b-saas/                    # 通用 B 端与商业 SaaS
│   ├── ai-native/                   # AI 原生应用与 Agent
│   └── indie-mvp/                   # 一人公司 / 独立产品极速 MVP
├── stacks/                          # 05_app 技术栈预设规范
│   ├── python-sqlite.md
│   ├── fastapi-react.md
│   └── nextjs-supabase.md
├── .agent/skills/                   # 6 个阶段独立 Skill（按需加载）
├── templates/                       # 文档与矩阵模板（含 Lite 一页纸模板）
├── scripts/                         # 零外部依赖 Python 3.9+ 自动化工具集
│   ├── harness_core.py              # 共享内核（Pack/Track/Stack/RTM）
│   ├── init_project.py              # 初始化新项目（支持 --list-presets）
│   ├── import_project.py            # 存量 PRD/CSV/代码中途切入导入
│   ├── gate_check.py                # 按 Pack & Track 的门控自检与状态流转
│   ├── impact.py                    # RTM 变更影响分析与 CR 生成器
│   ├── export_bundle.py             # 阶段打包、工时报价 CSV 与汇报大纲导出
│   ├── dashboard.py                 # 多项目总览面板（CLI / JSON / HTML）
│   └── test_harness.py              # Harness 自身端到端自动化回归测试
└── projects/                        # 业务项目孵化区（每个项目独立子目录）
```

---

## 快速上手

### 1. 直接对 Agent 描述需求（推荐）
在工作区中直接告诉 Agent 你的想法、行业类型和期望节奏，例如：
- **制造业重型交付**：“启动 `qms-iqc-workbench`，用 `mfg-b2b` + `enterprise` 做到 `03_prototype` 给车间评审。”
- **一人公司极速 MVP**：“我要做一个给独立开发者用的发票自动归类小工具，用 `indie-mvp` + `lite` 赛道，直接走 `nextjs-supabase` 跑通。”
- **存量 PRD 中途切入**：“这是客户发来的 `crm_prd.md`，用 `b2b-saas` 导入并直接从 `03_prototype` 开始做演示原型。”

### 2. CLI 命令速查
```bash
# 查看全部内置领域包、赛道与技术栈预设
python3 scripts/init_project.py --list-presets

# 1) 初始化一个 AI 原生标准项目
python3 scripts/init_project.py \
  --slug ai-kb-copilot --name "企业知识库 Copilot" \
  --pack ai-native --track standard --stack nextjs-supabase --stop-at 03_prototype

# 2) 初始化一个一人公司极速 MVP
python3 scripts/init_project.py \
  --slug invoice-snap --name "独立开发者发票助手" \
  --pack indie-mvp --track lite --stop-at 05_app

# 3) 从已有 PRD 文件中途切入，自动提取 rtm.csv 并直入原型阶段
python3 scripts/import_project.py \
  --slug crm-lead-hub --name "B2B 线索中心" \
  --pack b2b-saas --track standard \
  --from-file /path/to/existing_prd.md --as-stage 02_prd --start-at 03_prototype

# 4) 执行阶段门控自检并记录审批
python3 scripts/gate_check.py --project ai-kb-copilot --stage 00_intake --update-state
python3 scripts/gate_check.py --project ai-kb-copilot --stage 00_intake \
  --record-decision approved --comment "范围确认通过"

# 5) 评估需求变更影响面并生成 CR 变更单
python3 scripts/impact.py --project qms-iqc-workbench --ids FR-003 --create-cr "MRB特采增加二级会签"

# 6) 阶段停靠打包 + 生成 Excel 工时报价表与 PPT 汇报大纲
python3 scripts/export_bundle.py --project qms-iqc-workbench \
  --up-to 03_prototype --with-estimate --day-rate 2000 --currency CNY

# 7) 查看所有并行项目进度总览（并导出可视化 HTML 面板）
python3 scripts/dashboard.py --html
```

---

## 内置示范案例（`projects/`）

| 项目目录 | 领域包 / 域 | 停靠/完成阶段 | 包含产物 |
| :--- | :--- | :--- | :--- |
| [`projects/qms-iqc-workbench/`](projects/qms-iqc-workbench/) | `mfg-b2b` / QMS（来料质检 IQC） | `05_app`（全链路完成） | Intake、BRD、PRD、高保真交互原型、测试用例与 UAT 清单、可运行全栈应用（含自动化测试与 `WALKTHROUGH.md`）、RTM 追溯矩阵 |
| [`projects/oem-cop-system/`](projects/oem-cop-system/) | `mfg-b2b` / QMS（整车生产一致性 COP） | `05_app`（全链路待终审） | Intake、BRD、PRD、高保真交互原型、测试用例与 UAT 清单、可运行三端全栈应用（含 E2E 自动化测试与 `WALKTHROUGH.md`）、RTM 追溯矩阵 |

> 注：`projects/*/exports/` 下的打包产物已通过 `.gitignore` 忽略，可随时运行 `export_bundle.py` 一键重建。

---

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。
