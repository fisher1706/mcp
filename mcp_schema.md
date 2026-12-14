# How an MCP Agent Talks to an MCP Server

This page walks through four call sequences between an AI agent and an MCP server, using simple "orders" examples.

**Contents**

1. [Full sequence: from startup to the final answer](#1-full-sequence-from-startup-to-the-final-answer)
2. [Dependent calls: the second call needs the first result](#2-dependent-calls-the-second-call-needs-the-first-result)
3. [Independent calls: sent at the same time](#3-independent-calls-sent-at-the-same-time)
4. [When things go wrong: denial, error, timeout](#4-when-things-go-wrong-denial-error-timeout)

---

## Who is involved

| Participant           | What it is                                                                                   |
|-----------------------|----------------------------------------------------------------------------------------------|
| **User**              | The person asking the question.                                                              |
| **MCP host**          | The agent application. It contains the **LLM** (decides what to do) and the **MCP client** (sends the requests). |
| **MCP server**        | Exposes tools such as `count_orders`. Checks access and does the real work.                  |
| **External API / DB** | Where the data actually lives.                                                               |

**How to read the diagrams**

- Solid arrow `→` = a request. Dashed arrow `⇢` = a response.
- Yellow notes = something that happens *inside* one participant, with no message sent.
- Read from top to bottom.

---

## 1. Full sequence: from startup to the final answer

**Example:** the user asks *"How many orders were placed yesterday?"*
The server provides a `count_orders` tool.

```mermaid
sequenceDiagram
    actor U as User
    participant H as MCP host<br/>(agent + LLM)
    participant S as Orders MCP server
    participant D as External API / DB

    rect rgba(128, 128, 128, 0.1)
    Note over U,D: Phase 1 — Set up the session (once)
    U->>H: Start host
    H->>S: initialize
    S-->>H: Protocol version + capabilities
    H-)S: notifications/initialized
    H->>S: tools/list
    S-->>H: Tool catalog (names + input schemas)
    end

    rect rgba(128, 128, 128, 0.1)
    Note over U,D: Phase 2 — Choose the tool
    U->>H: "How many orders were placed yesterday?"
    Note over H: LLM proposes count_orders(date)<br/>Agent checks the call is allowed
    end

    rect rgba(128, 128, 128, 0.1)
    Note over U,D: Phase 3 — Run the tool and answer
    H->>S: tools/call count_orders(date)
    Note over S: Check access and date
    S->>D: Count orders for that day
    D-->>S: 1,423
    S-->>H: Result: 1,423
    Note over H: Pass the result back to the LLM
    H-->>U: "1,423 orders were placed yesterday."
    end
```

**What happens in each phase**

1. **Set up the session.**
   - `initialize` — client and server agree on a protocol version and share capabilities.
   - `notifications/initialized` — the client confirms it is ready (no reply expected).
   - `tools/list` — the client gets the tool catalog. The catalog *describes* tools; it contains **no order data**.
   - The host normally reuses this session and catalog for later questions.

2. **Choose the tool.**
   - The LLM only **proposes** the call. It does not run it.
   - The host gives the LLM the current date and time zone, so "yesterday" becomes a real date.
   - The agent checks the call is allowed before anything is sent.

3. **Run the tool and answer.**
   - The MCP client sends `tools/call`.
   - The server checks access **on its own**, queries the database, and returns the count.
   - The LLM turns the count into a user-friendly answer.

---

## 2. Dependent calls: the second call needs the first result

**Example:** *"Which store had the most orders yesterday, and who manages it?"*
The session is already open. The second call needs a `store_id` the user never gave.

```mermaid
sequenceDiagram
    actor U as User
    participant H as MCP host<br/>(agent + LLM)
    participant S as MCP server
    participant D as External API / DB

    U->>H: "Which store had the most orders yesterday,<br/>and who manages it?"

    H->>S: tools/call top_store_by_orders
    S->>D: Find top store
    D-->>S: Central, id = 42
    S-->>H: Central, store_id = 42

    Note over H: LLM now knows store_id = 42<br/>and asks for its manager

    H->>S: tools/call get_manager(42)
    S->>D: Manager of store 42?
    D-->>S: Anna Petrova
    S-->>H: Anna Petrova

    H-->>U: "Central had the most orders.<br/>Its manager is Anna Petrova."
```

> **Why the order matters:** the `42` in `get_manager(42)` comes from the first result.
> The host cannot make the second call until the first one returns.

---

## 3. Independent calls: sent at the same time

**Example:** *"How many orders did stores 42 and 57 receive yesterday?"*
Both store IDs are already known, so the host sends both requests without waiting.

```mermaid
sequenceDiagram
    actor U as User
    participant H as MCP host<br/>(agent + LLM)
    participant S as MCP server
    participant D as External API / DB

    U->>H: "Yesterday's order counts for stores 42 and 57?"

    H-)S: tools/call id=10 — count_orders(store 42)
    S-)D: Count for store 42?
    H-)S: tools/call id=11 — count_orders(store 57)
    S-)D: Count for store 57?

    Note over S,D: Answers can arrive in any order

    D--)S: Store 57: 98 orders
    S--)H: id=11 → 98
    D--)S: Store 42: 120 orders
    S--)H: id=10 → 120

    Note over H: Match each response to its request by id

    H-->>U: "Store 42: 120 orders. Store 57: 98 orders."
```

> **Note:** `id=10` and `id=11` are **JSON-RPC request IDs**, not store IDs.
> Store 57's answer arrives first, but because every response carries its request ID,
> the client still knows which count belongs to which store.

---

## 4. When things go wrong: denial, error, timeout

These are **three separate scenarios**, not steps of one flow.
For each one, ask two questions:

| Scenario               | Was `tools/call` sent? | Did a response arrive? | What it means                                     |
|------------------------|:----------------------:|:----------------------:|---------------------------------------------------|
| **A. User declines**   | ❌ No                  | —                      | Nothing happened. The action was never started.   |
| **B. Tool error**      | ✅ Yes                 | ✅ Yes (`isError: true`) | The server tried and reported a problem.         |
| **C. Timeout**         | ✅ Yes                 | ❌ No                  | **Unknown.** The action may or may not have happened. |

### A. The user declines before the tool is called

```mermaid
sequenceDiagram
    actor U as User
    participant H as MCP host<br/>(agent + LLM)
    participant S as MCP server
    participant D as External API / DB

    H->>U: "Send the report?"
    U-->>H: "No"
    Note over H: No tools/call is sent
    H-->>U: "Report not sent."
```

### B. The server returns a tool error

```mermaid
sequenceDiagram
    actor U as User
    participant H as MCP host<br/>(agent + LLM)
    participant S as MCP server
    participant D as External API / DB

    H->>S: tools/call get_report
    S->>D: Retrieve report
    D-->>S: Access denied
    S-->>H: result with isError = true
    H-->>U: "Cannot retrieve the report: access denied."
```

### C. The call is sent, but the host times out

```mermaid
sequenceDiagram
    actor U as User
    participant H as MCP host<br/>(agent + LLM)
    participant S as MCP server
    participant D as External API / DB

    H->>S: tools/call send_report
    S->>D: Send report
    Note over H: Timed out waiting for a response
    H-->>U: "I could not confirm that the report was sent."
```

> ⚠️ **A timeout is not a failure.** The report may already have been sent.
> Check its status before retrying, otherwise you may send it twice.
