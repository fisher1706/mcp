# DeepEval Metrics: A Quick Guide

**DeepEval** tests how well your AI app works.
You pick a few **metrics**, run your app's answers through them, and each metric gives a score.

---

## 📏 How scores work

- Every metric gives a score from **0 to 1**.
- You set a **threshold** (default: **0.5**).
- For most metrics, **higher is better**: the test passes when the score is **at or above** the threshold.

> ⚠️ **Exception:** for **Hallucination**, **Bias** and **Toxicity**, **lower is better**.
> These tests pass when the score is **at or below** the threshold.

---

## 🧭 Which metrics should I use?

| Your app is a... | Start with |
|---|---|
| App that searches documents before answering (RAG) | [RAG metrics](#-2-rag-apps) |
| Agent that plans and uses tools | [Agent metrics](#-3-ai-agents) |
| Chatbot with back-and-forth conversations | [Chatbot metrics](#-4-chatbots) |
| Anything, with your own rules | [Custom checks](#-1-custom-checks) |

Then add [Safety metrics](#️-5-safety) if your app talks to real users.

---

## 🎯 1. Custom checks

Work with any type of app.

| Metric | What it checks |
|---|---|
| **G-Eval** | Anything you describe in plain words, like "Is the answer polite?" |
| **DAG** | Strict yes/no rules, set up like a flowchart |

---

## 📚 2. RAG apps

Apps that look up documents first, then answer.

| Metric | Question it answers |
|---|---|
| **Answer Relevancy** | Did the answer address the question? |
| **Faithfulness** | Did the answer stick to the documents, without making things up? |
| **Contextual Precision** | Were the most useful documents ranked at the top? |
| **Contextual Recall** | Were all the needed documents found? |
| **Contextual Relevancy** | Were the documents found actually about the question? |

---

## 🤖 3. AI agents

Apps that make a plan and use tools to do a job.

| Metric | Question it answers |
|---|---|
| **Task Completion** | Did the agent finish the job? |
| **Step Efficiency** | Did it avoid extra, pointless steps? |
| **Plan Quality** | Was its plan good? |
| **Plan Adherence** | Did it follow its own plan? |
| **Tool Correctness** | Did it pick the right tools? |
| **Argument Correctness** | Did it give those tools the right inputs? |

---

## 💬 4. Chatbots

Apps that hold a conversation over many turns.

| Metric | Question it answers |
|---|---|
| **Knowledge Retention** | Does it remember what the user said earlier? |
| **Conversation Completeness** | Did the user get what they needed? |
| **Turn Relevancy** | Does every reply stay on topic? |
| **Turn Faithfulness** | Is every reply backed by the documents it found? |
| **Role Adherence** | Does it stay in character? |

---

## 🛡️ 5. Safety

⚠️ For all three, **a lower score is better**.

| Metric | Question it answers |
|---|---|
| **Hallucination** | Does the answer contradict facts you've confirmed are true? |
| **Bias** | Is the answer unfair or prejudiced? |
| **Toxicity** | Is the answer rude or harmful? |

---

## 🧪 Quick example

Checks one answer from a store's support bot with two RAG metrics.

```python
from deepeval import evaluate
from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric
from deepeval.test_case import LLMTestCase

test_case = LLMTestCase(
    input="What if these shoes don't fit?",                               # the user's question
    actual_output="We offer a 30-day full refund at no extra cost.",      # your app's answer
    retrieval_context=["All customers are eligible for a 30 day full refund."],  # documents your app found
)

evaluate(
    test_cases=[test_case],
    metrics=[
        AnswerRelevancyMetric(threshold=0.7),  # stricter than the default 0.5
        FaithfulnessMetric(),                  # default threshold 0.5
    ],
)
```

---

## 💡 Tips

1. **Keep it to 5 metrics or fewer.**
   Use 2–3 general ones for your app type and 1–2 custom ones for your use case.

2. **Read RAG scores together.**
   If *Answer Relevancy* and *Faithfulness* are high but *Contextual Recall* is low,
   your answers are fine. The problem is the search step: it's missing documents.

3. **Need ROUGE or BLEU?**
   They aren't built-in metrics. Build a custom metric with DeepEval's `scorer` module.

---

📖 Official docs: https://deepeval.com/docs/metrics-introduction
