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

- [x] Repository + 7 state labels
- [x] Specification template ([`factory/spec-template.md`](factory/spec-template.md))
- [x] AI refinement prompt ([`factory/ai-step-prompt.md`](factory/ai-step-prompt.md))
- [x] `refine-task` n8n workflow
- [x] `start-task` n8n workflow
- [x] `track-pull-requests` n8n workflow
- [x] 5+ real tasks run through the factory ([`chess/README.md`](chess/README.md))
- [x] Report ([`REPORT.md`](REPORT.md) / [`factory/docs/report.pdf`](factory/docs/report.pdf))
- [x] **Basic A** (manual factory) complete
- [ ] **Basic B** (unattended runner) — `run_task.py` + `resume-task` /
      `watch-stuck` workflows built, pending a live end-to-end test

## Repository layout

| Path | Contents |
| --- | --- |
| `factory/n8n-workflows/` | The 5 n8n workflows, as exported JSON |
| `factory/spec-template.md` | The fixed template the AI step fills in |
| `factory/ai-step-prompt.md` | The AI step's prompt + an example output |
| `factory/docs/architecture.md` | Architecture, state machine, permissions (Basic A + B) |
| `factory/runner/run_task.py` | Basic B's unattended runner (start / resume) |
| `chess/` | The chess game, built entirely through the factory |
| `REPORT.md` / `factory/docs/report.pdf` | The exam report |

## Running it yourself

1. n8n (self-hosted, local) with a GitHub fine-grained PAT credential
   (Issues: read/write, Pull requests: read/write, Contents: read-only)
   and an Ollama credential pointing at a local Ollama instance running
   `llama3.2`.
2. Import the 5 workflows from `factory/n8n-workflows/` (Import from File),
   wire each HTTP Request node to your own credential, and activate them.
3. Open an issue with label `Ideas` — the factory takes it from there.
4. For Basic B, the machine running n8n also needs: the `claude` CLI
   authenticated (`claude auth login`), and a `GITHUB_TOKEN` environment
   variable set to the same fine-grained PAT value used for the n8n
   credential above, in the environment n8n's own process runs in (restart
   n8n after setting it) — `factory/runner/run_task.py` runs directly on
   that machine and talks to the GitHub REST API itself.
