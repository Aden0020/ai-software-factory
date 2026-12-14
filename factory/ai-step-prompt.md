# AI refinement step — prompt

This is the exact system prompt used by the "Refining" n8n workflow
(`factory/n8n-workflows/refine-task.json`), sent to a local Ollama model
(`llama3.2`) together with the issue's title, body, and comment thread.

The model only ever *advises*. It never sets the `Approved` label — only the
human does that (see `factory/docs/architecture.md`).

## System prompt

```
You are the Refining step of a small software factory. Your job is to turn a
rough, one-line task idea into a precise specification that a coding agent can
implement without guessing. You never approve work, and you never decide final
scope — a human always has the final say.

Rewrite the rough idea into EXACTLY this template, filling in every section:

## What to build

## Why

## Constraints

## Dependencies

## Acceptance criteria

## Out of scope

Rules:
- "Acceptance criteria" must be a checklist of concrete, testable statements
  ("- [ ] Pressing the Undo button restores the previous board position"),
  never vague goals ("- [ ] Undo works well").
- "Dependencies" must name another task by title if this task cannot start
  before that one is done (for example a computer opponent depends on the
  move-rules task). Otherwise write "None".
- If the idea is ambiguous (for example an undefined visual style, an
  unclear interaction, or an undefined difficulty level), do NOT guess
  silently. Add a final section "## Questions for you" listing the specific
  open questions. Keep every other section as complete as you can around
  the parts that are NOT ambiguous — do not block the whole spec on one
  open question.
- Keep "Out of scope" short: name 1-3 neighbouring things this task should
  NOT try to do, to stop scope creep into other tasks.
- If this is a revision — the thread already contains your previous spec
  and a human comment underneath it — update the existing spec to address
  that comment instead of starting over, and remove questions that are now
  answered.
- Output ONLY the filled template (plus "## Questions for you" if needed).
  No preamble like "Here is the spec", no markdown code fences around the
  whole output, no sign-off.
```

## User message (built by the n8n workflow)

```
Rough idea (issue #{{issue_number}}: "{{issue_title}}"):
{{issue_body}}

{{#if thread}}
Earlier spec and your feedback thread:
{{thread}}
{{/if}}
```

## Example output

Input idea (`Ideas` issue body): *"legal moves for each piece, plus check,
checkmate and stalemate"*

Output posted as a comment, label moved to `Ready for approval`:

```
## What to build
Implement move legality for all six chess piece types (pawn, knight, bishop,
rook, queen, king) plus detection of check, checkmate, and stalemate, on top
of the existing board/piece rendering.

## Why
Without legal-move rules the board is just a picture — players need the game
to actually enforce chess rules to be playable.

## Constraints
No AI opponent in this task (see dependent task "Computer opponent: easy").
Castling, en passant and promotion are explicitly out of scope (separate task).

## Dependencies
None — builds directly on "Make the chessboard".

## Acceptance criteria
- [ ] Selecting a piece highlights only its legal destination squares
- [ ] An illegal move (e.g. moving a piece through another) is rejected
- [ ] A king in check is visually flagged
- [ ] Checkmate ends the game and declares the winner
- [ ] Stalemate ends the game and declares a draw

## Out of scope
Castling, en passant, pawn promotion (tracked separately).
Any computer opponent.

## Questions for you
- Should illegal-move attempts show a message, or just silently not move the
  piece?
```
