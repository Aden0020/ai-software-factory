# Architecture — Basic A and Basic B

![Architecture diagram](architecture-diagram.svg)

The diagram above, and most of this document, describes **Basic A** (the
manual factory). Basic B adds one thing on top: an unattended runner that
starts the coding agent itself instead of waiting for you to do it by hand.
See "Basic B — unattended runner" below for what changes.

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
| `Waiting for you` | Basic B runner | The unattended agent asked a question and is paused |
| `Stuck` | Basic B watchdog | No progress for 30+ minutes; needs direct attention |

`Waiting for you` and `Stuck` (from the assignment's full state diagram) are
**not used** in Basic A: in Basic A you run the coding agent yourself, in
your own terminal, so when it has a question you simply answer it directly in
that session — there is no need for n8n to post the question on the issue or
to track a 30-minute timeout, since you are watching the run live. **Basic B**
(below) is what actually activates these two states.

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

## Basic B — unattended runner

Basic A requires you to read `start-task`'s comment and start Claude Code by
hand. Basic B replaces that one manual step with an automatic one; nothing
else about the state machine or the human-approval gate changes.

**A wrinkle Basic A never had to deal with:** this project's n8n runs
self-hosted inside a Docker container (`docker.n8n.io/n8nio/n8n`), with only
its own data volume mounted - no access to this repo, and none of
python3/git/claude on its `PATH`. An Execute Command node inside that
container literally cannot run anything against the real repository. So
instead of n8n shelling out directly, **`factory/runner/bridge.py`** is a
small stdlib-only HTTP server you run on the host machine (outside the
container); n8n reaches it at `http://host.docker.internal:8765` (Docker
Desktop's built-in alias for "the host that's running me"), and it shells
out to `run_task.py` on the host, where python3/git/claude actually exist.

- **`factory/runner/run_task.py`** is the unattended runner. `start-task`'s
  last node (`Run Unattended Agent`, an HTTP Request node) now calls
  `GET http://host.docker.internal:8765/start?issue=<number>` as soon as it
  labels an issue `Building`, instead of leaving that to you; the bridge
  turns that into `run_task.py start <issue-number>` on the host. The script
  talks to the GitHub REST API the same way the n8n workflows do (no `gh`
  CLI dependency) - it reads the same fine-grained PAT from a `GITHUB_TOKEN`
  environment variable (inherited from whatever shell started `bridge.py`),
  and the unattended Claude Code run it launches gets that same variable
  passed through so it can open its own pull request via the REST API too.
  The script checks out a fresh `issue-N` branch and invokes Claude Code
  with:
  - `-p` (print mode, non-interactive)
  - `--dangerously-skip-permissions` — the only way to run with nobody there
    to answer a permission prompt
  - `--add-dir` restricted to this one repository
  - `--max-budget-usd 2.00` as a hard spend cap per run
  - a 20-minute wall-clock timeout enforced by the script itself (not by
    Claude Code), so a hung process can't block the pipeline forever
  - `--session-id` / `--resume` so a paused run can be continued later in
    the *same* conversation rather than starting over
- **If the agent has a genuinely ambiguous question**, its prompt instructs
  it to print `NEEDS_HUMAN_INPUT: <question>` and stop without pushing
  anything. The runner reads that, posts the question as an issue comment
  (with a hidden marker so it can find its own question again later), and
  relabels the issue `Waiting for you`.
- **`resume-task`** (new n8n workflow) polls every `Waiting for you` issue on
  the same 5-minute schedule and calls the bridge's `/resume?issue=<number>`
  for all of them unconditionally. The script itself checks whether a human
  has actually replied (any comment after its own marked question) and is a
  harmless no-op if not — so n8n never has to parse free-form human text out
  of a comment and splice it into a shell command.
- **`watch-stuck`** (new n8n workflow) is the timeout half of `Stuck`: if a
  `Building` or `Waiting for you` issue has had no activity (`updated_at`)
  for more than 30 minutes, it is relabelled `Stuck` with a comment
  explaining why, on the assumption that the runner crashed, the machine
  restarted, or nobody has answered yet.
- **Everything else is unchanged.** `track-pull-requests` still moves
  `Building` → `Your QA` → `Done` exactly as in Basic A, and you still merge
  every pull request yourself. The agent can get further unattended, but it
  still can't get code into `main` without you.

**Why `--dangerously-skip-permissions` is scoped this tightly:** this is the
one real safety trade-off Basic B makes versus Basic A, and it is intentional
and minimal rather than an oversight — the runner never touches anything
outside this one repository, never spends more than $2 without stopping,
never runs longer than 20 minutes unsupervised, and never gets to decide
`Approved` or merge a pull request; those two gates are still 100% yours.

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
