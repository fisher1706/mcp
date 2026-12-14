# MCP at a Technical Level: Architecture, Protocol, Handshake, and Tool Execution

Let's explore MCP (Model Context Protocol) from an engineering
perspective: from establishing a connection to executing tools,
returning results, and handling errors.

The core idea is that **MCP is a standardized protocol for interaction
between AI applications and external systems.** It defines not only the
format for function calls but also connection lifecycle, capability
discovery, context sharing, and message exchange.

We'll use the following architecture as an example:

-   **AI Application** --- Host.
-   **MCP Client** --- the protocol client inside the Host.
-   **MCP Server** --- the server exposing tools.
-   **PostgreSQL** --- an external system accessed by the MCP Server.
-   **LLM** --- the model that decides which tools to call.

## 1. MCP Architecture

The responsibilities are divided as follows:

  Component           Responsibility
  ------------------- ---------------------------------------------
  Host                Manages the LLM, conversation, and clients
  Client              Maintains communication with the MCP Server
  Server              Exposes Tools, Resources, and Prompts
  LLM                 Selects tools and interprets results
  External API / DB   Performs actual operations on data

An important architectural feature: a single Host can contain multiple
MCP Clients, each connecting to a different MCP Server.

For example:

``` text
                 AI HOST
                    |
          +---------+---------+
          |         |         |
       Client 1  Client 2  Client 3
          |         |         |
        GitHub    PostgreSQL  Slack
        Server     Server    Server
          |         |         |
        GitHub      DB       Slack API
```

The MCP Client and MCP Server communicate through the protocol. However,
the LLM does not need to know how the internal APIs of these systems
work.

## 2. Transport and Message Format

MCP is based on JSON-RPC 2.0.

This means that messages follow a standardized structure.

There are three main types of messages:

### 1. Request

A request that requires a response.

``` json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list",
  "params": {}
}
```

### 2. Response

A response to a request.

``` json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "tools": []
  }
}
```

### 3. Notification

A notification that does not require a response.

``` json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

Pay attention to the `id` field. It allows requests and responses to be
correlated, including when multiple requests are executed concurrently.

For example:

``` text
Client -> Server: request id=1
Client -> Server: request id=2

Server -> Client: response id=2
Server -> Client: response id=1
```

Responses may arrive in a different order from the order in which
requests were sent.

### Transport options

MCP supports two primary standard transports:

-   **stdio** --- a local process is launched by the Host, and messages
    are exchanged through standard input/output streams.
-   **Streamable HTTP** --- a remote server accepts HTTP requests and
    supports streaming message delivery through SSE when needed.

The older HTTP+SSE transport existed in previous protocol versions. The
modern architecture uses Streamable HTTP.

## 3. Lifecycle: How a Connection Is Established

There is an important nuance here: MCP evolves, so it's necessary to
distinguish the older model from the current specification.

### Legacy model: Initialize handshake

In protocol versions before `2026-07-28`, the client and server first
negotiated connection parameters.

The sequence:

1.  **Client sends `initialize`.** The client sends the protocol
    version, client information, and capabilities.
2.  **Server responds.** The server returns its protocol version,
    information, and capabilities.
3.  **Client sends `notifications/initialized`.** The client signals
    that initialization is complete.

Example request:

``` json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-11-25",
    "capabilities": {
      "roots": {
        "listChanged": true
      }
    },
    "clientInfo": {
      "name": "my-ai-client",
      "version": "1.0.0"
    }
  }
}
```

The server responds, for example:

``` json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-11-25",
    "capabilities": {
      "tools": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "postgres-mcp",
      "version": "1.0.0"
    }
  }
}
```

After that, the client sends `notifications/initialized`.

### New model: Stateless protocol

In the `2026-07-28` specification, significant changes were introduced:

-   The mandatory `initialize` handshake was removed.
-   The requirement for protocol sessions was removed.
-   Each request carries protocol version and client capability
    information in `_meta`.
-   `server/discover` is provided for preliminary capability discovery.

For example:

``` json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "get_users",
    "arguments": {
      "limit": 10
    },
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

This makes it possible to deploy MCP servers behind a standard Load
Balancer without requiring protocol session state to be stored.

**Important:** this does not mean every application operation must be
stateless. The server can still store data and issue operation IDs; the
difference is that the state is no longer tied to an MCP protocol
session.

## 4. Discovery: How the Client Learns Which Tools Are Available

After establishing compatibility, the client needs to understand what
the server can do.

This is handled through:

``` text
tools/list
```

Example request in the legacy model:

``` json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list"
}
```

Server response:

``` json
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
            "name": {
              "type": "string"
            },
            "email": {
              "type": "string"
            }
          },
          "required": ["name", "email"]
        }
      }
    ]
  }
}
```

The server doesn't just provide function names. It provides a JSON
Schema describing the accepted arguments.

The client can use this schema to build tool definitions that are
subsequently passed to the LLM.

As a result, the model receives a description:

``` text
Tool: get_users

Description:
Get users from database

Arguments:
- limit: integer (required)
```

The model doesn't need to know how the function is implemented. It only
needs to understand its purpose and argument format.

## 5. Tool Calling: How a Tool Is Executed

This is the central part of MCP.

Suppose the user asks:

> Show me the 10 most recent users.

### Step 1. The LLM makes a decision

The Host passes the list of available tools to the model.

The model generates a structured tool call:

``` json
{
  "tool": "get_users",
  "arguments": {
    "limit": 10
  }
}
```

This is not yet an MCP request. It is an internal representation of a
tool call within the AI Host.

### Step 2. The MCP Client creates an RPC request

The client converts the tool call into JSON-RPC:

``` json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "tools/call",
  "params": {
    "name": "get_users",
    "arguments": {
      "limit": 10
    }
  }
}
```

In the newer version, `_meta` is also added to the request with the
necessary information.

### Step 3. The MCP Server receives the request

Inside the server, something like this happens:

``` python
async def handle_tool_call(name, arguments):

    if name == "get_users":
        limit = arguments["limit"]

        users = await database.fetch(
            "SELECT * FROM users ORDER BY created_at DESC LIMIT $1",
            limit
        )

        return users
```

This is a simplified illustration of the internal implementation, not
mandatory MCP SDK code.

### Step 4. The server returns the result

A simplified response:

``` json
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

An important distinction:

-   **JSON-RPC error** --- an error in the RPC call itself, such as an
    unknown method or malformed request.
-   **`isError: true` in a `tools/call` result** --- an
    application-level error during tool execution.

### Step 5. The result is returned to the LLM

The Host receives the response from the MCP Client and passes its
contents to the model.

The LLM interprets the data and generates a natural-language response:

> I found 10 recent users. The newest user is Alex.

The Host is responsible for connecting MCP to the model's reasoning
cycle.

## 6. Tools, Resources, and Prompts --- Three Different Mechanisms

This is one of the most important parts of MCP architecture.

### Tools

A mechanism for executing actions.

Examples:

-   `send_email`
-   `execute_sql`
-   `create_ticket`
-   `search_documents`

Tools are typically invoked by the model through the AI Host.

### Resources

A mechanism for providing context and data.

Examples:

-   `file:///project/config.json`
-   `postgres://database/schema`
-   `docs://api/reference`

Main methods:

-   `resources/list`
-   `resources/read`

### Prompts

Ready-made templates for interacting with the model.

Examples:

-   `analyze_logs`
-   `review_code`
-   `summarize_document`

Main methods:

-   `prompts/list`
-   `prompts/get`

For example, an MCP server for PostgreSQL might expose:

  Type       Capability
  ---------- --------------------------------
  Tool       Execute an SQL query
  Tool       Create a table
  Resource   Read the database schema
  Resource   Get table descriptions
  Prompt     Analyze the database structure

The conceptual difference:

-   **Tool** --- "Do something."
-   **Resource** --- "Give me some data."
-   **Prompt** --- "Use this interaction template."

MCP does not require the Host to automatically load all Resources into
the model's context. The Host decides how to use them.

## 7. Capabilities: Negotiating Supported Features

MCP supports a capabilities mechanism through which each side declares
its functionality.

For example, a server might declare:

``` json
{
  "capabilities": {
    "tools": {
      "listChanged": true
    },
    "resources": {
      "subscribe": true,
      "listChanged": true
    },
    "prompts": {
      "listChanged": true
    },
    "logging": {}
  }
}
```

This means the server supports the corresponding capabilities.

What do capabilities provide?

1.  The Client understands which mechanisms are available.
2.  The Server understands which client features are available to it.
3.  Both sides avoid trying to use unsupported capabilities.

For example, if the server supports `resources.subscribe`, the client
can subscribe to changes in specific resources.

When a resource changes, the server can notify the client so that it can
refresh its context.

In the newer stateless model, client capability information is passed in
`_meta`, while preliminary server capability discovery can be performed
through `server/discover`.

## 8. Asynchronous Execution, Progress, and Cancellation

Imagine that a tool performs a complex query that takes 30 seconds.

The client doesn't necessarily have to wait without receiving feedback.

MCP provides a mechanism called Progress Notifications.

A simplified notification example:

``` json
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

This means the operation is approximately halfway complete.

Another mechanism is Cancellation.

For example, the user cancels a request. The client can send:

``` json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 10,
    "reason": "User cancelled"
  }
}
```

The server should stop execution where possible.

In Streamable HTTP, closing the response stream can also serve as a
signal to cancel the corresponding request.

**Important:** cancelling a request does not automatically mean rolling
back changes that have already been made to the database. That is the
responsibility of the application logic.

## 9. Authentication and Security

An MCP server often has access to critical systems:

-   Databases.
-   GitHub.
-   CRM systems.
-   File systems.
-   Corporate APIs.

Therefore, security is essential.

### Authentication

For remote MCP servers, OAuth-oriented authorization is used.

A simplified architecture:

``` text
MCP Client
    |
    | Authorization request
    v
Authorization Server
    |
    | OAuth 2.0 / Access Token
    v
MCP Server
    |
    | Token validation and permissions
    v
External API / Database
```

It's important to understand that MCP itself is not an access-control
management system.

You need to implement the following separately:

-   **Authentication** --- who is the user?
-   **Authorization** --- what is the user allowed to do?
-   **Scopes** --- which resources are accessible?
-   **Audit logging** --- which operations were performed?
-   **Secrets management** --- where are keys and tokens stored?

### Main security threats

  -----------------------------------------------------------------------
  Threat                              Potential impact
  ----------------------------------- -----------------------------------
  Prompt Injection                    External content tricks the model
                                      into calling an unwanted tool

  Excessive Permissions               MCP Server has overly broad
                                      permissions

  Token Leakage                       OAuth tokens are exposed

  Tool Poisoning                      Malicious or misleading tool
                                      descriptions

  DNS Rebinding                       A malicious website gains access to
                                      a local server
  -----------------------------------------------------------------------

For Streamable HTTP, validating the `Origin` header, implementing proper
authentication, and protecting local servers from external network
access are especially important.

## 10. What MCP Looks Like in a Real Python Project

Let's move from theory to implementation.

Imagine we want to create an MCP Server that provides access to a user
service.

Install the package:

``` bash
pip install "mcp[cli]"
```

Create a file called `server.py`:

``` python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("User Service")


# Tool
@mcp.tool()
async def get_user(user_id: int) -> dict:
    """Get user by ID"""

    # A database query could go here
    return {
        "id": user_id,
        "name": "Alex",
        "email": "alex@example.com"
    }


# Tool
@mcp.tool()
async def create_user(
    name: str,
    email: str
) -> dict:
    """Create a new user"""

    return {
        "id": 101,
        "name": name,
        "email": email
    }


# Resource
@mcp.resource("users://schema")
async def users_schema() -> str:
    """Returns users database schema"""

    return """
    CREATE TABLE users (
        id SERIAL PRIMARY KEY,
        name TEXT,
        email TEXT
    );
    """


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

What happens when it starts?

1.  An MCP Server instance is created.
2.  Two Tools are registered.
3.  One Resource is registered.
4.  The SDK generates tool descriptions and input schemas.
5.  The stdio transport starts.
6.  An MCP Client can connect to the process and invoke the available
    methods.

The SDK handles much of the underlying work: JSON-RPC, method routing,
message handling, and result serialization.

## 11. How to Write an MCP Client

So far, we've created a server. Now let's look at a client that connects
to it.

Example using the Python MCP SDK:

``` python
import asyncio

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():

    server_params = StdioServerParameters(
        command="python",
        args=["server.py"]
    )

    async with stdio_client(server_params) as (read, write):

        async with ClientSession(read, write) as session:

            # Initialize for the legacy lifecycle,
            # if using a compatible SDK version
            await session.initialize()

            # Get the list of tools
            tools = await session.list_tools()

            for tool in tools.tools:
                print(tool.name, tool.description)

            # Call a tool
            result = await session.call_tool(
                "get_user",
                arguments={"user_id": 1}
            )

            print(result)


asyncio.run(main())
```

Here's what happens:

-   `stdio_client` launches the local MCP Server and establishes the
    transport.
-   `ClientSession` manages MCP communication.
-   `list_tools()` retrieves the available tool descriptions.
-   `call_tool()` invokes the requested tool.

**Note:** this example demonstrates the traditional lifecycle using
`initialize()`. The `2026-07-28` specification no longer uses the
handshake. When developing, make sure the SDK and server versions are
compatible.

## 12. How MCP Fits into an AI Agent Architecture

Now for the most interesting part: integrating MCP with an LLM.

Suppose we're building an AI Agent that needs to work with GitHub,
PostgreSQL, and Slack.

Architecture:

``` text
                 USER
                   |
                   v
              AI AGENT
                   |
                   v
                  LLM
                   |
          Tool Selection Logic
                   |
                   v
              MCP HOST
                   |
          +--------+--------+
          |        |        |
       MCP      MCP      MCP
      Client   Client   Client
          |        |        |
       GitHub  Postgres   Slack
       Server   Server   Server
          |        |        |
       GitHub     DB      Slack
        API
```

For example, the user says:

> Find the bug in the latest release, create a GitHub Issue, and notify
> the team in Slack.

The agent might execute the following workflow:

1.  Call a GitHub Tool to retrieve information about the release.
2.  Call a PostgreSQL Tool to search for relevant logs.
3.  Pass the retrieved information to the LLM.
4.  The LLM generates a problem description.
5.  Call a GitHub Tool to create an Issue.
6.  Call a Slack Tool to send a message.

This is how MCP becomes infrastructure for AI Agents.

However, there's an important distinction: MCP provides integration,
while planning the sequence of actions, making decisions, and managing
workflow state are typically responsibilities of the Agent Framework or
Host itself.

## 13. MCP vs. REST API: What Happens Under the Hood?

Let's look at the architectural difference using a single example.

Suppose you already have a REST API:

``` http
GET /api/users/123
```

You can build an MCP Server on top of it:

``` text
LLM
 |
 v
MCP Client
 |
 v
MCP Server
 |
 | HTTP GET /api/users/123
 v
REST API
 |
 v
Database
```

In other words, the MCP Server acts as an adapter between AI
infrastructure and existing services.

  Layer          Responsibility
  -------------- -------------------------------
  LLM            Decides what needs to be done
  Agent / Host   Orchestration
  MCP            Standardized interaction
  REST API       Business operations
  Database       Data storage

**Practical takeaway:** if you already have a large microservices
architecture, you don't need to rewrite it for MCP. You can simply
create MCP adapters for the services you want to expose to AI.

## 14. What to Learn Next

I'd recommend following this learning path:

1.  **JSON-RPC 2.0** --- understand Request, Response, Notification, ID,
    and Error.
2.  **MCP Lifecycle** --- Initialize, Capabilities, Discovery, and
    protocol version differences.
3.  **MCP Server Development** --- build Tools, Resources, and Prompts
    using Python or TypeScript.
4.  **MCP Client Development** --- connect servers, discover tools,
    execute calls, and handle errors.
5.  **Streamable HTTP** --- HTTP, SSE, authentication, scaling, and
    network communication.
6.  **AI Agent Integration** --- connect MCP to an LLM, implement tool
    calling, orchestration, and multi-step workflows.

### Official technical resources

-   [MCP Specification](https://modelcontextprotocol.io/specification/)
-   [Building an MCP
    Server](https://modelcontextprotocol.io/docs/develop/build-server)
-   [Building an MCP
    Client](https://modelcontextprotocol.io/docs/develop/build-client)
-   [Official Python
    SDK](https://github.com/modelcontextprotocol/python-sdk)
-   [Official TypeScript
    SDK](https://github.com/modelcontextprotocol/typescript-sdk)

## 15. Recommended Hands-on Project

To truly understand MCP, it's better not to limit yourself to reading
the specification.

Build a complete learning project:

**AI Agent + MCP Server + PostgreSQL + Python.**

Implement:

1.  An MCP Server connected to PostgreSQL.
2.  Several tools: `get_users`, `create_user`, `execute_query`.
3.  An MCP Client that discovers and invokes tools.
4.  An LLM integration that independently selects the appropriate tool.
5.  JSON-RPC request/response logging, error handling, and
    authentication.

The result will be a small but real MCP architecture where you can trace
the entire journey from a user message to an SQL query executed against
the database.
