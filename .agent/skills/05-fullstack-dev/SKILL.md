---
name: 05-fullstack-dev
description: >-
  Stage 05 of Harness v2.0. Use after the prior active stage (04_testcases in
  enterprise, or 03_prototype in lite/standard) is approved to implement the
  runnable full-stack product in 05_app/ using the selected Stack Preset,
  run automated tests, produce WALKTHROUGH.md, and finalize rtm.csv & bundle.
---

# Stage 05 — 标准软件开发实现、测试与 Walkthrough 交付 (`05-fullstack-dev`)

本阶段将前面经过门控审批的需求、原型与用例转化为**可本地一键运行、数据结构规范、经过自动化测试验证**的软件产品（位于 `projects/<slug>/05_app/`），并交付完整的 `WALKTHROUGH.md` 与最终归档包。

## 触发前提与输入
- 读取 `projects/<slug>/state.json` 确认前序激活阶段已审批通过（`enterprise` 为 `04_testcases`，`lite`/`standard` 为 `03_prototype`）。
- 加载对应的领域规范 `packs/<pack>/principles.md` 与技术栈预设 `stacks/<stack>.md`（`python-sqlite` / `fastapi-react` / `nextjs-supabase`）。
- 读取 `projects/<slug>/02_prd.md`（如有）或 `projects/<slug>/00_intake.md`、`projects/<slug>/rtm.csv`、`projects/<slug>/04_testcases/testcases.csv`（如有）及 `03_prototype/` 参考。

## 标准软件工程执行流程

### 1. 技术栈确认与架构设计（先规划再编码）
- 默认遵循 `state.json` 中 `stack` 字段对应的 `stacks/<stack>.md` 规范；若本机缺少目标运行时或 PM 要求更换栈，先向 PM 确认再落盘 `05_app/ARCHITECTURE.md`：
  - 数据模型与迁移脚本（严格对齐 PRD 第 5 节字段字典 + 审计日志表）
  - 后端分层（路由/API 契约、状态机与业务规则引擎 `RULE-XXX`、RBAC 鉴权与数据范围过滤、幂等拦截）
  - 前端页面（对齐 `03_prototype` 视觉风格与端侧模式，联调真实后端 API）
  - 种子数据脚本（含不同权限测试账号、工厂/车间/产线/物料/批次期初数据，便于开箱即用）。

### 2. 分层编码实现（位于 `projects/<slug>/05_app/`）
必须落实以下制造业软件工程硬要求：
- **状态机服务端强校验**：禁止仅在前端隐藏按钮；后端必须强制校验当前状态、操作权限、前置规则与下游关联拦截。
- **审计日志强制落库**：所有创建、状态变更、特采、反审核/红冲操作自动写入不可修改的 `audit_logs` 表（操作人、角色、工位、时间、前后快照、原因）。
- **幂等与并发保护**：对扫码建单、报工、入库等核心写接口实现幂等键或唯一性保护，防止重复提交导致账实不符。
- **清晰可运行文档**：编写 `05_app/README.md`，包含环境要求、一行初始化/启动命令、默认测试账号密码表（按角色列出）、API 文档入口与测试运行命令。

### 3. 自动化测试与需求覆盖验证
- 编写并真实运行自动化测试（单元测试 + API 集成测试，覆盖核心 `FR-XXX`、状态机跃迁、RBAC 越权拦截、`EX-XX` 异常逆向流与幂等校验）。
- 测试代码中通过注释或用例名显式标注对应的 `FR-XXX` / `TC-XXX`，便于追溯。
- 将 `04_testcases/testcases.csv` 中已由自动化测试验证通过的用例状态更新为 `Passed`（未自动化覆盖的手工外设/UAT 项保留 `Pending(Manual UAT)` 并说明）。
- 若所有核心测试未 100% 通过，必须定位根因修复后重跑，严禁跳过或屏蔽失败用例。

### 4. 编写 `projects/<slug>/05_app/WALKTHROUGH.md`
交付一份清晰、有实证支撑的工程验收走查报告：
- **已实现能力清单**：对照 `FR-XXX` 与 `UI-XXX` 列出实现状态（已完成 / 暂缓说明）。
- **架构与关键实现说明**：状态机防线、RBAC 数据隔离、审计日志与异常处理机制的实现文件链接。
- **验证实证**：真实执行的启动命令、自动化测试执行命令与通过结果摘要（通过数/失败数）、核心 API 或界面验证记录。
- **已知限制与生产化建议**：如单机 SQLite 切换 PostgreSQL/MySQL、对接真实 ERP/扫码枪/打印机的扩展点指引。

### 5. 更新 `rtm.csv`、运行门控自检与最终打包
- 在 `projects/<slug>/rtm.csv` 中补全每个 `FR-XXX` 的 `code_module`（实现模块/文件路径）与 `verification_status`（如 `Automated-Passed` / `Manual-UAT-Pending` / `Deferred`）。
- 运行全链路门控检查：
  ```bash
  python3 scripts/gate_check.py --project <project-slug> --stage 05_app --update-state
  ```
- 若通过，提交《Stage 05 最终交付评审卡》等待 PM 验收；PM 确认通过后记录审批并执行最终打包：
  ```bash
  python3 scripts/gate_check.py --project <project-slug> --stage 05_app --record-decision approved --comment "最终产品验收通过"
  python3 scripts/export_bundle.py --project <project-slug> --up-to 05_app
  ```
