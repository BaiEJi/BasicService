# CLAUDE.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

---

## Project Constraints

### Tech Stack

- **Language:** Python
- **Structure:** `backend/`（后端服务）、`frontend/`（前端）、`shells/`（部署/运维脚本）、`logs/`（运行日志）

### Code Documentation

- **All methods must have docstrings** describing purpose, parameters, return values, and exceptions.
- **All modules must have a file-level docstring** describing the module's role in the architecture.

### Module Organization

**模块按职责拆分，避免单文件臃肿。当一个逻辑模块跨多个文件时，组织为带 `__init__.py` 的文件夹：**

```
# Good — module 是文件夹，__init__.py 对外暴露公共接口
backend/<service>/
├── __init__.py          # 公共接口 + 组合
├── _impl.py             # 内部实现（_ 前缀表示内部）
└── ...

# Bad — 扁平松散的文件
backend/<service>/
├── core.py
├── utils.py
└── ...
```

规则：**若一个模块有多个实现文件，放进文件夹。** 单文件模块（如 `config.py`、`health.py`）可保持扁平。

### Naming Conventions

- 内部实现文件用 `_` 前缀（如 `_impl.py`、`_utils.py`），表示不对外暴露。
- 对外只暴露 `__init__.py` 里的公共接口，内部细节对使用者不可见。
- **数据库表命名：`模块名_表名`**。所有模块的表必须以模块名为前缀，避免跨模块冲突：
  - `kvstore` 模块：`kvstore_spaces`、`kvstore_kv_entries`
  - `user` 模块：`user_users`（单表模块也遵循）
  - 约束名同样带模块前缀：`uq_kvstore_space_user_name`、`uq_kvstore_kv_space_key`

### Testing

- **Every modification must be verified by unit tests before being considered complete.**
- When adding a new feature, write tests first or alongside the implementation.
- When fixing a bug, write a test that reproduces it, then make it pass.
- When refactoring, ensure all existing tests pass before and after.
- Tests live under `tests/`, **按模块拆分到子文件夹**：
  ```
  tests/
  ├── conftest.py           # 共享 fixtures
  ├── common/               # 跨模块测试（健康检查、配置、集成）
  ├── user/                 # user 模块测试
  └── kvstore/              # kvstore 模块测试
  ```
- **测试数据库隔离**：测试使用独立数据库 `{生产库名}_test`（如 `basic_services_test`）和 Redis db=15，与生产数据完全隔离。每个测试结束后 `drop_all` 清空表结构。
- Run tests with: `pytest tests/ -q`

### Development Workflow

1. Read the task carefully
2. Explore the codebase before making changes
3. Follow the four principles above
4. Write tests to verify changes
5. Run `pytest tests/ -v` and ensure all tests pass
6. Keep changes minimal and focused
