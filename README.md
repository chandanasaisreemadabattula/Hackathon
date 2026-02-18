# Sentinel (Python)

An agentic, GitHub-connected PR review assistant that:

- Connects to GitHub and lets you **select a repository + base branch**
- Reviews Pull Requests **before merge** (manual CLI or real-time webhook)
- Flags **bugs, anti-patterns, and security risks** using:
  - lightweight static checks (secrets/suspicious patterns)
  - an LLM review pass over the PR diff (OpenAI-compatible)
- Learns **team preferences** over time via checklist feedback stored in SQLite

## Quickstart

### 0) Prerequisites

- Install **Python 3.10+** and ensure `python` is on PATH.
- If Windows shows “Python was not found…”, install from `python.org` and disable the Microsoft Store “App execution alias” for Python.

### 1) Install

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

### 2) Connect to GitHub + select repo/branch

```bash
python -m ai_pr_guard connect
python -m ai_pr_guard select-repo
python -m ai_pr_guard select-branch
```

You’ll be prompted for a GitHub token and then asked to pick:
- a repository (from your accessible repos)
- a base branch (e.g. `main`, `develop`)

#### GitHub token permissions

Use a Personal Access Token (PAT):
- **Fine-grained token** (recommended): grant access to the target repo and permissions:
  - Pull requests: Read
  - Contents: Read
  - Issues: Read and Write (to post PR comments)
- **Classic token**: `repo` scope is simplest for hackathon use.

### 3) Review a PR (manual)

```bash
python -m ai_pr_guard review-pr 123
```

This will:
- fetch PR changed files + patches
- run checks + LLM review
- post a single PR comment with a checklist

### 3b) Continuous polling mode (no webhooks)

```bash
python -m ai_pr_guard run-poller --interval-seconds 300
```

The poller reviews open PRs on your selected repo + base branch when a new commit SHA is detected.

### 4) Learn from feedback (optional)

After you (or teammates) check items in the posted checklist:

```bash
python -m ai_pr_guard sync-feedback 123
```

This updates the local style memory used in future reviews.

## Webhook mode (real-time PR reviews)

1. Set `GITHUB_WEBHOOK_SECRET` in `.env`
2. Run:

```bash
python -m ai_pr_guard run-dashboard --host 0.0.0.0 --port 8080
```

3. In GitHub repo settings, add a webhook:
   - **Payload URL**: your publicly reachable `http(s)://.../github/webhook`
   - **Content type**: `application/json`
   - **Secret**: the same as `GITHUB_WEBHOOK_SECRET`
   - Events: **Pull requests**

## Web UI dashboard

After starting the server, open:
- `http://127.0.0.1:8080/dashboard`

From the UI you can:
- Connect token
- Select repo + base branch
- Trigger PR reviews
- View local review history + stored findings

## Notes / Limitations (MVP)

- GitHub auth is done via **Personal Access Token** for simplicity.
- Some large diffs have truncated patches from GitHub; the agent will still review what it receives.
- This is a hackathon-friendly foundation: easy to extend with Semgrep/Bandit, embeddings, or deeper repo context retrieval.
