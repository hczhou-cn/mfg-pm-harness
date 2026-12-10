---
name: 04-testcase-designer
description: >-
  Stage 04 of Harness v2.0. Use in enterprise track after 03_prototype (or 02_prd)
  is approved to design domain-aligned test cases (testcases.md, testcases.csv)
  and UAT acceptance checklist (uat_checklist.md), and update rtm.csv.
---

# Stage 04 — 测试用例与 UAT 验收清单设计 (`04-testcase-designer`)

本阶段基于已确认的 `02_prd.md` 与 `03_prototype/`，按所选 `packs/<pack>/principles.md` 输出面向 QA 团队的结构化测试用例（Markdown 可读版 + CSV 可导入禅道/Jira/TestRail/Excel）及业务方 UAT 验收清单，并打通 `FR-XXX -> TC-XXX` 追溯链路。

## 触发前提与输入
- 读取 `projects/<slug>/state.json` 确认 `03_prototype`（或 `02_prd`）已审批通过，并加载对应 `packs/<pack>/principles.md`（如 `ai-native` 重点增加 Golden Eval 与幻觉/越权兜底用例，`b2b-saas` 重点增加多租户隔离用例，`mfg-b2b` 覆盖现场七大高风险场景）。
- 读取 `projects/<slug>/02_prd.md`、`projects/<slug>/rtm.csv`、`projects/<slug>/03_prototype/README.md`（如有）及 `templates/testcase_template.csv`。

## 制造业 B 端测试设计方法论

每个 P0 级 `FR-XXX` 必须至少覆盖 **正向主流程 + 异常/边界场景**（>= 2 条用例），整体测试集必须覆盖以下 7 类制造业高风险场景：
1. **正向功能流（Positive）**：从建单到完结的标准三流合一链路，验证账实状态同步正确。
2. **状态机与非法跃迁（State Machine）**：尝试跨状态操作、重复提交、对已关闭单据修改，验证系统阻断。
3. **异常与逆向流（Exception / Reversal）**：退料、返工、MRB 特采、报废、存在下游单据时尝试反审核拦截。
4. **权限与数据隔离（RBAC / Security）**：越权访问他车间数据、一线操作员尝试调用审批/反审核接口、敏感价格/配方字段脱敏验证。
5. **边界值与并发幂等（Boundary / Concurrency）**：数量为 0/负数/超工单余量、连续两次扫同一条码防重复入账、多工位并发扣减同一批次库存。
6. **批次追溯与审计留痕（Traceability / Audit）**：正向追踪（原料批次 → 成品序列号）与反向召回（成品 → 原料批次/检验员/工位），校验审计日志不可篡改。
7. **现场外设与弱网降级（Field / Integration）**：扫码枪回车触发、标签打印内容校验、ERP 接口超时进入异常补偿队列并支持人工重推。

## 执行步骤

### 1. 生成三件交付物（位于 `projects/<slug>/04_testcases/`）
1. **`testcases.md`**：
   - 测试策略与测试环境说明（角色账号、测试工厂/车间主数据准备）；
   - 按模块分组的详细用例说明与覆盖统计矩阵；
   - 重点标注每个用例关联的 `FR-XXX` 与 `RULE-XXX`。
2. **`testcases.csv`**（UTF-8，严格匹配模板表头）：
   - 必填表头：`tc_id,fr_id,module,scenario_type,priority,title,preconditions,steps,expected_result,role_terminal,status`
   - `tc_id` 格式：`TC-001`, `TC-002`...
   - `scenario_type` 取值建议：`正向功能` / `状态机校验` / `异常逆向` / `权限隔离` / `边界并发` / `追溯审计` / `集成外设`
   - `status` 初始值：`Pending`
   - 注意 CSV 字段中包含逗号或换行时必须使用标准双引号转义，确保 Excel / 测试管理工具无损导入。
3. **`uat_checklist.md`（工厂 UAT 现场验收清单）**：
   - 面向厂长/车间主管/品质经理/仓库主管的非技术语言验收清单；
   - 包含：上线前主数据与外设就绪检查、核心业务闭环演练脚本（含签字确认栏：验收人 / 车间 / 结果 / 遗留问题）、准予上线退出标准（如 P0 缺陷为 0、账实核对一致率 100%）。

### 2. 更新追溯矩阵 `projects/<slug>/rtm.csv`
- 为每个 `FR-XXX` 填入关联的 `tc_ids`（以分号分隔，如 `TC-001;TC-002;TC-003`）。

### 3. 运行阶段门控自检
```bash
python3 scripts/gate_check.py --project <project-slug> --stage 04_testcases --update-state
```
- 校验三个文件齐全、CSV 表头合法、所有 P0 `FR-XXX` 均有用例覆盖、包含异常/权限/逆向类用例、RTM 映射无孤儿。
- 修复所有 ERROR 后再提交评审。

### 4. 提交《Stage 04 评审摘要卡》并等待 PM 拍板
摘要卡包含：
- 交付文件链接：`testcases.md`、`testcases.csv`、`uat_checklist.md`、`rtm.csv`
- 用例统计（总条数、按场景类型分布、P0 `FR` 覆盖率）
- UAT 核心验收场景与现场准备依赖
- 门控自检结果
- 选项：**A. 通过进入 `05_app` 全栈开发实现 / B. 补充或调整测试场景 / C. 在此停靠并打包交付（适用于移交外包/内部 QA 验收）/ D. 回退修订 PRD**。

收到 PM 决策后，运行 `gate_check.py --record-decision ...`；如停靠或到达 `target_stop_stage`，运行 `export_bundle.py`。
