# Stack Preset: `nextjs-supabase`（一人公司独立产品 / AI 原生应用云端速发栈）

- **适用场景**：一人公司 Micro-SaaS、AI Agent / RAG 应用、C 端效率工具，需要快速上线云端（Vercel）、自带登录/数据库/流式响应。
- **全栈框架**：`Next.js (App Router)` + `TypeScript` + `Tailwind CSS`，使用 Route Handlers / Server Actions 实现服务端接口与流式 AI 响应（SSE）。
- **数据与认证**：`Supabase`（PostgreSQL + Auth + RLS 行级安全）或本地可零配置运行的 `Prisma + SQLite`（提供 `.env.example` 便于一键切生产）。
- **AI 能力（按需）**：统一封装模型网关层（支持 OpenAI/Gemini/兼容接口切换、超时重试、Token 计数与结构化输出校验）。
- **测试**：`vitest` / `playwright` 覆盖核心 Aha 路径、关键 API 与异常兜底。
- **启动约定**：`npm install && npm run dev` 启动，`npm test` 执行自动化验收测试，无外部密钥时必须提供 Mock/Demo 模式保障本地可跑通。
