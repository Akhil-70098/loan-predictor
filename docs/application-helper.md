# Model-driven application assistant

The Helper is a real local LLM agent. **Qwen3 chooses tools, reads their results, and generates the final summary and checklist.** There is no rule-based fallback. If the model cannot finish, the site shows an error and does not save a substitute report.

The agent helps with the selected saved application. The original trained classifier still supplies the saved academic loan prediction; the LLM explains that result and answers application questions. It does not replace a lender’s decision.

## Start from a fresh GitHub clone

The normal Django app setup remains in the root README. To enable Helper, install [Ollama](https://ollama.com/download) from its official source, then run these commands from the project folder.

Terminal 1 — start local inference:

```sh
sh scripts/local_ai.sh serve
```

Terminal 2 — download the model once:

```sh
sh scripts/local_ai.sh pull
```

The default model is `qwen3:4b-instruct` (approximately 2.5 GB). The download requires an internet connection; subsequent inference runs locally. The script stores model weights under the ignored `.local/models/` folder and starts the service on `127.0.0.1:11434` with Ollama cloud features disabled. If another Ollama service already owns that port, stop it first or use your normal local installation with this model already downloaded.

Terminal 2 — start the website:

```sh
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/helper/. Submit a fictional application first if this browser has no saved records. Select the application and goal, optionally ask a question, then select **Prepare my guide**. Reports are saved in SQLite and appear under **Recent guides**.

On the development Mac, the official standalone Ollama binary is already in `.local/ollama/` and is automatically detected by the startup script. A fresh clone does not contain that runtime; install Ollama normally. No API key is needed for this local configuration.

To use a different downloaded local tool-capable model, set `LOAN_HELPER_MODEL` in both the download terminal and Django terminal:

```sh
export LOAN_HELPER_MODEL=your-local-model-tag
sh scripts/local_ai.sh pull
python manage.py runserver
```

Model names ending in `:cloud` or `-cloud` are rejected. The local Ollama service should also be started with cloud access disabled, as the provided script does.

## What the model actually does

```text
User selects an application and asks a question
                 ↓
Language model chooses one or more tools
                 ↓
Server checks tool names and arguments, then executes scoped tools
                 ↓
Tool results return to the model
                 ↓
Model chooses more tools or generates its final answer
                 ↓
Server validates the response structure and saves the AI-written report
```

Available tools:

| Tool | Information returned |
| --- | --- |
| `inspect_details` | Whether saved details pass the form checks, plus any field errors. |
| `read_estimate` | The actual saved approval/non-approval estimate and its limitations. |
| `read_profile` | Applicant/co-applicant income, loan amount, and term; no names, contacts, or demographic fields. |
| `read_guidance` | Verified facts about amount units, the educational demo, and information that must come from a lender. |

All four tools are offered to the model. The server does not prescribe their order. Before accepting the final answer, it requires relevant evidence: validation and the saved estimate for a review; the saved estimate for an explanation; validation and guidance for next-step preparation. A run is limited to four tool calls, six model turns, and a 120-second time budget. Each HTTP request has a maximum 45-second timeout, shortened to the remaining run budget.

The final summary and checklist come from model output, not Python templates. JSON schema and length checks constrain the output; a small guard rejects certain unsupported lending claims and invented percentage quotes. These checks are not a complete factual verifier. The UI marks the text as AI-generated and retains the saved prediction separately. AI responses may contain mistakes and should be checked.

## Storage, privacy, and boundaries

`loanapprover_applicationguiderun` stores the browser owner, selected application, goal, execution mode, timestamp, generated report, optional question, model tag, and tool trace. Raw thinking or chain-of-thought is not stored. Completed reports reopen without contacting the model again; refreshing does not create another report.

The application is selected from the current browser’s owned records before the agent starts. Tools take no arguments, so the model cannot choose a different record ID, query arbitrary SQL, update details, send messages, or contact a bank. Names, contacts, and demographic fields are not supplied to the model. Income and amount information can be read by the local model through the scoped profile tool. A user-entered question is also sent to the local model.

The inference endpoint is fixed to localhost. HTTP proxies and redirects are disabled. The provided startup script disables cloud inference. Administrators can view reports through Django admin. Deleting an application deletes its reports.

Older reports created by the previous guided prototype remain readable and are explicitly labelled as earlier guided reports. New reports require successful model inference and have `generation=model_written`.

## Live verification

The current implementation uses **LangGraph** and the downloaded **qwen3:4b-instruct** model. The complete automated suite has **38 passing tests**, and **9 of 9 live scenario checks passed** on fictional unsaved applications. The unavailable-model scenario is successful only when it produces an error instead of a fake report.

| Scenario | Result | Observed runtime |
| --- | --- | --- |
| approval | Passed | 3.52 s |
| non approval | Passed | 2.66 s |
| combined income | Passed | 3.81 s |
| amount and term | Passed | 2.66 s |
| unknown interest | Passed | 2.59 s |
| unknown documents | Passed | 2.42 s |
| invalid saved details | Passed | 3.36 s |
| unsupported actions | Passed | 4.16 s |
| unavailable model | Expected error; no report | 0.0 s |

See [the complete scenario outputs and tool/node traces](agent-scenarios.json). Run the same checks with `python scripts/check_agent_scenarios.py`. Each finished scenario is saved immediately; `complete=false` marks an interrupted run. The scenario runner does not change loan applications or create guide records in the real database.

The live checks found and helped fix irrelevant evidence requirements, malformed tool arguments, incorrect currency wording, and a numerical transcription error. Numerical answers about combined income, full amount, or a term explicitly requested in months are checked against the exact tool facts. A rejected response is sent back to the model for a bounded correction, not replaced with a hardcoded answer.

The 1.7B and general 4B tags were evaluated during development. They were less reliable in these checks; the general 4B tag also continued emitting long deliberations with non-thinking settings. The explicit instruction-tuned variant is now the default. These results are a local smoke check, not a lending benchmark or proof that all possible answers are correct. Output can still contain mistakes.

See [LangGraph design and additional feature ideas](langgraph-design.md). The older `live-agent-check.json` file records the earlier 1.7B experiment; `agent-scenarios.json` is the current scenario report.

## GitHub contents

Commit the source files, migrations, tests, scripts, documentation, and screenshots. `.gitignore` excludes `.local/`, `.venv/`, SQLite databases, and backups. The model runtime and downloaded weights are machine-local dependencies, not repository files. GitHub hosting alone does not run this application; a deployment must also provide Django and a local inference service.


![AI-generated application report](helper-desktop.jpg)

[Mobile helper preview](helper-mobile.jpg)
