# OpenAPI 使用指南

BasicServices 提供基于 **API Token** 的 OpenAPI 接口，适用于外部系统集成、脚本自动化等场景。
无需 JWT 登录流程，通过 `X-API-Token` 请求头即可完成鉴权。

## 1. 获取 API Token

每个用户在创建时自动生成唯一的 `api_token`。获取方式：

**方式一：Web 界面**

登录 → 用户管理 → 编辑用户 → API Token 区域（可复制 / 重新生成）。

**方式二：JWT 接口**

```bash
# 登录获取 JWT
curl -X POST http://<host>:60661/token \
  -d "username=admin&password=admin"

# 用 JWT 查看当前用户信息（含 api_token）
curl http://<host>:60661/api/system/v1/users/me \
  -H "Authorization: Bearer <jwt_token>"
```

响应中的 `api_token` 字段即为 OpenAPI 所需的 Token。

## 2. 鉴权方式

所有 OpenAPI 请求需在请求头中携带：

```
X-API-Token: <你的 api_token>
```

缺失或无效的 Token 返回 `401`。

## 3. 权限规则

OpenAPI 与 Web 界面共享同一套权限体系：

| Space 类型 | 读（GET） | 写（POST） |
|---|---|---|
| 自己的 private space | ✅ | ✅ |
|他人的 private space | ❌ 403 | ❌ 403 |
| 任何 public space | ✅ | 仅 owner/admin |
| 任意 space（admin） | ✅ | ✅ |

## 4. 接口列表

### 4.1 获取 Space 全部 KV

```
GET /api/openapi/v1/spaces/{space_id}/keys
```

**路径参数**

| 参数 | 类型 | 说明 |
|---|---|---|
| `space_id` | int | Space ID |

**查询参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `search` | string | 否 | 按 key 模糊搜索（ilike） |

**示例**

```bash
curl http://<host>:60661/api/openapi/v1/spaces/1/keys \
  -H "X-API-Token: <token>"
```

```bash
# 带搜索
curl "http://<host>:60661/api/openapi/v1/spaces/1/keys?search=app" \
  -H "X-API-Token: <token>"
```

**响应（200）**

```json
[
  {
    "id": 1,
    "space_id": 1,
    "key": "app_name",
    "value": "MyApp",
    "description": "应用名称",
    "value_type": "string",
    "created_at": "2026-07-04T10:00:00Z",
    "updated_at": "2026-07-04T10:00:00Z"
  }
]
```

---

### 4.2 获取单个 KV

```
GET /api/openapi/v1/spaces/{space_id}/keys/{key}
```

**路径参数**

| 参数 | 类型 | 说明 |
|---|---|---|
| `space_id` | int | Space ID |
| `key` | string | KV 的 key |

**示例**

```bash
curl http://<host>:60661/api/openapi/v1/spaces/1/keys/app_name \
  -H "X-API-Token: <token>"
```

**响应（200）**

```json
{
  "id": 1,
  "space_id": 1,
  "key": "app_name",
  "value": "MyApp",
  "description": "应用名称",
  "value_type": "string",
  "created_at": "2026-07-04T10:00:00Z",
  "updated_at": "2026-07-04T10:00:00Z"
}
```

**错误码**

| HTTP | code | 说明 |
|---|---|---|
| 401 | CREDENTIALS_ERROR | Token 缺失或无效 |
| 403 | ACCESS_FORBIDDEN | 无权访问该 Space |
| 404 | RESOURCE_NOT_FOUND | Space 或 Key 不存在 |

> 该接口启用 cache-aside 缓存，热点数据会从 Redis 直接返回。

---

### 4.3 创建 KV

```
POST /api/openapi/v1/spaces/{space_id}/keys
```

**路径参数**

| 参数 | 类型 | 说明 |
|---|---|---|
| `space_id` | int | Space ID |

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `key` | string | 是 | 空间内唯一的 key |
| `value` | string | 是 | 存储的值 |
| `description` | string | 否 | 描述信息 |
| `value_type` | string | 否 | `"string"`（默认）或 `"json"` |

**示例**

```bash
curl -X POST http://<host>:60661/api/openapi/v1/spaces/1/keys \
  -H "X-API-Token: <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "key": "config",
    "value": "{\"timeout\": 30, \"retries\": 3}",
    "description": "服务配置",
    "value_type": "json"
  }'
```

**响应（201）**

```json
{
  "id": 5,
  "space_id": 1,
  "key": "config",
  "value": "{\"timeout\": 30, \"retries\": 3}",
  "description": "服务配置",
  "value_type": "json",
  "created_at": "2026-07-04T10:05:00Z",
  "updated_at": "2026-07-04T10:05:00Z"
}
```

**错误码**

| HTTP | code | 说明 |
|---|---|---|
| 400 | INVALID_JSON | `value_type=json` 但 value 不是合法 JSON |
| 403 | ACCESS_FORBIDDEN | 非 owner/admin 尝试写 |
| 409 | RESOURCE_ALREADY_EXISTS | 同名 key 已存在 |
| 429 | RATE_LIMITED | 触发限流（见下方说明） |
| 429 | QUOTA_EXCEEDED | Space 下 KV 数量已达上限（50） |

## 5. 限流机制

- **维度**：per-space（所有用户对同一个 space 的写操作共享一个计数器）
- **阈值**：`space.rate_limit`（在 Web 界面创建/编辑 Space 时设置，默认 100 次/分钟）
- **算法**：Redis Sorted Set 滑动窗口
- **适用端点**：POST（创建 KV）

超过阈值返回：

```json
{
  "code": "RATE_LIMITED",
  "message": "请求过于频繁，请稍后再试",
  "context": { "limit": 100, "window": 60 }
}
```

## 6. 快速上手

```bash
# 0. 变量
HOST="http://localhost:60661"
TOKEN="你的 api_token"
SPACE_ID=1

# 1. 创建 KV
curl -X POST "$HOST/api/openapi/v1/spaces/$SPACE_ID/keys" \
  -H "X-API-Token: $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"key":"hello","value":"world"}'

# 2. 读取单条
curl "$HOST/api/openapi/v1/spaces/$SPACE_ID/keys/hello" \
  -H "X-API-Token: $TOKEN"

# 3. 列出全部
curl "$HOST/api/openapi/v1/spaces/$SPACE_ID/keys" \
  -H "X-API-Token: $TOKEN"

# 4. 搜索
curl "$HOST/api/openapi/v1/spaces/$SPACE_ID/keys?search=hel" \
  -H "X-API-Token: $TOKEN"
```

## 7. Python 示例

```python
import requests

HOST = "http://localhost:60661"
TOKEN = "你的 api_token"
SPACE_ID = 1
headers = {"X-API-Token": TOKEN}

# 创建 KV
resp = requests.post(
    f"{HOST}/api/openapi/v1/spaces/{SPACE_ID}/keys",
    headers={**headers, "Content-Type": "application/json"},
    json={"key": "config", "value": '{"timeout": 30}', "value_type": "json"},
)
print(resp.json())

# 获取单条
resp = requests.get(
    f"{HOST}/api/openapi/v1/spaces/{SPACE_ID}/keys/config",
    headers=headers,
)
print(resp.json())

# 列出全部
resp = requests.get(
    f"{HOST}/api/openapi/v1/spaces/{SPACE_ID}/keys",
    headers=headers,
)
print(resp.json())
```
