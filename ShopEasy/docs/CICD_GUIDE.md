# ShopEasy CI/CD with GitHub Actions and Docker

This guide sets up a full pipeline from scratch: every time you push ShopEasy code to
`main`, GitHub tests it, builds a Docker image, pushes it to Docker Hub, and deploys it
as a Docker container on your Mac.

## 1. The big picture

```
 You: git push
      │
      ▼
 ┌──────────────── GitHub Actions ─────────────────┐
 │ Job 1  TEST      (GitHub's Linux machine)        │
 │   install Python 3.12 + libs, run pytest         │
 │        │ only if tests pass                      │
 │        ▼                                         │
 │ Job 2  BUILD     (GitHub's Linux machine)        │
 │   docker build, smoke test the container,        │
 │   push image to Docker Hub  ───────────────┐     │
 │        │ only on push to main              │     │
 │        ▼                                   ▼     │
 │ Job 3  DEPLOY    (YOUR Mac, self-hosted runner)  │
 │   docker pull ◄──────────── Docker Hub           │
 │   stop old container, start new one             │
 │   health check http://localhost:8501             │
 └──────────────────────────────────────────────────┘
```

| Word | Meaning |
|---|---|
| **CI** (Continuous Integration) | Every change is tested automatically (Jobs 1 and 2) |
| **CD** (Continuous Deployment) | Every tested change is deployed automatically (Job 3) |
| **Workflow** | The YAML file in `.github/workflows/` that describes the pipeline |
| **Job** | A group of steps that runs on one machine |
| **Runner** | The machine that runs a job. GitHub gives free Linux runners; a **self-hosted runner** is your own machine |
| **Secret** | A password or key stored in GitHub, hidden in logs |
| **Image tag** | The version label of an image. We use the short commit id, e.g. `shopeasy-agent:8f3a2c1` |

**Why does deploy run on your Mac?** The pipeline deploys "on Docker only", with no cloud
server. GitHub's machines cannot reach your laptop, so your Mac runs a small program (the
runner) that asks GitHub "any work for me?" and runs the deploy job locally. In a company,
the same runner would be installed on a server instead of a laptop; nothing else changes.

## 2. Files added to the repository

```
Agentic_AI_P2/                         (repo root)
├── .github/workflows/shopeasy-ci-cd.yml   the pipeline
└── ShopEasy/
    ├── requirements-dev.txt           app libraries + pytest
    ├── tests/
    │   ├── conftest.py                gives each test a fresh temporary shop.db
    │   ├── test_refund_rules.py       refund rules: ownership, 7-day window, 1000 INR threshold
    │   ├── test_auth.py               password hashing, email normalising
    │   └── test_app_loads.py          the LangGraph agent builds (catches import errors)
    └── docs/CICD_GUIDE.md             this file
```

The tests check plain Python business rules, so they need **no Gemini key** and cost nothing.
The `.github` folder **must** be at the repo root, not inside `ShopEasy`, or GitHub ignores it.

## 3. Prerequisites

| Need | Check |
|---|---|
| The repo on GitHub | https://github.com/pranavkumarpk01/Agentic_AI_P2 |
| Docker Desktop running | `docker ps` works without error |
| Python 3.12 venv for ShopEasy | `source .venv/bin/activate` inside `ShopEasy` |
| A Docker Hub account (free) | https://hub.docker.com/signup |
| A Gemini API key | https://aistudio.google.com/apikey |

## 4. Run the tests on your Mac first

Always make CI pass on your machine before you push.

```bash
cd ~/Documents/Agentic_AI_P2/ShopEasy
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -v
```

Expected ending: `15 passed`.

## 5. Create a Docker Hub access token

The pipeline logs in to Docker Hub with a token, not your password.

1. Sign in at https://hub.docker.com.
2. Click your avatar, then **Account settings > Personal access tokens > Generate new token**.
3. Description `github-actions`, access **Read & Write**. Click **Generate**.
4. Copy the token now (it is shown once).

The image `<your-dockerhub-username>/shopeasy-agent` is created automatically on the first push.
It is public by default, which is fine: the image contains no secrets (the `.env` file is
excluded by `.dockerignore` and the key is only passed when the container starts).

## 6. Add secrets in GitHub

Open the repo on GitHub, then **Settings > Secrets and variables > Actions**.

**Repository secrets** (tab *Secrets*, button **New repository secret**):

| Name | Value |
|---|---|
| `DOCKERHUB_USERNAME` | your Docker Hub user name |
| `DOCKERHUB_TOKEN` | the token from Step 5 |
| `GOOGLE_API_KEY` | your Gemini key |

**Repository variable** (tab *Variables*, optional):

| Name | Value |
|---|---|
| `GEMINI_MODEL` | e.g. `gemini-2.5-flash` (used if not set) |

## 7. Create the `production` environment

The deploy job uses an environment called `production`. It lets you add a "press approve
before deploying" button, which is how many companies guard production.

1. **Settings > Environments > New environment**, name `production`, **Configure environment**.
2. Optional: tick **Required reviewers**, add yourself, **Save protection rules**.
   Then every deploy waits until you click **Review deployments > Approve**.

If you skip this step GitHub creates the environment automatically with no approval.

## 8. Protect your Mac (important for a public repo)

Your repo is public and the self-hosted runner can run Docker on your Mac. Make sure
strangers' pull requests cannot run jobs on it:

1. **Settings > Actions > General > Approval for running fork pull request workflows from contributors**.
2. Choose **Require approval for all external contributors**. **Save**.

The deploy job also only runs for pushes to `main`, never for pull requests.

## 9. Install the self-hosted runner on your Mac

1. On GitHub: **Settings > Actions > Runners > New self-hosted runner**.
2. Choose **macOS** and architecture **ARM64**.
3. GitHub shows commands with a one-time token. Run them in Terminal, **outside** the
   project folder. They look like this (copy the real ones from GitHub, the version and token differ):

   ```bash
   mkdir ~/actions-runner && cd ~/actions-runner
   curl -o actions-runner-osx-arm64-<version>.tar.gz -L <url from GitHub>
   tar xzf ./actions-runner-osx-arm64-<version>.tar.gz
   ./config.sh --url https://github.com/pranavkumarpk01/Agentic_AI_P2 --token <TOKEN>
   ```

4. `config.sh` asks some questions:
   - Runner group: press Enter.
   - Runner name: `pranav-mac` (anything).
   - **Additional labels: type `shopeasy`** (the workflow looks for this label).
   - Work folder: press Enter.
5. Start it:

   ```bash
   ./run.sh
   ```

   Expected: `Listening for Jobs`. Keep this terminal open during class.
   On GitHub the runner now shows **Idle** with a green dot.

Optional, start it automatically in the background: `./svc.sh install` then `./svc.sh start`
(stop with `./svc.sh stop`).

Docker Desktop must be running whenever a deploy happens.

## 10. Commit and push the pipeline

From the repo root. Add only the CI/CD files (other folders may have unrelated changes):

```bash
cd ~/Documents/Agentic_AI_P2
git status
git add .github/workflows/shopeasy-ci-cd.yml ShopEasy/tests ShopEasy/requirements-dev.txt ShopEasy/docs/CICD_GUIDE.md
git commit -m "Add ShopEasy CI/CD pipeline"
git push origin main
```

## 11. Watch it run

Open the repo on GitHub, tab **Actions**, click the newest **ShopEasy CI/CD** run.

| Job | Time (approx.) | What you should see |
|---|---|---|
| 1. Run tests | 1 to 2 min | `15 passed` in the *Run unit tests* step |
| 2. Build & push Docker image | 5 to 10 min (first run) | `ok -> app is up` in the smoke test, then the push |
| 3. Deploy on Docker | 1 min | `ok -> ShopEasy is live at http://localhost:8501` |

The first build is slow because it builds for two CPU types (Intel and Apple Silicon).

If you added a required reviewer in Step 7, Job 3 waits: click **Review deployments**,
tick `production`, **Approve and deploy**.

## 12. Verify the deployment

```bash
docker ps
```

You should see a container `shopeasy`, image `<user>/shopeasy-agent:<7-char commit id>`,
status `Up ... (healthy)` after about a minute.

Open http://localhost:8501 and log in with a demo account, e.g. `asha@shopeasy.test` /
`Customer@123`. Check the deployed version matches your last commit:

```bash
git log -1 --format=%h        # e.g. 8f3a2c1
docker inspect shopeasy --format '{{.Config.Image}}'
```

On Docker Hub, the repository `shopeasy-agent` now has two tags: the commit id and `latest`.

Data lives in the Docker volume `shopeasy-data`, so accounts and refunds survive redeploys.

## 13. Test the pipeline end to end (class demo)

**Demo A: a bad change is blocked.**

1. In `ShopEasy/app/config.py` change `REFUND_APPROVAL_THRESHOLD = 1000` to `3000`.
2. `git commit -am "Raise threshold" && git push`.
3. In **Actions**, Job 1 fails with `3 failed, 12 passed`. For example
   `test_large_refund_needs_manager` expected `needs_approval` but got `auto` (the
   2500 INR speaker would now be refunded without a manager). Jobs 2 and 3 are skipped. **The running app is untouched.**
4. Explain: the test protected a business rule (big refunds need a manager).

**Demo B: a good change is shipped.**

1. Change it back to `1000`. Also make a visible change, e.g. in `app/tools.py` edit a line of
   `POLICY_TEXT`.
2. Commit and push. All three jobs go green.
3. Refresh http://localhost:8501 and ask the bot about the refund policy: the new text is live.
   `docker ps` shows the new commit id as the image tag.

**Demo C: pull requests are tested but not deployed.**

```bash
git checkout -b demo-pr
# change something small in ShopEasy, then
git commit -am "Demo PR" && git push -u origin demo-pr
```

Open a pull request on GitHub. Only **1. Run tests** runs, and its result appears on the PR.
Merging the PR into `main` triggers build and deploy.

**Manual run:** **Actions > ShopEasy CI/CD > Run workflow** runs the whole pipeline without a commit.

## 14. Roll back to an earlier version

Every build is tagged with its commit id, so going back is one command:

```bash
docker rm -f shopeasy
docker run -d --name shopeasy --restart unless-stopped --env-file .env \
  -p 127.0.0.1:8501:8501 -v shopeasy-data:/app/data \
  <user>/shopeasy-agent:<old-commit-id>
```

(The proper way is `git revert <commit>` and push, so the pipeline deploys the fix.)

## 15. Troubleshooting

| Problem | Fix |
|---|---|
| No workflow appears in Actions | The file must be at `.github/workflows/` in the **repo root**, and the push must change something under `ShopEasy/` or the workflow file |
| Job 1: `ModuleNotFoundError` | Add the missing package to `ShopEasy/requirements.txt` |
| Job 2: `unauthorized: incorrect username or password` | Check `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` secrets; token needs Read & Write |
| Job 2: invalid reference format / repository name must be lowercase | Secret `DOCKERHUB_USERNAME` is empty or has capitals or spaces |
| Job 3 stuck on "Waiting for a runner to pick up this job" | Runner not running (`./run.sh`), or label `shopeasy` missing: **Settings > Actions > Runners**, click the runner, add the label |
| Job 3 stuck on "Waiting for review" | Approve the deployment (Step 7) |
| Job 3: `docker: command not found` | Start Docker Desktop. If it still fails, restart the runner from a new terminal |
| Job 3: `Cannot connect to the Docker daemon` | Docker Desktop is not running |
| Job 3: `port is already allocated` | Something else uses 8501, e.g. a manual `streamlit run`. Stop it and re-run the job |
| Job 3 health check fails | Read the `docker logs` output printed in the step |
| App runs but the bot errors | `GOOGLE_API_KEY` secret wrong, or `GEMINI_MODEL` retired. Fix the secret/variable and re-run Job 3 |
| Mac went to sleep, deploy never ran | Wake it and click **Re-run jobs** |

## 16. Stop or clean up

```bash
docker rm -f shopeasy                 # stop the app
cd ~/actions-runner && ./svc.sh stop  # if installed as a service; otherwise Ctrl+C in run.sh
```

To remove the runner completely: **Settings > Actions > Runners**, click the runner,
**Remove**, and run the `./config.sh remove --token <TOKEN>` command GitHub shows.

## Test status

Checked on 2026-12-08 in a Linux test machine (not on a Mac, and not on GitHub itself):
- The 15 tests pass with Python 3.12 against a clean copy of the repo.
- The Docker image builds, the smoke test step passes, and the deploy steps (env file,
  replace container, health check) work when run by hand.
- The workflow file is valid YAML and uses the current major versions of each action.
- **Not run:** the workflow on GitHub Actions, the Docker Hub push, and the self-hosted runner
  on a Mac. Your first push in Step 10 is the real end-to-end test.
