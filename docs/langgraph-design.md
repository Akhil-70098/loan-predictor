# LangGraph implementation and extension ideas

The working application helper now uses a compiled **LangGraph StateGraph** in `loanapprover/agent_graph.py`. Qwen is still the actual language model. LangGraph controls the model/tool/validation cycle; it does not replace inference with rules.

```mermaid
flowchart LR
    Start --> Model
    Model -->|requests tools| Tools
    Tools -->|observations or argument error| Model
    Model -->|answer| Validate
    Validate -->|missing evidence or first format error| Model
    Validate -->|valid model-written report| Finish
```

## Code mapping

| File | Responsibility |
| --- | --- |
| `loanapprover/agent_graph.py` | Typed state, model node, scoped tool execution, validation node, conditional routing, cached graph compilation. |
| `loanapprover/agent.py` | Local Ollama client, tool implementations, question-relevant evidence requirements, final-output checks, execution budgets. |
| `loanapprover/agent_views.py` | Browser-owned application selection, helper form, SQLite report persistence, and reopening reports. |
| `scripts/check_agent_scenarios.py` | Reproducible real-model checks on fictional unsaved profiles. |
| `loanapprover/test_agent.py` | Model-protocol, authorization, persistence, node routing, and failure tests with simulated responses. |

State includes messages, tool observations, the executed tool trace, current model response, structured-output mode, model-call count, start time, and graph-node history. Each invocation receives its own engine and client. Graph compilation is reused, but request state is not shared.

The model sees all permitted tools and chooses which to call. Server validation ensures relevant evidence exists before accepting an answer. A known tool request with unexpected arguments is rejected without executing the batch; the model can correct its own request. Unknown tools, repeated completed tools, budget exhaustion, or an invalid final report fail the run. No rules-based replacement answer is saved.

Completed reports include `orchestrator=langgraph`, `graph_steps`, `model_calls`, and `tool_calls` for debugging. User-facing pages show plain-language explanations and check labels. Intermediate graph state is not checkpointed, and external LangSmith tracing is explicitly disabled. Before enabling durable checkpoints, move the live engine/client handles into runtime context and persist only serializable messages, observations, and identifiers. Every resumed thread must be checked against the authenticated or browser owner.

## Efficiency measures already included

- Reuse the compiled graph across requests while isolating state.
- Reuse the locally loaded model with Ollama's keep-alive setting.
- Allow multiple independent read tools in one model response, reducing round trips.
- Calculate combined income and full amount inside a tool rather than asking the LLM to do arithmetic.
- Send only relevant application facts; omit contacts and demographic fields.
- Cap model turns, tool calls, context size, output length, and total runtime.
- Reopen saved reports from SQLite without another inference request.

LangGraph itself does not make a model faster or more accurate. These controls reduce avoidable calls and make failures visible. A larger model can improve reliability while increasing memory use and latency; the scenario report records observed behaviour.

## Useful next features for this project

| Feature | Example request | Suggested implementation |
| --- | --- | --- |
| Document-completeness assistant | “Which items are missing from my submission?” | LangGraph reads an authorized document list, checks a configured checklist, and writes a missing-items summary. It should flag uncertainty rather than decide authenticity. |
| Guidance Q&A with sources | “Where does the repayment-term guidance come from?” | LangChain document loading/retrieval over curated, versioned project or lender guidance. Return source passages and dates with the answer. |
| Review-and-confirm corrections | “Change the amount to 150,000 and show the updated profile.” | A LangGraph interruption pauses after a proposed change. Resume only after the user approves the exact update; retain the old application. Requires an authorized checkpointer. |
| Bounded scenario comparison | “Compare these three loan amounts.” | A tool runs the existing classifier for at most three user-chosen alternatives. The model summarizes differences without inventing bank approvals or changing demographic inputs. |
| Reviewer preparation | “Summarize what still needs checking.” | Separate nodes retrieve an authorized application, collect factual gaps, and generate a draft for human review. The graph does not issue the lending decision. |
| Follow-up conversation | “Explain the second item in my checklist.” | Persist conversation context in SQLite under an owner-checked thread ID, retrieve only recent relevant turns, and reuse the saved report. |

Start with document completeness or guidance Q&A. Both extend the existing helper with useful evidence tools. Human approval flows and conversation memory can follow after ownership and storage behaviour are designed and tested.

## Run the checks

```sh
python manage.py test
python scripts/check_agent_scenarios.py
```

The second command needs a running local Ollama service and downloaded model. It uses fictional, unsaved objects and does not insert or modify loan applications. Its wording checks are smoke checks, not a complete semantic evaluator or lending benchmark.

References: [LangGraph quickstart](https://docs.langchain.com/oss/python/langgraph/quickstart), [persistence and thread identifiers](https://docs.langchain.com/oss/python/langgraph/persistence).


## Current verified run

The default is `qwen3:4b-instruct`. The automated suite passed **38 tests** and the live runner passed **9/9 scenarios**, including an expected error when the model is unavailable. The generated scenario report is [agent-scenarios.json](agent-scenarios.json). Typical successful scenario runtimes in that run were approximately 2.4–4.2 seconds on the development Mac; hardware and model load state affect timing.
