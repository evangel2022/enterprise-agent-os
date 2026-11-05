# Enterprise Agent OS — Phase 1-A 实施与验收报告

> **项目路径：** `E:\openSpec\enterprise-agent-os`  
> **阶段：** Phase 1-A — 工程骨架与白色 macOS Console  
> **报告日期：** 2026-11-05（Asia/Shanghai）  
> **状态：** **Phase 1-A 已完成，开发冻结**  
> **验证方式：** 所有测试、迁移、健康检查均针对实际运行的 PostgreSQL / Redis / OPA 服务执行；未使用前端 mock 或伪健康检查。  
> **关联文档：** [README](../README.md) · [架构](ARCHITECTURE.md) · [开发指南](DEVELOPMENT.md) · [原始验证记录](VERIFICATION.md) · [PRD](PRD.md)

---

## 一、执行摘要

Phase 1-A 交付了一套可运行的私有化 Enterprise Agent OS 基础工程：

- React 19 + TypeScript + Vite 8 + Tailwind CSS 4 的白色 Apple/macOS 风格 Console；
- 可交互的 Overview、Agents、Agent Detail，以及带真实 API 环境信息的 Settings；
- Tools & MCP、Policies、Runs & Traces、Approvals、Audit 五个**明确标注未实现**的结构化页面；
- FastAPI + Pydantic 2 + SQLAlchemy 2 async + Alembic 后端；
- 仅创建 `tenants`、`users`、`tenant_memberships` 三张最小租户基础表；
- PostgreSQL 16、Redis 7.4、OPA 1.22.0 的 Docker Compose 本地基础设施；
- Windows PowerShell 启动脚本、GitHub Actions CI、ADR 文档与 OpenSpec 变更记录。

### 最终质量结果

| 检查项                   | 最终结果                                             |
| ------------------------ | ---------------------------------------------------- |
| 后端 Ruff check / format | ✅ 全部通过（38 files formatted）                    |
| 后端 pytest              | ✅ **22 passed**                                     |
| 前端 Prettier            | ✅ 全部通过                                          |
| 前端 ESLint              | ✅ **0 errors / 0 warnings**                         |
| TypeScript strict        | ✅ api-client / ui / console 全部通过                |
| Vitest                   | ✅ **4 files / 16 tests passed**                     |
| Production build         | ✅ 通过                                              |
| Playwright E2E           | ✅ **6 passed**（真实 Vite + API + 三个依赖服务）    |
| PostgreSQL 迁移          | ✅ `0001_initial_tenancy (head)`                     |
| RLS                      | ✅ `tenant_memberships` 已 ENABLE + FORCE            |
| Docker 全栈 Smoke Test   | ✅ API、Console、PostgreSQL、Redis、OPA 全部 healthy |

> 验证结束后已停止临时 API、Console 和依赖容器；Docker 数据卷保留。重新启动命令见文末。

---

## 二、实施计划与执行结果

### 2.1 执行前检查

| 检查项           | 实际结果                                                 |
| ---------------- | -------------------------------------------------------- |
| 目标目录是否存在 | 存在，且已有 `.git/`、`.dsh/`、`openspec/`               |
| 已有文件         | `.dsh/skills/*`、`openspec/config.yaml`、两个 `.gitkeep` |
| Git 状态         | 初始仓库无提交，只有未跟踪文件                           |
| 处理原则         | 未覆盖、未删除、未重命名任何已有文件                     |
| AWS 参考项目     | 仅只读检查，未修改                                       |

初始目录中的 `.dsh/`、`openspec/config.yaml`、`openspec/specs/.gitkeep` 和 `openspec/changes/archive/.gitkeep` 均保留。本次仅新增 OpenSpec 规范与变更记录。

### 2.2 分阶段计划与完成情况

| 阶段            | 计划内容                                                | 实际交付                                                                | 状态 |
| --------------- | ------------------------------------------------------- | ----------------------------------------------------------------------- | ---- |
| 0. 工程审查     | 盘点目标目录、Git、参考项目、工具链和版本兼容性         | 保存原文件；验证 Node / Python / Docker / pnpm / uv；检查 npm peer 依赖 | ✅   |
| 1. Monorepo     | pnpm workspace、uv Python 工程、根配置、锁文件          | `apps/`、`packages/`、`backend/`、锁文件、ESLint、Prettier、TS strict   | ✅   |
| 2. 后端基础     | FastAPI、统一响应、异常、配置、数据库、迁移、Repository | 健康检查、就绪检查、租户模型、Alembic、22 个 pytest                     | ✅   |
| 3. 设计系统     | Apple 白色视觉、Radix/shadcn 基础组件                   | 设计 token、布局组件、11 个指定基础组件                                 | ✅   |
| 4. Console 页面 | Overview、Agents、Detail、占位模块、Settings            | 懒加载路由、URL 状态、加载/空/错误态、响应式抽屉                        | ✅   |
| 5. 基础设施     | PostgreSQL、Redis、OPA、可选 API/Console 容器           | Compose 健康检查、卷、依赖、Nginx、两阶段镜像构建                       | ✅   |
| 6. 工程保障     | PowerShell、CI、README、ADR、OpenSpec                   | 启动/验证脚本、CI、PRD/架构/开发文档、6 个 ADR                          | ✅   |
| 7. 验收         | 真实启动、迁移、健康检查、单元/E2E、截图                | 全部实际执行并记录于 `docs/evidence` 与 `docs/VERIFICATION.md`          | ✅   |

### 2.3 技术选型与兼容性决策

| 领域         | 版本决策                                                    | 原因                                                                    |
| ------------ | ----------------------------------------------------------- | ----------------------------------------------------------------------- |
| React        | 19.2.4                                                      | 满足 React 19 要求，采用已验证组合                                      |
| TypeScript   | 5.9.3                                                       | 当时 typescript-eslint 8 不支持 TypeScript 7，因此不使用未经验证的 TS 7 |
| Vite         | 8.0.0                                                       | 与 `@vitejs/plugin-react` 6.0.0 配合验证通过                            |
| Tailwind CSS | 4.2.1 + `@tailwindcss/postcss`                              | 验证时 Tailwind Vite 插件 peer 与 Vite 8 不匹配，选择 PostCSS 集成      |
| UI 基础      | shadcn/ui 风格 + Radix                                      | 自有源码、可类型检查，Dialog/Tabs/Tooltip 键盘行为由 Radix 提供         |
| 路由和状态   | React Router 7.13.1、TanStack Query 5.106.0、Zustand 5.0.16 | 服务端状态与客户端 UI 状态分离                                          |
| 表单和校验   | React Hook Form 7.91.0 + Zod 4.6.7                          | Agents 筛选和 API 运行时响应校验                                        |
| 图表         | Recharts 3.8.1                                              | Overview Agent 状态分布图                                               |
| 前端测试     | Vitest 4.1.2、Playwright 1.64.1                             | 单元/组件与真实浏览器 E2E 分层                                          |
| Python       | CPython 3.12.13（uv）                                       | 满足 Python 3.12 要求                                                   |
| API          | FastAPI 0.116.1、Pydantic 2.11.7                            | Pydantic 2 schema、统一 envelope                                        |
| ORM/DB       | SQLAlchemy 2.0.41、asyncpg 0.30.0、Alembic 1.16.4           | async SQLAlchemy + PostgreSQL 16                                        |
| 基础设施     | PostgreSQL 16、Redis 7.4、OPA 1.22.0                        | Compose 中固定版本/镜像标签并实际健康检查                               |

所有 JS/TS 和 Python 依赖分别锁定在：

- [pnpm-lock.yaml](../pnpm-lock.yaml)
- [backend/uv.lock](../backend/uv.lock)

### 2.4 关键范围决策

1. **数据库只创建三张最小基础表。** 未为了 Agents 页面新增 `agents` 表。
2. **Agents 数据为只读 seed inventory。** 后端从版本化的 `agents.json` 加载并校验，真实通过 FastAPI 提供；Console 没有在浏览器伪造列表。API/UI 均标注 `Seed data`、`Read-only`。
3. **身份认证不伪造。** 不提供默认管理员、开发登录后门、虚拟用户或客户端可信任 `X-Tenant-ID` 的授权路径。
4. **RLS 只做预留设计。** 策略已创建并 FORCE，但本地数据库使用超级用户，不能宣称生产级隔离已生效；Phase 1-B 必须拆分非超级用户运行角色并注入可信租户 claim。
5. **未实现模块不伪造。** Tools & MCP、Policies、Runs & Traces、Approvals、Audit 只展示明确未实现说明和未来范围。
6. **`apps/api` 是部署封装。** 真实后端代码在 `backend/app`；`apps/api` 仅包含 Dockerfile、入口脚本和说明，避免双份实现。

---

## 三、项目目录树

以下为产品文件目录树。为保证可读性，省略了依赖、构建和运行缓存：

- 省略：`.git/`、`.dsh/`、`.env`、`node_modules/`、`backend/.venv/`、`dist/`、`test-results/`、`playwright-report/`、`__pycache__/`、`.pytest_cache/`、`.ruff_cache/`
- `docs/evidence/` 中的原始证据文件以摘要标注。
- `.env` 为本地生成且被 Git 忽略；只提交 `.env.example`。

```text
enterprise-agent-os/
├── .github/
│   └── workflows/
│       └── ci.yml
├── apps/
│   ├── api/
│   │   ├── Dockerfile
│   │   ├── entrypoint.sh
│   │   └── README.md
│   └── console/
│       ├── Dockerfile
│       ├── e2e/
│       │   ├── console.spec.ts
│       │   └── screenshots.spec.ts
│       ├── index.html
│       ├── package.json
│       ├── playwright.config.ts
│       ├── postcss.config.mjs
│       ├── public/
│       │   └── favicon.svg
│       ├── src/
│       │   ├── App.tsx
│       │   ├── main.tsx
│       │   ├── styles.css
│       │   ├── vite-env.d.ts
│       │   ├── components/
│       │   │   ├── agents/
│       │   │   │   └── agent-badges.tsx
│       │   │   ├── app-error-boundary.tsx
│       │   │   ├── layout/
│       │   │   │   ├── app-shell.tsx
│       │   │   │   ├── brand-mark.tsx
│       │   │   │   ├── navigation.ts
│       │   │   │   ├── sidebar.tsx
│       │   │   │   └── topbar.tsx
│       │   │   ├── planned-module-page.tsx
│       │   │   ├── readiness-panel.tsx
│       │   │   └── seed-inventory-notice.tsx
│       │   ├── features/
│       │   │   └── agents/
│       │   │       ├── agent-filters.test.ts
│       │   │       ├── agent-filters.ts
│       │   │       └── presentation.ts
│       │   ├── hooks/
│       │   │   └── use-document-title.ts
│       │   ├── lib/
│       │   │   ├── api-client.test.ts
│       │   │   ├── api.ts
│       │   │   ├── errors.ts
│       │   │   ├── format.ts
│       │   │   ├── queries.ts
│       │   │   └── query-client.ts
│       │   ├── pages/
│       │   │   ├── agent-detail-page.tsx
│       │   │   ├── agents-page.test.tsx
│       │   │   ├── agents-page.tsx
│       │   │   ├── approvals-page.tsx
│       │   │   ├── audit-page.tsx
│       │   │   ├── not-found-page.tsx
│       │   │   ├── overview-page.tsx
│       │   │   ├── policies-page.tsx
│       │   │   ├── runs-traces-page.tsx
│       │   │   ├── settings-page.tsx
│       │   │   └── tools-mcp-page.tsx
│       │   ├── stores/
│       │   │   └── ui-store.ts
│       │   └── test/
│       │       ├── fixtures.ts
│       │       ├── interface-states.test.tsx
│       │       ├── render.tsx
│       │       └── setup.ts
│       ├── tsconfig.json
│       └── vite.config.ts
├── backend/
│   ├── .python-version
│   ├── README.md
│   ├── alembic.ini
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── deps.py
│   │   │   ├── router.py
│   │   │   └── routes/
│   │   │       ├── __init__.py
│   │   │       ├── agents.py
│   │   │       └── health.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   ├── errors.py
│   │   │   ├── logging.py
│   │   │   ├── middleware.py
│   │   │   ├── responses.py
│   │   │   └── tenancy.py
│   │   ├── data/
│   │   │   └── agents.json
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   └── models.py
│   │   ├── repositories/
│   │   │   ├── __init__.py
│   │   │   ├── interfaces.py
│   │   │   └── sqlalchemy_repositories.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── agents.py
│   │   │   ├── common.py
│   │   │   └── health.py
│   │   └── services/
│   │       ├── __init__.py
│   │       ├── agents.py
│   │       ├── health.py
│   │       └── tenancy.py
│   ├── migrations/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 20261105_0001_initial_tenancy.py
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       ├── test_agents.py
│       ├── test_config.py
│       ├── test_errors.py
│       ├── test_health.py
│       └── test_tenancy.py
├── packages/
│   ├── api-client/
│   │   ├── package.json
│   │   ├── tsconfig.json
│   │   └── src/
│   │       ├── client.ts
│   │       ├── index.ts
│   │       └── schemas.ts
│   └── ui/
│       ├── package.json
│       ├── tsconfig.json
│       └── src/
│           ├── index.ts
│           ├── lib/
│           │   └── utils.ts
│           └── components/
│               ├── badge.tsx
│               ├── button.tsx
│               ├── card.tsx
│               ├── confirm-dialog.tsx
│               ├── data-table.tsx
│               ├── dialog.tsx
│               ├── empty-state.tsx
│               ├── error-state.tsx
│               ├── input.tsx
│               ├── label.tsx
│               ├── loading-state.tsx
│               ├── page-header.tsx
│               ├── separator.tsx
│               ├── skeleton.tsx
│               ├── stat-card.tsx
│               ├── status-badge.tsx
│               ├── tabs.tsx
│               └── tooltip.tsx
├── infrastructure/
│   ├── docker/
│   │   └── nginx.conf
│   └── opa/
│       ├── README.md
│       └── policies/
│           └── .gitkeep
├── docs/
│   ├── ADR/
│   │   ├── 0001-monorepo-boundaries.md
│   │   ├── 0002-frontend-baseline-and-design-system.md
│   │   ├── 0003-api-contract-and-health.md
│   │   ├── 0004-read-only-seed-inventory.md
│   │   ├── 0005-tenancy-rls-and-deferred-auth.md
│   │   └── 0006-real-stack-testing.md
│   ├── evidence/                     # 27 个原始验证证据文件
│   │   ├── health.json / readiness.json / readiness-degraded.json
│   │   ├── migration-tables.txt / migration-columns.txt / migration-constraints.txt
│   │   ├── rls-policy.txt / rls-flags.txt
│   │   ├── compose-ps.txt / container-*.json / container-api-logs.txt
│   │   └── ...（openapi、agents、image digests 等）
│   ├── screenshots/
│   │   ├── overview.png
│   │   ├── agents.png
│   │   ├── agent-detail.png
│   │   └── overview-mobile.png
│   ├── ARCHITECTURE.md
│   ├── DEVELOPMENT.md
│   ├── PHASE-1A-IMPLEMENTATION-REPORT.md   # 本报告
│   ├── PRD.md
│   └── VERIFICATION.md
├── openspec/
│   ├── config.yaml
│   ├── specs/
│   │   ├── .gitkeep
│   │   └── phase-1-a-foundation/
│   │       └── spec.md
│   └── changes/
│       ├── archive/
│       │   └── .gitkeep
│       └── phase-1-a-foundation/
│           ├── design.md
│           ├── proposal.md
│           └── tasks.md
├── scripts/
│   ├── bootstrap.ps1
│   ├── dev-api.ps1
│   ├── dev-console.ps1
│   ├── e2e.ps1
│   └── verify.ps1
├── .dockerignore
├── .editorconfig
├── .env.example
├── .gitattributes
├── .gitignore
├── .npmrc
├── .nvmrc
├── .prettierignore
├── eslint.config.mjs
├── docker-compose.yml
├── Makefile
├── package.json
├── pnpm-lock.yaml
├── pnpm-workspace.yaml
├── prettier.config.mjs
├── README.md
└── tsconfig.base.json
```

---

## 四、启动结果

> 本节记录 2026-11-05 的实际启动与验证结果。验证结束后为保持环境干净，临时 API、Console 和三个依赖容器均已停止；Docker volumes 与 `.env` 保留。

### 4.1 启动命令

```powershell
cd E:\openSpec\enterprise-agent-os

# 首次本地准备（生成 .env、安装锁文件依赖）
pwsh -NoProfile -File scripts/bootstrap.ps1

# 终端 1：启动 PostgreSQL / Redis / OPA，迁移数据库并启动 FastAPI
pwsh -NoProfile -File scripts/dev-api.ps1

# 终端 2：启动 Vite Console
pwsh -NoProfile -File scripts/dev-console.ps1
```

实际地址：

- Console：`http://127.0.0.1:5173`
- FastAPI：`http://127.0.0.1:8000`
- OpenAPI：`http://127.0.0.1:8000/docs`
- Playwright 使用的 Vite 验证端口：`http://127.0.0.1:4173`

### 4.2 依赖服务启动结果

```text
NAME                             IMAGE                        COMMAND                  STATUS
enterprise-agent-os-opa-1        openpolicyagent/opa:1.22.0   "/opa run --server …"    Up (healthy)   127.0.0.1:8181->8181/tcp
enterprise-agent-os-postgres-1   postgres:16-alpine           "docker-entrypoint.s…"   Up (healthy)   127.0.0.1:5432->5432/tcp
enterprise-agent-os-redis-1      redis:7.4-alpine             "docker-entrypoint.s…"   Up (healthy)   127.0.0.1:6379->6379/tcp
```

直接服务检查：

```text
PostgreSQL SELECT 1  → 1
Redis PING           → PONG
OPA GET /health      → HTTP 200, body {}
```

### 4.3 Alembic 迁移结果

执行：

```powershell
uv run --directory backend alembic upgrade head
uv run --directory backend alembic current
```

结果：

```text
0001_initial_tenancy (head)
```

迁移曾执行 downgrade → upgrade 复核，初始迁移与回滚路径均成功。PostgreSQL 实际 introspection 结果：

- 应用表：`tenants`、`users`、`tenant_memberships`（另含 Alembic 管理表）；
- 三张应用表均具备 UUID 主键、`created_at`、`updated_at`；
- 外键、唯一约束、角色/状态 CHECK 约束存在；
- `tenant_memberships` 存在 `UNIQUE(tenant_id, user_id)`；
- `tenant_memberships` 已启用并强制执行 RLS；
- 策略名：`tenant_memberships_tenant_isolation`；
- 三张应用表初始数据行数均为 `0`，不存在默认管理员。

原始证据：[migration-tables.txt](evidence/migration-tables.txt)、[migration-columns.txt](evidence/migration-columns.txt)、[migration-constraints.txt](evidence/migration-constraints.txt)、[rls-policy.txt](evidence/rls-policy.txt)、[rls-flags.txt](evidence/rls-flags.txt)。

### 4.4 后端健康检查实际响应

#### Liveness

```http
GET /api/v1/health
HTTP/1.1 200 OK
X-Request-ID: verification-health-001
Content-Type: application/json
Cache-Control: no-store
X-Content-Type-Options: nosniff
```

```json
{
  "data": {
    "status": "ok",
    "service": "enterprise-agent-os-api",
    "version": "0.1.0",
    "environment": "development",
    "timestamp": "2026-11-05T04:51:19.571648Z"
  },
  "meta": {
    "request_id": "verification-health-001",
    "timestamp": "2026-11-05T04:51:19.571648Z"
  }
}
```

#### Readiness

```http
GET /api/v1/health/ready
HTTP/1.1 200 OK
```

```json
{
  "data": {
    "status": "ready",
    "checks": [
      {
        "name": "postgresql",
        "status": "up",
        "latency_ms": 508.78,
        "detail": "PostgreSQL accepted a SELECT 1 query."
      },
      {
        "name": "redis",
        "status": "up",
        "latency_ms": 478.52,
        "detail": "Redis replied to PING."
      },
      {
        "name": "opa",
        "status": "up",
        "latency_ms": 477.97,
        "detail": "OPA health endpoint returned HTTP 200."
      }
    ],
    "checked_at": "2026-11-05T04:51:20.144555Z"
  }
}
```

以上为首次连接测量值；后续实测 PostgreSQL / Redis / OPA 延迟约 19–31 ms。这些是实际依赖探测，不是硬编码健康状态。

#### 依赖失败模式

停止 OPA 后实际验证：

```text
docker compose stop opa
GET /api/v1/health/ready  → HTTP 503, code=dependencies_not_ready
GET /api/v1/health        → HTTP 200, status=ok（liveness 不受影响）
docker compose up -d --wait opa
GET /api/v1/health/ready  → HTTP 200, status=ready
```

原始证据：[readiness.json](evidence/readiness.json)、[readiness-degraded.json](evidence/readiness-degraded.json)、[liveness-while-degraded.json](evidence/liveness-while-degraded.json)、[readiness-recovered.json](evidence/readiness-recovered.json)。

#### Agents API

```text
GET /api/v1/agents
→ HTTP 200
→ registry_total=6
→ source=seed
→ 第一条记录：Customer Support Triage
```

### 4.5 前端启动结果

- Vite 启动成功，开发入口 `http://127.0.0.1:5173`；
- Playwright 实际启动的 Vite 验证服务为 `http://127.0.0.1:4173`；
- 前端通过 `/api` proxy 访问实际 FastAPI；
- 最终 Playwright 运行 6/6 通过；
- 页面截图从运行中的应用直接生成，不是设计稿。

![Overview 实际运行截图](screenshots/overview.png)

更多实际截图：[Agents](screenshots/agents.png) · [Agent Detail](screenshots/agent-detail.png) · [Mobile Overview](screenshots/overview-mobile.png)。

### 4.6 可选容器化全栈启动结果

构建：

```powershell
docker compose --profile app build
```

结果：API 镜像与 Console 镜像均构建成功。

启动：

```powershell
docker compose --profile app up -d --wait
```

实际状态：

```text
enterprise-agent-os-api-1        enterprise-agent-os-api       Up (healthy)   127.0.0.1:8000->8000/tcp
enterprise-agent-os-console-1    enterprise-agent-os-console   Up (healthy)   127.0.0.1:5173->80/tcp
enterprise-agent-os-postgres-1   postgres:16-alpine            Up (healthy)
enterprise-agent-os-redis-1      redis:7.4-alpine              Up (healthy)
enterprise-agent-os-opa-1        openpolicyagent/opa:1.22.0    Up (healthy)
```

Smoke Test 结果：

- 容器化 API readiness：HTTP 200，三个依赖全部 `up`；
- Nginx Console：HTTP 200，返回 SPA shell；
- Nginx `/api/v1/health/ready` proxy：HTTP 200，`status=ready`；
- `/healthz`：HTTP 200，body `ok`；
- 安全响应头：CSP、X-Frame-Options、nosniff、no-referrer、Permissions-Policy；
- API 容器启动日志显示先执行 Alembic migration，再启动 Uvicorn。

### 4.7 验证后的运行状态

为保持工作区干净，验证结束后：

- 已停止 Playwright 临时 Vite；
- 已停止宿主 Uvicorn；
- 已停止/移除 API 与 Console 临时容器；
- 已停止 PostgreSQL、Redis、OPA 容器；
- 保留 `.env`、Docker named volumes 和已构建镜像；
- 未执行 `docker compose down -v`，数据库数据卷未被删除。

重新启动请直接执行 4.1 中的 PowerShell 命令。

---

## 五、测试报告

### 5.1 测试环境

| 项目              | 版本/环境                                   |
| ----------------- | ------------------------------------------- |
| 操作系统          | Windows（PowerShell 7）                     |
| Node.js           | 26.13.0（项目最低要求 Node 22.12+）         |
| pnpm              | 12.9.1                                      |
| Python            | CPython 3.12.13（uv 环境）                  |
| uv                | 0.12.3                                      |
| Docker Engine     | 29.9.2                                      |
| Docker Compose    | v5.6.1                                      |
| PostgreSQL        | 16-alpine                                   |
| Redis             | 7.4-alpine                                  |
| OPA               | 1.22.0                                      |
| Playwright 浏览器 | Google Chrome 156.0.8078.74（本机 channel） |

### 5.2 结果汇总

| 层级          | 工具                   | 命令                                               | 实际结果                                |
| ------------- | ---------------------- | -------------------------------------------------- | --------------------------------------- |
| 格式          | Prettier               | `pnpm format:check`                                | ✅ All matched files use Prettier style |
| 静态检查      | ESLint                 | `pnpm lint`                                        | ✅ 0 warnings                           |
| 类型          | TypeScript strict      | `pnpm typecheck`                                   | ✅ 三个 TS 包全部通过                   |
| 前端单元/组件 | Vitest                 | `pnpm test`                                        | ✅ **16 passed / 4 files**              |
| 前端构建      | Vite 8                 | `pnpm build`                                       | ✅ Production build passed              |
| 后端静态      | Ruff                   | `uv run --directory backend ruff check .`          | ✅ All checks passed                    |
| 后端格式      | Ruff format            | `uv run --directory backend ruff format --check .` | ✅ 38 files already formatted           |
| 后端单元/仓储 | pytest                 | `uv run --directory backend pytest -q`             | ✅ **22 passed**                        |
| 浏览器 E2E    | Playwright             | `pnpm test:e2e`（本机 Chrome channel）             | ✅ **6 passed**                         |
| 迁移          | Alembic / PostgreSQL   | `alembic upgrade head` + SQL introspection         | ✅ head + 3 张表 + RLS                  |
| 真实依赖      | Docker Compose         | `docker compose up -d --wait`                      | ✅ 3/3 healthy                          |
| 容器全栈      | Docker Compose profile | `docker compose --profile app up -d --wait`        | ✅ 5/5 healthy                          |
| CI 配置       | GitHub Actions YAML    | YAML parser 语法校验                               | ✅ 可解析；未在 GitHub 远程执行         |

### 5.3 后端测试明细（22 passed）

| 测试文件          | 数量 | 覆盖内容                                                          |
| ----------------- | ---: | ----------------------------------------------------------------- |
| `test_config.py`  |    4 | 密码必填、DSN 编码、CORS 解析、OPA URL 校验                       |
| `test_errors.py`  |    3 | 404 统一 envelope、422 校验错误、500 不泄露内部异常               |
| `test_health.py`  |    5 | liveness、请求 ID 接受/拒绝、readiness 成功与 503                 |
| `test_agents.py`  |    5 | seed 列表、筛选、搜索、详情、404                                  |
| `test_tenancy.py` |    5 | 最小元数据、Repository 持久化、唯一约束、权限服务、tenant context |

pytest 的仓储测试使用 in-memory SQLite；真实 PostgreSQL 迁移、约束和 RLS 通过实际 Docker PostgreSQL 验证，未把 SQLite 结果伪装成 PostgreSQL 结果。

### 5.4 前端 Vitest 明细（16 passed）

| 测试文件                    | 数量 | 覆盖内容                                                           |
| --------------------------- | ---: | ------------------------------------------------------------------ |
| `agent-filters.test.ts`     |    5 | 搜索、状态/风险过滤、URL 往返、未知参数、统计                      |
| `api-client.test.ts`        |    5 | readiness 503 解析、typed agents、API error、schema 不符、网络失败 |
| `interface-states.test.tsx` |    3 | StatusBadge、EmptyState、Policies 未实现声明                       |
| `agents-page.test.tsx`      |    3 | Agents 筛选交互、seed notice/禁用注册、Detail 工具与复制 ID        |

### 5.5 Playwright 明细（6 passed）

最终一次完整运行：

```text
Running 6 tests using 1 worker
ok 1  Overview + live readiness
ok 2  Agents 搜索/筛选 → 详情 → declared tools
ok 3  Policies 明确未实现
ok 4  移动端导航 + Reduce Motion 真实交互
ok 5  Skip link 键盘可达性
ok 6  从实际运行页面生成截图
6 passed (8.9s)
```

其中移动端截图测试还断言 390 px 视口下无水平溢出。

### 5.6 实际发现的问题与修复

| 问题                     | 根因                                                                     | 修复                                                  |
| ------------------------ | ------------------------------------------------------------------------ | ----------------------------------------------------- |
| 后端唯一约束测试失败     | `IntegrityError` 在 Repository `add()` 的 flush 中抛出，测试断言位置错误 | 将测试的异常边界移到实际 `add()` 调用                 |
| TypeScript 编译失败      | `exactOptionalPropertyTypes` 下 `signal: undefined` 不符合 `RequestInit` | 仅在 signal 存在时传入该字段                          |
| ESLint 无法加载类型规则  | type-aware 规则误作用到 `.mjs` 配置                                      | 将 typed lint 限定为 `*.{ts,tsx}` 并单独配置 JS       |
| Vitest 命中真实网络      | 测试 QueryClient staleTime 为 0，挂载后自动 refetch                      | 测试辅助环境设置 `staleTime: Infinity`                |
| Playwright 首轮 3 个失败 | accessible locator 同时匹配可见链接和 `aria-label` 链接                  | 使用 `searchbox` role 与 `exact: true` 精确定位       |
| 截图图表无柱子           | 截图发生在 Recharts 动画完成前                                           | 截图前等待 bar 渲染并留出动画完成时间                 |
| 移动端截图宽 459px       | 单列 grid 被卡片 min-content 撑宽                                        | 显式 `grid-cols-1`、`min-w-0`、窄屏隐藏次要风险 badge |

最终复跑全部通过，没有将失败记录删除或改写为通过。

### 5.7 环境限制与真实处理方式

1. **Docker Hub 在本机不可达。**
   - PostgreSQL / Redis 从 Public ECR 同内容镜像拉取，OPA 从可用 registry mirror 拉取；
   - 本地重新 tag 为 `docker-compose.yml` 中的官方镜像名后启动；
   - Compose 配置仍使用官方引用，便于正常网络环境直接使用；
   - 实际内容 digest 保存在 [image-digests.txt](evidence/image-digests.txt)。

2. **Playwright 自带 Chromium 下载在 0% 停滞。**
   - 本地使用已安装的 Google Chrome channel 执行实际 E2E：`$env:PLAYWRIGHT_CHANNEL = "chrome"`；
   - CI 仍按标准安装 bundled Chromium，不使用该覆盖；
   - 没有使用 mock、假浏览器或跳过测试。

3. **CI 未在 GitHub 远程运行。**
   - 已创建并做 YAML 语法校验；
   - 本地等价的 lint、typecheck、unit test、build、Ruff、pytest、E2E 全部通过；
   - 未声称远程 CI 已跑过。

### 5.8 未验证与明确不宣称

- 不存在认证流程，故未测试登录、会话、OIDC 或租户授权 API；
- RLS 策略存在且 FORCE，但本地连接是 bootstrap superuser，且没有已认证 tenant context，因此不宣称生产级 RLS 已生效；
- 未进行生产负载、渗透测试、合规审计、灾备恢复测试；
- 未实现 Agent Runtime、MCP Gateway、OPA Policy Center、审批引擎和审计证据链，故这些功能无测试通过记录；
- Keycloak、MinIO、OpenTelemetry、Kubernetes 均不在 Phase 1-A 范围。

---

## 六、验收对照

| 原始交付要求                  | 实际交付                                                 | 状态 |
| ----------------------------- | -------------------------------------------------------- | ---- |
| 1. 完整项目目录               | Monorepo、源码、迁移、测试、基础设施、文档、脚本齐全     | ✅   |
| 2. 前端真实启动截图或运行说明 | 4 张实际 Playwright 截图 + PowerShell 启动说明           | ✅   |
| 3. 后端健康检查实际响应       | 200 liveness、200 readiness、503 OPA down、恢复 200      | ✅   |
| 4. PostgreSQL 迁移结果        | `0001_initial_tenancy (head)`、三张表、RLS、零种子行     | ✅   |
| 5. Redis / OPA 健康检查       | 容器 healthy、`PONG`、OPA HTTP 200                       | ✅   |
| 6. 单元测试和类型检查         | pytest 22、Vitest 16、TS strict、Ruff、Prettier          | ✅   |
| 7. Playwright E2E             | 6 passed，真实服务栈                                     | ✅   |
| 8. README 和 PowerShell 命令  | README、bootstrap / dev-api / dev-console / e2e / verify | ✅   |
| 9. 未实现功能清单             | README 状态表、占位页面、PRD、本报告                     | ✅   |
| 10. 设计决策与 Phase 1-B      | 6 个 ADR、架构文档、后续范围                             | ✅   |

---

## 七、未实现范围与后续计划

### 7.1 当前明确未实现

- OIDC / Keycloak 认证、用户管理、会话管理；
- 生产级租户身份 claim、可信租户上下文、非超级用户数据库运行角色；
- Agent Runtime、Agent 创建/生命周期持久化；
- Multi-Agent 协作；
- MCP Gateway、工具注册、工具执行、凭证交换；
- OPA Policy Center、策略编写/模拟/绑定/发布；
- Approval Engine 与人工审批流；
- Runs & Traces、OpenTelemetry；
- Audit 证据链与导出；
- MinIO、Kubernetes。

相关页面不会展示伪数据、伪计数或可执行假操作。

### 7.2 Phase 1-B 建议任务

1. 接入 Keycloak/OIDC，建立认证中间件和用户身份；
2. 将租户 ID 从可信 token claim 注入，禁止客户端自证 tenant；
3. 拆分非超级用户应用角色，在所有租户事务中设置 `eaos.tenant_id`，真正启用 RLS；
4. 将只读 seed inventory 替换为持久化 Agent Registry，实施注册、归属和生命周期；
5. 建立 MCP Server / Tool 注册与网关授权链路；
6. 实现 OPA 策略编写、模拟、绑定和发布；
7. 实现审批引擎和人工决策记录；
8. 将临时 seed 标识和本阶段的认证限制移除。

### 7.3 Phase 1-C 建议任务

- 执行历史和分布式 Trace；
- 不可变审计证据链、导出与保留策略；
- OpenTelemetry 接入；
- 运行时成本、延迟和失败诊断。

---

## 八、附录

### 8.1 验证命令

```powershell
# 环境
cd E:\openSpec\enterprise-agent-os
pwsh -NoProfile -File scripts/bootstrap.ps1

# 启动
pwsh -NoProfile -File scripts/dev-api.ps1
pwsh -NoProfile -File scripts/dev-console.ps1

# 静态检查与测试
pnpm format:check
pnpm lint
pnpm typecheck
pnpm test
pnpm build

uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
uv run --directory backend pytest -q

# 真实浏览器 E2E
$env:PLAYWRIGHT_CHANNEL = "chrome"   # 仅本机无 bundled Chromium 时
pnpm test:e2e

# 可选容器化全栈
docker compose --profile app build
docker compose --profile app up -d --wait
```

### 8.2 证据与相关文件

- [完整验证记录](VERIFICATION.md)
- [架构说明](ARCHITECTURE.md)
- [开发指南](DEVELOPMENT.md)
- [产品需求](PRD.md)
- [ADR 目录](ADR/)
- [原始 API 健康响应](evidence/health.json)
- [原始 readiness 响应](evidence/readiness.json)
- [降级 readiness](evidence/readiness-degraded.json)
- [迁移列信息](evidence/migration-columns.txt)
- [RLS 策略](evidence/rls-policy.txt)
- [容器全栈状态](evidence/container-stack-ps.txt)
- [截图目录](screenshots/)

### 8.3 结论

Phase 1-A 的工程骨架、Console 第一版、基础后端、最小租户数据模型、真实依赖健康检查、测试与文档均已交付。

**本轮不继续进入 Agent Runtime、MCP Gateway、OPA Policy Center、审批引擎、审计证据链或身份认证实现。**
