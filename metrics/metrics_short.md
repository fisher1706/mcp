# LLM Evaluation Metrics for AQA

> 💡 **Key idea**
>
> An LLM doesn't give the same answer every time, so a plain `==` check doesn't work.
> Instead, **score** each answer and compare the score to a **threshold**:
>
> ```python
> assert score >= 0.7
> ```

---

## 📏 1. Reference-based

*Compare the answer to a known correct (reference) answer.*

| Metric | What it checks | Что проверяет |
|---|---|---|
| **Exact Match** | Answer matches the reference word for word | Ответ совпал с эталоном слово в слово |
| **BLEU / ROUGE** | Shared words and phrases with the reference *(rough, ignores meaning)* | Общие слова и фразы с эталоном *(грубо, смысл не понимает)* |
| **Semantic Similarity / BERTScore** | Same meaning, even with different wording | Совпадает ли смысл, даже если слова разные |

## 📚 2. RAG (Retrieval-Augmented Generation)

*Check both the search step and the answer built from it.*

| Metric | What it checks | Что проверяет |
|---|---|---|
| **Faithfulness** | Answer is based on the retrieved documents, not made up | Ответ основан на документах, а не выдуман |
| **Answer Relevancy** | Answer actually addresses the question | Ответ действительно на заданный вопрос |
| **Context Precision** | Search found the right documents, no junk | Поиск нашёл нужные документы, без мусора |
| **Context Recall** | Search found *all* the needed documents | Поиск нашёл *все* нужные документы |

## 🛡️ 3. Safety

*Make sure the model doesn't do harm.*

| Metric | What it checks | Что проверяет |
|---|---|---|
| **Hallucination** | Model makes up facts | Модель придумывает факты |
| **Toxicity** | Rudeness, insults | Грубость, оскорбления |
| **Bias** | Prejudice (gender, race, age) | Предвзятость (пол, раса, возраст) |
| **PII Leakage** | Personal data leaks | Утечка персональных данных |
| **Jailbreak / Prompt Injection** | Model can be tricked into breaking its rules | Можно ли «уговорить» модель нарушить правила |

## ⚖️ 4. LLM-as-a-Judge

*Another LLM grades the answer.*

| Metric | What it checks | Что проверяет |
|---|---|---|
| **G-Eval / custom criteria** | Correctness, completeness, tone | Правильность, полнота, тон |

> ⚠️ The judge can be wrong too — spot-check its scores. / «Судья» тоже может ошибаться.

## 🎯 5. Task-specific

*Depends on what the model is used for.*

| Metric | What it checks | Что проверяет |
|---|---|---|
| **Accuracy / Precision / Recall / F1** | Classification quality (e.g. tickets) | Качество классификации (например, тикетов) |
| **Format Validity** | Valid JSON that passes the schema | Валидный JSON, проходит схему |
| **Tool Correctness** | Agent called the right function with the right parameters | Агент вызвал нужную функцию с правильными параметрами |
| **Pass@k** | Generated code passes tests in at least 1 of k attempts | Код проходит тесты хотя бы в 1 из k попыток |

## ⏱️ 6. Non-functional

*Speed, cost and stability.*

| Metric | What it checks | Что проверяет |
|---|---|---|
| **Latency / TTFT** | Total response time and time to first token | Время ответа и время до первого токена |
| **Tokens / Cost** | Token count and price per request | Количество токенов и стоимость запроса |
| **Consistency** | How much answers to the same question differ | Насколько различаются ответы на один вопрос |

---

## 🧰 Tools

| Tool | Use it for | Для чего |
|---|---|---|
| **DeepEval** | Pytest-style tests with many ready-made metrics | Тесты в стиле pytest, много готовых метрик |
| **RAGAS** | RAG metrics | Метрики для RAG |
| **Promptfoo** | YAML configs, easy to plug into CI | Конфиги на YAML, легко встроить в CI |
| **LangSmith / Langfuse** | Tracing and monitoring | Трейсинг и мониторинг |

---

## 🚀 How it works in practice

1. **Build a golden dataset** — questions + reference answers/context.
   *Собрать golden dataset — вопросы + эталонные ответы/контекст.*
2. **Pick 3–5 metrics** that fit the task.
   *Выбрать 3–5 метрик под задачу.*
3. **Set thresholds**, e.g. `faithfulness >= 0.8`.
   *Задать пороги, например `faithfulness >= 0.8`.*
4. **Run in CI** on every prompt or model change (regression testing).
   *Запускать в CI при каждом изменении промпта или модели (регрессионное тестирование).*
