# MCP at a Technical Level

> **Architecture, protocol, handshake, and tool execution:** a practical walkthrough of the Model Context Protocol, from opening a connection to calling tools, returning results, and handling errors.

**MCP (Model Context Protocol) is a standard protocol that lets AI applications talk to external systems.**
It covers more than the format of a function call. It also defines:

- the connection lifecycle
- how each side discovers what the other can do
- how context is shared
- how messages are exchanged

---

## Table of Contents

1. [Architecture](#1-architecture)
2. [Message Format and Transport](#2-message-format-and-transport)
3. [Lifecycle: Establishing a Connection](#3-lifecycle-establishing-a-connection)
4. [Discovery: Which Tools Are Available?](#4-discovery-which-tools-are-available)
5. [Tool Calling: Step by Step](#5-tool-calling-step-by-step)
6. [Tools, Resources, and Prompts](#6-tools-resources-and-prompts)
7. [Capabilities](#7-capabilities)
8. [Progress and Cancellation](#8-progress-and-cancellation)
9. [Authentication and Security](#9-authentication-and-security)
10. [Writing an MCP Server in Python](#10-writing-an-mcp-server-in-python)
11. [Writing an MCP Client in Python](#11-writing-an-mcp-client-in-python)
12. [MCP in an AI Agent Architecture](#12-mcp-in-an-ai-agent-architecture)
13. [MCP vs. REST API](#13-mcp-vs-rest-api)
14. [What to Learn Next](#14-what-to-learn-next)
15. [Hands-on Project](#15-hands-on-project)

---

## Running Example

The whole document uses one example setup:

| Component | Role |
|---|---|
| **AI Application (Host)** | The app the user works with |
| **MCP Client** | The protocol client that runs inside the Host |
| **MCP Server** | The server that exposes tools |
| **PostgreSQL** | The external system the MCP Server uses |
| **LLM** | The model that decides which tools to call |

---

## 1. Architecture

### Who does what

| Component | Responsibility |
|---|---|
| **Host** | Manages the LLM, the conversation, and the clients |
| **Client** | Maintains the connection to one MCP Server |
| **Server** | Exposes Tools, Resources, and Prompts |
| **LLM** | Picks tools and interprets their results |
| **External API / DB** | Does the actual work on the data |

### One Host, many Clients

A single Host can run **several MCP Clients**, and each one connects to a **different MCP Server**:

```text
                 AI HOST
                    |
          +---------+---------+
          |         |         |
       Client 1  Client 2  Client 3
          |         |         |
        GitHub   PostgreSQL  Slack
        Server    Server    Server
          |         |         |
        GitHub      DB      Slack API
```

> 💡 The Client and Server talk through the protocol, so the LLM never needs to know how GitHub's, Postgres's, or Slack's internal APIs work.

---

## 2. Message Format and Transport

MCP is built on **JSON-RPC 2.0**, so every message follows a standard structure.

### The three message types

| Type | Needs a reply? | Has `id`? |
|---|---|---|
| **Request** | ✅ Yes | ✅ Yes |
| **Response** | (it *is* the reply) | ✅ Same `id` as the request |
| **Notification** | ❌ No | ❌ No |

**Request:**

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list",
  "params": {}
}
```

**Response:**

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "tools": []
  }
}
```

**Notification:**

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

### Why the `id` matters

The `id` links each response to its request. This matters when several requests are in flight at once, because **responses can come back in any order**:

```text
Client -> Server: request  id=1
Client -> Server: request  id=2

Server -> Client: response id=2   <- arrives first
Server -> Client: response id=1
```

### Transports

| Transport | How it works | Typical use |
|---|---|---|
| **stdio** | The Host starts the server as a local process; messages go through stdin/stdout | Local tools |
| **Streamable HTTP** | A remote server accepts HTTP requests and can stream messages over SSE when needed | Remote / shared servers |

> ℹ️ Older protocol versions used a separate **HTTP+SSE** transport. **Streamable HTTP** has replaced it.

---

## 3. Lifecycle: Establishing a Connection

MCP keeps evolving, so there are **two models** to know about.

| | Legacy model | New model |
|---|---|---|
| **Protocol versions** | Before `2026-07-28` | `2026-07-28` and later |
| **Handshake** | Required (`initialize`) | Removed |
| **Protocol session** | Required | Not required |
| **Version & capabilities** | Exchanged once, at startup | Sent with **every** request in `_meta` |
| **Capability discovery** | In the `initialize` response | Optional `server/discover` call |

### 3.1 Legacy model: the `initialize` handshake

```text
Client                                Server
  |  1. initialize (version, caps) ---> |
  |  <--- 2. result (version, caps)     |
  |  3. notifications/initialized ----> |
  |                                     |
  |       ... normal requests ...       |
```

1. **Client sends `initialize`** with its protocol version, client info, and capabilities.
2. **Server replies** with its own protocol version, server info, and capabilities.
3. **Client sends `notifications/initialized`** to say setup is complete.

**Step 1: request**

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-11-25",
    "capabilities": {
      "roots": { "listChanged": true }
    },
    "clientInfo": {
      "name": "my-ai-client",
      "version": "1.0.0"
    }
  }
}
```

**Step 2: response**

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-11-25",
    "capabilities": {
      "tools": { "listChanged": true }
    },
    "serverInfo": {
      "name": "postgres-mcp",
      "version": "1.0.0"
    }
  }
}
```

### 3.2 New model: stateless protocol

The `2026-07-28` specification changes the following:

- ❌ The `initialize` handshake is **no longer required**.
- ❌ Protocol sessions are **no longer required**.
- ✅ Each request carries the protocol version and client capabilities in **`_meta`**.
- ✅ **`server/discover`** is available for checking capabilities up front.

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "get_users",
    "arguments": { "limit": 10 },
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientInfo": {
        "name": "my-client",
        "version": "1.0.0"
      },
      "io.modelcontextprotocol/clientCapabilities": {}
    }
  }
}
```

**Why it matters:** MCP servers can now sit behind an ordinary **load balancer** without storing session state.

> ⚠️ **"Stateless protocol" does not mean a stateless application.** The server can still store data and hand out operation IDs. The difference is that this state is no longer tied to an MCP protocol session.

---

## 4. Discovery: Which Tools Are Available?

Once the two sides are compatible, the client asks what the server can do:

**Request** (legacy model):

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list"
}
```

**Response:**

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "get_users",
        "description": "Get users from database",
        "inputSchema": {
          "type": "object",
          "properties": {
            "limit": {
              "type": "integer",
              "description": "Maximum number of users"
            }
          },
          "required": ["limit"]
        }
      },
      {
        "name": "create_user",
        "description": "Create a new user",
        "inputSchema": {
          "type": "object",
          "properties": {
            "name":  { "type": "string" },
            "email": { "type": "string" }
          },
          "required": ["name", "email"]
        }
      }
    ]
  }
}
```

### What the client does with this

Each tool comes with a **name**, a **description**, and a **JSON Schema** (`inputSchema`) for its arguments.
The client turns this into tool definitions for the LLM, which sees something like:

```text
Tool:        get_users
Description: Get users from database
Arguments:   limit: integer (required)
```

> 💡 The model never needs to know **how** a tool is implemented, only **what it does** and **which arguments it takes**.

---

## 5. Tool Calling: Step by Step

This is the core of MCP. Suppose the user asks:

> *"Show me the 10 most recent users."*

### Overview

```text
 User ──> Host ──> LLM ──(tool call)──> Host ──> MCP Client
                                                    │
                                              JSON-RPC request
                                                    ▼
                                                MCP Server ──> PostgreSQL
                                                    │
                                              JSON-RPC response
                                                    ▼
 User <── Host <── LLM <──(tool result)── Host <── MCP Client
```

### Step 1: The LLM decides to call a tool

The Host gives the model the list of tools. The model produces a structured call:

```json
{
  "tool": "get_users",
  "arguments": { "limit": 10 }
}
```

> ℹ️ This is **not an MCP message yet**. It is the Host's internal representation of a tool call.

### Step 2: The MCP Client builds a JSON-RPC request

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "tools/call",
  "params": {
    "name": "get_users",
    "arguments": { "limit": 10 }
  }
}
```

In the new model, the client also adds `_meta` (see [section 3.2](#32-new-model-stateless-protocol)).

### Step 3: The MCP Server runs the tool

A simplified view of what happens inside the server (an illustration, not SDK code):

```python
async def handle_tool_call(name, arguments):
    if name == "get_users":
        limit = arguments["limit"]
        users = await database.fetch(
            "SELECT * FROM users ORDER BY created_at DESC LIMIT $1",
            limit,
        )
        return users
```

### Step 4: The server returns the result

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "[{\"id\":1,\"name\":\"Alex\"}]"
      }
    ],
    "isError": false
  }
}
```

#### Two kinds of errors

| Error kind | Where it appears | Example |
|---|---|---|
| **JSON-RPC error** | Top-level `error` field instead of `result` | Unknown method, malformed request |
| **Tool error** | `result.isError: true` | The SQL query failed, the user was not found |

### Step 5: The result goes back to the LLM

The Host passes the result to the model, which writes the answer:

> *"I found 10 recent users. The newest one is Alex."*

> 💡 The **Host** connects MCP to the model's reasoning loop.

---

## 6. Tools, Resources, and Prompts

MCP offers three different mechanisms. Telling them apart is key to understanding MCP.

| Mechanism | In one phrase | Who usually triggers it | Main methods | Examples |
|---|---|---|---|---|
| **Tool** | "Do something" | The model (via the Host) | `tools/list`, `tools/call` | `send_email`, `execute_sql`, `create_ticket`, `search_documents` |
| **Resource** | "Give me some data" | The Host / application | `resources/list`, `resources/read` | `file:///project/config.json`, `postgres://database/schema`, `docs://api/reference` |
| **Prompt** | "Use this template" | The user | `prompts/list`, `prompts/get` | `analyze_logs`, `review_code`, `summarize_document` |

### Example: a PostgreSQL MCP server

| Type | Capability |
|---|---|
| Tool | Run an SQL query |
| Tool | Create a table |
| Resource | Read the database schema |
| Resource | Get table descriptions |
| Prompt | Analyze the database structure |

> ℹ️ MCP does **not** require the Host to load every Resource into the model's context. The Host decides how to use them.

---

## 7. Capabilities

Each side declares which features it supports. A server might declare:

```json
{
  "capabilities": {
    "tools":     { "listChanged": true },
    "resources": { "subscribe": true, "listChanged": true },
    "prompts":   { "listChanged": true },
    "logging":   {}
  }
}
```

### Why capabilities matter

1. The **client** knows which mechanisms the server offers.
2. The **server** knows which client features it can use.
3. **Neither side** tries to use something the other doesn't support.

**Example:** if the server supports `resources.subscribe`, the client can subscribe to a resource. When that resource changes, the server notifies the client, and the client can refresh its context.

| Model | How capabilities are exchanged |
|---|---|
| Legacy | In the `initialize` request and response |
| New (`2026-07-28`) | Client capabilities in `_meta` on each request; server capabilities via `server/discover` |

---

## 8. Progress and Cancellation

Suppose a tool runs a heavy query that takes **30 seconds**. MCP gives the client two ways to deal with this.

### Progress notifications

The server can report progress while it works:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "operation-123",
    "progress": 50,
    "total": 100
  }
}
```

This one means the work is about **50% done**.

### Cancellation

If the user cancels, the client sends:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 10,
    "reason": "User cancelled"
  }
}
```

The server should stop the work where it can.
With **Streamable HTTP**, closing the response stream can also signal cancellation.

> ⚠️ **Cancelling a request does not roll back changes.** If rows were already written to the database, undoing them is the application's job.

---

## 9. Authentication and Security

MCP servers often have access to critical systems: **databases, GitHub, CRMs, file systems, and corporate APIs.** Security is essential.

### Authentication flow (remote servers)

Remote MCP servers use **OAuth 2.0-based** authorization:

```text
MCP Client
    │  authorization request
    ▼
Authorization Server
    │  OAuth 2.0 access token
    ▼
MCP Server
    │  validates token and permissions
    ▼
External API / Database
```

### What MCP does *not* do for you

MCP is **not** an access-control system. You must build these yourself:

| Concern | Question it answers |
|---|---|
| **Authentication** | Who is the user? |
| **Authorization** | What is the user allowed to do? |
| **Scopes** | Which resources can they reach? |
| **Audit logging** | Which operations were performed? |
| **Secrets management** | Where are keys and tokens stored? |

### Main threats

| Threat | What can go wrong |
|---|---|
| **Prompt injection** | External content tricks the model into calling an unwanted tool |
| **Excessive permissions** | The MCP server has far more access than it needs |
| **Token leakage** | OAuth tokens get exposed |
| **Tool poisoning** | Tool descriptions are malicious or misleading |
| **DNS rebinding** | A malicious website reaches a server running on your machine |

> 🔒 **For Streamable HTTP:** validate the `Origin` header, require proper authentication, and keep local servers unreachable from outside networks.

---

## 10. Writing an MCP Server in Python

Let's build a small MCP server for a user service.

**Install the SDK:**

```bash
pip install "mcp[cli]"
```

**`server.py`:**

```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("User Service")


# --- Tool ---------------------------------------------------------------
@mcp.tool()
async def get_user(user_id: int) -> dict:
    """Get user by ID"""
    # A real database query would go here
    return {"id": user_id, "name": "Alex", "email": "alex@example.com"}


# --- Tool ---------------------------------------------------------------
@mcp.tool()
async def create_user(name: str, email: str) -> dict:
    """Create a new user"""
    return {"id": 101, "name": name, "email": email}


# --- Resource -----------------------------------------------------------
@mcp.resource("users://schema")
async def users_schema() -> str:
    """Returns users database schema"""
    return """
    CREATE TABLE users (
        id    SERIAL PRIMARY KEY,
        name  TEXT,
        email TEXT
    );
    """


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

### What happens at startup

1. An MCP server instance is created.
2. Two **Tools** are registered.
3. One **Resource** is registered.
4. The SDK generates tool descriptions and input schemas from the type hints and docstrings.
5. The **stdio** transport starts.
6. An MCP client can now connect and call the available methods.

> 💡 The SDK handles the low-level work for you: JSON-RPC, method routing, message handling, and result serialization.

---

## 11. Writing an MCP Client in Python

Now a client that connects to the server above:

```python
import asyncio

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    server_params = StdioServerParameters(
        command="python",
        args=["server.py"],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:

            # Legacy lifecycle handshake (if your SDK version uses it)
            await session.initialize()

            # 1. Discover tools
            tools = await session.list_tools()
            for tool in tools.tools:
                print(tool.name, "-", tool.description)

            # 2. Call a tool
            result = await session.call_tool(
                "get_user",
                arguments={"user_id": 1},
            )
            print(result)


asyncio.run(main())
```

### What each piece does

| Code | Purpose |
|---|---|
| `stdio_client(...)` | Starts the server process and opens the transport |
| `ClientSession(...)` | Manages MCP communication |
| `session.initialize()` | Runs the legacy handshake |
| `session.list_tools()` | Fetches the tool descriptions |
| `session.call_tool(...)` | Calls a tool |

> ⚠️ This example uses the **legacy** lifecycle with `initialize()`. The `2026-07-28` spec drops the handshake, so **make sure your SDK and server versions are compatible.**

---

## 12. MCP in an AI Agent Architecture

Suppose we're building an agent that works with **GitHub, PostgreSQL, and Slack**:

```text
┌─────────────────────────────────────────────┐
│ USER                                        │
│ "Create a GitHub issue and notify the team" │
└──────────────────────┬──────────────────────┘
                       │ 1. request
                       ▼
┌─────────────────────────────────────────────┐
│ AI AGENT / MCP HOST (the application)       │
│                                             │
│    ┌───────────────────────────────────┐    │
│    │ LLM                               │    │
│    │ 2. Understands the request        │    │
│    │ 3. Chooses which tool(s) to call  │    │
│    └───────────────────────────────────┘    │
│                                             │
│ 4. Host routes the call to the right        │
│    MCP client                               │
│                                             │
│  ┌───────────┐ ┌───────────┐ ┌───────────┐  │
│  │MCP Client │ │MCP Client │ │MCP Client │  │
│  │    #1     │ │    #2     │ │    #3     │  │
│  └─────┬─────┘ └─────┬─────┘ └─────┬─────┘  │
└────────┼─────────────┼─────────────┼────────┘
         │ 5.          │             │
         ▼             ▼             ▼
   ┌────────────┐ ┌────────────┐ ┌────────────┐
   │   GitHub   │ │  Postgres  │ │   Slack    │
   │ MCP Server │ │ MCP Server │ │ MCP Server │
   └─────┬──────┘ └─────┬──────┘ └─────┬──────┘
         │ 6.           │              │
         ▼              ▼              ▼
   ┌────────────┐ ┌────────────┐ ┌────────────┐
   │ GitHub API │ │  Database  │ │ Slack API  │
   └────────────┘ └────────────┘ └────────────┘

   ◄── 7. Results flow back up the same path ──►
```

### Example workflow

> *"Find the bug in the latest release, create a GitHub issue, and notify the team in Slack."*

| # | Action | Via |
|---|---|---|
| 1 | Get information about the release | GitHub tool |
| 2 | Search for relevant logs | PostgreSQL tool |
| 3 | Pass the findings to the model | Host → LLM |
| 4 | Write the problem description | LLM |
| 5 | Create the issue | GitHub tool |
| 6 | Post a message to the team | Slack tool |

> 💡 **MCP handles integration.** Planning the steps, making decisions, and tracking workflow state are the job of the **agent framework or Host**.

---

## 13. MCP vs. REST API

Say you already have a REST API:

```http
GET /api/users/123
```

You can put an MCP server **on top of it**:

```text
LLM
 │
 ▼
MCP Client
 │
 ▼
MCP Server
 │  HTTP GET /api/users/123
 ▼
REST API
 │
 ▼
Database
```

The MCP server acts as an **adapter** between the AI side and your existing services.

| Layer | Responsibility |
|---|---|
| **LLM** | Decides what needs to be done |
| **Agent / Host** | Orchestration |
| **MCP** | Standard interaction layer |
| **REST API** | Business operations |
| **Database** | Data storage |

> ✅ **Practical takeaway:** you don't have to rewrite a large microservice system for MCP. Add MCP adapters for the services you want AI to use.

---

## 14. What to Learn Next

A suggested learning path:

| # | Topic | Focus |
|---|---|---|
| 1 | **JSON-RPC 2.0** | Request, Response, Notification, ID, Error |
| 2 | **MCP lifecycle** | Initialize, capabilities, discovery, version differences |
| 3 | **Server development** | Tools, Resources, and Prompts in Python or TypeScript |
| 4 | **Client development** | Connecting, discovering tools, calling them, handling errors |
| 5 | **Streamable HTTP** | HTTP, SSE, authentication, scaling, networking |
| 6 | **AI agent integration** | Connecting MCP to an LLM, tool calling, orchestration, multi-step workflows |

### Official resources

- 📘 [MCP Specification](https://modelcontextprotocol.io/specification/)
- 🛠️ [Building an MCP Server](https://modelcontextprotocol.io/docs/develop/build-server)
- 🔌 [Building an MCP Client](https://modelcontextprotocol.io/docs/develop/build-client)
- 🐍 [Official Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- 🟦 [Official TypeScript SDK](https://github.com/modelcontextprotocol/typescript-sdk)

---

## 15. Hands-on Project

Reading the spec only gets you so far. To really understand MCP, build something:

### **AI Agent + MCP Server + PostgreSQL + Python**

- [ ] An MCP server connected to PostgreSQL
- [ ] Tools: `get_users`, `create_user`, `execute_query`
- [ ] An MCP client that discovers and calls the tools
- [ ] An LLM integration that picks the right tool by itself
- [ ] JSON-RPC request/response logging, error handling, and authentication

**The result:** a small but real MCP system where you can follow a user's message all the way to the SQL query that runs against the database.
