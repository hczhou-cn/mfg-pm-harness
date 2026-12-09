# 来料质检 IQC 数字化工作台 — 可运行全栈软件 (`05_app`)

> **项目标识**：`qms-iqc-workbench`  
> **运行依赖**：仅需 Python 3.9+ 标准库（零 `pip install`、零外部 CDN，开箱即用）。

---

## 1. 一键启动与访问
```bash
python3 projects/qms-iqc-workbench/05_app/server.py --port 8090
```
启动后浏览器访问：`http://127.0.0.1:8090`（首次启动会自动在 `05_app/data/iqc.db` 初始化 SQLite 数据库与华东一厂测试主数据）。

## 2. 运行全量自动化测试（覆盖 `TC-001` ~ `TC-020`）
```bash
python3 -m unittest discover -s projects/qms-iqc-workbench/05_app/tests -v
```

## 3. 内置测试账号（右上角下拉或 HTTP Header `X-User-Id` 切换）
| 账号 ID (`X-User-Id`) | 姓名 | 角色 (`role`) | 所属工厂 | 权限说明 |
| :--- | :--- | :--- | :--- | :--- |
| `wh_wang` | 王五 | `warehouse` | `PLT-HD01` | 收料建单、入库扫码防错校验；单价脱敏 |
| `iqc_zhang` | 张三 | `inspector` | `PLT-HD01` | 现场扫码抽检提交；单价脱敏；SoD 禁止终审本人不合格单 |
| `sqe_zhao` | 赵敏 | `sqe` | `PLT-HD01` | 发布 SIP 规范、检验、MRB 会签、确认加严抽检 |
| `mrb_eng` | 林工 | `mrb_eng` | `PLT-HD01` | MRB 工艺会签 |
| `mrb_prod` | 周主管 | `mrb_prod` | `PLT-HD01` | MRB 生产会签 |
| `qm_li` | 李四 | `qm` | `PLT-HD01` | 品质经理：可见采购单价、MRB 终审、急放双签、反审核红冲 |
| `prod_dir` | 陈总监 | `prod_dir` | `PLT-HD01` | 生产总监：与品质经理完成紧急放行双签 |
| `it_chen` | 陈工 | `it` | `PLT-HD01` | 系统管理员 |
| `qm_hn02` | 华南品质经理 | `qm` | `PLT-HN02` | 多工厂数据隔离验证对照账号（无法访问 `PLT-HD01`） |

## 4. 核心 REST API 列表
- `GET /api/v1/health` · 健康检查
- `GET /api/v1/iqc/orders` · 按账号工厂隔离返回待检/历史批次（敏感单价按角色脱敏）
- `POST /api/v1/iqc/receipts/scan` (`API-101`) · ERP 收料扫码建单与幂等防重（`RULE-001/002`）
- `POST /api/v1/iqc/lots/{lot_no}/stockin-check` (`API-102`) · 入库前状态强拦截与过账（`RULE-003`）
- `GET /api/v1/sips` & `POST /api/v1/sips/publish` (`API-103`) · SIP 规范查询与版本发布（`RULE-004`）
- `POST /api/v1/iqc/orders/{doc_no}/submit` (`API-104`) · 现场检验提交、AQL 拦截与 `Idempotency-Key` 幂等（`RULE-005/006`）
- `POST /api/v1/mrb/{mrb_no}/sign` & `POST /api/v1/mrb/{mrb_no}/decide` (`API-105`) · MRB 会签、SoD 终审与挑拣拆批（`RULE-007`, `EX-01`）
- `POST /api/v1/iqc/orders/{doc_no}/urgent-release` & `POST /api/v1/iqc/orders/{doc_no}/reverse` (`API-106`) · 双签急放与反审核过账阻断（`RULE-008`）
- `GET /api/v1/trace/lots?q=...` & `GET /api/v1/audit-logs` (`API-107`) · 全链路追溯与不可篡改审计日志（`RULE-009`）
- `GET /api/v1/analytics/suppliers/dashboard` & `POST /api/v1/analytics/tightening/apply` (`API-108`) · 供应商看板与动态加严（`RULE-010`）
