# 系统架构说明 — 来料质检 IQC 数字化工作台 (`05_app`)

## 1. 技术栈选型（零外部依赖、单机一键可跑、易私有化扩展）
- **后端服务**：Python 3.9+ 标准库 `http.server.ThreadingHTTPServer` + 分层领域服务（`service.py`）+ 数据访问与迁移（`db.py`）。
- **数据存储**：SQLite3（启用外键约束 + `WAL` 模式 + 数据库级 `BEFORE UPDATE` / `BEFORE DELETE` 触发器强制保护 `audit_logs` 只增不改）。
- **前端界面**：零外部 CDN 依赖的工业级原生 HTML/CSS/JS（`static/`），全部数据通过真实 REST API（`/api/v1/*`）与后端 SQLite 实时联调，支持 PC 管理后台与 PDA/平板现场模式切换。
- **自动化测试**：Python `unittest` 端到端 HTTP 集成测试（`tests/test_iqc_e2e.py`），逐条覆盖 `TC-001` ~ `TC-020`。

## 2. 分层目录结构
```text
05_app/
├── ARCHITECTURE.md      # 本架构说明
├── README.md            # 启动指南、测试账号、API 列表
├── WALKTHROUGH.md       # 验收走查报告与实测证据
├── db.py                # SQLite 表结构初始化、不可变审计触发器与期初种子数据
├── service.py           # 状态机、AQL 计算、RBAC/数据隔离/脱敏、SoD、拆批与反审核核心引擎
├── server.py            # REST API 路由层与静态页面托管入口
├── static/
│   ├── index.html       # 全栈工作台前端入口
│   ├── styles.css       # 工业级 B 端与 PDA 现场样式
│   └── app.js           # 真实 API 联调客户端逻辑
└── tests/
    └── test_iqc_e2e.py  # 覆盖 TC-001 ~ TC-020 的端到端自动化测试
```
