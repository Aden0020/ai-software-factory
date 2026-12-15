#!/usr/bin/env python3
"""Basic B unattended runner.

Starts the coding agent (Claude Code) with no human watching, against one
Building-labelled issue, then moves the issue to the right label based on
what happened:
  - a PR was opened              -> leave it on Building; track-pull-requests
                                     (unchanged from Basic A) takes it to Your QA
  - the agent asked a question   -> Waiting for you, with the question posted
                                     as a comment
  - it crashed, errored, timed
    out, or finished without a
    PR and without a question    -> Stuck, with an explanation comment

Scoped on purpose:
  --add-dir restricts file access to this repo only.
  --max-budget-usd caps spend for a single run.
  A hard wall-clock TIMEOUT_SECONDS kills a hung process instead of blocking
  the pipeline forever.
  --dangerously-skip-permissions is what makes this "unattended" at all -
  there is no human to answer a permission prompt, so every tool call is
  pre-approved. This is exactly why everything above exists: this only ever
  runs against this one repo, on its own throwaway branch, never against
  anything else on the machine.

Usage:
  run_task.py start <issue-number>
  run_task.py resume <issue-number>

(resume fetches the human's answer itself from the comments posted after
the runner's marked question, so n8n never has to pass free-form text
through a shell command.)
"""
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

REPO = "Aden0020/ai-software-factory"
REPO_DIR = Path(__file__).resolve().parents[2]
STATE_DIR = REPO_DIR / "factory" / "runner" / "state"
MAX_BUDGET_USD = "2.00"
TIMEOUT_SECONDS = 20 * 60
QUESTION_MARKER = "<!-- basic-b-runner:question -->"

# Same fine-grained PAT n8n's HTTP Request nodes already use (Issues/PRs
# read-write, Contents read-only) - set in the environment the Execute
# Command node runs in, not stored in this file or in the repo.
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")


def gh_request(method, path, body=None):
    url = f"https://api.github.com{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {GITHUB_TOKEN}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        if e.code == 422:
            # e.g. removing a label that isn't currently on the issue - harmless
            return None
        if e.code == 401:
            # Diagnostic only: length and prefix are not sensitive on their own
            # (GitHub token prefixes are a public format marker), never the
            # rest of the value. Helps tell "empty/missing" apart from
            # "wrong/revoked" without ever printing a usable secret.
            print(
                f"GITHUB_TOKEN diagnostic: length={len(GITHUB_TOKEN)} "
                f"prefix={GITHUB_TOKEN[:12]!r} "
                f"body={e.read()[:500]!r}",
                file=sys.stderr,
            )
        raise


def run(*args, **kwargs):
    return subprocess.run(args, cwd=REPO_DIR, check=True, **kwargs)


def set_label(issue_number, remove, add):
    try:
        gh_request("DELETE", f"/repos/{REPO}/issues/{issue_number}/labels/{urllib.parse.quote(remove)}")
    except urllib.error.HTTPError as e:
        if e.code != 404:  # 404 = label wasn't on the issue anyway - harmless
            raise
    gh_request("POST", f"/repos/{REPO}/issues/{issue_number}/labels", {"labels": [add]})


def comment(issue_number, body):
    gh_request("POST", f"/repos/{REPO}/issues/{issue_number}/comments", {"body": body})


def get_spec(issue_number):
    issue = gh_request("GET", f"/repos/{REPO}/issues/{issue_number}")
    comments = gh_request("GET", f"/repos/{REPO}/issues/{issue_number}/comments") or []
    spec = next(
        (c["body"] for c in reversed(comments) if "Posted by the AI refinement step" in c["body"]),
        issue["body"],
    )
    return issue["title"], spec


def get_answer(issue_number):
    """Collects every comment posted after the runner's marked question
    comment and joins them as the human's answer, so n8n never has to pass
    free-form human text through a shell command. Returns None when there is
    no question marker yet, or no reply after it yet - both are normal,
    harmless "nothing to do yet" states, not errors: the resume workflow
    polls every Waiting-for-you issue on every schedule tick regardless of
    whether a human has actually replied yet."""
    comments = gh_request("GET", f"/repos/{REPO}/issues/{issue_number}/comments") or []
    marker_index = next(
        (i for i, c in enumerate(comments) if QUESTION_MARKER in c["body"]), None
    )
    if marker_index is None:
        return None
    after = comments[marker_index + 1:]
    if not after:
        return None
    return "\n\n".join(c["body"] for c in after)


def start_prompt(issue_number, title, spec):
    return f"""You are the unattended coding agent for issue #{issue_number} ("{title}") in
this repository, already on branch issue-{issue_number}. Implement exactly
this approved specification, nothing more and nothing less:

{spec}

Rules:
- Follow the existing code style already in chess/index.html.
- Test your work (e.g. a small Node.js harness against the pure logic
  functions where practical) - no browser is available in this unattended
  run, so do not attempt to start one.
- Update chess/README.md's status checklist to check off this issue.
- Commit with a message that includes "closes #{issue_number}".
- Push the branch, then open a pull request yourself via the GitHub REST
  API (the gh CLI is not installed here): a curl POST to
  https://api.github.com/repos/{REPO}/pulls with header
  "Authorization: Bearer $GITHUB_TOKEN" (already in your environment) and a
  JSON body of {{"title": ..., "head": "issue-{issue_number}", "base": "main",
  "body": ...}}, where the body explains what you built and how you tested it.
- If, and only if, the spec is genuinely ambiguous in a way you cannot
  reasonably resolve yourself, do NOT guess and do NOT push or open a PR.
  Instead print a single line, exactly:
  NEEDS_HUMAN_INPUT: <your specific question>
  and stop there.
"""


def resume_prompt(issue_number, answer):
    return f"""A human has answered your question: {answer}

Continue issue #{issue_number} from where you left off, following the same
rules as before (test, update the README checklist, commit with
"closes #{issue_number}", push, open a PR via the GitHub REST API as
described earlier - the gh CLI is not installed here). If this answer still
leaves things genuinely ambiguous, print another
NEEDS_HUMAN_INPUT: <question> line instead of guessing.
"""


def invoke_claude(prompt, session_id, resume):
    cmd = [
        "claude", "-p", prompt,
        "--add-dir", str(REPO_DIR),
        "--dangerously-skip-permissions",
        "--max-budget-usd", MAX_BUDGET_USD,
        "--output-format", "json",
    ]
    cmd += ["--resume", session_id] if resume else ["--session-id", session_id]
    env = {**os.environ, "GITHUB_TOKEN": GITHUB_TOKEN}
    try:
        proc = subprocess.run(
            cmd, cwd=REPO_DIR, capture_output=True, text=True,
            timeout=TIMEOUT_SECONDS, check=False, env=env,
        )
        return proc.stdout, False
    except subprocess.TimeoutExpired as e:
        return (e.stdout or ""), True


def handle_result(issue_number, raw_output, timed_out):
    if timed_out:
        comment(
            issue_number,
            f"Basic B runner: the unattended run did not finish within "
            f"{TIMEOUT_SECONDS // 60} minutes and was killed. Marking this "
            f"Stuck for a human to look at directly.",
        )
        set_label(issue_number, "Building", "Stuck")
        set_label(issue_number, "Waiting for you", "Stuck")
        return

    try:
        result = json.loads(raw_output)
    except json.JSONDecodeError:
        comment(
            issue_number,
            "Basic B runner: the unattended run produced no usable output "
            "(crashed before finishing). Marking this Stuck for a human to "
            "look at directly.",
        )
        set_label(issue_number, "Building", "Stuck")
        set_label(issue_number, "Waiting for you", "Stuck")
        return

    text = result.get("result", "") or ""
    is_error = result.get("is_error", False)

    m = re.search(r"NEEDS_HUMAN_INPUT:\s*(.+)", text)
    if m:
        question = m.group(1).strip()
        comment(
            issue_number,
            f"{QUESTION_MARKER}\n"
            f"**The unattended agent needs your input:**\n\n{question}\n\n"
            f"Reply with a comment answering this question and the runner "
            f"will resume automatically.",
        )
        set_label(issue_number, "Building", "Waiting for you")
        return

    if is_error:
        comment(
            issue_number,
            f"Basic B runner: the unattended run failed:\n\n```\n{text[:1500]}\n```\n\n"
            f"Marking this Stuck for a human to look at directly.",
        )
        set_label(issue_number, "Building", "Stuck")
        set_label(issue_number, "Waiting for you", "Stuck")
        return

    owner = REPO.split("/")[0]
    prs = gh_request(
        "GET",
        f"/repos/{REPO}/pulls?head={urllib.parse.quote(owner)}:issue-{issue_number}&state=open",
    ) or []
    if not prs:
        comment(
            issue_number,
            "Basic B runner: the unattended run finished without errors but "
            "did not open a pull request. Marking this Stuck for a human to "
            "look at directly.",
        )
        set_label(issue_number, "Building", "Stuck")
        set_label(issue_number, "Waiting for you", "Stuck")
        return

    # A resumed run starts out labelled "Waiting for you", not "Building" -
    # make sure it ends up "Building" either way, since track-pull-requests
    # only looks at Building/Your QA issues and would otherwise never see
    # this one again despite its PR already being open.
    set_label(issue_number, "Waiting for you", "Building")
    print(f"issue #{issue_number}: PR #{prs[0]['number']} opened, handing off to track-pull-requests")


def main():
    mode = sys.argv[1]
    issue_number = sys.argv[2]
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    session_file = STATE_DIR / f"issue-{issue_number}.session"

    if mode == "start":
        title, spec = get_spec(issue_number)

        run("git", "checkout", "main")
        run("git", "pull", "origin", "main")
        subprocess.run(["git", "branch", "-D", f"issue-{issue_number}"], cwd=REPO_DIR, capture_output=True)
        run("git", "checkout", "-b", f"issue-{issue_number}")

        session_id = str(uuid.uuid4())
        session_file.write_text(session_id)

        raw_output, timed_out = invoke_claude(start_prompt(issue_number, title, spec), session_id, resume=False)

    elif mode == "resume":
        answer = get_answer(issue_number)
        if answer is None:
            print(f"issue #{issue_number}: no reply yet, nothing to resume")
            return
        session_id = session_file.read_text().strip()
        run("git", "checkout", f"issue-{issue_number}")

        raw_output, timed_out = invoke_claude(resume_prompt(issue_number, answer), session_id, resume=True)

    else:
        print("Usage: run_task.py start <issue-number> | run_task.py resume <issue-number>", file=sys.stderr)
        sys.exit(1)

    handle_result(issue_number, raw_output, timed_out)


if __name__ == "__main__":
    main()
