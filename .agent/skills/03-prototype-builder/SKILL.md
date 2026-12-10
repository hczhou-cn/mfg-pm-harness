---
name: 03-prototype-builder
description: >-
  Stage 03 of Harness v2.0. Use after 02_prd (or 00_intake in lite track) is
  approved to build a high-fidelity, standalone interactive HTML/CSS/JS prototype
  in 03_prototype/ aligned with the project's Domain Pack, and map UI-XXX in rtm.csv.
---

# Stage 03 — 高保真可交互原型构建 (`03-prototype-builder`)

本阶段将上游需求（`02_prd.md`，或在 `lite` 赛道下直接依据 `00_intake.md`）转化为**高保真、真实可交互、零后端依赖**的 HTML 原型（位于 `projects/<slug>/03_prototype/`），可直接双击打开或在浏览器中预览验收。

## 触发前提与输入
- 读取 `projects/<slug>/state.json` 确认前序激活阶段已审批通过，并按 `pack` 加载 `packs/<pack>/principles.md`（视觉风格按领域包适配：`mfg-b2b` 采用工业高对比度双端、`b2b-saas` 采用现代企业后台、`ai-native` 突出对话/引用/HITL 确认、`indie-mvp` 突出极简 Aha 路径与空状态引导）。
- 读取 `projects/<slug>/02_prd.md`（如有）或 `projects/<slug>/00_intake.md` 与 `projects/<slug>/rtm.csv`。

## 制造业 B 端高保真原型设计规范

1. **零外部运行时依赖（离线可打开）**：
   - `03_prototype/index.html` 必须能在无网络环境下通过 `file://` 直接双击打开，或通过 `python3 -m http.server` 在浏览器打开，严禁依赖外部 CDN 导致内网工厂电脑白屏。
   - CSS/JS 可内联或置于同目录 `styles.css` / `app.js`（所有相对引用路径必须真实存在）。
2. **工业级 B 端视觉与信息密度**：
   - 采用稳重、高对比度工业控制/企业软件美学（如深石板蓝导航栏 `#0F172A` + 洁净工作区 `#F8FAFC` + 清晰状态色：合格/运行绿、预警/待审琥珀、异常/不良/停机红、流转蓝）。
   - 等宽字体展示单号、批次号、物料编码与数量（`tabular-nums`），避免表格数字错位。
   - 若 PRD 同时涵盖 **PC 管理端** 与 **车间现场端（PDA/工位平板）**，原型顶部必须提供一键切换视图（例如：`PC 管理后台` ↔ `PDA/工位现场模式`），并在现场模式提供大按钮（>= 44px）、模拟扫码枪输入与明确成败反馈提示。
3. **真实交互与完整状态闭环（绝不做死图）**：
   - 内置贴近真实制造业场景的仿真数据（真实感的物料编码、批次号、车间产线、班次、单据状态，绝不使用 Lorem Ipsum）。
   - 支持核心交互：多视图/Tab 切换、列表筛选/搜索、新建/编辑表单（含 PRD 中的 `RULE-XXX` 实时校验）、状态流转按钮（提交/审核/驳回/特采/返工/反审核，实时改变单据状态并写入可查看的操作审计日志）、角色切换演示 RBAC 按钮显隐差异。
   - 支持异常路径演示（如重复扫码拦截提示、无权限提示、反审核校验拦截）。
4. **原型与需求双向可追溯**：
   - 为每个核心页面/弹窗视图分配明确编号 `UI-001`, `UI-002`...，并在原型顶部提供一个可折叠的 **「需求映射抽屉 / PRD 标注开关」**，打开后可查看当前视图覆盖的 `UI-XXX` 与 `FR-XXX`，极大降低评审沟通成本！

## 执行步骤

### 1. 规划视图映射与创建原型文件
- 盘点 `rtm.csv` 中所有 P0（及重要 P1）`FR-XXX`，规划 `UI-001` ~ `UI-XX` 覆盖方案。
- 在 `projects/<slug>/03_prototype/` 下构建：
  - `index.html`（主交互原型入口）
  - 可选：`styles.css`、`app.js`（如逻辑复杂可拆分，确保相对路径正确）
  - `README.md`（原型说明：打开方式、演示角色切换说明、`UI-XXX <-> FR-XXX` 视图清单、可演练的主流程与异常流脚本）。

### 2. 更新追溯矩阵 `projects/<slug>/rtm.csv`
- 为每个已覆盖的 `FR-XXX` 填入对应的 `ui_id`（如 `UI-001` 或 `UI-001;UI-002`）。确保所有 P0 `FR-XXX` 均已覆盖。

### 3. 本地启动与真实渲染自检
- 运行阶段门控自检：
  ```bash
  python3 scripts/gate_check.py --project <project-slug> --stage 03_prototype --update-state
  ```
- 检查无断链资源、无语法错误。若具备浏览器子代理工具且需要视觉验收，可起本地静态服务验证核心交互与无 console 报错，然后关闭临时端口。

### 4. 提交《Stage 03 评审摘要卡》并等待 PM 拍板
摘要卡包含：
- 原型入口链接：`03_prototype/index.html` 及 `03_prototype/README.md`（附一条本地预览命令：`python3 -m http.server 8080 -d projects/<slug>/03_prototype`）
- 视图清单（`UI-001` ~ `UI-XX`）及可演练的核心正向/异常场景、角色切换说明
- `FR -> UI` 覆盖率与门控自检结果
- 选项：**A. 通过进入 `04_testcases` / B. 调整交互或页面细节 / C. 在此停靠并打包交付（适用于业务汇报/车间走查）/ D. 回退修订 PRD**。

收到 PM 决策后，运行 `gate_check.py --record-decision ...`；如停靠或到达 `target_stop_stage`，运行 `export_bundle.py`。
