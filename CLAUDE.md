# CLAUDE.md

Guidance for Claude Code (claude.ai/code) when working in this repository.

---

## 📌 About this repo

A study repo about **MCP (Model Context Protocol)** and **QA for AI/LLM apps**.

| Part | What it is |
|---|---|
| 🐍 **Code** | A small Python MCP server with tests. This is the only real code. |
| 📝 **Notes** | Markdown study notes. Most of the repo is here. |

---

## 🚀 Quick start

```bash
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

| File | What it holds |
|---|---|
| `requirements.txt` | Runtime deps. Main one: `mcp[cli]>=1.25,<2` (Python MCP SDK 1.x, `FastMCP`). List only packages the code imports directly. |
| `requirements-dev.txt` | Adds `mcp-cli`, a client for chatting with a server through an LLM. |

> There is no linter, formatter or `pyproject.toml`.
>
> **CI:** `.gitlab-ci.yml` runs `pytest` (Python 3.12, `requirements.txt` only) on every push and merge request.

---

## ⌨️ Commands

| Task | Command |
|---|---|
| Run all tests | `pytest` |
| Run one file | `pytest tests/unit/test_tools.py` |
| Run one test | `pytest tests/unit/test_protocol.py::test_add_tool` |
| Run the main server (Streamable HTTP) | `PYTHONPATH=src python -m mcp_server.server` |
| Open the toy server in MCP Inspector | `mcp dev hello_mcp.py` |

---

## 🗂️ Code layout

| Path | What it is |
|---|---|
| `src/mcp_server/services.py` | Plain business logic (`add_numbers`, `get_user_by_id`). No MCP code. |
| `src/mcp_server/server.py` | `FastMCP` server. Thin `@mcp.tool()` wrappers around the services. Also exposes `app` (ASGI app for Streamable HTTP). |
| `hello_mcp.py` | A separate toy server (`get_random_name`). Uses stdio transport. |
| `n_gramm.py` | A standalone n-gram example. Not part of the server. |
| `tests/conftest.py` | Adds `src/` to `sys.path`. Sets the `anyio_backend` fixture to `asyncio`. |

---

## 📏 Rules for code

1. **Keep logic and protocol apart.**
   Put logic in `services.py`. Wrap it as a tool in `server.py`.
2. **Tests follow the same split.**
   - `tests/unit/test_tools.py` → tests service functions directly. No MCP.
   - `tests/unit/test_protocol.py` → talks to the real `mcp` object over an **in-memory MCP session** (`create_connected_server_and_client_session`). No network.
3. **`src/` is not installed as a package.**
   Pytest finds it through `conftest.py`. Outside pytest, set `PYTHONPATH=src`.
4. **Async tests use anyio, not pytest-asyncio.**
   Mark them with `pytestmark = pytest.mark.anyio`.

---

## ⚠️ SDK behavior the tests rely on

| Situation | What you get |
|---|---|
| Tool returns `int` | Structured output: `result.structuredContent == {"result": 30}` |
| Tool returns bare `dict` | **No** structured output. Only JSON text: `json.loads(result.content[0].text)` |
| Tool raises, unknown tool, or missing args | `result.isError == True`. The client does **not** raise. |

---

## 📝 Study notes (Markdown)

| Folder | Topic |
|---|---|
| `server/` | MCP theory, call sequences, how to test an MCP server (unit, protocol, HTTP, security, load), QA interview notes |
| `metrics/` | LLM evaluation metrics and DeepEval. Some files are bilingual (English first, then Russian). |
| `questions/` | AQA interview questions and answers (English and Russian) |
| `assets/colors/` | Small SVG color markers used in the notes (e.g. `metrics/metrics.md`) |

### Writing style

- Plain, simple English. Short sentences.
- Use tables and emoji color markers.
- In bilingual files, keep English and Russian sections **in sync**.

### Watch out

- `server/mcp_testing.md` code is for **SDK 1.x**. Check imports against the installed `mcp` version before copying code from it.
