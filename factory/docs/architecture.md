# Architecture — Basic A (manual factory)

![Architecture diagram](architecture-diagram.svg)

## The four parts

- **GitHub** holds everything the factory knows about a task. An issue is a
  specification, its label is its state, the comments are the AI's questions
  and the human's answers, and the pull request is the result.
- **n8n** is the orchestrator. It polls GitHub on a schedule (GitHub cannot
  call a workflow running on a laptop, so everything here is pull-based, not
  webhook-based), runs the AI refinement step, changes labels, and writes
  comments.
- **Ollama** (`llama3.2`, local) is the model behind the AI step. It only
  ever advises — it writes the spec and asks questions, but never sets the
  `Approved` label.
- **You** start the coding agent by hand (Claude Code), with the approved
  issue as its input, and review every pull request before merging. Nothing
  reaches `main` without that review.

## State machine

Labels are the only state a task has. This is Basic A, so two of the states
from the assignment are intentionally unused (see "Why Basic A" below).

| Label | Set by | Meaning |
| --- | --- | --- |
| `Ideas` | you | A rough, one-line task you wrote |
| `Refining` | n8n | The AI step is rewriting it into the spec template |
| `Ready for approval` | n8n | AI has produced a spec; waiting for your read |
| `Approved` | **only you** | You approved it; waiting for a building slot |
| `Building` | n8n | A coding-agent run is in progress on branch `issue-N` |
| `Your QA` | n8n (sees the PR) | Pull request opened; waiting for your review |
| `Done` | n8n (sees merge/close) | Pull request merged, or issue closed |

`Waiting for you` and `Stuck` (from the assignment's full state diagram) are
**not used** in Basic A: in Basic A you run the coding agent yourself, in
your own terminal, so when it has a question you simply answer it directly in
that session — there is no need for n8n to post the question on the issue or
to track a 30-minute timeout, since you are watching the run live. Basic B
introduces a runner that starts the agent unattended, which is when those two
states start to matter.

## n8n workflows

Three workflows, each triggered by its own Schedule node (every few minutes):

1. **`refine-task`** — finds open issues labelled `Ideas`, calls the AI step,
   posts the result as a comment, and labels the issue `Ready for approval`.
   The same workflow also watches `Ready for approval` issues: if the latest
   comment is from a human (it does not carry the AI step's signature) and
   is newer than the AI's last comment, that is read as feedback — the issue
   is sent back through the AI step and re-posted.
2. **`start-task`** — enforces "one task building at a time". If no issue is
   currently `Building`, it takes the oldest `Approved` issue, labels it
   `Building`, and comments with the exact branch name (`issue-N`) you should
   start the coding agent on.
3. **`track-pull-requests`** — for `Building` issues, checks for an open pull
   request on branch `issue-N` and relabels to `Your QA` once one appears.
   For `Your QA` issues, checks whether that pull request was merged or
   closed, and relabels to `Done`.

All three call the GitHub REST API directly through HTTP Request nodes
(rather than n8n's dedicated GitHub node), authenticated with a fine-grained
personal access token scoped to only this repository
(Issues: read/write, Pull requests: read/write, Contents: read-only).

## Permissions and safety (Basic A)

- The coding agent runs on your own machine, with your own shell and your own
  git credentials — same as any normal local coding-agent session. There is
  no sandboxing yet; that is the "safe agent" extension in Advanced.
- n8n's GitHub token is scoped to one repository and cannot touch any other
  project.
- n8n never merges anything. `track-pull-requests` only *observes* merges
  that you performed yourself on GitHub.
- The AI refinement step never sets `Approved`. It can only move a task
  between `Refining` and `Ready for approval` — approval is a human action,
  by design.
