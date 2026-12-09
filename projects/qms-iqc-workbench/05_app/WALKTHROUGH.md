# 工程验收走查报告（WALKTHROUGH）— 来料质检 IQC 数字化工作台

> **项目标识**：`qms-iqc-workbench`  
> **验收日期**：2026-12-09  
> **对应需求与用例**：`02_prd.md` (`v1.0`) / `04_testcases/testcases.csv` (`TC-001` ~ `TC-020`)

---

## 1. 已实现能力与需求覆盖清单
全部 **8 项功能需求（7 项 P0 + 1 项 P1）** 与 **10 条核心业务规则（`RULE-001` ~ `RULE-010`）** 均已完成前后端全栈实现并通过自动化集成测试：

| 需求编号 | 优先级 | 实现模块文件 | 覆盖测试用例 | 验证状态 |
| :--- | :---: | :--- | :--- | :---: |
| `FR-001` | P0 | `05_app/service.py:scan_receipt`, `05_app/server.py` | `TC-001;TC-002;TC-003` | `Automated-Passed` |
| `FR-002` | P0 | `05_app/service.py:stockin_check`, `05_app/static/app.js` | `TC-004;TC-005` | `Automated-Passed` |
| `FR-003` | P0 | `05_app/service.py:publish_sip`, `05_app/db.py` | `TC-006;TC-007` | `Automated-Passed` |
| `FR-004` | P0 | `05_app/service.py:submit_inspection`, `05_app/static/app.js` | `TC-008;TC-009;TC-010;TC-011` | `Automated-Passed` |
| `FR-005` | P0 | `05_app/service.py:sign_mrb,decide_mrb` | `TC-012;TC-013;TC-014;TC-015` | `Automated-Passed` |
| `FR-006` | P0 | `05_app/service.py:urgent_release,reverse_order` | `TC-016;TC-017` | `Automated-Passed` |
| `FR-007` | P0 | `05_app/service.py:trace_lots`, `05_app/db.py` (触发器) | `TC-018;TC-019` | `Automated-Passed` |
| `FR-008` | P1 | `05_app/service.py:supplier_dashboard,apply_tightening` | `TC-020` | `Automated-Passed` |

---

## 2. 制造业 B 端关键工程防线实现说明
1. **数据库级只增不改审计防线（`RULE-009`）**：在 `05_app/db.py` 中创建了 SQLite 触发器 `trg_audit_logs_no_update` 与 `trg_audit_logs_no_delete`，任何尝试篡改或删除 `audit_logs` 的 SQL 均在数据库层直接抛出 `IntegrityError` 拦截。
2. **服务端状态机与规则强校验（`RULE-001` ~ `RULE-008`）**：全部业务防线均落在 `05_app/service.py` 服务端，而非仅前端隐藏按钮：
   - 同一收料行重复推送返回 `409 Conflict`；
   - 检验单提交支持 `Idempotency-Key` 幂等回放表 `idempotency_keys`；
   - 超公差或超 AQL 拒收值时服务端拒绝 `PASSED` 提交（`422`），不合格必传照片并自动创建 MRB；
   - MRB 终审强制校验 SoD（`user_id != inspector_id`，违规返 `403`）与工艺/生产双会签齐备（缺签返 `422`）；
   - 挑拣拆批强制校验子批数量和严格等于原批数量（`EX-01`），子批保留 `parent_lot_no` 血缘指针；
   - 反审核红冲强制校验 `erp_stockin_posted`，下游已过账直接 `422` 阻断并留痕。
3. **多工厂数据隔离与敏感字段脱敏**：`service.py` 对全部读写接口按 `user.plant_code` 强制过滤（`PLT-HN02` 无法查询或操作 `PLT-HD01`）；`serialize_order` 对非授权角色将 `unit_price` 置为 `None`。

---

## 3. 自动化测试验证实证
执行命令：
```bash
python3 -m unittest discover -s projects/qms-iqc-workbench/05_app/tests -v
```
实测输出摘要：
- **测试文件**：`05_app/tests/test_iqc_e2e.py`
- **执行结果**：`Ran 10 tests in 5.522s — OK`（10 个端到端 HTTP 集成测试方法完整覆盖 `TC-001` ~ `TC-020`，**20/20 项用例全部通过，失败 0、跳过 0**）。
- 验证包括：真实 HTTP 启动、SQLite 持久化、409/422/403 异常响应码、数据库触发器防篡改验证、多工厂隔离与动态加严抽检流转。

---

## 4. 已知限制与生产化演进建议
- **数据库升级**：当前单机版使用 SQLite（WAL 模式）实现零依赖一键运行；正式进驻制造基地多终端并发生产环境时，建议将 `db.py` 连接层切换为 PostgreSQL / MySQL（保留 `audit_logs` 只增不改权限与触发器）。
- **鉴权与单点登录**：当前通过 `X-User-Id` 演示多角色切换；生产环境应接入工厂企业微信/钉钉 OAuth2 或 LDAP/AD 签发 JWT 令牌。
- **真实外部集成**：在 `service.py` 质检放行/退货节点已预留清晰扩展点，生产上线时将同步逻辑接入金蝶云星空 WebAPI 发件箱队列及斑马 ZPL 网络打印服务即可。
