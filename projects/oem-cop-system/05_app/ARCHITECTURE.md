# 系统架构设计说明书 — 整车制造生产一致性管控系统(COP)

> **项目标识**：`oem-cop-system`  
> **所属阶段**：Stage 05 (`05_app`)  
> **上游依据**：`02_prd.md (v1.0)`、`03_prototype (v1.0)`、`04_testcases (v1.0)`

---

## 1. 技术栈选型与设计原则

| 层级 | 本期可运行交付实现 | 选型理由 | 工厂生产化平滑演进路线 |
| :--- | :--- | :--- | :--- |
| **后端运行时** | Python 3.9+ 标准库 (`http.server.ThreadingHTTPServer`) | 零外部依赖、内网无网开箱即跑、代码结构清晰 | 业务逻辑完全解耦在 `services.py`，可 1 天内无缝挂载 FastAPI / Uvicorn + Gunicorn |
| **持久化数据库** | SQLite 3（开启 WAL 模式与外键约束） | 单文件零配置、支持事务 ACID 与唯一索引约束 | 表结构采用标准 ANSI SQL，可直接迁移至 PostgreSQL 15+ / MySQL 8.0 |
| **前端界面** | 原生 HTML5 + CSS3 + ES6 Fetch API（零 CDN） | 完美适配内网工厂隔离环境与 PC/工位一体机/工业平板三端 | 可按需演进为 Vue 3 / React + Vite SPA |
| **自动化测试** | Python `unittest` + 真实 HTTP 端到端集成测试 | 零依赖一键执行，100% 实测真实数据库与 API 契约 | 接入 GitLab CI / Jenkins 门禁流水线 |

---

## 2. 目录结构规划

```text
05_app/
├── ARCHITECTURE.md           # 本架构设计文档
├── README.md                 # 启动指南、8类默认角色账号表、API索引与测试命令
├── WALKTHROUGH.md            # 交付走查报告与实测验证证据
├── run.py                    # 一键启动入口（初始化数据库+启动Web与API服务）
├── backend/
│   ├── __init__.py
│   ├── db.py                 # SQLite 12表Schema定义、WAL连接池与期初种子数据
│   ├── auth.py               # 鉴权令牌、RBAC权限矩阵、基地数据隔离与电子签名摘要
│   ├── services.py           # 核心领域服务（状态机、RULE-001~024、EX-01~10、审计）
│   └── server.py             # REST API 路由层（API-101~116）+ 静态前端托管
├── frontend/
│   ├── index.html            # 三端一体化工作台入口（PC + 工位HMI + EOL平板）
│   ├── styles.css            # 工业级高对比度样式表
│   └── app.js                # 真实后端 API 联调客户端
└── tests/
    └── test_cop_e2e.py       # 全链路自动化测试（映射 TC-001 ~ TC-041 / FR-001 ~ FR-016）
```

---

## 3. 核心工程防线设计

1. **服务端强状态机与规则引擎 (`backend/services.py`)**：
   - 所有状态跃迁（单车 9 态、ECN 8 态、8D D1~D8）均在后端事务内校验前置状态与业务规则，绝不信任前端状态。
   - **法规红线永久禁令 (`RULE-017` / `RULE-018`)**：发证四重校核引擎实时计算 `is_redline`，凡涉及活跃 Hold、3C 证书失效、ECU `CALID/CVN` 不符或 EOL 未过，后端特批接口无条件拒绝并返回 `403 Forbidden`。
2. **多级 RBAC + 基地数据隔离 + SoD (`backend/auth.py`)**：
   - 支持 `P01`/`P02`/`ALL` 基地级数据隔离，基地账号查询或导出跨基地 VIN 时 API 硬拦截返回 `403`。
   - 强制校验 ECN `initiator_id != approver_id`（职责分离）及操作员禁止带病下线/解锁扣车。
3. **只增不改审计与电子签名存证 (`audit_logs`)**：
   - 所有写操作与高危拦截（含 403 越权尝试）自动写入 `audit_logs` 表，携带 `operator_id`, `role_code`, `plant_code`, `terminal`, `action_type`, `before_json`, `after_json`, `esign_hash`。
4. **幂等性与并发保护 (`idempotency_keys` & 唯一索引)**：
   - 车间关键件扫码以 `vin + station_code + part_barcode + scan_seq` 作为幂等键防抖重入（`RULE-010`），唯一序列号（SN）跨车复用强制拦截 `409 Conflict`（`RULE-009`）。
   - 多锁并发叠加机制（`cop_vehicle_hold_locks` + `active_hold_count`）彻底杜绝多起质量围堵并发时的误解封（`EX-10`）。
