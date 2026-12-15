# AI-software-factory — Report

**Exam project: AI agenter og automatisering, E26**

**Repository:** https://github.com/Aden0020/ai-software-factory

Scope delivered: **Basic A** (manual factory) only, built against the
**chess game** case from the assignment. Basic B (an unattended runner that
starts the coding agent itself) was deliberately not built — see
"Why Basic A" below.

## 1. Architecture

![Architecture diagram](factory/docs/architecture-diagram.svg)

Four parts, communicating only through GitHub:

- **GitHub** holds everything the factory knows about a task: an issue is
  the specification, its label is its state, comments are the AI's
  questions and my answers, and a pull request is the result.
- **n8n** is the orchestrator — three Schedule-Trigger workflows
  (`refine-task`, `start-task`, `track-pull-requests`) that poll GitHub
  every few minutes, run the AI refinement step, change labels, and write
  comments. Everything is pull-based: GitHub cannot call a workflow running
  on my laptop.
- **Ollama** (`llama3.2`, local) is the model behind the AI refinement
  step. It only ever *advises* — it writes the spec and can ask questions,
  but never sets the `Approved` label.
- **I** start the coding agent (Claude Code) by hand with the approved
  issue as input, and review every pull request before merging. Nothing
  reaches `main` without my review.

### State machine

| Label | Set by | Meaning |
| --- | --- | --- |
| `Ideas` | me | A rough, one-line task |
| `Refining` | n8n | AI step is rewriting it into the spec template |
| `Ready for approval` | n8n | Spec produced; waiting for my read |
| `Approved` | **only me** | I approved it; waiting for a building slot |
| `Building` | n8n | A coding-agent run in progress on branch `issue-N` |
| `Your QA` | n8n | Pull request opened; waiting for my review |
| `Done` | n8n | Pull request merged, or issue closed |

**Why Basic A:** `Waiting for you` and `Stuck`, from the assignment's full
state diagram, are intentionally unused. In Basic A I run the coding agent
myself in my own terminal, so when it has a question I answer it directly in
that live session — there's no need for n8n to post the question on the
issue or track a timeout. Basic B, where a runner starts the agent
unattended, is when those two states would start to matter.

## 2. Coding agent and model choice

The coding agent is Claude Code itself, run interactively by me against
each `Building`-labelled issue. The AI *refinement* step runs on a local
Ollama model (`llama3.2`) rather than a hosted API, mainly because of a
hardware constraint — the development machine has 8GB RAM, which rules out
most larger local models and makes a local, free, always-available model
the practical choice over a metered external API for a step that runs on
every single issue.

## 3. Spec template and AI-step prompt

`factory/spec-template.md` is a fixed six-section template (`What to
build`, `Why`, `Constraints`, `Dependencies`, `Acceptance criteria`, `Out of
scope`) embedded verbatim in the AI step's system prompt
(`factory/ai-step-prompt.md`), so every spec has the same shape regardless
of how rough the original idea was, and the coding agent always receives
the same kind of input.

**Worked example** — issue #5, rough idea: *"when a player's king is in
check, show it somehow, and figure out checkmate... vs stalemate... to end
the game. depends on legal move enforcement already existing."* The AI step
turned this into a full spec with concrete acceptance criteria
(`- [ ] A checkmate position is correctly detected...`) and an `Out of
scope` list. It is also a good example of the step's weaknesses (see §4).

## 4. Evaluation — what worked, what didn't

**n8n item-cardinality bugs.** Nodes that mutate labels return one GitHub
API item *per label changed*, silently turning a 1-item flow into a 2-item
flow further down the chain; nodes checking "is there a PR for this branch"
return *zero* items — and get skipped entirely — when there isn't one yet.
Fixed with small "Collapse" Code nodes after every label-mutation call, and
by switching branch-existence checks to the GitHub **Search API**, which
always returns a result node (even `total_count: 0`) instead of silently
omitting itself.

**GitHub Search API indexing lag.** Discovered this session: after a label
change or a PR merge, the public Search API used by several nodes can lag
the real state by up to one 5-minute poll cycle, even though the normal
REST API and the web UI are already correct. Diagnosed each time with a
direct `curl` to `api.github.com/search/issues`, then simply waiting for
the next scheduled poll rather than forcing a re-run. A clear limitation of
building a factory on top of GitHub's public search index rather than
webhooks.

**The AI refinement step is unreliable in specific, recurring ways:**
- Its `Dependencies` field is not trustworthy: issues #5 and #6 were both
  marked "Dependencies: None" despite my own rough description explicitly
  naming a dependency on #4. Mitigated by approving dependency chains one
  issue at a time and waiting for the merge before approving the next.
- It can produce self-contradictory acceptance criteria: issue #4's spec
  referenced checkmate in an acceptance criterion while its own `Out of
  scope` section excluded checkmate logic.
- It can invent scope beyond the original idea: issue #7's spec added a
  "toggle open/closed" requirement for the captured-pieces panel that
  nothing in the original one-line idea asked for. Caught during review
  before approval, noted in a comment on the issue, and the coding agent
  (me) built the simpler version instead.

These are exactly the kind of issues the human-approval gate in Basic A is
meant to catch — the factory does not trust the AI step's output blindly at
any stage.

## 5. Permissions and safety

Two real, unplanned incidents this project both confirm the intended
safety boundaries rather than being bugs:
- An attempt to serve a local scratch directory over plain HTTP for a
  diagram preview was blocked by the coding agent's own safety classifier,
  because that directory also contained a live API key file — correctly
  read as a secret-exposure risk. Resolved by isolating the one file that
  needed serving into an empty directory instead.
- In an earlier session, an attempt by the coding agent to approve its own
  work was similarly blocked — only a human sets the `Approved` label in
  this design, and the tooling enforces that even if the agent tries to
  shortcut it.

Design-level safeguards: the n8n GitHub credential is a scoped
fine-grained PAT (Issues/PRs read-write, Contents read-only — n8n never
merges a pull request itself); the AI step's output is always a comment,
never a label change; and `main` only changes through a pull request I
personally click merge on.

## 6. Results

Five real tasks were run end-to-end through the factory (`Ideas` →
... → `Done`): #1 (board and pieces), #4 (legal move enforcement), #5
(check/checkmate/stalemate), #6 (legal-destination highlighting), #7
(captured-pieces display) — all on [`chess/`](chess/), all merged into
`main` only after my review.

## 7. Reflection and future work

Basic A proved the state machine and the human-in-the-loop gate work in
practice, including against a model (`llama3.2`) that is small enough to
need that gate. The two recurring weak points — GitHub Search API lag and
the AI step's unreliable `Dependencies`/scope behaviour — are both
addressable without changing the architecture: a webhook-based trigger
would remove the indexing-lag class of bug entirely, and a stricter prompt
or a second verification pass could catch more of the AI step's scope and
dependency mistakes before a human ever sees them. Basic B would build on
exactly this foundation by adding an unattended runner and activating the
`Waiting for you` / `Stuck` states that Basic A deliberately leaves unused.

One outstanding housekeeping item: a GitHub PAT pasted directly into chat
earlier in the project should still be rotated.
