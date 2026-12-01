# LangChain course: practice files

One runnable file per concept. Teach the concept first (see the course doc), then run
the matching file live. Every file prints clearly labelled parts and ends with a
"BREAK IT ON PURPOSE" or "TRY IT" section for the class.

## Set up (about 5 minutes)

```bash
cd langchain
python3 -m venv .venv && source .venv/bin/activate      # Python 3.10+, 3.11+ recommended
pip install -r requirements.txt
cp .env.example .env                                    # then paste your key into .env
python 00_setup_check.py
```

Get a free Gemini key at https://aistudio.google.com/apikey and put it in `.env` as
`GEMINI_API_KEY`. Keys live only in `.env` (which is git-ignored), never in the code.

### Choosing the model (one line in `.env`)

| `LLM_PROVIDER` | What it is | Works for |
| --- | --- | --- |
| `gemini` (default) | Google Gemini, free tier | every file |
| `ollama` | A model on your laptop (default `llama3.1`, needs tool support for 09 to 15) | every file |
| `fake` | Canned replies, no key, no internet | files 00, 01, 02, 04, 05, 06, 07, 08 and `langserve_demo` (plumbing only) |

## The files, in teaching order

| Topic | File | What it shows |
| --- | --- | --- |
| 1 Big picture | `00_setup_check.py` | How config, `llm.py` and a first call fit together |
| 2 Chat models | `01_chat_model.py` | Messages in, AI message out; stateless model; temperature |
| 3 Prompt templates | `02_prompt_templates.py` | Variables, chat templates, few-shot examples |
| 4 Output parsers | `03_output_parsers.py` | String parser, structured output, validation |
| 5 Chains and LCEL | `04_lcel_chains.py` | The pipe, opening the pipe, nesting chains |
| 6 Runnable protocol | `05_runnable_protocol.py` | invoke, batch, stream, async, schemas, events |
| 7 Parallel and routing | `06_parallel_and_routing.py` | RunnableParallel, passthrough, lambda, router |
| 8 Reliability | `07_reliability.py` | Retry, no-retry for bad input, fallback, tracing |
| 9 Memory | `08_memory.py` | History by hand, session memory, trimming |
| 10 Tools | `09_tools.py` | A tool, a tool request, running it, the final answer |
| 11 Agents (Module 7) | `10_agent_from_scratch.py` | The ReAct loop built from LCEL, with a step limit |
| 11 Agents (Module 7) | `11_agent_create_agent.py` | `create_agent`, thread memory, streaming steps |
| Scenario 1 | `12_scenario_ticket_triage.py` | Classify, route, draft, batch |
| Scenario 2 | `13_scenario_incident_assistant.py` | On-call agent with read-only tools and memory |
| Scenario 3 | `14_scenario_meeting_notes.py` | Parallel chains, typed action items, streamed email |
| Stretch | `15_code_debugger_agent.py` | A self-correcting code debugger (asks before running code) |
| Part B | `langserve_demo/` | LangServe: serve a chain as an API (deprecated, bridge lesson) |

Shared files: `config.py` (settings), `llm.py` (the one function that builds the model),
`util.py` (print helpers), `devops_tools.py` (three fake tools used by 09, 10, 11, 13).

## Tested with

`langchain` 1.4.7, `langchain-core` 1.7.3, `langchain-google-genai` 4.4.2,
`langgraph` 1.2.18 (Oct 30, 2026). Plumbing was verified offline with stand-in models.
Run each file once with your own key before class, because model answers vary.

## Safety notes

- `15_code_debugger_agent.py` runs code written by a model on your computer. It asks
  before every run, uses a temporary folder and a 10-second limit. Keep tasks small.
- The tools in `devops_tools.py` are read-only and return fake data. Add actions that
  change systems only with a human approval step.
