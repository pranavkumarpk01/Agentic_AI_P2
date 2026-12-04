# Setup: Jenkins MCP Server (step by step)

Follow these steps in order to run everything the instructor shows in class.
Works on macOS (Apple Silicon or Intel). Linux works the same way.

What you will have at the end:
1. Jenkins running in a Docker container with two sample jobs.
2. A Python **MCP server** with 4 Jenkins tools.
3. An AI agent (Google Gemini) that answers questions about your Jenkins jobs using those tools.
4. The same MCP server running in its own Docker container.

---

## Step 1. Install the prerequisites

| Tool | Check it works | Get it |
|---|---|---|
| Docker Desktop | `docker --version` and `docker ps` (no error) | https://www.docker.com/products/docker-desktop/ (choose "Apple Silicon" on M1 to M4 Macs) |
| Python 3.12 | `python3.12 --version` | `brew install python@3.12` or https://www.python.org/downloads/ |
| VS Code | — | https://code.visualstudio.com/ |
| A Google account | — | For a free Gemini API key |

Open **Docker Desktop** and wait until it shows **Engine running** before you continue.

## Step 2. Start Jenkins in Docker

Open the VS Code terminal (**Terminal > New Terminal**) and run:

```bash
# A private network so the Jenkins and MCP containers can talk to each other
docker network create jenkins-net

# Start Jenkins (LTS version with Java 21)
docker run -d --name jenkins --network jenkins-net \
  -p 8080:8080 \
  -v jenkins_home:/var/jenkins_home \
  jenkins/jenkins:lts-jdk21
```

The first download is about 300 MB. Check it is running:

```bash
docker ps
```

You should see a container named `jenkins` with status `Up`.

Get the one-time admin password:

```bash
docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword
```

## Step 3. Finish the Jenkins setup wizard

1. Open http://localhost:8080 in your browser (wait 30 to 60 seconds if the page is not ready).
2. Paste the password from Step 2 and click **Continue**.
3. Click **Install suggested plugins** and wait (2 to 5 minutes).
4. **Create First Admin User**: user name `admin`, choose a password, fill the other fields. Click **Save and Continue**.
5. **Instance Configuration**: keep `http://localhost:8080/`. Click **Save and Finish**, then **Start using Jenkins**.

## Step 4. Create two sample jobs

**Job 1: `hello-world` (passes)**

1. Click **New Item**.
2. Name: `hello-world`. Choose **Freestyle project**. Click **OK**.
3. Scroll to **Build Steps**, click **Add build step > Execute shell**, and paste:
   ```bash
   echo "Hello from Jenkins"
   echo "Running unit tests..."
   echo "All 12 tests passed"
   ```
4. Click **Save**, then **Build Now** (left menu).

**Job 2: `failing-job` (fails on purpose)**

Same steps, name `failing-job`, with this shell step:

```bash
echo "Installing dependencies..."
echo "Running tests..."
echo "ERROR: test_login failed: expected 200 but got 500"
exit 1
```

Click **Save**, then **Build Now**. The build turns red. That is expected: the AI will explain this failure later.

## Step 5. Create a Jenkins API token

Programs should log in with an **API token**, not your password.

1. Click your user name (top right).
2. Click **Security** (on some versions: **Configure**).
3. Under **API Token**, click **Add new Token**, type the name `mcp`, click **Generate**.
4. **Copy the token now.** Jenkins shows it only once.

## Step 6. Get a free Gemini API key

1. Open https://aistudio.google.com/apikey and sign in.
2. Click **Create API key** and copy it.

The free tier has per-minute and per-day request limits. If you see error `429`, wait a minute.

## Step 7. Create the Python environment

```bash
cd ~/Documents/Agentic_AI_P2/jenkins_mcp

python3.12 -m venv .venv
source .venv/bin/activate          # your prompt now starts with (.venv)

pip install --upgrade pip
pip install -r requirements.txt
```

In VS Code, press **Cmd+Shift+P > Python: Select Interpreter** and choose the `.venv` in this folder.

## Step 8. Fill in the .env file

```bash
cp .env.example .env
```

Open `.env` and set:

```
JENKINS_URL=http://localhost:8080
JENKINS_USER=admin
JENKINS_API_TOKEN=<the token from Step 5>
JENKINS_ALLOW_BUILDS=true
GOOGLE_API_KEY=<the key from Step 6>
GEMINI_MODEL=gemini-2.5-flash
MCP_SERVER_URL=
```

Leave `MCP_SERVER_URL` empty for now. Never share or commit `.env`.

> If `GEMINI_MODEL` gives a "model not found" error, open AI Studio, pick a current Flash model, and put its name here.

## Step 9. Run the three scripts (MCP server on your Mac)

**9a. Check the Jenkins connection (no MCP, no AI)**

```bash
python 01_check_jenkins.py
```

Expected:

```
Connected to Jenkins 2.xxx at http://localhost:8080 as admin
  - failing-job          color=red
  - hello-world          color=blue
```

**9b. Talk to the MCP server without AI**

```bash
python 02_mcp_client.py
```

This starts `jenkins_mcp_server.py` for you (stdio transport), lists the tools, and calls three of them. Expected (shortened):

```
The server offers 4 tools:
  * list_jobs: List all Jenkins jobs with their current status ...
  * get_job_status: Get details of one Jenkins job ...
  * trigger_build: Start a new build of a Jenkins job ...
  * get_build_log: Get the console log of a build ...

=== tools/call list_jobs ===
{ "name": "failing-job", "status": "FAILED", ... }
{ "name": "hello-world", "status": "SUCCESS", ... }
...
All 12 tests passed
Finished: SUCCESS
```

**9c. Let Gemini use the tools**

```bash
python 03_gemini_agent.py
python 03_gemini_agent.py "Why did failing-job fail? Read the log."
python 03_gemini_agent.py "Start a build of hello-world"
```

You will see which tools Gemini asked for, then its answer, for example:

```
[Gemini asked for] list_jobs({})
[Gemini asked for] get_build_log({'job_name': 'failing-job'})
ANSWER:
failing-job is failing because the test test_login expected HTTP 200 but got 500 ...
```

(The exact wording changes each time; that is normal for an LLM.)

## Step 10. Run the MCP server in Docker

Build the image (from the `jenkins_mcp` folder):

```bash
docker build -t jenkins-mcp .
```

Run it on the same network as Jenkins. Replace `<token>` with your Jenkins API token:

```bash
docker run -d --name jenkins-mcp --network jenkins-net \
  -p 8000:8000 \
  -e JENKINS_URL=http://jenkins:8080 \
  -e JENKINS_USER=admin \
  -e JENKINS_API_TOKEN=<token> \
  -e JENKINS_ALLOW_BUILDS=true \
  jenkins-mcp
```

Note: inside Docker, Jenkins is `http://jenkins:8080` (the container name), **not** `localhost`.

Check the logs:

```bash
docker logs jenkins-mcp
```

Expected last line: `Uvicorn running on http://0.0.0.0:8000`.

Now point the client at the container. In `.env` set:

```
MCP_SERVER_URL=http://localhost:8000/mcp
```

Run the same scripts again:

```bash
python 02_mcp_client.py
python 03_gemini_agent.py "Which jobs are failing and why?"
```

The first line now says `[connecting to MCP server over HTTP: http://localhost:8000/mcp]`. Same tools, same answers, but the server runs in a container.

## Step 11 (optional). Everything with Docker Compose

`docker-compose.yml` starts Jenkins and the MCP server together. First remove the containers you started by hand:

```bash
docker rm -f jenkins-mcp jenkins
docker network rm jenkins-net
```

Then (with `JENKINS_USER` and `JENKINS_API_TOKEN` in your `.env`):

```bash
docker compose up -d --build
```

Compose uses its own volume, so this Jenkins is new: repeat Steps 2 (password: `docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword`) to 5, put the new token in `.env`, then `docker compose up -d` again so the MCP container gets it.

Stop everything with `docker compose down`.

## Step 12 (optional). Use the server from VS Code

With the MCP container running, create `.vscode/mcp.json` in this folder:

```json
{
  "servers": {
    "jenkins": { "type": "http", "url": "http://localhost:8000/mcp" }
  }
}
```

Open Copilot Chat in **Agent** mode and ask "List my Jenkins jobs".

## Stop and clean up

```bash
docker stop jenkins-mcp jenkins      # stop (data is kept)
docker start jenkins jenkins-mcp     # start again later

# remove everything, including Jenkins data
docker rm -f jenkins-mcp jenkins
docker volume rm jenkins_home
docker network rm jenkins-net
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `Cannot connect to the Docker daemon` | Open Docker Desktop and wait for "Engine running" |
| `port is already allocated` (8080 or 8000) | Use another port, e.g. `-p 8081:8080`, and update `JENKINS_URL` |
| `network jenkins-net already exists` | Fine, continue |
| `container name "/jenkins" is already in use` | `docker start jenkins`, or remove it with `docker rm -f jenkins` |
| `401` in `01_check_jenkins.py` | Wrong user or token in `.env`. Create a new token (Step 5) |
| `404` / "not found" for a job | Check the exact job name with `list_jobs` |
| `Cannot reach Jenkins at http://localhost:8080` from the container | Use `JENKINS_URL=http://jenkins:8080` and `--network jenkins-net` |
| `Connection refused` on port 8000 | `docker ps` to check `jenkins-mcp` runs; `docker logs jenkins-mcp` for errors |
| `Set GOOGLE_API_KEY in your .env file first.` | Put your Gemini key in `.env` |
| Gemini error `429` | Free-tier limit reached. Wait a minute |
| Gemini error `404 ... model` | Change `GEMINI_MODEL` to a current model from AI Studio |
| `trigger_build` says "disabled" | Set `JENKINS_ALLOW_BUILDS=true` (in `.env`, or with `-e` for the container) and restart |
| `ModuleNotFoundError: No module named 'mcp'` | Activate the venv: `source .venv/bin/activate` |

## Files in this folder

| File | What it is |
|---|---|
| `jenkins_mcp_server.py` | The MCP server with the 4 Jenkins tools |
| `mcp_connection.py` | Chooses stdio (local) or HTTP (Docker) from `MCP_SERVER_URL` |
| `01_check_jenkins.py` | Checks your Jenkins login, no MCP |
| `02_mcp_client.py` | MCP client without AI: lists and calls tools |
| `03_gemini_agent.py` | Gemini agent that uses the MCP tools |
| `Dockerfile` | Builds the MCP server image |
| `docker-compose.yml` | Starts Jenkins and the MCP server together |
| `requirements.txt` | Python libraries |
| `.env.example` | Template for your settings and keys |
