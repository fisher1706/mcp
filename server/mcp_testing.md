# How to Test a Python MCP Server (Streamable HTTP)

This guide shows how to write tests for a Python
[MCP](https://modelcontextprotocol.io/) server.
MCP means **Model Context Protocol**.
The server uses the **Streamable HTTP** transport. This means clients talk to
the server over HTTP.

> [!IMPORTANT]
> **Check your SDK version first.**
> The Python MCP SDK changes from version to version.
> The code in this guide is for SDK version **1.x** (the `mcp` package).
> In 1.x, the server class is `FastMCP` from `mcp.server.fastmcp`.
> Always fix (pin) the SDK version in your project.
> Check every import before you copy the code.

---

## Table of contents

1. [Types of tests](#1-types-of-tests)
2. [Project folders](#2-project-folders)
3. [Install the tools](#3-install-the-tools)
4. [Example server](#4-example-server)
5. [Unit tests](#5-unit-tests)
6. [MCP protocol tests](#6-mcp-protocol-tests)
7. [HTTP integration tests](#7-http-integration-tests)
8. [Security tests](#8-security-tests)
9. [Concurrency and load tests](#9-concurrency-and-load-tests)
10. [pytest and coverage settings](#10-pytest-and-coverage-settings)
11. [CI (automatic tests on GitHub)](#11-ci-automatic-tests-on-github)
12. [Other useful tests](#12-other-useful-tests)
13. [What to do first](#13-what-to-do-first)
14. [Versions and links](#14-versions-and-links)
15. [Final checklist](#final-checklist)

---

## 1. Types of tests

| Test type       | What it tests                                | Server must run? | Speed  |
|-----------------|----------------------------------------------|------------------|--------|
| **Unit**        | Your Python functions (business logic)       | No               | Fast   |
| **Protocol**    | Tools, resources, prompts, errors over MCP   | No (in memory)   | Fast   |
| **Integration** | The real HTTP endpoint                       | Yes              | Medium |
| **Security**    | Login, bad input, HTTP protection            | Usually          | Medium |
| **Concurrency** | Many clients at the same time                | Yes              | Medium |
| **Load**        | Speed when there is a lot of traffic         | Yes              | Slow   |

```text
                            ┌──────────┐
                            │  pytest  │
                            └────┬─────┘
           ┌─────────────────────┼─────────────────────┐
           ▼                     ▼                     ▼
   ┌───────────────┐     ┌───────────────┐     ┌───────────────┐
   │  Unit tests   │     │ Protocol tests│     │  Integration  │
   │ business logic│     │ MCP operations│     │ HTTP transport│
   └───────────────┘     └───────┬───────┘     └───────┬───────┘
                                 ▼                     ▼
                         ┌───────────────┐     ┌───────────────┐
                         │Security tests │     │  Load tests   │
                         │auth/input/etc.│     │  concurrency  │
                         └───────────────┘     └───────────────┘
```

### Tools we use

| Tool             | What it does                                   |
|------------------|------------------------------------------------|
| `pytest`         | Runs the tests                                 |
| `pytest-asyncio` | Lets you write `async` tests                   |
| `pytest-cov`     | Shows how much code the tests cover            |
| `httpx`          | Sends HTTP requests                            |
| `respx`          | Makes fake answers from other web services     |
| `locust`         | Load tests (a lot of traffic)                  |
| `bandit`         | Finds security problems in Python code         |
| `pip-audit`      | Finds packages with known security problems    |
| MCP Inspector    | Lets you try the server by hand (not for CI)   |

> **Tip:** Use MCP Inspector when you write code.
> But trust your automatic tests more.

---

## 2. Project folders

```text
mcp-project/
├── src/
│   └── mcp_server/
│       ├── __init__.py
│       ├── server.py        # MCP code: tools and transport
│       └── services.py      # Business logic: plain Python, no MCP
├── tests/
│   ├── conftest.py          # Shared fixtures
│   ├── unit/
│   │   └── test_services.py
│   ├── protocol/
│   │   └── test_protocol.py
│   ├── integration/
│   │   └── test_http.py
│   ├── security/
│   │   └── test_security.py
│   └── load/
│       ├── test_concurrency.py
│       └── locustfile.py
├── pyproject.toml
└── .github/
    └── workflows/
        └── tests.yml
```

**Main rule:** keep business logic and MCP code in different files.
Then unit tests are fast, and you can test the MCP part alone.

---

## 3. Install the tools

**With `uv` (best choice):**

```bash
uv init
uv add "mcp[cli]" uvicorn
uv add --dev pytest pytest-asyncio pytest-cov httpx respx bandit pip-audit locust
```

**With `pip`:**

```bash
python -m pip install "mcp[cli]" uvicorn
python -m pip install pytest pytest-asyncio pytest-cov httpx respx bandit pip-audit locust
```

Add the lock file (`uv.lock`) to git.
Then every computer and every CI run uses the same versions.

---

## 4. Example server

### Business logic

`src/mcp_server/services.py`

```python
USERS = {
    1: {"id": 1, "name": "Alice"},
    2: {"id": 2, "name": "Bob"},
}


def add_numbers(a: int, b: int) -> int:
    return a + b


def get_user_by_id(user_id: int) -> dict:
    user = USERS.get(user_id)
    if user is None:
        raise ValueError("User not found")
    return user
```

### MCP code

`src/mcp_server/server.py`

```python
from mcp.server.fastmcp import FastMCP

from mcp_server.services import add_numbers, get_user_by_id

mcp = FastMCP("Test MCP Server")


@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two integers."""
    return add_numbers(a, b)


@mcp.tool()
def get_user(user_id: int) -> dict:
    """Look up a user by ID."""
    return get_user_by_id(user_id)


# ASGI app for Uvicorn (SDK 1.x). The URL path is /mcp by default.
app = mcp.streamable_http_app()


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
```

Start the server on your computer:

```bash
uv run uvicorn mcp_server.server:app --port 8000
# MCP endpoint: http://127.0.0.1:8000/mcp
```

> **Note:** If a tool raises an error, FastMCP does **not** send a protocol
> error. It sends a normal result with `isError=True`.
> Your tests must check this.

---

## 5. Unit tests

Unit tests check your Python functions.
They do **not** start the server. They do **not** use the network.

`tests/unit/test_services.py`

```python
import pytest

from mcp_server.services import add_numbers, get_user_by_id


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        (1, 2, 3),
        (0, 0, 0),
        (-1, 1, 0),
        (100, 200, 300),
    ],
)
def test_add_numbers(a, b, expected):
    assert add_numbers(a, b) == expected


def test_get_existing_user():
    assert get_user_by_id(1) == {"id": 1, "name": "Alice"}


def test_get_missing_user():
    with pytest.raises(ValueError, match="User not found"):
        get_user_by_id(999)
```

**What to test:**

- Normal input and output
- Edge values (zero, very big, very small)
- Wrong types and wrong values
- Errors that you expect
- Special cases in your business rules
- Problems with other services (use fake answers with `respx` or `unittest.mock`)

Do not chase a high coverage number. Test the important things.

---

## 6. MCP protocol tests

Protocol tests use a real MCP client.
But everything runs **in memory**: no port, no HTTP.

### Fixture

The SDK has a helper. It connects a client and a server in memory.

`tests/conftest.py`

```python
from contextlib import asynccontextmanager

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from mcp_server.server import mcp


@pytest.fixture
def mcp_session():
    """Return a factory. Use it like this: `async with mcp_session() as session:`."""

    @asynccontextmanager
    async def _open():
        async with create_connected_server_and_client_session(
            mcp._mcp_server
        ) as session:
            yield session

    return _open
```

> **Why not a simple `yield` fixture?**
> The SDK uses `anyio`. With an async `yield` fixture, the session can open in
> one task and close in another task. Then you can get this error:
> *"Attempted to exit cancel scope in a different task"*.
> If you open the session inside the test, this problem does not happen.

### Tests

`tests/protocol/test_protocol.py`

```python
import pytest


@pytest.mark.asyncio
async def test_tools_are_listed(mcp_session):
    async with mcp_session() as session:
        result = await session.list_tools()

    names = {tool.name for tool in result.tools}
    assert {"add", "get_user"} <= names


@pytest.mark.asyncio
async def test_add_tool_schema(mcp_session):
    async with mcp_session() as session:
        result = await session.list_tools()

    add = next(t for t in result.tools if t.name == "add")
    assert add.inputSchema["required"] == ["a", "b"]
    assert add.inputSchema["properties"]["a"]["type"] == "integer"


@pytest.mark.asyncio
async def test_add_tool_call(mcp_session):
    async with mcp_session() as session:
        result = await session.call_tool("add", {"a": 10, "b": 20})

    assert result.isError is False
    assert result.content[0].text == "30"


@pytest.mark.asyncio
async def test_missing_user_returns_tool_error(mcp_session):
    async with mcp_session() as session:
        result = await session.call_tool("get_user", {"user_id": 999})

    assert result.isError is True
    assert "User not found" in result.content[0].text


@pytest.mark.asyncio
async def test_invalid_arguments_are_rejected(mcp_session):
    async with mcp_session() as session:
        result = await session.call_tool("add", {"a": "not-a-number", "b": 1})

    assert result.isError is True
```

> **Check the result fields.**
> Names like `isError`, `content` and `structuredContent` can change between
> SDK versions. Look at the `CallToolResult` class in your SDK.
> Then check the fields that really exist.

### Protocol checklist

- [ ] The client can connect (initialize)
- [ ] `tools/list` returns the right names, descriptions and input schemas
- [ ] `tools/call` with good arguments returns the right result
- [ ] Bad arguments are rejected
- [ ] Errors always look the same
- [ ] Unknown tool names and unknown methods are handled
- [ ] Resources (list and read), if you have them
- [ ] Prompts (list and get), if you have them
- [ ] Error format and error codes are correct
- [ ] Notifications and cancel, if you use them

---

## 7. HTTP integration tests

Integration tests start the **real server** and connect over HTTP.
This is the same way real clients connect.

You can do this in two ways:

| Way                            | Good                      | Bad                              |
|--------------------------------|---------------------------|----------------------------------|
| ASGI client in the same process| Fast, no ports            | Can miss some transport problems |
| Real server process (Uvicorn)  | Very close to production  | Start and stop need extra care   |

### Fixture: start the server and wait until it is ready

Do not use a fixed `time.sleep()`. It is not reliable.
Instead, ask the server again and again until it answers, with a time limit.
If the server fails to start, show its output.

`tests/conftest.py`

```python
import socket
import subprocess
import sys
import time

import httpx
import pytest


def find_free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_until_ready(url: str, process: subprocess.Popen, timeout: float = 10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            output = process.stdout.read().decode(errors="replace")
            raise RuntimeError(f"MCP server exited during startup:\n{output}")
        try:
            # Any HTTP answer (even 4xx) means the server is working.
            httpx.get(url, timeout=0.5)
            return
        except httpx.TransportError:
            time.sleep(0.1)
    raise TimeoutError(f"MCP server not ready after {timeout}s: {url}")


@pytest.fixture(scope="session")
def mcp_server_url():
    port = find_free_port()
    process = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn", "mcp_server.server:app",
            "--host", "127.0.0.1", "--port", str(port),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}/mcp"

    try:
        wait_until_ready(url, process)
        yield url
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
```

### Tests over HTTP

`tests/integration/test_http.py`

```python
import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


@pytest.mark.asyncio
async def test_list_and_call_tool_over_http(mcp_server_url):
    async with streamablehttp_client(mcp_server_url) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            assert "add" in {t.name for t in tools.tools}

            result = await session.call_tool("add", {"a": 2, "b": 3})
            assert result.content[0].text == "5"


@pytest.mark.asyncio
async def test_endpoint_does_not_crash_on_plain_get(mcp_server_url):
    async with httpx.AsyncClient() as client:
        response = await client.get(mcp_server_url)

    # The exact status depends on the protocol version and server settings.
    # Change this to the status your server should return.
    assert response.status_code < 500
```

> **"The server answers" is not enough.**
> Always have at least one test that starts a real MCP session and calls a
> tool over HTTP.

### Integration checklist

- [ ] The server starts with the right settings
- [ ] The client can connect (initialize)
- [ ] The client can list tools over HTTP
- [ ] The client can call tools over HTTP
- [ ] Content types and response headers are correct
- [ ] Sessions work as the spec says (for example, the `Mcp-Session-Id` header)
- [ ] A client can disconnect and connect again
- [ ] The server stops cleanly

---

## 8. Security tests

Security tests must check **exact** results.
Do not write `pytest.raises(Exception)`. This test passes for any error,
even for errors that have nothing to do with security.

### Login and permissions

Test at least these cases:

- No credentials (no token)
- Wrong credentials
- Old (expired) credentials
- A user without enough permissions
- A user calls a tool that they must not use
- A user tries to read data of another user or another customer

```python
import httpx
import pytest


@pytest.mark.asyncio
async def test_request_without_token_is_rejected(protected_mcp_url):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            protected_mcp_url,
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            headers={"Accept": "application/json, text/event-stream"},
        )

    assert response.status_code == 401
```

`protected_mcp_url` is a fixture. It starts a server **with login turned on**.
This example expects status `401`. Change it if your server returns a
different status.

### Bad input

Use `@pytest.mark.parametrize` to test each group:

| Group            | Examples                                         |
|------------------|--------------------------------------------------|
| Size             | Very big requests, very long strings             |
| Types            | Wrong JSON types, missing fields, extra fields   |
| Text             | Unicode, control characters, null bytes          |
| Injection        | SQL injection strings (if you use a database)    |
| File paths       | `../../etc/passwd` (if you accept file paths)    |
| URLs             | Bad URLs, internal hosts, SSRF targets           |
| Repeats          | The same request many times, requests that conflict |

For each case, check two things:

1. The server rejects the input, or handles it safely.
2. The error message does **not** show secret details
   (stack traces, file paths, passwords, keys).

### HTTP and deployment protection

Test these if they apply to your setup:

- Login middleware
- `Origin` header check and DNS rebinding protection
- CORS rules
- TLS (HTTPS) and proxy headers
- Request size limit
- Rate limit
- Timeouts
- Secrets are not written to logs
- Package security problems (`pip-audit`)

> **The SDK does not protect you from everything.**
> Decide who is responsible for each protection: your app, the reverse proxy,
> or the platform. Then test each protection in that place.

---

## 9. Concurrency and load tests

### Concurrency

Concurrency means many things happen at the same time.
These tests find bugs that only happen when clients work in parallel.
The tests must do **real MCP calls**, not only open connections.

`tests/load/test_concurrency.py`

```python
import asyncio

import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


async def call_add(url: str, a: int, b: int) -> str:
    async with streamablehttp_client(url) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool("add", {"a": a, "b": b})
            return result.content[0].text


@pytest.mark.asyncio
async def test_concurrent_sessions(mcp_server_url):
    results = await asyncio.gather(
        *(call_add(mcp_server_url, i, i + 1) for i in range(20))
    )

    assert results == [str(2 * i + 1) for i in range(20)]
```

Also test:

- Many requests in **one** session
- Data that many requests change at the same time
- A client cancels a request or disconnects
- Another service is slow or does not answer

### Load tests with Locust

For long tests with a lot of traffic, use Locust (or a similar tool).
The test client must send **real MCP requests**:

1. Initialize the session.
2. Keep the session ID.
3. Call tools.

Random POST requests with random JSON are not a real test.

**What to measure:**

| Metric                  | Why it is important                     |
|-------------------------|-----------------------------------------|
| Requests per second     | How much work the server can do         |
| P50 / P95 / P99 latency | Normal speed and the slowest requests   |
| Error rate              | How stable the server is                |
| CPU and memory          | Limits and memory leaks                 |
| Open connections / files| Connection leaks                        |
| Speed of other services | If the slow part is outside your server |

Decide what "good" and "bad" results are **before** you start the test.
Start with a few users. Then add more users step by step.

---

## 10. pytest and coverage settings

`pyproject.toml`

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
addopts = "-ra"

[tool.coverage.run]
branch = true
source = ["mcp_server"]

[tool.coverage.report]
show_missing = true
fail_under = 85   # Only an example. Choose a number that fits your project.
```

> With `asyncio_mode = "auto"`, you do not need `@pytest.mark.asyncio`.
> The examples in this guide still show it, so they are clear.

### Useful commands

| What you want              | Command                                                               |
|----------------------------|-----------------------------------------------------------------------|
| Run all tests              | `pytest`                                                              |
| Run with coverage          | `pytest --cov=mcp_server --cov-report=term-missing --cov-report=html` |
| Only unit tests            | `pytest tests/unit`                                                   |
| Only protocol tests        | `pytest tests/protocol`                                               |
| Only integration tests     | `pytest tests/integration`                                            |
| Only security tests        | `pytest tests/security`                                               |

---

## 11. CI (automatic tests on GitHub)

CI runs your tests automatically after every push and every pull request.

`.github/workflows/tests.yml`

```yaml
name: Tests

on:
  push:
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest

    steps:
      - name: Check out repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install uv
        uses: astral-sh/setup-uv@v5

      - name: Install dependencies
        run: uv sync --locked

      - name: Run tests
        run: uv run pytest --cov=mcp_server --cov-report=term-missing

      - name: Run Bandit
        run: uv run bandit -r src

      - name: Audit dependencies
        run: uv run pip-audit
```

This needs a `uv.lock` file in git, with the dev packages in it.

**Ideas to make CI better later:**

- Test on more than one Python version
- Check types (`mypy` or `pyright`)
- Check code style (`ruff`)
- Save coverage reports
- A separate load-test job that you start by hand
- Scan the container image, if you use containers

---

## 12. Other useful tests

| Test type           | What it does                                                               |
|---------------------|----------------------------------------------------------------------------|
| **Contract**        | Checks that tool names, schemas and error formats do not change by mistake. |
| **Regression**      | For every fixed bug, add a test. It fails before the fix and passes after.  |
| **Fault injection** | Makes other services fail on purpose: timeouts, 5xx errors, bad JSON, etc.  |
| **Observability**   | Checks that logs are useful and do not contain secrets.                     |

For fault injection, check three things:

1. The server returns a clear, controlled error.
2. The server does not show secrets.
3. The server works again when the other service is OK again.

---

## 13. What to do first

Write the tests in this order:

1. **Unit tests**: your Python functions.
2. **Protocol tests**: list tools, call tools, schemas, errors.
3. **Integration tests**: real HTTP server and real MCP client.
4. **Security tests**: login, bad input, origin check, safe errors.
5. **Concurrency tests**: many sessions at the same time.
6. **Load tests**: speed under a lot of traffic.
7. **CI**: run fast tests on every change. Run slow tests on a schedule.

> **Most important idea:**
> Test the server the same way real clients use it.
> Keep business logic simple, so you can test it alone.

---

## 14. Versions and links

MCP and the Python SDK change over time.

- Fix (pin) the SDK version. Write down which protocol version you support.
- Different versions can work differently. Do not assume they are the same.
- For protocol tests, use the SDK client. Write raw HTTP requests only when
  you test the HTTP layer.
- Take the expected status codes and headers from the spec for **your**
  version.

**Links**

- MCP specification: <https://modelcontextprotocol.io/specification>
- MCP Python SDK: <https://github.com/modelcontextprotocol/python-sdk>
- MCP Inspector: <https://github.com/modelcontextprotocol/inspector>
- pytest: <https://docs.pytest.org/>
- HTTPX: <https://www.python-httpx.org/>
- Locust: <https://docs.locust.io/>

---

## Final checklist

- [ ] Business logic and MCP code are in different files
- [ ] Unit tests check normal, edge and wrong input
- [ ] Protocol tests check listing and calling tools
- [ ] Resources and prompts are tested (if you have them)
- [ ] Integration tests use the real HTTP transport
- [ ] The tests wait for the server in a loop, not with a fixed sleep
- [ ] Login and permission tests check exact results
- [ ] Bad and dangerous input is tested
- [ ] Origin and deployment protection is tested
- [ ] Many sessions at the same time are tested
- [ ] Load tests measure P95/P99 latency and error rate
- [ ] CI runs tests, coverage and security checks
- [ ] SDK and protocol versions are pinned and written down
