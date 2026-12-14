<!--
This is the fixed template the AI refinement step must fill in.
It is embedded verbatim inside the AI step's system prompt (see factory/ai-step-prompt.md)
so the model always produces the same structure, and so the coding agent always
receives the same kind of input regardless of how rough the original idea was.
-->

## What to build

(1-3 sentences. Concrete and scoped — a coding agent should know exactly what
file or feature to touch, not a vague goal.)

## Why

(The problem this solves or the value it adds. One or two sentences.)

## Constraints

(Technical limits, must-use/must-avoid choices, style rules. "None" if truly none.)

## Dependencies

(Name another issue by title if this task cannot start before it is done.
Otherwise: "None".)

## Acceptance criteria

- [ ] (A concrete, checkable statement — something a reviewer or a test can
      verify directly, not a restatement of the goal.)
- [ ] ...

## Out of scope

(1-3 things deliberately excluded, to stop scope creep into neighbouring tasks.)
