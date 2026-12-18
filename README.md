# AI-software-factory

**Exam project — AI agenter og automatisering, E26**

A small software factory: n8n orchestrates a pipeline of GitHub issues
through a fixed set of states, a local Ollama model rewrites rough task ideas
into a precise specification, and a human (me) stays in control of what gets
approved and merged. The coding agent (Claude Code) does the actual building,
on the chess game under [`chess/`](chess/).

See [`factory/docs/architecture.md`](factory/docs/architecture.md) for the
full architecture, state machine, and permissions model.

## Status

- [x] Repository + 9 state labels
- [x] Specification template ([`factory/spec-template.md`](factory/spec-template.md))
- [x] AI refinement prompt ([`factory/ai-step-prompt.md`](factory/ai-step-prompt.md))
- [x] `refine-task` n8n workflow
- [x] `start-task` n8n workflow
- [x] `track-pull-requests` n8n workflow
- [x] 7 real tasks run through the factory ([`chess/README.md`](chess/README.md))
- [x] Report ([`REPORT.md`](REPORT.md) / [`factory/docs/report.pdf`](factory/docs/report.pdf) / [`factory/docs/report.docx`](factory/docs/report.docx))
- [x] **Basic A** (manual factory) complete
- [x] **Basic B** (unattended runner) — `run_task.py` + `resume-task` /
      `watch-stuck` workflows built and proven end-to-end twice, live
      ([#12](https://github.com/Aden0020/ai-software-factory/pull/13),
      [#14](https://github.com/Aden0020/ai-software-factory/pull/15) — including
      the question/resume path)

## Repository layout

| Path | Contents |
| --- | --- |
| `factory/n8n-workflows/` | The 5 n8n workflows, as exported JSON |
| `factory/spec-template.md` | The fixed template the AI step fills in |
| `factory/ai-step-prompt.md` | The AI step's prompt + an example output |
| `factory/docs/architecture.md` | Architecture, state machine, permissions (Basic A + B) |
| `factory/runner/run_task.py` | Basic B's unattended runner (start / resume) |
| `factory/runner/bridge.py` | Host-side HTTP bridge n8n's Docker container calls into |
| `chess/` | The chess game, built entirely through the factory |
| `REPORT.md` / `factory/docs/report.pdf` / `factory/docs/report.docx` | The exam report |

## Running it yourself

1. n8n (self-hosted, local) with a GitHub fine-grained PAT credential
   (Issues: read/write, Pull requests: read/write, Contents: read-only)
   and an Ollama credential pointing at a local Ollama instance running
   `llama3.2`.
2. Import the 5 workflows from `factory/n8n-workflows/` (Import from File),
   wire each HTTP Request node to your own credential, and activate them.
3. Open an issue with label `Ideas` — the factory takes it from there.
4. Basic B's n8n runs self-hosted in Docker with no access to this repo or
   to python3/claude - so instead of n8n running the agent directly, you run
   a small bridge on the host yourself:
   ```
   claude auth login          # once, if this machine's claude CLI isn't already logged in
   factory/runner/start-bridge.sh
   ```
   The launcher reads `GITHUB_TOKEN` from a plain text file at
   `~/.ai-software-factory-github-token` (same fine-grained PAT as the n8n
   credential above - create the file with any text editor, contents
   nothing but the token) if the variable isn't already exported, checks it
   against GitHub immediately so you get a clear pass/fail before anything
   else runs, then starts `bridge.py`.

   Leave it running (it listens on `localhost:8765`, which the container
   reaches at `http://host.docker.internal:8765`) for as long as you want
   Basic B active. `start-task` and `resume-task`'s HTTP Request nodes call
   it automatically from there.
