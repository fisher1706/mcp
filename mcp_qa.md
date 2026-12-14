# QA Automation: Python, AI, and MCP Testing

## Contents

1. [About me](#1-about-me)
2. [Python and pytest API framework](#2-python-and-pytest-api-framework)
3. [Testing AI applications with DeepEval](#3-testing-ai-applications-with-deepeval)
4. [Using AI to review requirements and write test cases](#4-using-ai-to-review-requirements-and-write-test-cases)
5. [Working with Claude agents](#5-working-with-claude-agents)
6. [AI tools and MCP testing](#6-ai-tools-and-mcp-testing)
7. [CI/CD and teamwork](#7-cicd-and-teamwork)

---

## 1. About me

- I’m a QA Automation Engineer with eight years of experience in software testing.
- I’ve used Python and pytest for seven years to test backend services and REST APIs.
- I write test plans, build test frameworks, and check how services work together.

---

## 2. Python and pytest API framework

### Main idea

- I keep the tests separate from the code that sends API requests.
- This makes each test easy to read: it shows what I do and what I expect to happen.
- I use pytest fixtures to prepare test data and clean it up after each test.

### Project structure

```text
api-test-framework/
├── clients/
│   └── ticket_client.py       # Sends API requests
├── config/
│   └── settings.py            # Stores the API URL and timeout settings
├── test_data/
│   └── ticket_cases.json      # Test inputs and expected results
├── tests/
│   ├── conftest.py            # Shared setup and cleanup
│   ├── api/
│   │   └── test_tickets.py    # Tests one API
│   └── integration/
│       └── test_workflow.py   # Tests how services work together
├── reports/                   # Test results
├── pyproject.toml             # Python packages and pytest settings
└── .gitlab-ci.yml             # Runs the tests in GitLab
```

### Example: ticket test

1. A fixture creates a ticket and gives its ID to the test.
2. The test reads the ticket through the API and checks its details.
3. The fixture then deletes the ticket.

I can run the same test on my computer or in a GitLab pipeline.

---

## 3. Testing AI applications with DeepEval

I built a Python framework with DeepEval to check the quality of AI answers.

### Main parts

| Part | What it does |
|------|--------------|
| **Golden dataset** | I keep a set of questions with known, expected answers. I add source text when it is needed to check an answer. |
| **Test runner** | Pytest sends each question to the AI application and collects its answer. |
| **G-Eval metric** | I define the facts a correct answer must include. G-Eval uses my rules to compare the actual answer with the expected answer. The words can be different, but the facts must match. G-Eval gives a score and explains why. The test passes if the score meets the minimum I set. |

### Project structure

```text
ai-eval-tests/
├── datasets/
│   └── golden_cases.json      # Questions, expected answers, and source text
├── clients/
│   └── ai_client.py           # Sends questions and gets answers
├── metrics/
│   └── answer_quality.py      # Scoring rules and minimum score
├── tests/
│   └── test_answers.py        # Runs each case and checks the score
├── reports/                   # Answers, scores, and reasons
└── .gitlab-ci.yml             # Runs the tests in GitLab
```

### After a prompt or model change

- I run the same questions again.
- If a score drops, I read the answer and the reason for the score to understand what changed.

---

## 4. Using AI to review requirements and write test cases

| Step | What I do |
|------|-----------|
| **1. Understand the requirements** | I give Claude the requirements and API documentation. I ask it to explain what the system should do and point out unclear rules. I take open questions to the team. |
| **2. Plan what to test** | I use Claude to list normal actions, wrong inputs, missing data, and permission errors. I compare the list with our existing tests to see what is missing. |
| **3. Write test cases** | Each case has a title, test data, steps, and an expected result. I make sure the result is easy to check. “The ticket status is `Open`” is clearer than “The feature works.” |
| **4. Keep tests up to date** | I link each test to a requirement, remove repeated cases, and choose which tests to automate. When a rule changes, I use Claude to find tests that may need an update. I review the changes myself. |

---

## 5. Working with Claude agents

I use **three Claude agents** to help me write automated tests. Each agent has one job.

### The agents

| Agent | Job |
|-------|-----|
| **1. Research agent** | Reads the requirements, API documentation, and existing tests. It writes a test plan and lists any open questions. |
| **2. Coding agent** | Turns the plan into pytest tests. It follows the project rules and uses the fixtures we already have. |
| **3. Review agent** | Checks the tests against the requirements. It looks for missing checks, wrong expected results, and tests that could pass even if the feature is broken. |

### Workflow

```text
Research agent  →  Coding agent  →  Review agent
                        ↑                │
                        └── review notes ┘
```

- If a test needs changes, I send the review notes back to the coding agent.
- I run the tests and review the final code myself.

### Project structure

```text
.claude/
├── CLAUDE.md                  # Project rules and test commands
└── agents/
    ├── test-researcher.md     # Reads the docs and plans the tests
    ├── test-writer.md         # Writes the test code
    └── test-reviewer.md       # Checks the test code
```

---

## 6. AI tools and MCP testing

For an MCP gateway, I would check more than the final answer. I would also check:

- **which tool the AI calls**
- **what data it sends**
- **what the tool actually does**

### What I would check

| Check | Expected behavior |
|-------|-------------------|
| **Find the right tools** | A user with read-only access should see the tool for reading tickets, but not the tool for changing them. |
| **Call the right tool** | If a user asks for the status of ticket `125`, the AI should call the read tool with ID `125`. It should not change the ticket. |
| **Ask for missing details** | If it is not clear which ticket the user means, the AI should ask for the ticket number instead of guessing. |
| **Check permissions** | I would send an update request from a read-only account. I would check both that the gateway blocks the request and that the ticket stays unchanged. |
| **Report the result** | If the tool returns `Open`, the AI should say the ticket is open. It should not add details the tool did not return. |
| **Explain errors clearly** | “Ticket not found” and “Could not check the ticket” mean different things. If the tool times out, the AI should not tell the user the ticket does not exist. |

### Automation

I would automate these checks with Python and pytest, run them for each supported AI client, and add them to the CI/CD pipeline.

---

## 7. CI/CD and teamwork

- I run automated tests in Jenkins and GitLab pipelines.
- I also work with cloud platforms.
- I plan my tasks and review tests with other engineers.
- When time is short, I test the highest risks first.
- I tell the team what passed, what failed, and what still needs testing.
