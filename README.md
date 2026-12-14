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

Building **Basic A** (manual factory) from the assignment:

- [x] Repository + 7 state labels
- [x] Specification template ([`factory/spec-template.md`](factory/spec-template.md))
- [x] AI refinement prompt ([`factory/ai-step-prompt.md`](factory/ai-step-prompt.md))
- [ ] `refine-task` n8n workflow
- [ ] `start-task` n8n workflow
- [ ] `track-pull-requests` n8n workflow
- [ ] 5+ real tasks run through the factory
- [ ] Report

## Repository layout

| Path | Contents |
| --- | --- |
| `factory/n8n-workflows/` | The 3 n8n workflows, as exported JSON |
| `factory/spec-template.md` | The fixed template the AI step fills in |
| `factory/ai-step-prompt.md` | The AI step's prompt + an example output |
| `factory/docs/architecture.md` | Architecture, state machine, permissions |
| `chess/` | The chess game, built entirely through the factory |

## Running it yourself

1. n8n (self-hosted, local) with a GitHub fine-grained PAT credential
   (Issues: read/write, Pull requests: read/write, Contents: read-only)
   and an Ollama credential pointing at a local Ollama instance running
   `llama3.2`.
2. Import the 3 workflows from `factory/n8n-workflows/` (Import from File),
   wire each HTTP Request node to your own credential, and activate them.
3. Open an issue with label `Ideas` — the factory takes it from there.
