---
name: 01-brd-author
description: >-
  Stage 01 of Harness v2.0. Use in enterprise track after 00_intake is approved
  to author a domain-aligned Business Requirements Document (01_brd.md) covering
  pain quantification, ROI, scope, compliance, and risk, and seed rtm.csv.
---

# Stage 01 — 商业需求文档编写 (`01-brd-author`)

本阶段面向管理层、业务负责人、IT 部门与立项评审会（`enterprise` 赛道激活；`lite`/`standard` 赛道默认跳过），将 `00_intake.md` 转化为论证严密、边界清晰、可量化评估的商业需求文档 `01_brd.md`，并建立 `rtm.csv` 的首层追溯链路（`PAIN-XX -> BR-XX`）。

## 触发前提与输入
- 读取 `projects/<slug>/state.json` 确认 `00_intake` 已通过，并按 `state.json` 中的 `pack` 加载 `packs/<pack>/principles.md`。
- 完整阅读 `projects/<slug>/00_intake.md` 与 `templates/brd_template.md`。

## 执行步骤

### 1. 痛点闭环与商业需求拆解
- 逐一检查 `00_intake.md` 中的每个 `PAIN-XX`，在 `01_brd.md` 中**全部显式响应**：
  - 纳入本期解决的，映射为明确的商业需求编号 `BR-01`, `BR-02`...；
  - 暂不纳入的，必须在《现状痛点与量化分析》与《明确排除范围》中写明暂缓理由与后续期次规划。
- 每个 `BR-XX` 必须包含：商业需求名称、对应 `PAIN-XX`、业务价值、优先级（P0/P1/P2）及**可衡量的 KPI**（若缺少基线数据，给出合理测算口径并显式标注 `[待确认]`，严禁编造虚假财务数字）。

### 2. 制造业 B 端 BRD 专项强化检查
编写 `projects/<slug>/01_brd.md` 时，必须涵盖模板中的 7 个核心章节，并重点落实：
1. **执行摘要与商业背景**：讲清楚“不做有什么损失（客诉/停线/呆滞料/验厂风险）”与“做了有什么价值”。
2. **现状痛点与量化分析**：区分显性成本（加班录单、错漏发、报废）与隐性风险（质量追溯断链、账实不符）。
3. **商业目标与成功指标（KPI / ROI）**：明确试点期与推广期的验收指标。
4. **业务范围与边界**：
   - 明确物理组织范围（试点工厂/车间/产线）与物料范围（原材料/WIP/成品/委外）；
   - 明确**主数据权威源（SSOT）**与 ERP/WMS/PLM/OA/硬件设备的系统职责边界。
5. **干系人与组织影响分析**：制造业项目成败一半在车间执行阻力，必须分析一线操作工/班组长/计划员/质检员的变革阻力与降负对策（如扫码替代手工填表）。
6. **合规、安全与风险评估**：覆盖 ISO 9001 / IATF 16949 / 追溯留存年限 / 工艺配方与单价脱敏 / 上线双轨并行风险。
7. **里程碑规划与上线策略**：建议采用“单车间/单产线试点并行 → 差异收敛 → 全厂推广”的稳健切换路径。

### 3. 更新端到端追溯矩阵 `projects/<slug>/rtm.csv`
在 `rtm.csv` 中为每个 `BR-XX` 初始化追踪行（`pain_id`, `br_id`, `priority`, `notes`；`fr_id` 等下游列暂留空，等待 Stage 02 拆解填充）。

### 4. 运行阶段门控自检
```bash
python3 scripts/gate_check.py --project <project-slug> --stage 01_brd --update-state
```
- 确认所有 `PAIN-XX` 已被承接、所有 `BR-XX` 已登记到 `rtm.csv`、无残留占位符、所有必填章节齐全。
- 修复所有 ERROR 后再提交评审。

### 5. 提交《Stage 01 评审摘要卡》并等待 PM 拍板
摘要卡聚焦高层视角：
- 交付文件链接：`01_brd.md`、`rtm.csv`
- 商业需求清单（`BR-01` ~ `BR-XX`）与核心边界（In-Scope vs Out-of-Scope）
- 主数据归属与核心商业假设（需 PM/老板确认项）
- 门控自检结果
- 选项：**A. 通过进入 `02_prd` / B. 提出修改意见 / C. 在此停靠并打包交付（适用于立项汇报场景）/ D. 调整目标停靠点**。

收到 PM 决策后，运行 `gate_check.py --record-decision ...`；如停靠或到达 `target_stop_stage`，运行 `export_bundle.py`。
