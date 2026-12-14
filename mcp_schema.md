# How an MCP Agent Talks to an MCP Server

This page walks through four call sequences between an AI agent and an MCP server, using simple "orders" examples.

**Contents**

1. [Full sequence: from startup to the final answer](#1-full-sequence-from-startup-to-the-final-answer)
2. [Dependent calls: the second call needs the first result](#2-dependent-calls-the-second-call-needs-the-first-result)
3. [Independent calls: sent at the same time](#3-independent-calls-sent-at-the-same-time)
4. [When things go wrong: denial, error, timeout](#4-when-things-go-wrong-denial-error-timeout)

---

## Who is involved

| Participant           | Color      | What it is                                                                                   |
|-----------------------|------------|----------------------------------------------------------------------------------------------|
| **User**              | 🟪 Purple  | The person asking the question.                                                              |
| **MCP host**          | 🟦 Blue    | The agent application. It contains the **LLM** (decides what to do) and the **MCP client** (sends the requests). |
| **MCP server**        | 🟩 Green   | Exposes tools such as `count_orders`. Checks access and does the real work.                  |
| **External API / DB** | 🟧 Orange  | Where the data actually lives.                                                               |

**How to read the diagrams**

- Solid arrow `→` = a request. Dashed arrow `⇢` = a response.
- Yellow notes = something that happens *inside* one participant, with no message sent.
- Each participant sits in its own colored column (see the table above).
- Colored bands group steps into phases. Red = an error, amber = an unknown outcome.
- Read from top to bottom.

---

## 1. Full sequence: from startup to the final answer

**Example:** the user asks *"How many orders were placed yesterday?"*
The server provides a `count_orders` tool.

```mermaid
%%{init: {'themeCSS': 'rect.rect { stroke: #555; stroke-width: 2px; }'}}%%
sequenceDiagram
    box rgba(156, 39, 176, 0.35)
    actor U as User
    end
    box rgba(33, 150, 243, 0.35)
    participant H as MCP host<br/>(agent + LLM)
    end
    box rgba(76, 175, 80, 0.35)
    participant S as Orders MCP server
    end
    box rgba(255, 152, 0, 0.35)
    participant D as External API / DB
    end

    rect rgba(63, 81, 181, 0.30)
    Note over U,D: Phase 1 — Set up the session (once)
    U->>H: Start host
    H->>S: initialize
    S-->>H: Protocol version + capabilities
    H-)S: notifications/initialized
    H->>S: tools/list
    S-->>H: Tool catalog (names + input schemas)
    end

    rect rgba(255, 193, 7, 0.40)
    Note over U,D: Phase 2 — Choose the tool
    U->>H: "How many orders were placed yesterday?"
    Note over H: LLM proposes count_orders(date)<br/>Agent checks the call is allowed
    end

    rect rgba(0, 150, 136, 0.30)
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

1. **Set up the session** (indigo band).
   - `initialize` — client and server agree on a protocol version and share capabilities.
   - `notifications/initialized` — the client confirms it is ready (no reply expected).
   - `tools/list` — the client gets the tool catalog. The catalog *describes* tools; it contains **no order data**.
   - The host normally reuses this session and catalog for later questions.

2. **Choose the tool** (yellow band).
   - The LLM only **proposes** the call. It does not run it.
   - The host gives the LLM the current date and time zone, so "yesterday" becomes a real date.
   - The agent checks the call is allowed before anything is sent.

3. **Run the tool and answer** (teal band).
   - The MCP client sends `tools/call`.
   - The server checks access **on its own**, queries the database, and returns the count.
   - The LLM turns the count into a user-friendly answer.

---

## 2. Dependent calls: the second call needs the first result

**Example:** *"Which store had the most orders yesterday, and who manages it?"*
The session is already open. The second call needs a `store_id` the user never gave.

```mermaid
%%{init: {'themeCSS': 'rect.rect { stroke: #555; stroke-width: 2px; }'}}%%
sequenceDiagram
    box rgba(156, 39, 176, 0.35)
    actor U as User
    end
    box rgba(33, 150, 243, 0.35)
    participant H as MCP host<br/>(agent + LLM)
    end
    box rgba(76, 175, 80, 0.35)
    participant S as MCP server
    end
    box rgba(255, 152, 0, 0.35)
    participant D as External API / DB
    end

    U->>H: "Which store had the most orders yesterday,<br/>and who manages it?"

    rect rgba(48, 63, 159, 0.60)
    Note over H,D: Call 1 — find the top store
    H->>S: tools/call top_store_by_orders
    S->>D: Find top store
    D-->>S: Central, id = 42
    S-->>H: Central, store_id = 42
    end

    Note over H: LLM now knows store_id = 42<br/>and asks for its manager

    rect rgba(233, 30, 99, 0.50)
    Note over H,D: Call 2 — uses store_id from call 1
    H->>S: tools/call get_manager(42)
    S->>D: Manager of store 42?
    D-->>S: Anna Petrova
    S-->>H: Anna Petrova
    end

    H-->>U: "Central had the most orders.<br/>Its manager is Anna Petrova."
```

> **Why the order matters:** the `42` in `get_manager(42)` comes from the first result.
> The host cannot make the second call until the first one returns.

---

## 3. Independent calls: sent at the same time

**Example:** *"How many orders did stores 42 and 57 receive yesterday?"*
Both store IDs are already known, so the host sends both requests without waiting.

```mermaid
%%{init: {'themeCSS': 'rect.rect { stroke: #555; stroke-width: 2px; }'}}%%
sequenceDiagram
    box rgba(156, 39, 176, 0.35)
    actor U as User
    end
    box rgba(33, 150, 243, 0.35)
    participant H as MCP host<br/>(agent + LLM)
    end
    box rgba(76, 175, 80, 0.35)
    participant S as MCP server
    end
    box rgba(255, 152, 0, 0.35)
    participant D as External API / DB
    end

    U->>H: "Yesterday's order counts for stores 42 and 57?"

    rect rgba(63, 81, 181, 0.30)
    Note over H,D: Both requests sent without waiting
    H-)S: tools/call id=10 — count_orders(store 42)
    S-)D: Count for store 42?
    H-)S: tools/call id=11 — count_orders(store 57)
    S-)D: Count for store 57?
    end

    rect rgba(0, 150, 136, 0.30)
    Note over H,D: Answers can arrive in any order
    D--)S: Store 57: 98 orders
    S--)H: id=11 → 98
    D--)S: Store 42: 120 orders
    S--)H: id=10 → 120
    end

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

| Scenario                  | Was `tools/call` sent? | Did a response arrive? | What it means                                     |
|---------------------------|:----------------------:|:----------------------:|---------------------------------------------------|
| ⬜ **A. User declines**   | ❌ No                  | —                      | Nothing happened. The action was never started.   |
| 🟥 **B. Tool error**      | ✅ Yes                 | ✅ Yes (`isError: true`) | The server tried and reported a problem.         |
| 🟨 **C. Timeout**         | ✅ Yes                 | ❌ No                  | **Unknown.** The action may or may not have happened. |

### A. The user declines before the tool is called

```mermaid
%%{init: {'themeCSS': 'rect.rect { stroke: #555; stroke-width: 2px; }'}}%%
sequenceDiagram
    box rgba(156, 39, 176, 0.35)
    actor U as User
    end
    box rgba(33, 150, 243, 0.35)
    participant H as MCP host<br/>(agent + LLM)
    end
    box rgba(76, 175, 80, 0.35)
    participant S as MCP server
    end
    box rgba(255, 152, 0, 0.35)
    participant D as External API / DB
    end

    rect rgba(158, 158, 158, 0.40)
    H->>U: "Send the report?"
    U-->>H: "No"
    Note over H: No tools/call is sent
    H-->>U: "Report not sent."
    end
```

### B. The server returns a tool error

```mermaid
%%{init: {'themeCSS': 'rect.rect { stroke: #555; stroke-width: 2px; }'}}%%
sequenceDiagram
    box rgba(156, 39, 176, 0.35)
    actor U as User
    end
    box rgba(33, 150, 243, 0.35)
    participant H as MCP host<br/>(agent + LLM)
    end
    box rgba(76, 175, 80, 0.35)
    participant S as MCP server
    end
    box rgba(255, 152, 0, 0.35)
    participant D as External API / DB
    end

    H->>S: tools/call get_report
    S->>D: Retrieve report
    rect rgba(244, 67, 54, 0.40)
    D-->>S: Access denied
    S-->>H: result with isError = true
    H-->>U: "Cannot retrieve the report: access denied."
    end
```

### C. The call is sent, but the host times out

```mermaid
%%{init: {'themeCSS': 'rect.rect { stroke: #555; stroke-width: 2px; }'}}%%
sequenceDiagram
    box rgba(156, 39, 176, 0.35)
    actor U as User
    end
    box rgba(33, 150, 243, 0.35)
    participant H as MCP host<br/>(agent + LLM)
    end
    box rgba(76, 175, 80, 0.35)
    participant S as MCP server
    end
    box rgba(255, 152, 0, 0.35)
    participant D as External API / DB
    end

    H->>S: tools/call send_report
    S->>D: Send report
    rect rgba(255, 193, 7, 0.45)
    Note over H: Timed out waiting for a response
    H-->>U: "I could not confirm that the report was sent."
    end
```

> ⚠️ **A timeout is not a failure.** The report may already have been sent.
> Check its status before retrying, otherwise you may send it twice.
