# MCP Server Teaching Guide: Build a Jenkins MCP Server

Instructor reference notes. Students follow `setup.md`; this file is for you.

**What students build:** a small Python MCP server that lets an AI assistant (Gemini) read and run Jenkins jobs, first on the laptop, then inside Docker next to a Jenkins container.

**Time:** about 2 to 2.5 hours (45 min concepts + Jenkins setup, 60 min server and client, 30 min Docker).

---

## Part 1. What MCP is (in plain words)

**MCP (Model Context Protocol)** is an open standard for connecting AI applications to tools and data. It defines *how* an AI app asks a program "what can you do?" and "please do this".

Analogy: **MCP is the USB-C port for AI apps.** Jenkins, GitHub, a database or your own RAG system each get one MCP server. Any MCP-capable app (Claude Desktop, VS Code Copilot, Cursor, your own Python agent) can plug into it without custom glue code per app.

### The three roles

| Role | What it is | In our lesson |
|---|---|---|
| **Host** | The AI application the user talks to | Our Python script `03_gemini_agent.py` (in real life: Claude Desktop, VS Code) |
| **Client** | The connector inside the host; keeps one connection to one server | `mcp.Client(...)` in our scripts |
| **Server** | A program that exposes tools, and speaks MCP | `jenkins_mcp_server.py` |

The **LLM is not part of MCP.** Gemini never talks to the MCP server directly. The host reads the tool list from the server, shows it to Gemini, and when Gemini asks for a tool, the *host* calls the server.

### What a server can expose

- **Tools**: actions the model can ask to run (`list_jobs`, `trigger_build`). *This lesson uses only tools.*
- **Resources**: read-only data the app can load (files, records).
- **Prompts**: reusable prompt templates.

### The two calls to remember

1. `tools/list`: "What tools do you have?" The server answers with each tool's **name**, **description** and **input schema** (JSON Schema).
2. `tools/call`: "Run tool X with these arguments." The server runs it and returns the result.

Everything else (handshake, versions) the SDK handles for you.

### Transports (how bytes travel)

| Transport | How it works | When |
|---|---|---|
| **stdio** | The client starts the server as a child process and talks through stdin/stdout | Local, single user. Part A of the lab |
| **Streamable HTTP** | The server runs as a web service at a URL like `http://localhost:8000/mcp` | Server in a container or on another machine. Part B of the lab |

Same server code, same tools. Only one line changes (`mcp.run()` vs `mcp.run("streamable-http", ...)`).

### What MCP is NOT (say this clearly)

- It is **not an agent framework**. It does not plan, loop, or decide. The host and LLM do that.
- It does **not give agents shared memory**. Each server only returns tool results.
- It does **not orchestrate several agents**. Multi-agent work is LangGraph's job, not MCP's.
- It does **not make tools safe automatically**. The server author must add checks (we add a read-only switch).

---

## Part 2. Why a Jenkins MCP server? (the company story)

Jenkins is a CI/CD server: it runs **jobs** (build, test, deploy). Each run is a **build** with a number, a result (`SUCCESS`, `FAILURE`, `UNSTABLE`, `ABORTED`) and a **console log**.

Everyday developer questions:
- "Is the main build green?"
- "Why did last night's build fail?"
- "Re-run the tests job."

Without MCP, someone opens the Jenkins UI, clicks into the job, scrolls a 2000-line log. With an MCP server, a developer asks the AI assistant in their IDE and it reads the job status and log for them.

**How companies typically do this** (matches our design):
1. A **small MCP server** wraps the existing **REST API** of the tool (Jenkins already has one).
2. It uses a **service account + API token**, stored as an **environment variable or secret**, never in code.
3. It starts with **read-only tools**; write actions (trigger a build) are behind a switch or need approval.
4. It **keeps outputs small** (only the end of a log), so they fit in the model context.
5. It is **shipped as a container image** and run next to other services, reachable over HTTP.

(Jenkins also has an official "MCP Server" plugin that runs MCP inside Jenkins itself. Mention it as the "buy" option; we build our own to understand how it works.)

---

## Part 3. Architecture

### Version 1: everything local (stdio)

```
 ┌──────────────────────────── Your Mac ─────────────────────────────┐
 │                                                                    │
 │  03_gemini_agent.py  (HOST + MCP CLIENT)                           │
 │      │   ▲                                                         │
 │      │   │ stdio (stdin/stdout, JSON-RPC)                           │
 │      ▼   │                                                         │
 │  jenkins_mcp_server.py  (MCP SERVER, 4 tools)                      │
 │      │                                                             │
 └──────┼─────────────────────────────────────────────────────────────┘
        │ HTTP REST + Basic auth (user + API token)
        ▼
   Jenkins container  (localhost:8080)

   03_gemini_agent.py ──HTTPS──► Gemini API (Google AI Studio)
```

### Version 2: MCP server in Docker (Streamable HTTP)

```
 ┌──── Your Mac ────┐        ┌──────── Docker network "jenkins-net" ────────┐
 │                  │  :8000 │                                               │
 │ 03_gemini_agent  │───────►│  jenkins-mcp container                        │
 │ (host + client)  │  /mcp  │  (MCP server, HTTP)                           │
 │                  │        │        │  http://jenkins:8080                 │
 │                  │  :8080 │        ▼                                      │
 │ Browser ─────────┼───────►│  jenkins container (Jenkins UI + REST API)    │
 └──────┬───────────┘        └───────────────────────────────────────────────┘
        │ HTTPS
        ▼
   Gemini API
```

**Key networking idea:** inside a Docker network, containers find each other by **container name**. So the MCP container uses `http://jenkins:8080`, while your Mac uses `http://localhost:8080` (the published port). `localhost` *inside* a container means *that container itself*, which is the most common student mistake.

### Components

| Component | Purpose | Input | Output |
|---|---|---|---|
| Jenkins container | Runs CI jobs, exposes REST API | HTTP requests | JSON, console text |
| `jenkins_mcp_server.py` | Translates MCP tool calls into Jenkins REST calls | `tools/list`, `tools/call` | Tool list; tool results |
| `mcp_connection.py` | Chooses stdio or HTTP from `MCP_SERVER_URL` | `.env` | A target for `mcp.Client` |
| `02_mcp_client.py` | Plain MCP client, no AI. Proves the server works | none | Printed tools and results |
| `03_gemini_agent.py` | Host: connects MCP tools to Gemini function calling | A question | Final answer |
| Gemini API | Decides which tool to call, writes the answer | Question + tool descriptions + results | Function calls or text |

### End-to-end flow for "Why is failing-job failing?"

1. Agent starts and connects to the MCP server (stdio or HTTP). Handshake happens.
2. Agent calls **`tools/list`**, gets 4 tools with descriptions and schemas.
3. Agent converts them into Gemini **function declarations** and sends the question.
4. Gemini answers with a **function call**: `list_jobs()`.
5. Agent sends **`tools/call list_jobs`** to the MCP server.
6. Server calls `GET /api/json` on Jenkins with user + token, returns jobs and statuses.
7. Agent sends the result back to Gemini. Gemini sees `failing-job: FAILED` and asks for `get_build_log(job_name="failing-job")`.
8. Server calls `GET /job/failing-job/lastBuild/consoleText`, returns the last 4000 characters.
9. Gemini reads the log and writes: "failing-job fails because test_login got HTTP 500 instead of 200."

**Control flow** (who decides): Gemini. **Data flow** (who touches Jenkins): only the MCP server.

### Failure scenarios (and what the server returns)

| What breaks | What the student sees |
|---|---|
| Jenkins container stopped | `Cannot reach Jenkins at http://... Is the Jenkins container running?` |
| Wrong user or token | `Error 401: Jenkins rejected the login...` |
| Job name typo | `Error 404: not found. Check the job name (use list_jobs)...` |
| Builds disabled | `Triggering builds is disabled on this server...` |
| Gemini key missing | Script stops: `Set GOOGLE_API_KEY in your .env file first.` |
| Free-tier quota hit | Gemini error `429 RESOURCE_EXHAUSTED`; wait a minute or switch `GEMINI_MODEL` |

Teaching point: tools return **readable error text** instead of crashing, so the LLM can explain the problem to the user.

---

## Part 4. The four tools, one by one

The server is `jenkins_mcp_server.py`. Each tool is a normal Python function with `@mcp.tool()`.

- The **function name** becomes the tool name.
- The **docstring** becomes the description that the LLM reads to choose a tool. Good descriptions = good tool choices.
- The **type hints** (`job_name: str`, `build_number: int = 0`) become the JSON input schema. The SDK builds and validates it for you.

| Tool | Arguments | Jenkins REST call | Returns | Read or write |
|---|---|---|---|---|
| `list_jobs` | none | `GET /api/json?tree=jobs[name,url,color]` | list of `{name, status, url}` | Read |
| `get_job_status` | `job_name` | `GET /job/<name>/api/json?tree=...lastBuild[...]` | last build number, result, duration, URL, last success/failure | Read |
| `trigger_build` | `job_name` | `POST /job/<name>/build` | "Build queued" message | **Write** (off unless `JENKINS_ALLOW_BUILDS=true`) |
| `get_build_log` | `job_name`, `build_number` (0 = latest) | `GET /job/<name>/<n or lastBuild>/consoleText` | the end of the log (max 4000 chars) | Read |

Details worth explaining:

- **Jenkins colours.** Jenkins reports job state as a colour: `blue` = success, `red` = failed, `yellow` = unstable, `notbuilt` = never built, and `_anime` at the end means "running now". The server translates these into words because the LLM (and students) understand `FAILED` better than `red`.
- **The `tree` parameter** asks Jenkins for only the fields we need, which keeps responses small and fast.
- **Folders.** A job inside a folder (`team/app`) becomes `/job/team/job/app`. The `job_path()` helper does that.
- **Why only the end of the log?** Logs can be huge. Errors are usually at the end. Sending a whole log wastes tokens and can exceed the context window.
- **CSRF crumb.** Jenkins normally needs a "crumb" token for POST requests from browsers. Requests authenticated with an **API token** do not need it, so `trigger_build` is a single POST.
- **`trigger_build` returns quickly.** Jenkins puts the build in a **queue** first. The agent can call `get_job_status` a few seconds later.

---

## Part 5. Jenkins in Docker (what you will do live)

Full commands are in `setup.md`, Steps 2 to 5. The short version:

```bash
docker network create jenkins-net
docker run -d --name jenkins --network jenkins-net \
  -p 8080:8080 -v jenkins_home:/var/jenkins_home \
  jenkins/jenkins:lts-jdk21
docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword
```

Then in the browser at http://localhost:8080:
1. Paste the initial admin password.
2. **Install suggested plugins** (takes 2 to 5 minutes; good moment for the MCP concepts slide).
3. Create the first admin user (`admin`, a password you remember).
4. Keep the Jenkins URL as `http://localhost:8080/`.
5. Create two **Freestyle** jobs with an **Execute shell** build step:
   - `hello-world`: prints messages and passes.
   - `failing-job`: prints an error and ends with `exit 1`.
6. Click **Build Now** on both once.
7. Create an API token: top-right user name, then **Security** (on older versions **Configure**), **API Token**, **Add new Token**, **Generate**, copy it once.

Explain to students:
- `-p 8080:8080` publishes the port so the Mac browser can reach it.
- `-v jenkins_home:/var/jenkins_home` keeps jobs and users if the container is removed.
- `--network jenkins-net` puts it on a network the MCP container will join later.
- The `lts-jdk21` tag is the Long-Term Support release; that is what companies run.
- An **API token** is used instead of the password: it can be revoked on its own and is tied to one user.

## Part 6. Containerizing the MCP server

`Dockerfile` (already in the folder):
- Starts from `python:3.12-slim`.
- Installs only `mcp`, `requests`, `python-dotenv` (no Gemini SDK in the server, because the server has no AI in it).
- Sets `MCP_TRANSPORT=http`, so the server listens on `0.0.0.0:8000/mcp`.
- Runs as a non-root user.

```bash
docker build -t jenkins-mcp .
docker run -d --name jenkins-mcp --network jenkins-net -p 8000:8000 \
  -e JENKINS_URL=http://jenkins:8080 \
  -e JENKINS_USER=admin \
  -e JENKINS_API_TOKEN=<token> \
  -e JENKINS_ALLOW_BUILDS=true \
  jenkins-mcp
```

Then on the Mac set `MCP_SERVER_URL=http://localhost:8000/mcp` in `.env` and run the same `02_mcp_client.py` and `03_gemini_agent.py`. Nothing else changes. That is the "aha": **same server, same tools, different transport.**

Why `0.0.0.0`? A server listening on `127.0.0.1` inside a container only accepts connections from inside that same container. `0.0.0.0` means "all network interfaces", so the published port works.

`docker-compose.yml` does both containers in one command (`docker compose up -d --build`). Show it at the end as "how teams usually write this down".

Alternative if Jenkins runs directly on the Mac (not in Docker): use `JENKINS_URL=http://host.docker.internal:8080` for the MCP container. `host.docker.internal` is Docker Desktop's name for "the Mac itself".

---

## Part 7. Teaching flow (run-of-show)

| Time | You explain | You show | Students do |
|---|---|---|---|
| 0:00 | The problem: AI apps need tools; N apps × M tools without a standard | Part 1 table, USB-C analogy | — |
| 0:10 | Host / client / server, tools/list, tools/call, transports | Architecture v1 diagram | — |
| 0:20 | Jenkins basics: job, build, result, log | Jenkins UI after setup | Setup Steps 1 to 5 (Docker + Jenkins + token) |
| 0:45 | Jenkins REST API is what we wrap | Open `http://localhost:8080/api/json?pretty=true` | `python 01_check_jenkins.py` |
| 0:55 | Walk through `jenkins_mcp_server.py` tool by tool | Part 4 table | Read the code |
| 1:10 | Discovery and invocation without AI | `python 02_mcp_client.py` | Same |
| 1:20 | How the host connects MCP tools to Gemini | `03_gemini_agent.py` loop | Ask 3 questions (below) |
| 1:40 | Containers, networks, `jenkins` vs `localhost` | Architecture v2 diagram | Build and run the MCP container, re-run 02 and 03 |
| 2:05 | Safety: read-only by default, tokens, small outputs | Turn `JENKINS_ALLOW_BUILDS` off and ask for a build | — |
| 2:15 | Recap and questions | Part 9 checklist | Quiz |

Good questions to type into the agent:
- `python 03_gemini_agent.py "List my Jenkins jobs and their status"`
- `python 03_gemini_agent.py "Why did failing-job fail? Read the log."`
- `python 03_gemini_agent.py "Start a build of hello-world, then tell me its last build number"`

## Part 8. Talking points

- "The LLM never sees your Jenkins password or token. Only the MCP server has it."
- "The docstring is a prompt. If the description is vague, the model picks the wrong tool."
- "MCP standardises the plug. The intelligence is still in the model and the host loop."
- "Start read-only. Writes are where real incidents happen."
- "One server per system: Jenkins server, GitHub server, RAG server. The host can connect to several at once."
- "Our earlier GitHub MCP lesson used someone else's server. Today we wrote our own."

## Part 9. Likely student questions

**Q: Is MCP the same as function calling?**
A: No. Function calling is how an LLM asks for a tool (Gemini's `function_call`). MCP is how an app *finds and runs* tools that live in a separate program. Our agent uses both: MCP to get tools, Gemini function calling to choose them.

**Q: Why not just call the Jenkins API from the agent directly?**
A: You can for one app. MCP lets *any* MCP app (Claude Desktop, VS Code, Cursor, your agent) reuse the same server without rewriting the integration.

**Q: Does the MCP server use Gemini?**
A: No. The server has no AI. It only runs Jenkins requests. The Docker image does not even install the Gemini SDK.

**Q: Where does the tool schema come from?**
A: From the Python type hints. `job_name: str` becomes `{"job_name": {"type": "string"}}`.

**Q: Can two agents share memory through this server?**
A: No. MCP servers return tool results; they are not a shared memory or orchestration layer.

**Q: stdio or HTTP in production?**
A: stdio for a personal tool on one laptop. HTTP when a team shares one server, or it runs in a container or cloud. HTTP servers in production need authentication in front of them (OAuth or an API gateway); our lab server has none, so keep it on your laptop.

**Q: What about FastMCP? I saw it in tutorials.**
A: Version 1 of the official Python SDK called the class `FastMCP` (`from mcp.server.fastmcp import FastMCP`). In version 2 (what we install) it is `MCPServer` (`from mcp.server.mcpserver import MCPServer`). Same idea, same decorator. There is also a separate community package named `fastmcp`.

**Q: Can I use this server from Claude Desktop or VS Code?**
A: Yes. VS Code `.vscode/mcp.json` example for the HTTP version:
```json
{ "servers": { "jenkins": { "type": "http", "url": "http://localhost:8000/mcp" } } }
```

**Q: Why does Jenkins not ask for a crumb when we trigger a build?**
A: Requests authenticated with an API token are exempt from CSRF crumbs. Password-based scripts would need one.

## Part 10. Troubleshooting (instructor quick list)

| Symptom | Cause | Fix |
|---|---|---|
| `Cannot connect to the Docker daemon` | Docker Desktop not running | Open Docker Desktop, wait for "Engine running" |
| Port 8080 already in use | Another app on 8080 | `-p 8081:8080` and `JENKINS_URL=http://localhost:8081` |
| Plugins fail to install | Network/proxy | Retry; the jobs only need the default Freestyle job type |
| `401` from `01_check_jenkins.py` | Wrong user or token | Generate a new token; user name is the login ID, not the full name |
| `404` for a job | Name typo or job inside a folder | Use `list_jobs`; for folders use `folder/job` |
| Container: `Cannot reach Jenkins at http://localhost:8080` | Used `localhost` inside container | Use `http://jenkins:8080` and same `--network jenkins-net` |
| Client: connection refused on 8000 | MCP container not running or no `-p 8000:8000` | `docker ps`, `docker logs jenkins-mcp` |
| `ModuleNotFoundError: mcp.server.fastmcp` | Mixing v1 code with v2 SDK | Use `MCPServer` from `mcp.server.mcpserver` (our code already does) |
| Gemini `429 RESOURCE_EXHAUSTED` | Free-tier limit | Wait a minute; try another model in `GEMINI_MODEL` |
| Gemini `404 model not found` | Model renamed/retired | Pick a current model in AI Studio, set `GEMINI_MODEL` |
| `trigger_build` says disabled | Safety switch | `JENKINS_ALLOW_BUILDS=true` (in `.env` or `-e` for the container) |

## Part 11. Can I teach this? Self-check

- [ ] I can explain host, client and server, and say which file is which.
- [ ] I can explain `tools/list` and `tools/call` without notes.
- [ ] I can explain why the LLM never talks to Jenkins directly.
- [ ] I can say what changes between stdio and HTTP (one line in the server, one env var in the client).
- [ ] I can explain why the container uses `http://jenkins:8080` and not `localhost`.
- [ ] I can explain each of the 4 tools and which Jenkins endpoint it uses.
- [ ] I can explain why `trigger_build` is behind a switch.
- [ ] I can say clearly what MCP does NOT do (memory, orchestration, automatic security).

## Test status (honest note)

Tested on 2026-12-04 against a real `jenkins/jenkins:lts-jdk21` container (Jenkins 2.580.3) with `mcp` 2.3.0:
- `01_check_jenkins.py` and `02_mcp_client.py` over **stdio**: all 4 tools worked (list, status, log, trigger, plus 404 handling).
- The **Docker image** built on `python:3.12-slim`; the container on `jenkins-net` served all tools over HTTP at `http://localhost:8000/mcp`, reaching Jenkins at `http://jenkins:8080`.
- `03_gemini_agent.py`: the full tool loop was tested with a **simulated Gemini reply** (no API key was available). The real Gemini call has **not** been run. Do one dry run with your own key before class.
- Tested on Linux, not on a Mac. The Jenkins first-run wizard (plugins, admin user) was skipped in the test; jobs and token were created by script.
