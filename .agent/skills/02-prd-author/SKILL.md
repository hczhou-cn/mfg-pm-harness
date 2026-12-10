---
name: 02-prd-author
description: >-
  Stage 02 of Harness v2.0. Use in standard/enterprise tracks after upstream
  stage (01_brd or 00_intake) is approved to author an engineering-ready PRD
  (02_prd.md) aligned with the project's Domain Pack, and update rtm.csv.
---

# Stage 02 — 产品需求文档编写 (`02-prd-author`)

本阶段面向研发架构师、前后端工程师、测试工程师与业务专家，将上游基线（`enterprise` 赛道为 `01_brd.md`，`standard` 赛道为 `00_intake.md`）转化为可直接用于技术评审、估工、原型设计与编码开发的工程级 `02_prd.md`，并打通 `PAIN/BR -> FR-XXX` 追溯链路。

## 触发前提与输入
- 读取 `projects/<slug>/state.json` 确认前序激活阶段已审批通过，并按 `pack` 读取 `packs/<pack>/principles.md` 与 `packs/<pack>/pack.json` 中的必填章节规则。
- 读取 `projects/<slug>/01_brd.md`（若已启用）或 `projects/<slug>/00_intake.md`、`projects/<slug>/rtm.csv` 与 `templates/prd_template.md`。

## 执行步骤

### 1. 需求拆解与编号（确保 BR 100% 闭环）
- 将每个 `BR-XX` 拆解为粒度适中、独立可测的功能需求 `FR-001`, `FR-002`...，标注优先级（P0/P1/P2）与适用终端（PC / PDA / 工位平板 / 看板大屏）。
- 为关键计算公式、校验逻辑、唯一性约束、并发控制分配明确规则编号 `RULE-001`, `RULE-002`...。

### 2. 撰写工程级 `projects/<slug>/02_prd.md`
必须完整覆盖模板中的 8 大核心章节，落实制造业 B 端深度细节：
1. **文档信息与需求概述**：含制造业术语表（杜绝工厂口语与开发理解偏差）与 `BR -> FR` 总览表。
2. **角色与权限矩阵（RBAC 与数据范围）**：
   - 明确**功能权限**（菜单/按钮）+ **数据权限**（工厂/车间/产线/仓库/班组隔离）+ **字段敏感权限**（价格/成本/配方脱敏）。
   - 明确审批/放行/特采/反审核等高危操作的职责分离（SoD）。
3. **业务流程与状态机（必须含 Mermaid 图）**：
   - 至少包含 1 张端到端业务流程图（`flowchart`）与 1 张核心单据状态机（`stateDiagram-v2`）；
   - 附带《状态流转约束表》，写清每个转换的允许角色、前置校验条件及副作用（如库存冻结/解冻、WIP 转移、消息推送、审计日志）。
4. **功能需求详述**：
   - 每个 `FR-XXX` 必须包含：关联 `BR-XX`、优先级、适用终端、前置条件、步骤流程、业务规则 `RULE-XXX` 与 **Given-When-Then 验收标准（AC）**。
5. **字段字典与数据模型**：
   - 含 Mermaid `erDiagram` 实体关系图；
   - 主单据/明细表字段字典必须精确到：字段标识（snake_case）、类型长度、必填、编码/生成规则、枚举值、校验规则与可见权限。
6. **异常处理与逆向流程（制造业核心！）**：
   - 必须显式覆盖与本业务相关的逆向异常，如：退料、返工/返修（Rework）、特采/让步接收（MRB）、报废（Scrap）、拆批/合批、反审核/红冲（含下游单据存在性拦截）、重复扫码幂等拦截、弱网离线暂存与补录标记。
7. **接口契约与外部集成**：
   - 外部系统集成表：对接系统、同步方向/时机、幂等键、重试策略与人工补偿队列；
   - 内部核心 REST API 契约表（`API-XXX`）：Method/Path、关联 `FR-XXX`、核心入参、响应与业务错误码（如 409 重复提交、422 规则校验失败）。
8. **非功能需求与现场适配**：
   - 性能指标、扫码枪回车自动提交/防误触大按钮、条码/标签打印规格、只增不改的审计日志规范与期初数据导入策略。

### 3. 更新端到端追溯矩阵 `projects/<slug>/rtm.csv`
- 将原本仅到 `BR-XX` 的行展开为 `PAIN-XX -> BR-XX -> FR-XXX`（每行一个 `FR-XXX`，填好 `priority` 与 `fr_title`）。
- 确保 `01_brd.md` 中的每一个 `BR-XX` 在 `rtm.csv` 中都至少对应一条 `FR-XXX`。

### 4. 运行阶段门控自检
```bash
python3 scripts/gate_check.py --project <project-slug> --stage 02_prd --update-state
```
- 检查必填章节、Mermaid 流程图/状态机存在性、`BR -> FR` 100% 闭环、无未填占位符。
- 修复所有 ERROR 后再提交给 PM。

### 5. 提交《Stage 02 评审摘要卡》并等待 PM 拍板
摘要卡聚焦研发可落地性与业务闭环：
- 交付文件链接：`02_prd.md`、`rtm.csv`
- 功能清单统计（P0/P1/P2 数量）、核心状态机与异常逆向流要点、RBAC 与关键集成点
- 需 PM 拍板的业务规则细节（最多 5 条）
- 门控自检与 `BR -> FR` 覆盖率（应为 100%）
- 选项：**A. 通过进入 `03_prototype` / B. 提出修改意见 / C. 在此停靠并打包交付（适用于移交研发/外包评审）/ D. 回退修订 BRD 或调整停靠点**。

收到 PM 决策后，运行 `gate_check.py --record-decision ...`；如停靠或到达 `target_stop_stage`，运行 `export_bundle.py`。
