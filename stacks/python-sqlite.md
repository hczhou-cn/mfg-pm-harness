# Stack Preset: `python-sqlite`（零依赖单机 / 工厂内网极速演示栈）

- **适用场景**：工厂局域网离线部署、客户现场零安装演示、快速交付可运行 PoC / 单体 B 端工具。
- **后端**：Python 3.9+ 标准库 `http.server`（或轻量 `FastAPI` / `Flask`），REST JSON API。
- **数据库**：内置 `sqlite3`（开启 `PRAGMA foreign_keys = ON` 与 `WAL` 模式，使用触发器/约束保护不可变审计日志），自动初始化建表 + 种子数据。
- **前端**：原生 HTML5 + 现代 CSS + ES6 Vanilla JS（无构建步骤，静态资源由后端同源托管，开箱即用）。
- **测试**：Python 标准库 `unittest`（端到端启临时端口验证 API、状态机、RBAC 与幂等）。
- **启动约定**：一行命令 `python3 server.py` 即可在 `http://127.0.0.1:8000` 启动，`python3 -m unittest discover -s tests -v` 一键跑通全量测试。
