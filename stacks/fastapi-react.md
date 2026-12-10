# Stack Preset: `fastapi-react`（标准企业级 B 端 / SaaS 前后端分离栈）

- **适用场景**：中大型 B 端系统、多租户 SaaS、需要规范 OpenAPI 文档与组件化复杂交互（多表联动、权限矩阵、图表看板）的项目。
- **后端**：Python `FastAPI` + `Pydantic v2` + `SQLAlchemy 2.0`（本地开发默认 SQLite，生产无缝切换 PostgreSQL/MySQL），自动输出 `/docs` OpenAPI 文档。
- **前端**：`React 18+` + `TypeScript` + `Vite` + `Tailwind CSS`（可选 shadcn/ui 或 Ant Design 风格），清晰拆分 `api/`、`components/`、`pages/`、`stores/`。
- **鉴权与审计**：JWT / Session + 中间件级 RBAC 与租户/组织范围注入 + 统一审计日志拦截器。
- **测试**：后端 `pytest` + `TestClient` 覆盖核心 FR/TC；前端 `vitest` / 关键流程烟雾测试。
- **启动约定**：提供根目录 `README.md` 与 `Makefile` / 启动脚本，清晰列出后端（`:8000`）与前端（`:5173`）一键启动及测试命令。
