---
name: 00-intake-clarify
description: >-
  Stage 00 of mfg-pm-harness. Use when starting a new manufacturing B2B requirement
  from raw pain points, meeting notes, spreadsheets, or verbal ideas to initialize
  the project workspace, clarify critical factory context, and produce 00_intake.md.
---

# Stage 00 — 需求采集与制造业痛点结构化 (`00-intake-clarify`)

本阶段负责将 PM 输入的碎片化原始需求转化为结构化、可进入 BRD 的工厂业务需求基线 `00_intake.md`。

## 触发前提与输入
- 用户提供原始业务需求、现场痛点、会议纪要、历史表格或改造诉求。
- 若项目目录尚未创建，必须先初始化项目。

## 执行步骤

### 1. 初始化项目工作区（如尚未初始化）
根据需求提炼英文短标识 `<slug>`（kebab-case，如 `mes-wip-tracking`）、中文名称、业务域与目标停靠阶段，运行：
```bash
python3 scripts/init_project.py \
  --slug <project-slug> \
  --name "<项目名称>" \
  --domain <MES|QMS|WMS|EAM|APS|PLM|SRM|IIoT|General> \
  --stop-at <00_intake|01_brd|02_prd|03_prototype|04_testcases|05_app>
```
> 若 PM 未指明停靠阶段，默认 `--stop-at 05_app`，并在评审卡中提醒 PM 可随时在任意阶段停靠打包。

### 2. 制造业现场六维诊断（轻量提问原则）
快速审视原始输入是否覆盖以下 6 个核心维度：
1. **制造模式与物理流**：离散/流程/多品种小批量？核心单据与物料如何流转？
2. **组织与端侧角色**：涉及哪些车间/部门/角色？各自在 PC 后台还是 PDA/工位平板操作？
3. **痛点现状与替代手段**：现在怎么靠 Excel/微信/纸质流转卡硬扛？卡点与损耗在哪里？
4. **范围边界（In / Out）**：一期试点范围与明确不做的事项。
5. **系统与外设集成**：是否需要对接 ERP/WMS/PLM/OA 或扫码枪/电子秤/条码打印机/PLC？
6. **合规与约束**：是否有 ISO 9001 / IATF 16949 / 客户验厂追溯、弱网离线或私有化部署要求？

**低心智负担提问规范**：
- 若信息足够清晰，直接先产出 `00_intake.md` 初稿，将未提及的非阻塞细节标记为 `[默认假设: ...]` 放入第 6 节《待确认假设清单》。
- 若核心边界严重缺失（如连适用业务域或核心场景都模糊），**单轮最多提出 3~5 个聚焦的选择题**（每个问题附带推荐默认选项），避免冗长问卷。

### 3. 编写 `projects/<slug>/00_intake.md`
严格保留模板规定的 6 个必选章节（不要删除或篡改章节核心关键词，否则 `gate_check.py` 会拦截）：
1. `项目背景与业务场景`
2. `涉及组织与角色`
3. `核心痛点清单`（每条痛点必须分配 `PAIN-01`, `PAIN-02`...）
4. `业务目标与范围边界`
5. `关键约束与集成依赖`
6. `待确认假设清单`（每条给出编号 `Q-01` 与推荐默认值）

确保彻底清除所有 `{{...}}`、`TODO`、`TBD`、`待填写` 等模板占位符。

### 4. 运行阶段门控自检
```bash
python3 scripts/gate_check.py --project <project-slug> --stage 00_intake --update-state
```
若存在 ERROR，修复后重跑直至 PASS。

### 5. 提交《Stage 00 评审摘要卡》并等待 PM 拍板
输出简洁评审卡：
- 交付文件链接：`00_intake.md`
- 已识别的核心痛点数量（`PAIN-01` ~ `PAIN-XX`）与目标停靠点
- 需要 PM 重点确认的 2~5 个假设（编号 + 默认方案）
- 提示 PM 选择：**A. 通过进入 `01_brd` / B. 补充修改 / C. 在此停靠并打包 / D. 调整目标停靠阶段**。

收到 PM 决策后，立即执行：
```bash
python3 scripts/gate_check.py --project <project-slug> --stage 00_intake --record-decision <approved|changes_requested|parked> --comment "<摘要>"
```
若决策为 `parked` 或已达 `target_stop_stage`，运行 `export_bundle.py`。
