# BasicServices - KVStore 设计文档

## 1. 架构总览

| 层 | 技术选型 | 说明 |
|---|---|---|
| **前端** | React 18 + TS + Vite + AntD 5 + Zustand | 参考 CrownFlow 的 Layout.tsx 侧边栏，品牌色/布局调整 |
| **后端** | FastAPI + SDK `basic_tool.fastapi.create_app()` | 一行创建服务，自动集成 CORS/JWT/日志/健康检查/错误处理 |
| **数据库** | PostgreSQL 17 (async SQLAlchemy 2.0 + asyncpg) | 主存储，直接引入，不封装 SDK |
| **缓存** | Redis (SDK `basic_tool.redis.Cache`) | KV 热点数据 cache-aside 读缓存 |
| **密码** | SDK `basic_tool.crypto` Argon2id | 替代 bcrypt |

### API 路由规范

每个侧边栏功能对应一个版本化的 API 模块：`/api/{service}/v{version}/`

```
POST   /auth/token                                    # SDK 自动注册
GET    /health                                        # SDK 自动注册

# System 模块（共享用户管理）
GET    /api/system/v1/users                           # 用户列表 (admin)
POST   /api/system/v1/users                           # 创建用户 (admin)
GET    /api/system/v1/users/me                        # 当前用户信息
PUT    /api/system/v1/users/{id}                      # 更新用户 (admin)
DELETE /api/system/v1/users/{id}                      # 删除用户 (admin)

# KVStore 模块 v1
GET    /api/kvstore/v1/spaces                         # Space 列表 (自己的 + public)
POST   /api/kvstore/v1/spaces                         # 创建 Space
GET    /api/kvstore/v1/spaces/{id}                    # Space 详情
PUT    /api/kvstore/v1/spaces/{id}                    # 更新 Space
DELETE /api/kvstore/v1/spaces/{id}                    # 删除 Space (级联)
GET    /api/kvstore/v1/spaces/{sid}/keys              # KV 列表 + 搜索 + 分页
POST   /api/kvstore/v1/spaces/{sid}/keys              # 创建 KV
GET    /api/kvstore/v1/spaces/{sid}/keys/{key}        # 获取 KV (Redis 缓存)
PUT    /api/kvstore/v1/spaces/{sid}/keys/{key}        # 更新 KV
DELETE /api/kvstore/v1/spaces/{sid}/keys/{key}        # 删除 KV
POST   /api/kvstore/v1/spaces/{sid}/keys/import       # 批量导入
GET    /api/kvstore/v1/spaces/{sid}/keys/export       # 导出全部
```

## 2. 数据模型

### User -> Space -> KvEntry

**无外键约束**：表间通过 `user_id`、`space_id` 普通 Integer 列逻辑关联，级联删除在应用层处理。

```
users         (id, username UNIQUE, password_hash, is_admin, quota, rate_limit, created_at)
spaces        (id, user_id INT, name, description, visibility VARCHAR(16), created_at, updated_at, UNIQUE(user_id,name))
kv_entries    (id, space_id INT, key, value TEXT, value_type VARCHAR(16), created_at, updated_at, UNIQUE(space_id,key))
```

### Space 可见性

`visibility` 字段：

| 值 | 说明 | 访问控制 |
|---|---|---|
| `"private"` | 私有（默认） | 仅 owner 和 admin 可访问 |
| `"public"` | 公共 | 所有已登录用户可读，仅 owner/admin 可写 |

Space 列表 API 返回逻辑：
- **admin**：返回所有 Space
- **普通用户**：返回自己的 Space + 所有 `public` Space

### 级联删除（应用层）

```
删除 User   -> 删除该 user 的所有 Space -> 删除这些 Space 的所有 KvEntry -> 清理 Redis 缓存
删除 Space  -> 删除该 space 的所有 KvEntry -> 清理 Redis 缓存
删除 KvEntry -> 清理 Redis 缓存
```

### 相比 KvStore v2 的改进

- **无外键约束**：表间逻辑关联，避免 FK 约束带来的迁移/分库复杂性
- **Space 公共/私有**：`visibility` 字段，支持公共 Space 共享
- 新增 `value_type` 字段（`"string"` | `"json"`），JSON 类型写入时校验合法性
- 密码哈希改用 SDK Argon2id（比 bcrypt 更安全）
- 错误处理改用 SDK `AppError` 异常抛出模式
- Redis cache-aside 读缓存

## 3. Redis 缓存策略 (cache-aside)

```
# 读 KV
1. GET kv:{space_id}:{key}  ->  命中则直接返回
2. 未命中 -> 查 PG -> SET kv:{space_id}:{key} (TTL 300s) -> 返回

# 写/删 KV
PG 操作 -> DEL kv:{space_id}:{key}  (失效缓存)
```

## 4. 基础设施

| 服务 | 地址 | 凭据 |
|---|---|---|
| PostgreSQL | localhost:50002 | postgres / lizy111postgres |
| Redis | localhost:50001 | lizy111redis |
| 后端 | localhost:**60661** | - |
| 前端 | localhost:**60662** | - |
| PG 数据库 | **basic_services** | 需预先创建 |

默认管理员：`admin / admin`（启动自动创建）

## 5. 目录结构

```
BasicServices/
├── backend/
│   ├── pyproject.toml
│   ├── .env
│   ├── app/
│   │   ├── main.py                 # create_app + lifespan + ensure_admin
│   │   ├── config.py               # Pydantic Settings
│   │   ├── database.py             # async engine + session + Base + get_db
│   │   ├── deps.py                 # 共享依赖 (get_current_user, check_space_access)
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── user.py
│   │   │   ├── space.py
│   │   │   └── kv.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── system.py
│   │   │   └── kvstore.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── system/v1/users.py
│   │   │   └── kvstore/v1/
│   │   │       ├── spaces.py
│   │   │       └── keys.py
│   │   ├── services/kv_cache.py
│   │   └── utils/response.py
│   └── tests/
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── index.html
│   └── src/
│       ├── main.tsx                # ConfigProvider (dark mode, zhCN)
│       ├── App.tsx                 # Routes + PrivateRoute
│       ├── index.css
│       ├── components/Layout.tsx   # 侧边栏 (参考 CrownFlow)
│       ├── pages/
│       │   ├── Login.tsx
│       │   ├── Dashboard.tsx       # 占位
│       │   ├── KvStore.tsx         # Space 列表
│       │   ├── SpaceDetail.tsx     # KV 管理
│       │   └── Settings.tsx        # 占位
│       ├── services/api.ts
│       ├── stores/auth.ts
│       ├── types/index.ts
│       └── hooks/useLocalStorage.ts
├── shells/
│   ├── start.sh
│   ├── stop.sh
│   ├── restart.sh
│   └── status.sh
├── logs/
├── doc/
│   └── design.md
└── README.md
```

### 前端侧边栏

```tsx
const menuItems = [
  { key: '/dashboard', icon: <DashboardOutlined />, label: '概览' },
  { key: '/kvstore',   icon: <DatabaseOutlined />,   label: 'KV存储' },
  { key: '/settings',  icon: <SettingOutlined />,    label: '设置' },
];
```

## 6. 实施计划

```
 1. 创建 PG 数据库 basic_services           -> 验证: psql 连接成功
 2. 搭建后端骨架 (config/database/main)     -> 验证: uvicorn 启动 + /health 返回 200
 3. 实现 Models + Schemas                   -> 验证: init_db 建表成功
 4. 实现 Auth (user_loader/login_handler)   -> 验证: POST /auth/token 获取 JWT
 5. 实现 System Users API                   -> 验证: 用户 CRUD 可用
 6. 实现 KVStore Spaces API                 -> 验证: Space CRUD 可用
 7. 实现 KVStore Keys API + Redis 缓存      -> 验证: KV CRUD + 缓存命中
 8. 搭建前端骨架 (Vite/AntD/Layout)         -> 验证: 页面加载 + 侧边栏渲染
 9. 实现 Login + KvStore + SpaceDetail 页面 -> 验证: 全流程可用
10. 编写 Shell 脚本                         -> 验证: start/stop 正常工作
```
